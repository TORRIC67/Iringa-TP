"""Announcements ("Toa Taarifa"): short messages sent to customers.

Sending:
  Agent -> only customers in their assigned street(s), or one of those streets.
  Admin -> a whole zone, or one street/mtaa in it.
  Super admin -> the same, after choosing the zone.

Reading:
  A resident sees messages for their zone, their street, and messages an agent sent
  for the streets that agent covers (including the resident's own street).
"""
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_roles
from app.models.agent_ward import AgentWard
from app.models.announcement import Announcement
from app.models.customer import Customer
from app.models.provider import ServiceProvider
from app.models.user import Role, User
from app.schemas import AnnouncementCreate, AnnouncementOut

router = APIRouter(prefix="/announcements", tags=["announcements"])

_SENDERS = (Role.ADMIN, Role.SUPER_ADMIN, Role.AGENT)


def _my_wards(db: Session, user: User) -> List[str]:
    return list(db.scalars(select(AgentWard.ward).where(AgentWard.user_id == user.id).order_by(AgentWard.ward)).all())


def _zone_wards(db: Session, provider_id: int) -> List[str]:
    return list(
        db.scalars(
            select(Customer.ward).where(Customer.provider_id == provider_id).distinct().order_by(Customer.ward)
        ).all()
    )


def _target_provider(db: Session, user: User, requested: Optional[int]) -> int:
    """The one zone an announcement belongs to. A regular admin is always their own."""
    if user.role == Role.SUPER_ADMIN:
        if requested is None:
            raise HTTPException(400, "provider_id is required for a super admin")
        provider = db.get(ServiceProvider, requested)
        if provider is None or not provider.is_active:
            raise HTTPException(404, "Service provider not found")
        return provider.id
    if user.provider_id is None:
        raise HTTPException(400, "Your account has no service provider assigned")
    return user.provider_id


def _out(db: Session, a: Announcement) -> AnnouncementOut:
    author = db.get(User, a.author_user_id)
    agent = db.get(User, a.agent_id) if a.agent_id else None
    return AnnouncementOut(
        id=a.id,
        message=a.message,
        ward=a.ward,
        agent_id=a.agent_id,
        author_name=author.full_name if author else None,
        agent_name=agent.full_name if agent else None,
        created_at=a.created_at,
    )


@router.get("/options")
def announcement_options(
    provider_id: Optional[int] = Query(default=None),
    user: User = Depends(require_roles(*_SENDERS)),
    db: Session = Depends(get_db),
):
    """Everything the send screen needs: which streets can be targeted, and (for a
    super admin only) which zones they may choose from."""
    if user.role == Role.AGENT:
        wards = _my_wards(db, user)
        return {
            "role": user.role,
            "provider_id": user.provider_id,
            "wards": wards,
            "can_send_all": bool(wards),
            "providers": [],
        }

    providers = []
    if user.role == Role.SUPER_ADMIN:
        rows = db.scalars(
            select(ServiceProvider).where(ServiceProvider.is_active.is_(True)).order_by(ServiceProvider.name)
        ).all()
        providers = [{"id": p.id, "name": p.name} for p in rows]
        if provider_id is None:
            return {
                "role": user.role,
                "provider_id": None,
                "wards": [],
                "can_send_all": False,
                "providers": providers,
            }

    target = provider_id if user.role == Role.SUPER_ADMIN else user.provider_id
    if target is None:
        raise HTTPException(400, "Your account has no service provider assigned")
    return {
        "role": user.role,
        "provider_id": target,
        "wards": _zone_wards(db, target),
        "can_send_all": True,
        "providers": providers,
    }


@router.post("", response_model=AnnouncementOut, status_code=201)
def create_announcement(
    data: AnnouncementCreate,
    user: User = Depends(require_roles(*_SENDERS)),
    db: Session = Depends(get_db),
):
    if user.role == Role.AGENT:
        if user.provider_id is None:
            raise HTTPException(400, "Your account has no service provider assigned")
        wards = _my_wards(db, user)
        if not wards:
            raise HTTPException(400, "You have no streets assigned yet")
        if data.ward and data.ward not in wards:
            raise HTTPException(400, "You can only send to a street assigned to you")
        provider_id = user.provider_id
        agent_id = user.id
    else:
        provider_id = _target_provider(db, user, data.provider_id)
        if data.ward and data.ward not in _zone_wards(db, provider_id):
            raise HTTPException(400, "That street is not in this zone")
        agent_id = None

    announcement = Announcement(
        provider_id=provider_id,
        ward=data.ward,
        agent_id=agent_id,
        author_user_id=user.id,
        message=data.message,
    )
    db.add(announcement)
    db.commit()
    db.refresh(announcement)
    return _out(db, announcement)


@router.get("/history", response_model=List[AnnouncementOut])
def announcement_history(
    provider_id: Optional[int] = Query(default=None),
    user: User = Depends(require_roles(*_SENDERS)),
    db: Session = Depends(get_db),
):
    """What this sender has sent recently (agents see only their own messages)."""
    query = select(Announcement).order_by(Announcement.id.desc()).limit(50)
    if user.role == Role.AGENT:
        query = query.where(Announcement.agent_id == user.id)
    else:
        if user.role == Role.SUPER_ADMIN and provider_id is None:
            return []  # nothing to show until a zone is chosen on the send screen
        query = query.where(Announcement.provider_id == _target_provider(db, user, provider_id))
    return [_out(db, a) for a in db.scalars(query).all()]


@router.get("/mine", response_model=List[AnnouncementOut])
def my_announcements(user: User = Depends(require_roles(Role.RESIDENT)), db: Session = Depends(get_db)):
    """The messages the logged-in customer may see: zone-wide, their street, or an agent's
    message that covers their street."""
    customer = db.scalar(select(Customer).where(Customer.user_id == user.id))
    if customer is None:
        raise HTTPException(404, "No customer profile for this user")

    agent_covers_my_street = (
        select(AgentWard.id)
        .where(AgentWard.user_id == Announcement.agent_id, AgentWard.ward == customer.ward)
        .correlate(Announcement)
        .exists()
    )
    rows = db.scalars(
        select(Announcement)
        .where(
            Announcement.provider_id == customer.provider_id,
            or_(
                Announcement.ward == customer.ward,
                and_(Announcement.ward.is_(None), Announcement.agent_id.is_(None)),
                and_(
                    Announcement.ward.is_(None),
                    Announcement.agent_id.is_not(None),
                    agent_covers_my_street,
                ),
            ),
        )
        .order_by(Announcement.id.desc())
        .limit(30)
    ).all()
    return [_out(db, a) for a in rows]
