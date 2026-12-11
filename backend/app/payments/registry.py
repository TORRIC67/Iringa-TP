"""Payment provider selection.

PAYMENT_PROVIDER picks the preferred provider (like SMS_PROVIDER for SMS):

  harakapay -> HarakaPay only
  snippe    -> Snippe, with automatic HarakaPay fallback for amounts below TZS 500
  mock      -> fake provider for local testing only

Every payment row stores the provider that started it. When a payment is checked later
(webhook, polling, reconcile), get_provider_by_name() is used with that stored name,
so switching PAYMENT_PROVIDER never leaves old pending payments stuck.
"""
from functools import lru_cache

from app.core.config import settings

from .base import PaymentProvider, PaymentProviderError
from .harakapay import HarakaPayProvider
from .mock import MockProvider
from .snippe import SnippeProvider

SNIPPE_MIN_AMOUNT_TZS = 500


@lru_cache
def get_provider_by_name(name: str) -> PaymentProvider:
    name = (name or "").strip().lower()
    if name == "harakapay":
        if not settings.HARAKAPAY_API_KEY:
            raise PaymentProviderError("PAYMENT_PROVIDER=harakapay needs HARAKAPAY_API_KEY in the environment")
        return HarakaPayProvider(settings.HARAKAPAY_API_KEY, settings.HARAKAPAY_BASE_URL)
    if name == "snippe":
        if not settings.SNIPPE_API_KEY:
            raise PaymentProviderError("PAYMENT_PROVIDER=snippe needs SNIPPE_API_KEY in the environment")
        return SnippeProvider(
            settings.SNIPPE_API_KEY,
            settings.SNIPPE_BASE_URL,
            session_token=settings.SNIPPE_SESSION_TOKEN,
        )
    if name == "mock":
        return MockProvider()
    raise PaymentProviderError(f"Unknown payment provider: {name or '(empty)'}")


def provider_for_amount(amount: int) -> PaymentProvider:
    """The provider to use for a new payment of `amount`.

    Snippe cannot collect less than TZS 500. When Snippe is selected and a bill is
    smaller (for example a customer's custom fee), HarakaPay is used automatically.
    """
    preferred = (settings.PAYMENT_PROVIDER or "").strip().lower()
    if preferred == "snippe" and amount < SNIPPE_MIN_AMOUNT_TZS:
        if settings.HARAKAPAY_API_KEY:
            return get_provider_by_name("harakapay")
        raise PaymentProviderError(
            f"Snippe requires at least TZS {SNIPPE_MIN_AMOUNT_TZS}. "
            "Set HARAKAPAY_API_KEY to use HarakaPay for smaller amounts."
        )
    return get_provider_by_name(preferred)
