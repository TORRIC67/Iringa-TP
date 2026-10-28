"""A tiny helper: write one line to the audit log. It only adds the row - the caller commits, so the log entry
and the change it describes are saved together (or neither is)."""
from typing import Optional

from sqlalchemy.orm import Session

from app.models.audit_log import AuditLog
from app.models.user import User


def record(db: Session, actor: Optional[User], target: Optional[User], action: str, detail: str = "") -> None:
    db.add(AuditLog(
        actor_user_id=actor.id if actor else None,
        target_user_id=target.id if target else None,
        action=action[:40],
        detail=detail[:300],
    ))
