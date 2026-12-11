"""Local sanity check for the Snippe Payment Sessions QR path (no network)."""
import json

import httpx

from app.payments.base import PaymentStatus
from app.payments.snippe import SnippeProvider


def make_provider(handler):
    provider = SnippeProvider("snp_test")
    provider._client = httpx.Client(
        base_url="https://api.snippe.sh",
        transport=httpx.MockTransport(handler),
        headers={"Authorization": "Bearer snp_test"},
    )
    return provider


def test_create_qr():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["method"] = request.method
        seen["path"] = request.url.path
        seen["auth"] = request.headers.get("authorization")
        seen["body"] = json.loads(request.content)
        return httpx.Response(
            201,
            json={
                "code": 201,
                "data": {
                    "reference": "sess_abc123",
                    "status": "pending",
                    "amount": 1000,
                    "currency": "TZS",
                    "checkout_url": "https://snippe.me/checkout/W0SzdUSHQm",
                },
            },
        )

    provider = make_provider(handler)
    result = provider.create_qr(
        amount=1000,
        description="Iringa TP 2026-12",
        webhook_url="https://example.com/payments/webhooks/snippe",
        phone="0712345678",
        customer_name="John Doe",
        customer_email="john@example.com",
        metadata={"customer_id": 7},
    )

    assert seen["method"] == "POST"
    assert seen["path"] == "/api/v1/sessions"
    assert seen["auth"] == "Bearer snp_test"
    assert seen["body"]["amount"] == 1000
    assert seen["body"]["customer"] == {
        "phone": "+255712345678",
        "name": "John Doe",
        "email": "john@example.com",
    }
    assert result.order_id == "sess_abc123"
    assert result.qr_data == "https://snippe.me/checkout/W0SzdUSHQm"
    assert result.amount == 1000


def test_session_status():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/v1/sessions/sess_abc123"
        return httpx.Response(
            200,
            json={"code": 200, "data": {"reference": "sess_abc123", "status": "completed", "amount": 1000}},
        )

    result = make_provider(handler).get_status("sess_abc123")
    assert result.status == PaymentStatus.COMPLETED
    assert result.amount == 1000


def test_payment_status_still_uses_payments_endpoint():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v1/payments/pi_123"
        return httpx.Response(
            200,
            json={"status": "success", "data": {"reference": "pi_123", "status": "pending", "amount": {"value": 1000}}},
        )

    result = make_provider(handler).get_status("pi_123")
    assert result.status == PaymentStatus.PENDING


def test_session_token_overrides_auth():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers.get("authorization") == "Bearer jwt_test"
        return httpx.Response(
            201,
            json={"code": 201, "data": {"reference": "sess_x", "checkout_url": "https://snippe.me/checkout/x"}},
        )

    provider = SnippeProvider("snp_test", session_token="jwt_test")
    provider._client = httpx.Client(
        base_url="https://api.snippe.sh",
        transport=httpx.MockTransport(handler),
        headers={"Authorization": "Bearer snp_test"},
    )
    result = provider.create_qr(amount=1000, description="test")
    assert result.order_id == "sess_x"


if __name__ == "__main__":
    test_create_qr()
    test_session_status()
    test_payment_status_still_uses_payments_endpoint()
    test_session_token_overrides_auth()
    print("all snippe session tests passed")
