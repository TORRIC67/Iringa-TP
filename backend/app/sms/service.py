"""Billing SMS logic: build the message, send it, log it, and move the customer to 'billed'."""
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from typing import List

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.customer import Customer, PaymentStatus
from app.models.payment import Payment
from app.models.sms_log import SmsLog

from .base import SmsProvider
from .briq import BriqSmsProvider
from .meseji import MesejiSmsProvider
from .mock import MockSmsProvider


@lru_cache
def get_sms_provider() -> SmsProvider:
    if settings.SMS_PROVIDER == "briq":
        if not settings.BRIQ_API_KEY or not settings.BRIQ_SENDER_ID:
            raise RuntimeError("SMS_PROVIDER=briq needs BRIQ_API_KEY and BRIQ_SENDER_ID in .env")
        return BriqSmsProvider(settings.BRIQ_API_KEY, settings.BRIQ_SENDER_ID, settings.BRIQ_BASE_URL)
    if settings.SMS_PROVIDER == "meseji":
        if not settings.MESEJI_API_KEY:
            raise RuntimeError("SMS_PROVIDER=meseji needs MESEJI_API_KEY in .env")
        return MesejiSmsProvider(settings.MESEJI_API_KEY, settings.MESEJI_SENDER_ID, settings.MESEJI_BASE_URL)
    return MockSmsProvider()


DEFAULT_BILLING_TEMPLATE = (
    "{app}: Habari {name}, ada ya {period} ni TZS {amount}. "
    "Lipa {bank} {account} ({account_name}), kisha pakia risiti ya muamala kwenye {url}"
)
DEFAULT_REMINDER_TEMPLATE = (
    "{app}: Kumbusho {name}, ada ya {period} TZS {amount} bado haijalipwa. "
    "Lipa {bank} {account} ({account_name}), kisha pakia risiti kwenye {url}"
)


def _sms_values(full_name: str, period: str, fee_tzs: int, is_institution: bool) -> dict:
    # A person is greeted by first name; a company/institution by its whole name (\"Habari Chuo\" would be wrong).
    name = full_name.strip() if is_institution else full_name.split()[0]
    return {
        "app": settings.APP_NAME,
        "name": name,
        "amount": f"{fee_tzs:,}",
        "period": period,
        "bank": settings.BANK_NAME.strip(),
        "account": settings.BANK_ACCOUNT_NUMBER.strip(),
        "account_name": settings.BANK_ACCOUNT_NAME.strip(),
        "url": settings.APP_URL.strip().rstrip("/"),
    }


def _render(template: str, default: str, values: dict) -> str:
    try:
        return (template.strip() or default).format(**values)
    except (KeyError, IndexError, ValueError):
        # A typo in the template (e.g. {amout}) must never stop a billing run: use the built-in wording.
        return default.format(**values)


def billing_message(full_name: str, period: str, fee_tzs: int, is_institution: bool = False) -> str:
    """The first SMS of the month. Wording = BILLING_SMS_TEMPLATE (set it in Render to change the words
    without touching code); empty = DEFAULT_BILLING_TEMPLATE. Every 160 characters = 1 SMS charged.
    fee_tzs is THIS customer's own amount (their custom fee if they have one, otherwise the zone's fee)."""
    return _render(settings.BILLING_SMS_TEMPLATE, DEFAULT_BILLING_TEMPLATE, _sms_values(full_name, period, fee_tzs, is_institution))


def reminder_message(full_name: str, period: str, fee_tzs: int, is_institution: bool = False) -> str:
    """The reminder an admin sends later in the month. Wording = BILLING_REMINDER_TEMPLATE (empty = built-in)."""
    return _render(settings.BILLING_REMINDER_TEMPLATE, DEFAULT_REMINDER_TEMPLATE, _sms_values(full_name, period, fee_tzs, is_institution))


def send_billing_sms(db: Session, provider: SmsProvider, customers: List[Customer], period: str, force: bool = False) -> dict:
    """Send the billing SMS to each customer who has not paid for `period`.
    - Already paid this period      -> skipped
    - Already got the SMS this period -> skipped (so a double click never costs you twice), unless force=True
    - A customer marked 'paid' from an OLDER month is moved back to unpaid here: this is the monthly reset."""
    out = {"sent": 0, "failed": 0, "already_sent": 0, "skipped_paid": 0, "details": []}

    paid_ids = set(
        db.scalars(select(Payment.customer_id).where(Payment.billing_period == period, Payment.status == "completed"))
    )
    sent_ids = set(
        db.scalars(select(SmsLog.customer_id).where(SmsLog.period == period, SmsLog.kind == "billing", SmsLog.status == "ok"))
    )

    for c in customers:
        if c.id in paid_ids:
            c.payment_status = PaymentStatus.PAID
            out["skipped_paid"] += 1
            continue
        if c.payment_status == PaymentStatus.PAID:  # paid in an older month: new month starts now
            c.payment_status = PaymentStatus.REGISTERED
        if c.id in sent_ids and not force:
            c.payment_status = PaymentStatus.BILLED
            out["already_sent"] += 1
            continue

        message = billing_message(c.full_name, period, c.effective_fee_tzs, c.category == "institution")
        result = provider.send(c.phone, message)
        db.add(
            SmsLog(
                customer_id=c.id,
                period=period,
                phone=c.phone,
                message=message,
                status="ok" if result.ok else "failed",
                error=result.error,
                provider_ref=result.provider_ref,
            )
        )
        if result.ok:
            c.payment_status = PaymentStatus.BILLED
            out["sent"] += 1
        else:
            out["failed"] += 1
        out["details"].append({"customer_id": c.id, "name": c.full_name, "ok": result.ok, "error": result.error})

    db.commit()
    return out


def send_reminder_sms(db: Session, provider: SmsProvider, customers: List[Customer], period: str, recent_hours: int = 24) -> dict:
    """Send a payment reminder to each customer who has not paid for `period`.
    - Already paid this period -> skipped
    - Got ANY SMS from us in the last `recent_hours` hours -> skipped (a double click or a second admin never
      costs you twice; use a small number for one customer you really want to nudge again)
    Unlike the billing SMS this can be sent many times in a month: the admin decides when."""
    out = {"sent": 0, "failed": 0, "skipped_paid": 0, "skipped_recent": 0, "details": []}

    paid_ids = set(
        db.scalars(select(Payment.customer_id).where(Payment.billing_period == period, Payment.status == "completed"))
    )
    recent_ids = set()
    if recent_hours > 0:
        since = datetime.now(timezone.utc) - timedelta(hours=recent_hours)
        recent_ids = set(db.scalars(select(SmsLog.customer_id).where(SmsLog.status == "ok", SmsLog.created_at >= since)))

    for c in customers:
        if c.id in paid_ids:
            c.payment_status = PaymentStatus.PAID
            out["skipped_paid"] += 1
            continue
        if c.id in recent_ids:
            out["skipped_recent"] += 1
            continue
        if c.payment_status == PaymentStatus.PAID:  # paid in an older month: this month is unpaid
            c.payment_status = PaymentStatus.REGISTERED

        message = reminder_message(c.full_name, period, c.effective_fee_tzs, c.category == "institution")
        result = provider.send(c.phone, message)
        db.add(
            SmsLog(
                customer_id=c.id, period=period, kind="reminder", phone=c.phone, message=message,
                status="ok" if result.ok else "failed", error=result.error, provider_ref=result.provider_ref,
            )
        )
        if result.ok:
            if c.payment_status == PaymentStatus.REGISTERED:
                c.payment_status = PaymentStatus.BILLED
            out["sent"] += 1
        else:
            out["failed"] += 1
        out["details"].append({"customer_id": c.id, "name": c.full_name, "ok": result.ok, "error": result.error})

    db.commit()
    return out
