"""Admin: send the monthly billing SMS, send reminders, and see the SMS history.
Also: /billing/auto-run, a locked door an outside timer can knock on the 1st of the month."""
import hmac
from typing import List, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_optional_scope, require_roles
from app.core.config import settings
from app.models.customer import Customer
from app.models.sms_log import SmsLog
from app.models.user import Role, User
from app.services.billing import today_tz
from app.sms.service import get_sms_provider, send_billing_sms, send_reminder_sms

router = APIRouter(prefix="/admin", tags=["billing"], dependencies=[Depends(require_roles(*Role.ADMINS))])


class BillingRequest(BaseModel):
    customer_ids: Optional[List[int]] = None  # leave empty = every customer (in your zone)
    billing_period: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}$")  # default: this month
    force: bool = False  # True = send again even if this month's SMS already went out


@router.post("/billing/send")
def send_billing(body: BillingRequest, scope: Optional[int] = Depends(get_optional_scope), db: Session = Depends(get_db)):
    try:
        provider = get_sms_provider()
    except RuntimeError as exc:
        raise HTTPException(503, str(exc))

    period = body.billing_period or today_tz().strftime("%Y-%m")
    query = select(Customer).join(User, User.id == Customer.user_id).where(User.is_active.is_(True), User.phone_verified.is_(True)).order_by(Customer.id)
    if scope is not None:
        query = query.where(Customer.provider_id == scope)
    if body.customer_ids:
        query = query.where(Customer.id.in_(body.customer_ids))
    customers = db.scalars(query).all()
    if not customers:
        raise HTTPException(404, "No customers found")

    result = send_billing_sms(db, provider, customers, period, body.force)
    result.update(billing_period=period, sms_provider=settings.SMS_PROVIDER)
    return result


class ReminderRequest(BaseModel):
    customer_ids: Optional[List[int]] = None  # leave empty = every customer in your zone who has not paid
    billing_period: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}$")  # default: this month
    # Skip anyone who got an SMS from us in the last N hours (protects you from paying twice for a double click).
    recent_hours: int = Field(default=24, ge=0, le=720)


@router.post("/billing/remind")
def send_reminder(body: ReminderRequest, scope: Optional[int] = Depends(get_optional_scope), db: Session = Depends(get_db)):
    """Payment reminder for customers who still have not paid this month. Can be sent as often as the admin likes."""
    try:
        provider = get_sms_provider()
    except RuntimeError as exc:
        raise HTTPException(503, str(exc))

    period = body.billing_period or today_tz().strftime("%Y-%m")
    query = select(Customer).join(User, User.id == Customer.user_id).where(User.is_active.is_(True), User.phone_verified.is_(True)).order_by(Customer.id)
    if scope is not None:
        query = query.where(Customer.provider_id == scope)
    if body.customer_ids:
        query = query.where(Customer.id.in_(body.customer_ids))
    customers = db.scalars(query).all()
    if not customers:
        raise HTTPException(404, "No customers found")

    result = send_reminder_sms(db, provider, customers, period, body.recent_hours)
    result.update(billing_period=period, sms_provider=settings.SMS_PROVIDER)
    return result


# ---- the monthly timer's door --------------------------------------------------------------------------------
cron_router = APIRouter(prefix="/billing", tags=["billing-auto"])


@cron_router.api_route("/auto-run", methods=["GET", "POST"], include_in_schema=False)
def auto_run(
    key: Optional[str] = Query(default=None),
    x_cron_secret: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    """Sends this month's billing SMS to every customer (all zones) who has not paid and has not had it yet.
    Safe to call twice: whoever already got this month's SMS is skipped, so nobody is charged twice.
    Locked with CRON_SECRET (sent as header X-Cron-Secret, or as ?key=). No CRON_SECRET set = door closed."""
    secret = settings.CRON_SECRET.strip()
    given = (x_cron_secret or key or "").strip()
    if not secret or not hmac.compare_digest(secret.encode(), given.encode()):
        raise HTTPException(404, "Not found")  # same answer whether it is closed or the key is wrong
    try:
        provider = get_sms_provider()
    except RuntimeError as exc:
        raise HTTPException(503, str(exc))

    period = today_tz().strftime("%Y-%m")
    customers = db.scalars(
        select(Customer).join(User, User.id == Customer.user_id)
        .where(User.is_active.is_(True), User.phone_verified.is_(True)).order_by(Customer.id)
    ).all()
    result = send_billing_sms(db, provider, customers, period, False)
    result.pop("details", None)  # counts only: this door has no login, so it tells nothing about people
    result.update(billing_period=period)
    return result


@router.get("/sms-logs")
def sms_logs(limit: int = 50, scope: Optional[int] = Depends(get_optional_scope), db: Session = Depends(get_db)):
    q = select(SmsLog).order_by(SmsLog.id.desc())
    if scope is not None:
        q = q.join(Customer, Customer.id == SmsLog.customer_id).where(Customer.provider_id == scope)
    rows = db.scalars(q.limit(min(limit, 200))).all()
    return [
        {"id": r.id, "customer_id": r.customer_id, "phone": r.phone, "period": r.period,
         "status": r.status, "error": r.error, "message": r.message, "created_at": r.created_at}
        for r in rows
    ]
