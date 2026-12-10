from __future__ import annotations

from typing import Protocol

from src.services.email.models import EmailMessage, EmailSendResult


class EmailDeliveryError(Exception):
    pass


class EmailProvider(Protocol):
    kind: str

    async def send(self, message: EmailMessage) -> EmailSendResult: ...
