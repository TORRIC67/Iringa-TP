"""Snippe implementation of PaymentProvider.

Docs: https://docs.snippe.sh
Endpoints used (auth = Authorization: Bearer <api_key>):
  POST /v1/payments                 -> send a USSD push to the customer's phone
  GET  /v1/payments/{reference}     -> check one payment
  GET  /v1/payments/balance         -> account balance (admin use)

Snippe requires a customer first name, last name and email when creating a payment.
The caller passes what it has; this provider fills safe defaults for the rest.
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
    StatusResult,
)

# Snippe only supports TZS and rejects amounts below TZS 500.
MIN_AMOUNT_TZS = 500

_STATUS_MAP = {
    "completed": PaymentStatus.COMPLETED,
    "failed": PaymentStatus.FAILED,
    "voided": PaymentStatus.FAILED,
    "expired": PaymentStatus.FAILED,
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
    supports_qr = False  # Snippe mobile money uses a USSD push; no QR endpoint in the docs

    def __init__(self, api_key: str, base_url: str = "https://api.snippe.sh", timeout: float = 30.0):
        self._client = httpx.Client(
            base_url=base_url,
            timeout=timeout,
            headers={"Authorization": f"Bearer {api_key}"},
        )

    def _request(self, method: str, path: str, **kwargs) -> dict:
        try:
            resp = self._client.request(method, path, **kwargs)
        except httpx.HTTPError as exc:
            raise PaymentProviderError(f"Snippe unreachable: {exc}") from exc

        try:
            data = resp.json()
        except ValueError:
            raise PaymentProviderError(f"Snippe returned non-JSON (HTTP {resp.status_code})")

        if resp.status_code >= 400 or data.get("status") != "success":
            raise PaymentProviderError(data.get("message") or data.get("error") or f"HTTP {resp.status_code}")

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

    def get_status(self, order_id: str) -> StatusResult:
        data = self._request("GET", f"/v1/payments/{quote(order_id, safe='')}")
        settlement = data.get("settlement") or {}
        amount = _money(data.get("amount"))
        fee = _money(settlement.get("fees"))
        net_amount = _money(settlement.get("net")) or amount
        return StatusResult(
            order_id=data.get("reference", order_id),
            status=_STATUS_MAP.get(data.get("status"), PaymentStatus.PENDING),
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
