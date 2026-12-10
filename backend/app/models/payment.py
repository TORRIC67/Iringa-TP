"""`payments` table - replaces the earlier "payments-placeholder" table.

One row = one payment attempt. A customer can have several attempts for the
same month (e.g. first one failed), but only one should end up 'completed'.
"""
from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base  # <- adjust to wherever your declarative Base lives


class Payment(Base):
    __tablename__ = "payments"

    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), index=True)
    # Copied from the customer at payment time, so zone reports stay correct even if a
    # customer is ever moved to a different provider later.
    provider_id: Mapped[Optional[int]] = mapped_column(ForeignKey("providers.id"), nullable=True, index=True)
    provider: Mapped[str] = mapped_column(String(30), default="harakapay")
    order_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)  # HarakaPay order_id
    phone: Mapped[str] = mapped_column(String(20))
    billing_period: Mapped[str] = mapped_column(String(7), index=True)  # e.g. "2026-09"

    # Money in whole TZS. We store what HarakaPay reports instead of calculating
    # the fee ourselves (see note about 5.9% vs 6% in the docs).
    amount: Mapped[int]
    fee: Mapped[int] = mapped_column(default=0)
    net_amount: Mapped[int] = mapped_column(default=0)

    # "monthly_bill" (the normal case) or "wallet_topup" (adds to the customer's wallet
    # instead of marking a bill paid - see on_payment_completed()).
    purpose: Mapped[str] = mapped_column(String(20), default="monthly_bill")
    # How the customer paid: "push" (USSD prompt), "qr", "bank" (transfer + uploaded receipt),
    # "wallet", or "cash" (a field agent collected physical money door-to-door).
    method: Mapped[str] = mapped_column(String(10), default="push")
    # Cash only: the agent (users.id, role=agent) who collected the money. The cash is the
    # agent's debt to the company until it is handed over (see AgentRemittance).
    agent_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    # Cash only: set once an admin records the hand-over. NULL = still owed by the agent.
    remittance_id: Mapped[Optional[int]] = mapped_column(ForeignKey("agent_remittances.id"), nullable=True, index=True)
    qr_data: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # text drawn as the QR code (method = qr)
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
