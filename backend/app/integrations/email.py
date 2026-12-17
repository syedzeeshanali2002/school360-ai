from __future__ import annotations

import logging
import smtplib
from email.message import EmailMessage

from app.core.config import settings

logger = logging.getLogger("school360.email")


def send_email(*, to: str, subject: str, body: str, html: str | None = None) -> dict:
    if settings.email_provider == "smtp":
        if not settings.smtp_host:
            raise RuntimeError("SMTP_HOST is not configured")
        msg = EmailMessage()
        msg["From"] = settings.smtp_from
        msg["To"] = to
        msg["Subject"] = subject
        msg.set_content(body)
        if html:
            msg.add_alternative(html, subtype="html")
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20) as server:
            if settings.smtp_tls:
                server.starttls()
            if settings.smtp_username:
                server.login(settings.smtp_username, settings.smtp_password or "")
            server.send_message(msg)
        return {"status": "sent", "provider": "smtp"}
    logger.info("CONSOLE EMAIL -> %s | %s | %s", to, subject, body[:200])
    return {"status": "console", "provider": "console"}
