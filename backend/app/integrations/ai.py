from __future__ import annotations

import logging
from typing import Any

from app.core.config import settings

logger = logging.getLogger("school360.ai")


class AIProvider:
    name = "base"
    is_mock = False

    def generate_text(self, *, system: str, prompt: str, max_tokens: int = 700) -> str:
        raise NotImplementedError

    def generate_image(self, *, prompt: str) -> str:
        """Return an image URL or data path."""
        raise NotImplementedError


class MockAIProvider(AIProvider):
    name = "mock"
    is_mock = True

    def generate_text(self, *, system: str, prompt: str, max_tokens: int = 700) -> str:
        # Deterministic, clearly-labelled mock. Never claims a real AI call happened.
        first_line = prompt.strip().splitlines()[0][:160] if prompt.strip() else "your school"
        return (
            "[MOCK AI OUTPUT - review before use]\n"
            f"{first_line}\n\n"
            "Join our vibrant learning community where every child is guided to excel. "
            "Admissions are open now - limited seats available. "
            "Contact our admissions team today to schedule a campus visit.\n\n"
            "Note: This is deterministic development output. Configure AI_PROVIDER=openai with a valid key for real generation."
        )

    def generate_image(self, *, prompt: str) -> str:
        from app.integrations.storage import get_storage

        svg = _placeholder_poster_svg(prompt)
        storage = get_storage()
        key = f"posters/mock-{abs(hash(prompt)) % 10_000_000}.svg"
        return storage.save_bytes(key=key, data=svg.encode("utf-8"), content_type="image/svg+xml")


class OpenAIProvider(AIProvider):
    name = "openai"
    is_mock = False

    def __init__(self) -> None:
        if not settings.openai_api_key:
            raise RuntimeError("OpenAI API key is not configured")

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {settings.openai_api_key}"}

    def generate_text(self, *, system: str, prompt: str, max_tokens: int = 700) -> str:
        import httpx

        payload = {
            "model": settings.openai_model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
            "max_tokens": max_tokens,
            "temperature": 0.7,
        }
        with httpx.Client(timeout=60) as client:
            resp = client.post(
                "https://api.openai.com/v1/chat/completions",
                json=payload,
                headers=self._headers(),
            )
            resp.raise_for_status()
            return resp.json()["choices"][0]["message"]["content"]

    def generate_image(self, *, prompt: str) -> str:
        import base64

        import httpx

        from app.integrations.storage import get_storage

        payload = {"model": settings.openai_image_model, "prompt": prompt, "size": "1024x1024"}
        with httpx.Client(timeout=120) as client:
            resp = client.post(
                "https://api.openai.com/v1/images/generations",
                json=payload,
                headers=self._headers(),
            )
            resp.raise_for_status()
            data = resp.json()["data"][0]
        if data.get("b64_json"):
            raw = base64.b64decode(data["b64_json"])
            key = f"posters/{data.get('revised_prompt', 'poster')[:20].replace(' ', '-')}-{abs(hash(prompt)) % 10_000_000}.png"
            return get_storage().save_bytes(key=key, data=raw, content_type="image/png")
        return data.get("url", "")


def get_ai_provider() -> AIProvider:
    if settings.ai_provider == "openai":
        return OpenAIProvider()
    return MockAIProvider()


def _placeholder_poster_svg(prompt: str) -> str:
    safe = (
        prompt.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")[:120]
    )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1024" height="1024" viewBox="0 0 1024 1024">
  <defs>
    <linearGradient id="g" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#0f766e"/>
      <stop offset="100%" stop-color="#1e3a8a"/>
    </linearGradient>
  </defs>
  <rect width="1024" height="1024" fill="url(#g)"/>
  <circle cx="850" cy="170" r="220" fill="#ffffff" opacity="0.08"/>
  <circle cx="150" cy="900" r="260" fill="#ffffff" opacity="0.06"/>
  <text x="80" y="360" font-family="Georgia, serif" font-size="72" fill="#ffffff">School360 AI</text>
  <text x="80" y="450" font-family="Arial, sans-serif" font-size="40" fill="#e2e8f0">Admissions Open</text>
  <foreignObject x="80" y="520" width="860" height="260">
    <div xmlns="http://www.w3.org/1999/xhtml" style="font-family:Arial,sans-serif;font-size:30px;color:#f8fafc;line-height:1.4">{safe}</div>
  </foreignObject>
  <text x="80" y="900" font-family="Arial, sans-serif" font-size="28" fill="#cbd5e1">Mock poster - replace with AI_PROVIDER=openai</text>
</svg>"""
