from __future__ import annotations

import logging
import time
from typing import Any

from src.services.email.base import EmailProvider
from src.services.email.factory import get_email_provider
from src.services.email.models import EmailMessage, EmailSendResult
from src.utils import metrics as metrics_module
from src.utils.metrics import MetricsCollector


logger = logging.getLogger(__name__)


class EmailService:
    def __init__(
        self,
        provider: EmailProvider | None = None,
        metrics: MetricsCollector | None = None,
    ):
        self._provider = provider
        self.metrics = metrics or metrics_module.metrics

    async def send(
        self,
        message: EmailMessage,
        delivery: dict[str, Any] | None = None,
    ) -> EmailSendResult:
        provider = self._provider if self._provider is not None else get_email_provider(delivery)

        if provider is None:
            self.metrics.increment_email_skipped()
            logger.warning("Email delivery skipped: no provider configured")
            return EmailSendResult(provider="none", status="skipped")

        started = time.perf_counter()
        try:
            result = await provider.send(message)
        except Exception as exc:
            elapsed = time.perf_counter() - started
            self.metrics.increment_email_send(provider=provider.kind, status="failed")
            self.metrics.observe_email_latency(provider=provider.kind, seconds=elapsed)
            logger.warning(
                "Email delivery failed",
                extra={
                    "provider": provider.kind,
                    "recipient_domain": _recipient_domain(message),
                    "error": str(exc)[:200],
                },
            )
            raise

        elapsed = time.perf_counter() - started
        self.metrics.increment_email_send(provider=provider.kind, status=result.status)
        self.metrics.observe_email_latency(provider=provider.kind, seconds=elapsed)
        logger.info(
            "Email delivery completed",
            extra={
                "provider": provider.kind,
                "status": result.status,
                "recipient_domain": _recipient_domain(message),
            },
        )
        return result


def _recipient_domain(message: EmailMessage) -> str:
    if not message.recipients:
        return "none"
    return message.recipients[0].rsplit("@", 1)[-1]
