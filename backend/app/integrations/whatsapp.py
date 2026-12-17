from __future__ import annotations

import logging
import secrets
from typing import Any

from app.core.config import settings

logger = logging.getLogger("school360.whatsapp")


class WhatsAppProvider:
    name = "base"
    is_mock = False

    def send_template(
        self,
        *,
        to: str,
        template_name: str,
        language: str,
        variables: list[str],
        payment_link: str | None = None,
    ) -> dict[str, Any]:
        raise NotImplementedError


def _normalise_phone(phone: str) -> str:
    digits = "".join(ch for ch in phone if ch.isdigit())
    if len(digits) == 10:
        return f"91{digits}"
    return digits


class MockWhatsAppProvider(WhatsAppProvider):
    name = "mock"
    is_mock = True

    def send_template(self, *, to, template_name, language, variables, payment_link=None) -> dict[str, Any]:
        message_id = f"wamid.mock.{secrets.token_hex(10)}"
        logger.info(
            "MOCK WhatsApp -> %s template=%s lang=%s vars=%s (no real message sent)",
            to,
            template_name,
            language,
            variables,
        )
        return {"id": message_id, "status": "mock_sent", "mock": True}


class MetaWhatsAppProvider(WhatsAppProvider):
    name = "meta"
    is_mock = False

    def __init__(self) -> None:
        if not settings.whatsapp_phone_number_id or not settings.whatsapp_access_token:
            raise RuntimeError("WhatsApp Cloud API credentials are not configured")

    def send_template(self, *, to, template_name, language, variables, payment_link=None) -> dict[str, Any]:
        import httpx

        url = (
            f"https://graph.facebook.com/{settings.whatsapp_api_version}/"
            f"{settings.whatsapp_phone_number_id}/messages"
        )
        components = []
        if variables:
            components.append(
                {
                    "type": "body",
                    "parameters": [{"type": "text", "text": str(v)} for v in variables],
                }
            )
        payload = {
            "messaging_product": "whatsapp",
            "to": _normalise_phone(to),
            "type": "template",
            "template": {
                "name": template_name,
                "language": {"code": language},
                **({"components": components} if components else {}),
            },
        }
        headers = {"Authorization": f"Bearer {settings.whatsapp_access_token}"}
        with httpx.Client(timeout=20) as client:
            resp = client.post(url, json=payload, headers=headers)
            if resp.status_code >= 400:
                raise RuntimeError(f"WhatsApp API error {resp.status_code}: {resp.text}")
            data = resp.json()
            messages = data.get("messages", [])
            return {"id": messages[0]["id"] if messages else None, "status": "sent", "raw": data}


def get_whatsapp_provider() -> WhatsAppProvider:
    if settings.whatsapp_provider == "meta":
        return MetaWhatsAppProvider()
    return MockWhatsAppProvider()


def verify_webhook_challenge(mode: str | None, token: str | None, challenge: str | None) -> str | None:
    if mode == "subscribe" and token == settings.whatsapp_verify_token:
        return challenge
    return None
