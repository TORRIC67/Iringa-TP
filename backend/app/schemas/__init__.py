"""Request/response shapes (what the frontend sends and receives). Pydantic validates them for us."""
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.phone import validate_tz_mobile


class _WithPhone(BaseModel):
    phone: str

    @field_validator("phone")
    @classmethod
    def _clean_phone(cls, v: str) -> str:
        return validate_tz_mobile(v)  # real Tanzanian mobile numbers only; ValueError becomes a clear 422 message


class CustomerCreate(_WithPhone):
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=8, max_length=72)  # bcrypt only reads the first 72 bytes
    ward: str = Field(min_length=1, max_length=80)
    address: Optional[str] = Field(default=None, max_length=255)
    # The physical house number. Required for every new household, and unique across the zone/system.
    house_number: str = Field(min_length=1, max_length=50)
    # Optional caretaker for the house. If set, the caretaker receives the same billing/reminder SMS.
    caretaker_name: Optional[str] = Field(default=None, max_length=120)
    caretaker_phone: Optional[str] = None
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    # Ignored for a regular admin (their own zone is used automatically).
    # Required when a super admin registers a customer directly.
    provider_id: Optional[int] = None
    category: str = "residential"  # "residential" | "institution"
    monthly_fee_tzs: Optional[int] = Field(default=None, gt=0)  # custom fee; blank = zone's standard fee

    @field_validator("house_number")
    @classmethod
    def _clean_house_number(cls, v: str) -> str:
        v = (v or "").strip()
        if not v:
            raise ValueError("House number is required")
        return v

    @field_validator("caretaker_phone")
    @classmethod
    def _clean_caretaker_phone(cls, v: Optional[str]) -> Optional[str]:
        return validate_tz_mobile(v) if v else None


class CustomerUpdate(BaseModel):
    """Every field is optional: send only what changed. Password is not editable here -
    add a separate 'reset password' action later if you need that."""
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    phone: Optional[str] = None
    ward: Optional[str] = Field(default=None, min_length=1, max_length=80)
    address: Optional[str] = Field(default=None, max_length=255)
    house_number: Optional[str] = Field(default=None, min_length=1, max_length=50)
    caretaker_name: Optional[str] = Field(default=None, max_length=120)
    caretaker_phone: Optional[str] = None
    latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    longitude: Optional[float] = Field(default=None, ge=-180, le=180)
    category: Optional[str] = None
    # Send a number to set a custom fee, or 0 to clear it back to the zone's standard fee.
    monthly_fee_tzs: Optional[int] = Field(default=None, ge=0)

    @field_validator("phone")
    @classmethod
    def _clean_phone(cls, v):
        return validate_tz_mobile(v) if v else v

    @field_validator("house_number")
    @classmethod
    def _clean_house_number(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        v = v.strip()
        if not v:
            raise ValueError("House number cannot be empty")
        return v

    @field_validator("caretaker_phone")
    @classmethod
    def _clean_caretaker_phone(cls, v: Optional[str]) -> Optional[str]:
        return validate_tz_mobile(v) if v else None


class DriverCreate(_WithPhone):
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=8, max_length=72)
    plate_number: str = Field(min_length=3, max_length=20)
    fuel_km_per_liter: float = Field(gt=0)  # truck fuel efficiency, used for trip cost
    provider_id: Optional[int] = None  # see CustomerCreate.provider_id


class BinCreate(BaseModel):
    code: str = Field(min_length=1, max_length=50)  # the ID the sensor will send
    ward: str = Field(min_length=1, max_length=80)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    provider_id: Optional[int] = None  # see CustomerCreate.provider_id


class BinUpdate(BaseModel):
    """Every field is optional: send only what changed (e.g. just latitude/longitude
    after a bin was physically moved to a new spot)."""
    ward: Optional[str] = Field(default=None, min_length=1, max_length=80)
    latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    longitude: Optional[float] = Field(default=None, ge=-180, le=180)


class AdminCreate(_WithPhone):
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=8, max_length=72)
    provider_id: int  # which zone this admin manages - required (only a super admin has none)


class AgentCreate(_WithPhone):
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=8, max_length=72)
    wards: List[str] = Field(min_length=1)  # the street(s)/mitaa this agent covers
    provider_id: Optional[int] = None  # see CustomerCreate.provider_id


class AgentWardsUpdate(BaseModel):
    wards: List[str] = Field(min_length=1)


class AgentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    phone: str
    is_active: bool
    provider_id: Optional[int] = None
    provider_name: Optional[str] = None
    wards: List[str] = []
    # Cash ledger (filled in by the endpoint): what this agent collected door-to-door,
    # and how much of it they still owe the company (not yet handed over).
    cash_customers: int = 0
    cash_collected_tzs: int = 0
    cash_unremitted_tzs: int = 0
    cash_remitted_tzs: int = 0


class CashCollectRequest(BaseModel):
    """Agent marks a customer's bill as paid with physical cash. Amount is NOT accepted -
    the server always uses the customer's effective monthly fee."""
    billing_period: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}$")  # default: this month


class CashPaymentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    order_id: str
    customer_id: int
    billing_period: str
    amount: int
    status: str


class CashClaimCreate(BaseModel):
    """Resident says they paid an agent in cash. The amount is fixed server-side."""
    customer_id: int
    billing_period: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}$")  # default: this month


class CashClaimOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_id: str
    customer_id: int
    billing_period: str
    amount: int
    status: str
    created_at: datetime
    customer_name: Optional[str] = None  # filled in for the agent's pending list
    phone: Optional[str] = None
    ward: Optional[str] = None


class CashClaimReject(BaseModel):
    reason: Optional[str] = Field(default=None, max_length=300)  # written to the audit log


class AnnouncementCreate(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    # Empty/None = every street the sender covers (an agent's own streets, or the admin's whole zone).
    ward: Optional[str] = Field(default=None, max_length=80)
    # Only a super admin uses this, because they do not belong to one zone.
    provider_id: Optional[int] = None

    @field_validator("message")
    @classmethod
    def _clean_message(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Message is required")
        return v

    @field_validator("ward")
    @classmethod
    def _clean_ward(cls, v: Optional[str]) -> Optional[str]:
        v = v.strip() if v else None
        return v or None


class AnnouncementOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    message: str
    ward: Optional[str] = None
    agent_id: Optional[int] = None
    author_name: Optional[str] = None  # filled in by the endpoint
    agent_name: Optional[str] = None
    created_at: datetime


class AgentSettleRequest(BaseModel):
    note: Optional[str] = Field(default=None, max_length=200)  # optional remark for the audit trail


class AgentRemittanceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    amount_tzs: int
    payments_count: int
    note: Optional[str] = None
    settled_by_name: Optional[str] = None  # filled in by the endpoint
    created_at: datetime


class ProviderCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    depot_latitude: float = Field(ge=-90, le=90)
    depot_longitude: float = Field(ge=-180, le=180)
    fuel_price_tzs_per_liter: int = Field(gt=0)


class ProviderUpdate(BaseModel):
    fuel_price_tzs_per_liter: Optional[int] = Field(default=None, gt=0)
    depot_latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    depot_longitude: Optional[float] = Field(default=None, ge=-180, le=180)


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=72)


class ForgotPasswordRequest(BaseModel):
    phone: str


class ResetPasswordRequest(BaseModel):
    phone: str
    otp_code: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")
    new_password: str = Field(min_length=8, max_length=72)


class ComplaintCreate(BaseModel):
    rating: int = Field(ge=1, le=5)
    message: str = Field(min_length=1, max_length=1000)


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class CustomerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    phone: str
    ward: str
    address: Optional[str]
    house_number: Optional[str] = None
    caretaker_name: Optional[str] = None
    caretaker_phone: Optional[str] = None
    registered_by: Optional[int] = None
    latitude: float
    longitude: float
    payment_status: str
    is_active: bool = True
    category: str = "residential"
    monthly_fee_tzs: Optional[int] = None  # the RAW custom override (None = uses the zone's standard fee)
    effective_fee_tzs: int = 0  # what they actually owe - filled in by the endpoint
    phone_verified: bool = True  # False = signed up but has not entered the OTP yet
    # The newest SMS we tried to send this customer (any kind), so the admin knows when to remind again.
    last_sms_at: Optional[datetime] = None
    last_sms_status: Optional[str] = None  # ok | failed
    last_sms_kind: Optional[str] = None  # billing | reminder
    billing_sms_sent: bool = False  # this month's first (billing) SMS already went out
    # Only set in the answer to a registration: did the OTP SMS go out, and if not, why.
    otp_sent: Optional[bool] = None
    otp_error: Optional[str] = None


class BinOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    ward: str
    latitude: float
    longitude: float
    fill_level: int
    status: str
    is_active: bool = True


class AdminOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    phone: str
    role: str  # "admin" | "super_admin"
    is_active: bool
    provider_id: Optional[int] = None
    provider_name: Optional[str] = None


class DriverOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    driver_id: int
    user_id: int
    full_name: str
    phone: str
    plate_number: str
    fuel_km_per_liter: float
    is_active: bool
    provider_id: int
    provider_name: str


class ProviderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    depot_latitude: float
    depot_longitude: float
    fuel_price_tzs_per_liter: int
    is_active: bool
    customers_total: int = 0
    bins_total: int = 0
    trucks_total: int = 0
    revenue_this_month_tzs: int = 0


class PaymentHistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    order_id: str
    billing_period: str
    amount: int
    status: str
    method: str = "push"  # push | qr | bank | wallet | cash - so the customer sees HOW they paid
    created_at: datetime
    completed_at: Optional[datetime] = None


class VerifyPhoneRequest(_WithPhone):
    otp_code: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")


class ResendOtpRequest(_WithPhone):
    pass


class BankReceiptOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    billing_period: str
    amount_claimed: int
    reference: Optional[str] = None
    status: str  # pending | approved | rejected
    reject_reason: Optional[str] = None
    amount_received: Optional[int] = None
    created_at: datetime


class ReceiptApprove(BaseModel):
    amount_received: int = Field(gt=0, le=100_000_000)  # the amount actually seen in the bank statement


class ReceiptReject(BaseModel):
    reason: str = Field(min_length=3, max_length=300)


class ProfileUpdate(BaseModel):
    """An admin renaming themself. (Their phone and role are NOT changeable here.)"""
    full_name: str = Field(min_length=2, max_length=120)

    @field_validator("full_name")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = " ".join(v.split())
        if len(v) < 2:
            raise ValueError("Name is too short")
        return v


class AdminUpdate(BaseModel):
    """A super admin editing another admin: send only what changed."""
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    phone: Optional[str] = None

    @field_validator("full_name")
    @classmethod
    def _strip_name(cls, v: Optional[str]) -> Optional[str]:
        v = " ".join(v.split()) if v else v
        if v is not None and len(v) < 2:
            raise ValueError("Name is too short")
        return v

    @field_validator("phone")
    @classmethod
    def _clean_phone(cls, v: Optional[str]) -> Optional[str]:
        return validate_tz_mobile(v) if v else None


class PhoneChangeRequest(_WithPhone):
    """A super admin asking to move THEIR OWN login to a new number. `phone` is the new number."""
    password: str = Field(min_length=1, max_length=72)


class PhoneChangeConfirm(BaseModel):
    otp_code: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")
