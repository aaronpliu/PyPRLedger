from __future__ import annotations

from src.core.config import settings
from src.services.email.api_provider import HttpEmailApiProvider
from src.services.email.base import EmailProvider
from src.services.email.smtp_provider import SmtpEmailProvider


def smtp_configured() -> bool:
    return bool(settings.SMTP_HOST and settings.EMAIL_FROM)


def api_configured() -> bool:
    return bool(settings.EMAIL_API_URL)


def get_email_provider() -> EmailProvider | None:
    if smtp_configured():
        return SmtpEmailProvider()
    if api_configured():
        return HttpEmailApiProvider()
    return None
