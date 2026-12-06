from __future__ import annotations

from pydantic import BaseModel, Field


class EmailAttachment(BaseModel):
    filename: str = Field(..., min_length=1)
    content: str = Field(..., min_length=1)


class EmailMessage(BaseModel):
    recipients: list[str] = Field(..., min_length=1)
    subject: str = Field(..., min_length=1)
    html_body: str = Field(..., min_length=1)
    text_body: str | None = None
    attachments: list[EmailAttachment] = Field(default_factory=list)
    requested_by: str | None = None


class EmailSendResult(BaseModel):
    provider: str
    status: str
    detail: str | None = None
