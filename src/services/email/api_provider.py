from __future__ import annotations

import asyncio
import base64

import httpx

from src.core.config import settings
from src.services.email.base import EmailDeliveryError
from src.services.email.models import EmailMessage, EmailSendResult


MAX_ATTEMPTS = 3
RETRY_BACKOFF_SECONDS = 0.5
RETRYABLE_STATUS = {429, 500, 502, 503, 504}


class HttpEmailApiProvider:
    kind = "http_api"

    def __init__(self, client: httpx.AsyncClient | None = None):
        self._client = client
        self._owns_client = client is None

    async def send(self, message: EmailMessage) -> EmailSendResult:
        if not settings.EMAIL_API_URL:
            raise EmailDeliveryError("EMAIL_API_URL is not configured")

        headers = {"Content-Type": "application/json"}
        if settings.EMAIL_API_TOKEN:
            headers["Authorization"] = f"Bearer {settings.EMAIL_API_TOKEN}"

        payload = {
            "recipientList": ",".join(message.recipients),
            "mailFrom": settings.EMAIL_API_MAIL_FROM or settings.EMAIL_FROM or "no-reply@localhost",
            "subject": message.subject,
            "mailBody": base64.b64encode(message.html_body.encode("utf-8")).decode("ascii"),
            "rawMailBodyFormat": 1,
            "isMailBodyHtml": True,
            "Base64Attachments": [
                {"filename": attachment.filename, "content": attachment.content}
                for attachment in message.attachments
            ],
            "requestedBy": message.requested_by or settings.EMAIL_API_REQUESTED_BY,
        }

        client = self._client or httpx.AsyncClient(
            timeout=settings.EMAIL_API_TIMEOUT_SECONDS,
            follow_redirects=False,
            verify=settings.EMAIL_API_VERIFY_TLS,
        )

        try:
            for attempt in range(1, MAX_ATTEMPTS + 1):
                try:
                    response = await client.post(
                        settings.EMAIL_API_URL, json=payload, headers=headers
                    )
                except (httpx.TimeoutException, httpx.TransportError) as exc:
                    if attempt < MAX_ATTEMPTS:
                        await asyncio.sleep(RETRY_BACKOFF_SECONDS * attempt)
                        continue
                    raise EmailDeliveryError("email API transport failure") from exc

                if response.status_code < 400:
                    return EmailSendResult(
                        provider=self.kind,
                        status="sent",
                        detail=f"status={response.status_code}",
                    )

                if response.status_code in RETRYABLE_STATUS and attempt < MAX_ATTEMPTS:
                    await asyncio.sleep(RETRY_BACKOFF_SECONDS * attempt)
                    continue

                raise EmailDeliveryError(f"email API returned status {response.status_code}")
        finally:
            if self._owns_client:
                await client.aclose()

        raise EmailDeliveryError("email API delivery failed")
