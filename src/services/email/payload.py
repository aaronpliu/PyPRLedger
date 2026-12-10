"""The JSON body posted to the HTTP email gateway.

The gateway's field names are the gateway's business, and they change on the
gateway's schedule. So the body is a system setting an administrator edits, and
what lives here is only the vocabulary: a closed set of placeholders and the
built-in body that reproduces the original hardcoded one.

Rendering is strict substitution. A placeholder fills a value; it never becomes
an expression to evaluate, so a template cannot reach beyond the message it is
rendering.
"""

from __future__ import annotations

import base64
import json
import re
from collections.abc import Iterator
from typing import Any

from src.core.config import settings
from src.services.email.models import EmailMessage


MAX_TEMPLATE_BYTES = 20000

PLACEHOLDER_PATTERN = re.compile(r"\{\{\s*([a-z][a-z0-9_]*)\s*\}\}")

PLACEHOLDERS: tuple[str, ...] = (
    "to",
    "to_list_json",
    "subject",
    "html",
    "html_base64",
    "text",
    "text_base64",
    "from",
    "from_name",
    "requested_by",
    "attachments_json",
)

DEFAULT_PAYLOAD_TEMPLATE: dict[str, Any] = {
    "recipientList": "{{to}}",
    "mailFrom": "{{from}}",
    "subject": "{{subject}}",
    "mailBody": "{{html_base64}}",
    "rawMailBodyFormat": 1,
    "isMailBodyHtml": True,
    "Base64Attachments": "{{attachments_json}}",
    "requestedBy": "{{requested_by}}",
}


def default_payload_template() -> dict[str, Any]:
    """A fresh copy of the built-in body, so callers can store it safely."""
    return json.loads(json.dumps(DEFAULT_PAYLOAD_TEMPLATE))


def parse_payload_template(raw: str | None) -> dict[str, Any]:
    """The stored template, or the built-in one when the row is empty or broken.

    A row can be broken by hand or by a placeholder that has since been
    retired, and a template that cannot be rendered must not become a silent
    delivery failure - the built-in body is always renderable.
    """
    if not raw:
        return default_payload_template()

    try:
        stored = json.loads(raw)
    except ValueError:
        return default_payload_template()

    if not isinstance(stored, dict) or not stored:
        return default_payload_template()

    try:
        return normalize_payload_template(stored)
    except ValueError:
        return default_payload_template()


def normalize_payload_template(data: Any) -> dict[str, Any]:
    """Accept a template only if every placeholder in it is one we can fill.

    Validated when saved, so a typo is an edit-time error rather than a delivery
    that fails in a background task.
    """
    if not isinstance(data, dict) or not data:
        raise ValueError("payload must be a JSON object")

    encoded = json.dumps(data, ensure_ascii=False)
    if len(encoded.encode("utf-8")) > MAX_TEMPLATE_BYTES:
        raise ValueError(f"payload is larger than {MAX_TEMPLATE_BYTES} bytes")

    for text in _strings(data):
        for name in PLACEHOLDER_PATTERN.findall(text):
            if name not in PLACEHOLDERS:
                raise ValueError("unknown placeholder: {{" + name + "}}")
        if "{{" in PLACEHOLDER_PATTERN.sub("", text):
            raise ValueError("malformed placeholder in: " + text)

    return data


def render_payload(template: dict[str, Any], message: EmailMessage) -> dict[str, Any]:
    """Fill the template with this message. Whole-value placeholders keep their type."""
    return _render_node(template, _placeholder_values(message))


def _strings(node: Any) -> Iterator[str]:
    if isinstance(node, dict):
        for value in node.values():
            yield from _strings(value)
    elif isinstance(node, list):
        for value in node:
            yield from _strings(value)
    elif isinstance(node, str):
        yield node


def _placeholder_values(message: EmailMessage) -> dict[str, Any]:
    html_body = message.html_body
    text_body = message.text_body or ""
    return {
        "to": ",".join(message.recipients),
        "to_list_json": list(message.recipients),
        "subject": message.subject,
        "html": html_body,
        "html_base64": base64.b64encode(html_body.encode("utf-8")).decode("ascii"),
        "text": text_body,
        "text_base64": base64.b64encode(text_body.encode("utf-8")).decode("ascii"),
        "from": settings.EMAIL_API_MAIL_FROM or settings.EMAIL_FROM or "no-reply@localhost",
        "from_name": settings.EMAIL_FROM_NAME,
        "requested_by": message.requested_by or settings.EMAIL_API_REQUESTED_BY,
        "attachments_json": [
            {"filename": attachment.filename, "content": attachment.content}
            for attachment in message.attachments
        ],
    }


def _render_node(node: Any, values: dict[str, Any]) -> Any:
    if isinstance(node, dict):
        return {key: _render_node(value, values) for key, value in node.items()}
    if isinstance(node, list):
        return [_render_node(value, values) for value in node]
    if isinstance(node, str):
        return _render_string(node, values)
    return node


def _render_string(text: str, values: dict[str, Any]) -> Any:
    whole = PLACEHOLDER_PATTERN.fullmatch(text)
    if whole:
        return values[whole.group(1)]
    return PLACEHOLDER_PATTERN.sub(lambda match: str(values[match.group(1)]), text)
