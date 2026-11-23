"""Agent cash collection: a field agent takes physical money door-to-door and marks the bill paid.

The cash stays the agent's debt to the company until an admin records a hand-over
(settle_cash). Both actions are atomic: the Payment row, the customer's paid status /
collection stop, and the debt ledger all commit together or not at all. Nothing is ever
deleted - settling only links payments to an AgentRemittance row, keeping the audit trail.
"""
import logging
from datetime import datetime, timezone
from typing import Dict, List, Optional

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.models.agent_remittance import AgentRemittance
from app.models.customer import Customer
from app.models.payment import Payment
from app.models.user import User
from app.payments.base import PaymentStatus
from app.payments.service import AlreadyPaidError, on_payment_completed
from app.services import audit
from app.services.bank_receipts import has_pending_receipt
from app.services.billing import today_tz

log = logging.getLogger(__name__)


class CashCollectionError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


def _cash_payments_query(agent_ids: List[int]):
    """Every completed cash payment collected by these agents (the debt ledger's source)."""
    return select(Payment).where(
        Payment.agent_id.in_(agent_ids),
        Payment.method == "cash",
        Payment.status == PaymentStatus.COMPLETED.value,
    )


def collect_cash(db: Session, *, agent: User, customer: Customer, billing_period: Optional[str] = None) -> Payment:
    """The agent received this month's fee in physical cash. Records a completed cash Payment
    and marks the customer paid + adds them to today's collection list, in ONE transaction.
    The amount is fixed server-side (the customer's effective fee) - never taken from the client."""
    if not customer.is_active:
        raise CashCollectionError("Customer not found", 404)
    if not customer.phone_verified:
        raise CashCollectionError(
            "Namba ya simu ya mteja haijathibitishwa (OTP). / The customer's phone number is not verified (OTP) yet."
        )

    period = billing_period or today_tz().strftime("%Y-%m")
    if has_pending_receipt(db, customer.id, period):
        raise CashCollectionError(
            "Una risiti ya benki inasubiri uthibitisho kwa mwezi huu. / "
            "A bank receipt for this month is waiting for review. Wait for it before collecting cash.", 423
        )
    already_paid = db.scalar(
        select(Payment.id).where(
            Payment.customer_id == customer.id, Payment.billing_period == period,
            Payment.purpose == "monthly_bill", Payment.status == PaymentStatus.COMPLETED.value,
        )
    )
    if already_paid:
        raise AlreadyPaidError(f"Customer {customer.id} already paid for {period}")

    amount = customer.effective_fee_tzs
    payment = Payment(
        customer_id=customer.id, provider_id=customer.provider_id, provider="cash", method="cash",
        agent_id=agent.id, order_id=f"CASH-{customer.id}-{period}-{int(datetime.now(timezone.utc).timestamp())}",
        phone=customer.phone, billing_period=period, amount=amount, fee=0, net_amount=amount,
        purpose="monthly_bill", status=PaymentStatus.COMPLETED.value, completed_at=datetime.now(timezone.utc),
    )
    try:
        db.add(payment)
        db.flush()
        on_payment_completed(db, payment)  # paid status + today's collection list, same transaction
        audit.record(db, agent, customer.user, "cash_collected", f"TZS {amount:,} for {period} ({customer.full_name})")
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(payment)
    log.info("Agent %s collected TZS %s cash from customer %s for %s", agent.id, amount, customer.id, period)
    return payment


def cash_summaries(db: Session, agent_ids: List[int]) -> Dict[int, dict]:
    """Per-agent cash totals in ONE grouped query (no N+1 when the admin lists all agents).
    unremitted = completed cash payments not yet linked to a hand-over = what the agent owes."""
    empty = {"cash_customers": 0, "cash_collected_tzs": 0, "cash_unremitted_tzs": 0, "cash_remitted_tzs": 0}
    if not agent_ids:
        return {}
    unremitted = func.coalesce(func.sum(case((Payment.remittance_id.is_(None), Payment.amount), else_=0)), 0)
    rows = db.execute(
        select(
            Payment.agent_id,
            func.count(func.distinct(Payment.customer_id)),
            func.coalesce(func.sum(Payment.amount), 0),
            unremitted,
        )
        .where(
            Payment.agent_id.in_(agent_ids),
            Payment.method == "cash",
            Payment.status == PaymentStatus.COMPLETED.value,
        )
        .group_by(Payment.agent_id)
    ).all()
    out = {aid: dict(empty) for aid in agent_ids}
    for agent_id, customers, collected, owed in rows:
        out[agent_id] = {
            "cash_customers": customers,
            "cash_collected_tzs": collected,
            "cash_unremitted_tzs": owed,
            "cash_remitted_tzs": collected - owed,
        }
    return out


def agent_cash_summary(db: Session, agent_id: int) -> dict:
    return cash_summaries(db, [agent_id])[agent_id]


def settle_cash(db: Session, *, agent: User, admin: User, note: Optional[str] = None) -> AgentRemittance:
    """The admin received the agent's physical cash. Links every outstanding cash payment to a
    new AgentRemittance row in ONE transaction - the debt clears, the payment history stays."""
    try:
        # Lock the outstanding rows so two admins settling at once cannot double-count.
        outstanding = db.scalars(
            _cash_payments_query([agent.id]).where(Payment.remittance_id.is_(None)).with_for_update()
        ).all()
        if not outstanding:
            raise CashCollectionError("Hakuna taslimu inayosubiri kufikishwa. / There is no unremitted cash for this agent.", 400)

        amount = sum(p.amount for p in outstanding)
        remittance = AgentRemittance(
            agent_user_id=agent.id, provider_id=agent.provider_id, amount_tzs=amount,
            payments_count=len(outstanding), settled_by_user_id=admin.id,
            note=(note or "").strip()[:200] or None,
        )
        db.add(remittance)
        db.flush()
        for payment in outstanding:
            payment.remittance_id = remittance.id
        audit.record(db, admin, agent, "cash_settled", f"TZS {amount:,} ({len(outstanding)} payments)")
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(remittance)
    log.info("Admin %s settled TZS %s cash from agent %s (%s payments)", admin.id, amount, agent.id, len(outstanding))
    return remittance


def list_remittances(db: Session, agent_id: int, limit: int = 50) -> List[AgentRemittance]:
    return db.scalars(
        select(AgentRemittance).where(AgentRemittance.agent_user_id == agent_id)
        .order_by(AgentRemittance.id.desc()).limit(min(limit, 200))
    ).all()
