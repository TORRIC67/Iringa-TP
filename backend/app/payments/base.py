"""Payment abstraction layer.

The rest of Iringa TP only talks to `PaymentProvider`. HarakaPay is just one
implementation, so if you change provider later you write one new class and
nothing else in the system changes.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum
from typing import Optional


class PaymentStatus(str, Enum):
    PENDING = "pending"            # USSD push sent, customer has not approved yet
    PENDING_VERIFICATION = "pending_verification"  # customer says they paid cash; the agent must confirm
    COMPLETED = "completed"        # money received -> customer counts as paid
    FAILED = "failed"              # customer cancelled / timed out / no funds
    NEEDS_REVIEW = "needs_review"  # provider says completed but the amount does not match; admin must check


class PaymentProviderError(Exception):
    """Raised when the provider rejects a request or cannot be reached."""


@dataclass
class CollectResult:
    order_id: str      # provider's reference - we save it and use it to check status later
    amount: int        # what the customer is charged (TZS)
    fee: int           # provider fee (TZS)
    net_amount: int    # what Iringa TP receives (TZS)


@dataclass
class StatusResult:
    order_id: str
    status: PaymentStatus
    amount: int
    fee: int
    net_amount: int
    completed_at: Optional[str] = None  # ISO timestamp from provider


@dataclass
class QrResult:
    order_id: str      # provider's reference for this QR payment (used to check its status later)
    qr_data: str       # the exact text the QR code must encode (the provider decides its format)
    amount: int
    fee: int
    net_amount: int


class PaymentProvider(ABC):
    # Stored on every payment row so status checks and webhooks always use the provider that
    # started that payment, even after PAYMENT_PROVIDER is switched to another one.
    name: str = ""

    # Providers that can issue a QR code the customer pays by scanning (phone wallet or bank app)
    # set this to True and implement create_qr(). The QR option is only offered when it is True.
    supports_qr: bool = False

    def create_qr(
        self,
        amount: int,
        description: str = "",
        webhook_url: Optional[str] = None,
        phone: str = "",
        customer_name: str = "",
        customer_email: Optional[str] = None,
        metadata: Optional[dict] = None,
    ) -> QrResult:
        """Create a QR payment. Like collect(), it returns at once; the result arrives later via
        webhook or get_status(). Not every provider has this. Providers that don't need the
        customer details simply ignore the extra arguments."""
        raise PaymentProviderError("This payment provider does not support QR payments")

    @abstractmethod
    def collect(
        self,
        phone: str,
        amount: int,
        description: str = "",
        webhook_url: Optional[str] = None,
        customer_name: str = "",
        customer_email: Optional[str] = None,
        metadata: Optional[dict] = None,
    ) -> CollectResult:
        """Ask the customer to pay (USSD push). Returns immediately;
        the final result arrives later via webhook or via get_status().
        customer_name/customer_email/metadata are used by providers that need them
        (Snippe); providers that don't need them simply ignore the extra arguments."""

    @abstractmethod
    def get_status(self, order_id: str) -> StatusResult:
        """Ask the provider for the current state of one payment."""

    def get_balance(self) -> dict:
        """Account wallet/float balance for the admin screen. Not every provider has one."""
        raise PaymentProviderError("This payment provider does not expose a balance")
