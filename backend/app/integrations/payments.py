from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import time
from typing import Any

from app.core.config import settings


class PaymentProvider:
    name = "base"
    is_mock = False

    def create_order(self, *, amount: Decimal, currency: str, receipt: str, notes: dict | None = None) -> dict[str, Any]:
        raise NotImplementedError

    def verify_signature(self, *, order_id: str, payment_id: str, signature: str) -> bool:
        raise NotImplementedError

    def verify_webhook(self, *, body: bytes, signature: str) -> bool:
        raise NotImplementedError

    def create_payment_link(self, *, amount: Decimal, currency: str, description: str, reference: str) -> str:
        raise NotImplementedError


from decimal import Decimal  # noqa: E402


class MockPaymentProvider(PaymentProvider):
    name = "mock"
    is_mock = True

    def create_order(self, *, amount: Decimal, currency: str, receipt: str, notes: dict | None = None) -> dict[str, Any]:
        order_id = f"order_mock_{secrets.token_hex(8)}"
        return {
            "id": order_id,
            "amount": int((amount * 100).to_integral_value()),
            "currency": currency,
            "receipt": receipt,
            "status": "created",
            "notes": notes or {},
            "mock": True,
            "checkout_hint": "Mock mode: call /payments/online/verify with signature='mock-signature'.",
        }

    def verify_signature(self, *, order_id: str, payment_id: str, signature: str) -> bool:
        # Explicit documented mock behavior: only accepts the literal mock signature.
        return signature == "mock-signature" and order_id.startswith("order_mock_")

    def verify_webhook(self, *, body: bytes, signature: str) -> bool:
        return signature == "mock-signature"

    def create_payment_link(self, *, amount: Decimal, currency: str, description: str, reference: str) -> str:
        return f"mock://pay/{reference}?amount={amount}&currency={currency}"


class RazorpayProvider(PaymentProvider):
    name = "razorpay"
    is_mock = False

    def __init__(self) -> None:
        if not settings.razorpay_key_id or not settings.razorpay_key_secret:
            raise RuntimeError("Razorpay credentials are not configured")

    def _auth(self) -> tuple[str, str]:
        return settings.razorpay_key_id or "", settings.razorpay_key_secret or ""

    def create_order(self, *, amount: Decimal, currency: str, receipt: str, notes: dict | None = None) -> dict[str, Any]:
        import httpx

        payload = {
            "amount": int((amount * 100).to_integral_value()),
            "currency": currency,
            "receipt": receipt,
            "notes": notes or {},
        }
        with httpx.Client(timeout=20) as client:
            resp = client.post("https://api.razorpay.com/v1/orders", json=payload, auth=self._auth())
            resp.raise_for_status()
            return resp.json()

    def verify_signature(self, *, order_id: str, payment_id: str, signature: str) -> bool:
        secret = (settings.razorpay_key_secret or "").encode()
        message = f"{order_id}|{payment_id}".encode()
        expected = hmac.new(secret, message, hashlib.sha256).hexdigest()
        return hmac.compare_digest(expected, signature)

    def verify_webhook(self, *, body: bytes, signature: str) -> bool:
        secret = (settings.razorpay_webhook_secret or "").encode()
        if not secret:
            return False
        expected = hmac.new(secret, body, hashlib.sha256).hexdigest()
        return hmac.compare_digest(expected, signature)

    def create_payment_link(self, *, amount: Decimal, currency: str, description: str, reference: str) -> str:
        import httpx

        payload = {
            "amount": int((amount * 100).to_integral_value()),
            "currency": currency,
            "description": description,
            "reference_id": reference,
            "callback_url": f"{settings.backend_cors_origins[0] if settings.backend_cors_origins else ''}/payments/callback",
            "callback_method": "get",
        }
        with httpx.Client(timeout=20) as client:
            resp = client.post("https://api.razorpay.com/v1/payment_links/", json=payload, auth=self._auth())
            resp.raise_for_status()
            return resp.json().get("short_url", "")


def get_payment_provider() -> PaymentProvider:
    if settings.payment_provider == "razorpay":
        return RazorpayProvider()
    return MockPaymentProvider()
