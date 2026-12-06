from __future__ import annotations

import base64
from email.message import EmailMessage as MimeEmailMessage
from email.utils import formataddr

import aiosmtplib

from src.core.config import settings
from src.services.email.base import EmailDeliveryError
from src.services.email.models import EmailMessage, EmailSendResult


class SmtpEmailProvider:
    kind = "smtp"

    async def send(self, message: EmailMessage) -> EmailSendResult:
        if not settings.SMTP_HOST or not settings.EMAIL_FROM:
            raise EmailDeliveryError("SMTP is not configured")

        if settings.SMTP_USE_TLS and settings.SMTP_USE_SSL:
            raise EmailDeliveryError("SMTP_USE_TLS and SMTP_USE_SSL cannot both be enabled")

        mime_message = MimeEmailMessage()
        mime_message["From"] = formataddr((settings.EMAIL_FROM_NAME, settings.EMAIL_FROM))
        mime_message["To"] = ", ".join(message.recipients)
        mime_message["Subject"] = message.subject
        mime_message.set_content(message.text_body or message.subject)
        mime_message.add_alternative(message.html_body, subtype="html")

        for attachment in message.attachments:
            mime_message.add_attachment(
                base64.b64decode(attachment.content),
                maintype="application",
                subtype="octet-stream",
                filename=attachment.filename,
            )

        try:
            await aiosmtplib.send(
                mime_message,
                hostname=settings.SMTP_HOST,
                port=settings.SMTP_PORT,
                username=settings.SMTP_USERNAME,
                password=settings.SMTP_PASSWORD,
                start_tls=settings.SMTP_USE_TLS,
                use_tls=settings.SMTP_USE_SSL,
                timeout=settings.EMAIL_TIMEOUT_SECONDS,
            )
        except Exception as exc:
            raise EmailDeliveryError("SMTP delivery failed") from exc

        return EmailSendResult(provider=self.kind, status="sent")
