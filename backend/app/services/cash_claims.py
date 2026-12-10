"""Customer-initiated "Lipa Cash kwa Wakala" claims.

The resident says they already handed cash to a field agent. Nothing is marked paid
yet: the claim waits as `pending_verification` until an agent who covers that street
confirms it. Confirming reuses the normal completion path, so the customer becomes
Paid and the cash joins the agent's remittance debt exactly like money the agent
recorded himself.

The existing instant agent collection stays untouched: that still creates
provider="cash" rows; these claims use provider="cash_claim".
"""
import logging
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.agent_ward import AgentWard
from app.models.customer import Customer
from app.models.payment import Payment
from app.models.user import User
from app.payments.base import PaymentStatus
from app.payments.service import AlreadyPaidError, on_payment_completed
from app.services import audit
from app.services.bank_receipts import has_pending_receipt
from app.services.billing import today_tz

log = logging.getLogger(__name__)


class CashClaimError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


def _agent_wards(db: Session, agent_id: int) -> List[str]:
    return list(db.scalars(select(AgentWard.ward).where(AgentWard.user_id == agent_id)).all())


def _claim_out(payment: Payment, customer: Customer) -> Dict:
    return {
        "id": payment.id,
        "order_id": payment.order_id,
        "customer_id": payment.customer_id,
        "billing_period": payment.billing_period,
        "amount": payment.amount,
        "status": payment.status,
        "created_at": payment.created_at,
        "customer_name": customer.full_name,
        "phone": customer.phone,
        "ward": customer.ward,
    }


def create_cash_claim(db: Session, *, customer: Customer, billing_period: Optional[str] = None) -> Payment:
    """Create (or return the already waiting) claim for this customer/month."""
    if not customer.is_active:
        raise CashClaimError("Customer not found", 404)
    if not customer.phone_verified:
        raise CashClaimError(
            "Namba ya simu ya mteja haijathibitishwa (OTP). / The customer's phone number is not verified (OTP) yet."
        )

    period = billing_period or today_tz().strftime("%Y-%m")
    if has_pending_receipt(db, customer.id, period):
        raise CashClaimError(
            "Una risiti ya benki inasubiri uthibitisho kwa mwezi huu. / "
            "A bank receipt for this month is waiting for review. Wait for it before claiming a cash payment.", 423
        )
    already_paid = db.scalar(
        select(Payment.id).where(
            Payment.customer_id == customer.id,
            Payment.billing_period == period,
            Payment.purpose == "monthly_bill",
            Payment.status == PaymentStatus.COMPLETED.value,
        )
    )
    if already_paid:
        raise AlreadyPaidError(f"Customer {customer.id} already paid for {period}")

    waiting = db.scalar(
        select(Payment)
        .where(
            Payment.customer_id == customer.id,
            Payment.billing_period == period,
            Payment.method == "cash",
            Payment.provider == "cash_claim",
            Payment.status == PaymentStatus.PENDING_VERIFICATION.value,
        )
        .order_by(Payment.id.desc())
    )
    if waiting is not None:
        return waiting  # the same claim, not a second one

    amount = customer.effective_fee_tzs
    payment = Payment(
        customer_id=customer.id,
        provider_id=customer.provider_id,
        provider="cash_claim",
        method="cash",
        order_id=f"CASHCLAIM-{customer.id}-{period}-{int(datetime.now(timezone.utc).timestamp())}",
        phone=customer.phone,
        billing_period=period,
        amount=amount,
        fee=0,
        net_amount=amount,
        purpose="monthly_bill",
        status=PaymentStatus.PENDING_VERIFICATION.value,
    )
    try:
        db.add(payment)
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(payment)
    log.info("Customer %s claimed cash payment for %s (TZS %s)", customer.id, period, amount)
    return payment


def pending_claim_for_customer(db: Session, customer_id: int) -> Optional[Payment]:
    """The customer's newest claim still waiting for an agent (for the payment screen)."""
    return db.scalar(
        select(Payment)
        .where(
            Payment.customer_id == customer_id,
            Payment.method == "cash",
            Payment.provider == "cash_claim",
            Payment.status == PaymentStatus.PENDING_VERIFICATION.value,
        )
        .order_by(Payment.id.desc())
    )


def list_agent_claims(db: Session, agent: User) -> List[Dict]:
    """Pending claims from customers in this agent's own streets."""
    wards = _agent_wards(db, agent.id)
    if not wards:
        return []
    rows = db.execute(
        select(Payment, Customer)
        .join(Customer, Payment.customer_id == Customer.id)
        .where(
            Payment.method == "cash",
            Payment.provider == "cash_claim",
            Payment.status == PaymentStatus.PENDING_VERIFICATION.value,
            Payment.provider_id == agent.provider_id,
            Customer.ward.in_(wards),
        )
        .order_by(Payment.id.asc())
    ).all()
    return [_claim_out(payment, customer) for payment, customer in rows]


def _claim_for_agent(db: Session, agent: User, claim_id: int) -> Tuple[Payment, Customer]:
    claim = db.scalar(select(Payment).where(Payment.id == claim_id).with_for_update())
    if (
        claim is None
        or claim.method != "cash"
        or claim.provider != "cash_claim"
        or claim.status != PaymentStatus.PENDING_VERIFICATION.value
    ):
        raise CashClaimError("Ombi la malipo halipo au limeshughulikiwa. / Claim not found or already handled.", 404)
    customer = db.get(Customer, claim.customer_id)
    if customer is None or claim.provider_id != agent.provider_id or customer.ward not in _agent_wards(db, agent.id):
        raise CashClaimError("Customer not found in your streets", 404)
    return claim, customer


def confirm_cash_claim(db: Session, *, agent: User, claim_id: int) -> Dict:
    """The agent really received the cash: mark the month paid and add the cash to their debt."""
    try:
        claim, customer = _claim_for_agent(db, agent, claim_id)
        claim.agent_id = agent.id
        claim.status = PaymentStatus.COMPLETED.value
        claim.completed_at = datetime.now(timezone.utc)
        on_payment_completed(db, claim)  # customer paid + collection list, same transaction
        audit.record(
            db, agent, customer.user, "cash_claim_confirmed",
            f"TZS {claim.amount:,} for {claim.billing_period} ({customer.full_name})",
        )
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(claim)
    log.info("Agent %s confirmed cash claim %s for customer %s", agent.id, claim.id, customer.id)
    return _claim_out(claim, customer)


def reject_cash_claim(db: Session, *, agent: User, claim_id: int, reason: Optional[str] = None) -> Dict:
    """The agent says they never received this cash. The customer may submit a new claim."""
    try:
        claim, customer = _claim_for_agent(db, agent, claim_id)
        claim.status = PaymentStatus.FAILED.value
        detail = f"TZS {claim.amount:,} for {claim.billing_period} ({customer.full_name})"
        if reason:
            detail += f" - {reason[:300]}"
        audit.record(db, agent, customer.user, "cash_claim_rejected", detail)
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(claim)
    log.info("Agent %s rejected cash claim %s for customer %s", agent.id, claim.id, customer.id)
    return _claim_out(claim, customer)
