from __future__ import annotations

from typing import Any

from src.core.config import settings
from src.services.email.api_provider import HttpEmailApiProvider
from src.services.email.base import EmailProvider
from src.services.email.delivery import resolve_delivery_config
from src.services.email.smtp_provider import SmtpEmailProvider


def smtp_configured() -> bool:
    return bool(settings.SMTP_HOST and settings.EMAIL_FROM)


def api_configured(delivery: dict[str, Any] | None = None) -> bool:
    return bool(resolve_delivery_config(delivery)["url"])


def get_email_provider(delivery: dict[str, Any] | None = None) -> EmailProvider | None:
    if smtp_configured():
        return SmtpEmailProvider()
    if api_configured(delivery):
        return HttpEmailApiProvider(delivery=delivery)
    return None
