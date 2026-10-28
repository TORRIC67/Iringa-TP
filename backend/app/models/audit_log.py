"""audit_logs table - who changed what, and when (account changes by admins).

Rows are only ever added. A super admin can read them (Admins tab) to see, for example, that an admin
renamed themself or that a phone number was changed, and by whom."""
from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    actor_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)  # who did it
    target_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)  # whose account
    action: Mapped[str] = mapped_column(String(40))  # e.g. "name_changed", "phone_changed"
    detail: Mapped[str] = mapped_column(String(300), default="")  # e.g. "Asha -> Asha M."
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
