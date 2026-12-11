"""Snippe implementation of PaymentProvider.

Docs: https://docs.snippe.sh
Endpoints used (auth = Authorization: Bearer <api_key>):
  POST /v1/payments                 -> send a USSD push to the customer's phone
  GET  /v1/payments/{reference}     -> check one payment
  GET  /v1/payments/balance         -> account balance (admin use)
  POST /api/v1/sessions             -> hosted checkout used for the QR screen
  GET  /api/v1/sessions/{reference} -> check one checkout session

Snippe requires a customer first name, last name and email when creating a payment.
The caller passes what it has; this provider fills safe defaults for the rest.

QR payments: Snippe has no endpoint that returns a raw QR payload. Their Payment
Sessions product gives us a hosted checkout URL instead, so the QR code simply
encodes that URL. The customer scans it and pays on Snippe's checkout page. The
session reference (sess_...) is stored as the payment's order_id, so the normal
status/webhook/reconcile path keeps working.
"""
import uuid
from typing import Optional
from urllib.parse import quote

import httpx

from app.core.phone import to_international

from .base import (
    CollectResult,
    PaymentProvider,
    PaymentProviderError,
    PaymentStatus,
    QrResult,
    StatusResult,
)

# Snippe only supports TZS and rejects amounts below TZS 500.
MIN_AMOUNT_TZS = 500

# A session is the QR checkout. Keep it open as long as a mobile-money payment (4 hours).
SESSION_EXPIRES_SECONDS = 4 * 60 * 60

_STATUS_MAP = {
    "completed": PaymentStatus.COMPLETED,
    "failed": PaymentStatus.FAILED,
    "voided": PaymentStatus.FAILED,
    "expired": PaymentStatus.FAILED,
    "cancelled": PaymentStatus.FAILED,
}


def _money(value) -> int:
    """Snippe returns amounts as {"value": 500, "currency": "TZS"}."""
    if isinstance(value, dict):
        value = value.get("value")
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def _split_name(full_name: str) -> tuple[str, str]:
    parts = (full_name or "").strip().split(" ", 1)
    first = parts[0] if parts and parts[0] else "Customer"
    last = parts[1] if len(parts) > 1 and parts[1] else "Iringa TP"
    return first[:60], last[:60]


class SnippeProvider(PaymentProvider):
    name = "snippe"
    # The hosted checkout URL is what the QR code encodes; see create_qr().
    supports_qr = True

    def __init__(
        self,
        api_key: str,
        base_url: str = "https://api.snippe.sh",
        timeout: float = 30.0,
        session_token: Optional[str] = None,
    ):
        self._client = httpx.Client(
            base_url=base_url,
            timeout=timeout,
            headers={"Authorization": f"Bearer {api_key}"},
        )
        # Payment Sessions are documented as JWT-authenticated. If the account is
        # issued a separate token, use it for /api/v1/sessions; otherwise the API key
        # is sent and any rejection is reported clearly to the caller.
        self._session_token = (session_token or "").strip() or None

    def _request(self, method: str, path: str, **kwargs) -> dict:
        if self._session_token and path.startswith("/api/v1/sessions"):
            headers = dict(kwargs.pop("headers", {}) or {})
            headers["Authorization"] = f"Bearer {self._session_token}"
            kwargs["headers"] = headers

        try:
            resp = self._client.request(method, path, **kwargs)
        except httpx.HTTPError as exc:
            raise PaymentProviderError(f"Snippe unreachable: {exc}") from exc

        try:
            data = resp.json()
        except ValueError:
            raise PaymentProviderError(f"Snippe returned non-JSON (HTTP {resp.status_code})")

        # Payments use {"status": "success", ...}; sessions only return {"code", "data"}.
        if resp.status_code >= 400 or data.get("status") == "error":
            detail = data.get("message") or data.get("error") or "request failed"
            raise PaymentProviderError(f"{detail} (HTTP {resp.status_code})")

        return data.get("data") or {}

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
        if amount < MIN_AMOUNT_TZS:
            raise PaymentProviderError(f"Amount is below the Snippe minimum (TZS {MIN_AMOUNT_TZS})")

        try:
            phone_number = to_international(phone)
        except ValueError as exc:
            raise PaymentProviderError(str(exc)) from exc

        first_name, last_name = _split_name(customer_name)
        payload = {
            "payment_type": "mobile",
            "details": {"amount": amount, "currency": "TZS"},
            "phone_number": phone_number,
            "customer": {
                "firstname": first_name,
                "lastname": last_name,
                "email": (customer_email or "").strip() or "no-reply@iringatp.co.tz",
            },
            "metadata": metadata or {"description": description},
        }
        if webhook_url:
            payload["webhook_url"] = webhook_url

        data = self._request(
            "POST",
            "/v1/payments",
            json=payload,
            # Snippe rejects keys longer than 30 characters.
            headers={"Idempotency-Key": uuid.uuid4().hex[:30]},
        )
        reference = data.get("reference")
        if not reference:
            raise PaymentProviderError("Snippe did not return a payment reference")
        return CollectResult(
            order_id=str(reference),
            amount=_money(data.get("amount")) or amount,
            fee=0,  # the fee is only known after the payment completes
            net_amount=amount,
        )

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
        """Create a Payment Session and return its checkout URL as the QR payload.

        Snippe does not expose a raw dynamic-QR API, so the QR code opens Snippe's
        hosted checkout page. The customer scans it and pays there (mobile money,
        and any other method Snippe enables for the account).
        """
        if amount < MIN_AMOUNT_TZS:
            raise PaymentProviderError(f"Amount is below the Snippe minimum (TZS {MIN_AMOUNT_TZS})")

        payload = {
            "amount": amount,
            "currency": "TZS",
            "description": (description or "")[:500],
            "metadata": metadata or {"description": description},
            "expires_in": SESSION_EXPIRES_SECONDS,
        }
        if webhook_url:
            payload["webhook_url"] = webhook_url

        customer = {}
        if phone:
            try:
                customer["phone"] = "+" + to_international(phone)
            except ValueError as exc:
                raise PaymentProviderError(str(exc)) from exc
        if customer_name:
            customer["name"] = customer_name[:200]
        if customer_email:
            customer["email"] = customer_email.strip()
        if customer:
            payload["customer"] = customer

        try:
            data = self._request(
                "POST",
                "/api/v1/sessions",
                json=payload,
                headers={"Idempotency-Key": uuid.uuid4().hex[:30]},
            )
        except PaymentProviderError as exc:
            if "HTTP 401" in str(exc) or "HTTP 403" in str(exc):
                raise PaymentProviderError(
                    f"{exc}. Snippe Payment Sessions may need a separate JWT: "
                    "ask Snippe for the session token and set SNIPPE_SESSION_TOKEN."
                ) from exc
            raise
        reference = data.get("reference")
        checkout_url = data.get("checkout_url") or data.get("payment_link_url")
        if not reference or not checkout_url:
            raise PaymentProviderError("Snippe did not return a session reference and checkout URL")

        return QrResult(
            order_id=str(reference),
            qr_data=str(checkout_url),
            amount=_money(data.get("amount")) or amount,
            fee=0,  # the fee is only known after the session is paid
            net_amount=amount,
        )

    def get_status(self, order_id: str) -> StatusResult:
        # Session references are stored as the order_id for QR payments.
        if order_id.startswith("sess_"):
            data = self._request("GET", f"/api/v1/sessions/{quote(order_id, safe='')}")
        else:
            data = self._request("GET", f"/v1/payments/{quote(order_id, safe='')}")

        settlement = data.get("settlement") or {}
        amount = _money(data.get("amount"))
        fee = _money(settlement.get("fees"))
        net_amount = _money(settlement.get("net")) or amount

        status = _STATUS_MAP.get(data.get("status"), PaymentStatus.PENDING)
        if data.get("status") == "active":
            status = PaymentStatus.PENDING

        return StatusResult(
            order_id=data.get("reference", order_id),
            status=status,
            amount=amount,
            fee=fee,
            net_amount=net_amount,
            completed_at=data.get("completed_at"),
        )

    def get_balance(self) -> dict:
        data = self._request("GET", "/v1/payments/balance")
        return {
            "wallet_balance": _money(data.get("balance")),
            "float_balance": _money(data.get("available")),
        }
