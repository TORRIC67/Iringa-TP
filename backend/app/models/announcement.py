"""announcements table - a message an agent or admin sends to customers.

Targeting (all rows always belong to one zone/provider):
  ward set                       -> only that street/mtaa
  ward NULL + agent_id set       -> every street assigned to that agent
  ward NULL + agent_id NULL      -> the whole zone
"""
from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Announcement(Base):
    __tablename__ = "announcements"

    id: Mapped[int] = mapped_column(primary_key=True)
    provider_id: Mapped[int] = mapped_column(ForeignKey("providers.id"), index=True)
    ward: Mapped[Optional[str]] = mapped_column(String(80), nullable=True, index=True)
    # Set only when a field agent sent it: all their assigned streets (ward NULL) or one of them.
    agent_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    author_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    message: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
