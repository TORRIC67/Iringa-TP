"""phone_change_otps table - the code that proves a super admin owns the NEW phone number they want to switch to.

Same rules as the signup and reset codes (stored hashed, attempts counted, limited sends). It also remembers
which new number the code was sent to, so the number cannot be swapped between asking for and confirming the change."""
from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class PhoneChangeOtp(Base):
    __tablename__ = "phone_change_otps"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True, index=True)
    new_phone: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    code_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    attempts: Mapped[int] = mapped_column(default=0)
    window_started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    sends_in_window: Mapped[int] = mapped_column(default=0)
    last_sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
