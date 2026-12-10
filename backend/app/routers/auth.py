"""Login, password self-service, and 'who am I'.

Customer (resident) accounts are no longer self-registered here: only an admin or a field
agent can create them (POST /admin/customers or POST /agent/customers). The old public
/auth/register endpoint is kept only to answer a clear 403 for anyone still calling it."""
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.core.config import settings
from app.core.phone import normalize_phone
from app.core.ratelimit import client_ip, forgot_per_ip, login_failures, resend_per_ip
from app.core.security import create_access_token, hash_password, verify_password
from app.models.customer import Customer
from app.models.user import Role, User
from app.schemas import (
    ChangePasswordRequest, CustomerOut, ForgotPasswordRequest,
    ResendOtpRequest, ResetPasswordRequest, TokenOut, VerifyPhoneRequest,
)
from app.services.otp import OtpError, WRONG_CODE, check_reset_code, send_reset_otp, send_signup_otp, verify_code

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=TokenOut)
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    """Log in with phone number (as 'username') and password."""
    try:
        phone = normalize_phone(form.username)
    except ValueError:
        phone = form.username
    # Guessing passwords is capped per phone number: 10 wrong tries, then a 15-minute pause.
    if login_failures.blocked(phone):
        raise HTTPException(429, "Umekosea mara nyingi. Jaribu tena baada ya dakika 15. / Too many wrong attempts. Try again in 15 minutes.")
    user = db.scalar(select(User).where(User.phone == phone))
    if user is None or not user.is_active or not verify_password(form.password, user.password_hash):
        login_failures.record(phone)
        raise HTTPException(401, "Wrong phone number or password")
    login_failures.clear(phone)
    if user.role == Role.RESIDENT and not user.phone_verified:
        # The frontend recognises this exact text and shows the OTP screen instead of an error.
        raise HTTPException(403, "PHONE_NOT_VERIFIED")
    return {"access_token": create_access_token(user.id, user.role)}


@router.post("/register", status_code=403)
def self_register():
    """Self-registration is closed. Residents/customers are registered by an admin or a field
    agent, who record the house number and (optionally) the caretaker. This endpoint stays
    here only so an old client or bookmark gets a clear, explicit 403 instead of a 404."""
    raise HTTPException(
        403,
        "Kujisajili mwenyewe hakuruhusiwi. Omba usajili kwa msimamizi au wakala wako. / "
        "Self-registration is not allowed. Please ask your admin or field agent to register you.",
    )


def _unverified_resident(db: Session, phone: str):
    return db.scalar(
        select(User).where(
            User.phone == phone, User.role == Role.RESIDENT, User.is_active.is_(True), User.phone_verified.is_(False)
        )
    )


@router.post("/verify-phone")
def verify_phone(data: VerifyPhoneRequest, db: Session = Depends(get_db)):
    """The customer (or whoever is registering them) types the 6-digit code that was texted to the
    customer's phone. Open to everyone on purpose - the code itself is the proof. Wrong guesses are
    limited per code (see services/otp.py)."""
    user = _unverified_resident(db, data.phone)
    if user is None:
        raise HTTPException(400, WRONG_CODE)  # same answer as a wrong code: reveals nothing about the number
    try:
        verify_code(db, user, data.otp_code)
    except OtpError as exc:
        raise HTTPException(exc.status, str(exc))
    return {"ok": True}


@router.post("/resend-otp")
def resend_otp(data: ResendOtpRequest, request: Request, db: Session = Depends(get_db)):
    """Texts a new code. Limited per phone (cooldown + per hour) and per visitor."""
    if not resend_per_ip.allow(client_ip(request)):
        raise HTTPException(429, "Majaribio mengi sana. Jaribu tena baadaye. / Too many attempts. Try again later.")
    user = _unverified_resident(db, data.phone)
    if user is None:
        return {"ok": True}  # don't reveal whether this number has a pending signup
    try:
        send_signup_otp(db, user, public=True)
    except OtpError as exc:
        raise HTTPException(exc.status, str(exc))
    return {"ok": True}


@router.get("/me")
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """The frontend calls this after login. residents get their customer_id (needed for the Pay button)."""
    customer = db.scalar(select(Customer).where(Customer.user_id == user.id))
    return {
        "id": user.id,
        "full_name": user.full_name,
        "phone": user.phone,
        "role": user.role,
        "customer_id": customer.id if customer else None,
        "customer": CustomerOut.model_validate(customer).model_dump() if customer else None,
        "monthly_fee_tzs": customer.effective_fee_tzs if customer else settings.MONTHLY_FEE_TZS,
    }


# ---------- password: change (logged in) and forgot/reset (via SMS code) ----------
@router.post("/change-password")
def change_password(data: ChangePasswordRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Any logged-in user (customer, admin or super admin) changes their own password."""
    if not verify_password(data.current_password, user.password_hash):
        raise HTTPException(401, "Current password is wrong")
    user.password_hash = hash_password(data.new_password)
    db.commit()
    return {"ok": True}


@router.post("/forgot-password")
def forgot_password(data: ForgotPasswordRequest, request: Request, db: Session = Depends(get_db)):
    """Texts a 6-digit code to the phone on file. Always answers the same way whether or not that
    phone is registered (and whether or not a code could be sent right now), so this can't be used
    to check who has an account. Only the per-visitor limit answers differently."""
    if not forgot_per_ip.allow(client_ip(request)):
        raise HTTPException(429, "Majaribio mengi sana. Jaribu tena baadaye. / Too many attempts. Try again later.")
    try:
        phone = normalize_phone(data.phone)
    except ValueError:
        phone = data.phone
    user = db.scalar(select(User).where(User.phone == phone, User.is_active.is_(True)))
    if user is not None:
        try:
            send_reset_otp(db, user)
        except OtpError:
            pass  # too soon after the last code, or SMS not working: say nothing different
    return {"ok": True, "message": "If that phone number is registered, a code has been sent to it."}


@router.post("/reset-password")
def reset_password(data: ResetPasswordRequest, db: Session = Depends(get_db)):
    """Sets a new password if the code is right. Wrong guesses are limited per code (see services/otp.py)."""
    try:
        phone = normalize_phone(data.phone)
    except ValueError:
        phone = data.phone
    user = db.scalar(select(User).where(User.phone == phone, User.is_active.is_(True)))
    if user is None:
        raise HTTPException(400, WRONG_CODE)  # same answer as a wrong code
    try:
        check_reset_code(db, user, data.otp_code)
    except OtpError as exc:
        raise HTTPException(exc.status, str(exc))
    user.password_hash = hash_password(data.new_password)
    user.reset_otp_code = None  # old plain-text column: no longer used, make sure nothing stale remains
    user.reset_otp_expires_at = None
    login_failures.clear(phone)
    db.commit()
    return {"ok": True}
