from __future__ import annotations

import hashlib
import hmac
import json

from app.core.config import settings
from tests.helpers import create_org


def test_razorpay_webhook_requires_valid_signature(client):
    create_org(client)
    body = json.dumps({"event": "payment.captured"}).encode()
    missing = client.post("/api/v1/webhooks/razorpay", content=body)
    assert missing.status_code == 403

    bad = client.post(
        "/api/v1/webhooks/razorpay", content=body, headers={"X-Razorpay-Signature": "nope"}
    )
    assert bad.status_code == 400


def test_whatsapp_webhook_signature_is_enforced_when_configured(client, monkeypatch):
    create_org(client)
    monkeypatch.setattr(settings, "whatsapp_app_secret", "app-secret")
    body = b'{"entry":[]}'

    bad = client.post(
        "/api/v1/webhooks/whatsapp",
        content=body,
        headers={"X-Hub-Signature-256": "sha256=deadbeef"},
    )
    assert bad.status_code == 403

    signature = "sha256=" + hmac.new(b"app-secret", body, hashlib.sha256).hexdigest()
    good = client.post(
        "/api/v1/webhooks/whatsapp",
        content=body,
        headers={"X-Hub-Signature-256": signature},
    )
    assert good.status_code == 200
    assert good.json()["received"] is True


def test_whatsapp_webhook_rejected_for_live_provider_without_secret(client, monkeypatch):
    create_org(client)
    monkeypatch.setattr(settings, "whatsapp_provider", "meta")
    monkeypatch.setattr(settings, "whatsapp_app_secret", None)
    response = client.post("/api/v1/webhooks/whatsapp", json={"entry": []})
    assert response.status_code == 503


def test_whatsapp_verification_challenge(client):
    response = client.get(
        "/api/v1/webhooks/whatsapp",
        params={
            "hub.mode": "subscribe",
            "hub.verify_token": settings.whatsapp_verify_token,
            "hub.challenge": "12345",
        },
    )
    assert response.status_code == 200
    assert response.json() == 12345
