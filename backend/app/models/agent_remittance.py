"""agent_remittances table - one row per cash hand-over from a field agent to the company.

An agent collects physical cash door-to-door (Payment rows with method='cash' and agent_id set).
Until an admin records a remittance here, that cash is the agent's debt to the company.
Settling links the outstanding cash payments to a remittance row (Payment.remittance_id) -
nothing is ever deleted, so the full history stays auditable."""
from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class AgentRemittance(Base):
    __tablename__ = "agent_remittances"

    id: Mapped[int] = mapped_column(primary_key=True)
    agent_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)  # whose cash was handed over
    provider_id: Mapped[Optional[int]] = mapped_column(ForeignKey("providers.id"), nullable=True, index=True)  # agent's zone at settlement time
    amount_tzs: Mapped[int]  # total physical cash received from the agent
    payments_count: Mapped[int] = mapped_column(default=0)  # how many cash payments this settlement covers
    settled_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))  # the admin who received the cash
    note: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)  # optional remark, e.g. "hand-delivered at office"
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
