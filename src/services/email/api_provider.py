from __future__ import annotations

import asyncio
from typing import Any

import httpx

from src.core.config import settings
from src.services.email.base import EmailDeliveryError
from src.services.email.delivery import render_headers, resolve_delivery_config
from src.services.email.models import EmailMessage, EmailSendResult
from src.services.email.payload import render_payload


MAX_ATTEMPTS = 3
RETRY_BACKOFF_SECONDS = 0.5
RETRYABLE_STATUS = {429, 500, 502, 503, 504}


class HttpEmailApiProvider:
    kind = "http_api"

    def __init__(
        self,
        client: httpx.AsyncClient | None = None,
        delivery: dict[str, Any] | None = None,
    ):
        self._client = client
        self._owns_client = client is None
        self._delivery = delivery

    async def send(self, message: EmailMessage) -> EmailSendResult:
        delivery = resolve_delivery_config(self._delivery)
        url = delivery["url"]
        if not url:
            raise EmailDeliveryError("EMAIL_API_URL is not configured")

        headers = render_headers(delivery["headers"])
        payload = render_payload(delivery["payload"], message)

        client = self._client or httpx.AsyncClient(
            timeout=delivery["timeout_seconds"],
            follow_redirects=False,
            verify=settings.EMAIL_API_VERIFY_TLS,
        )

        try:
            for attempt in range(1, MAX_ATTEMPTS + 1):
                try:
                    response = await client.request(
                        delivery["method"], url, json=payload, headers=headers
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
