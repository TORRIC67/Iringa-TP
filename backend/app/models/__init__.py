# Importing every model here makes SQLAlchemy know about all tables when we create them.
from app.models.agent_remittance import AgentRemittance  # noqa: F401
from app.models.agent_ward import AgentWard  # noqa: F401
from app.models.announcement import Announcement  # noqa: F401
from app.models.complaint import Complaint  # noqa: F401
from app.models.customer import Customer  # noqa: F401
from app.models.fleet import Driver, Truck  # noqa: F401
from app.models.payment import Payment  # noqa: F401
from app.models.provider import ServiceProvider  # noqa: F401
from app.models.route import CollectionStop, Route  # noqa: F401
from app.models.user import User  # noqa: F401
from app.models.waste_bin import WasteBin  # noqa: F401
from app.models.sms_log import SmsLog  # noqa: F401
from app.models.webhook_log import WebhookLog  # noqa: F401
from app.models.phone_otp import PhoneOtp  # noqa: F401
from app.models.bank_receipt import BankReceipt  # noqa: F401
from app.models.password_reset_otp import PasswordResetOtp  # noqa: F401
from app.models.audit_log import AuditLog  # noqa: F401
from app.models.phone_change_otp import PhoneChangeOtp  # noqa: F401
