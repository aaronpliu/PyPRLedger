"""Where the HTTP email gateway lives, and how it is addressed.

The gateway is third-party, so its URL, method, headers and body are settings an
administrator edits - a vendor that moves or renames anything is a form change,
not a release. The environment keeps what an edit should not carry: the secret a
header template reads, and the defaults used before anything is saved.

One document describes the whole call, because the parts change together: a new
vendor rarely keeps the old URL, the old auth header and the old body.
"""

from __future__ import annotations

import json
import re
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import settings
from src.models.system_setting import SystemSetting
from src.services.email.payload import (
    PLACEHOLDER_PATTERN,
    default_payload_template,
    normalize_payload_template,
    parse_payload_template,
)


SETTING_KEY = "email_delivery"
SETTING_DESCRIPTION = "HTTP email gateway: URL, method, headers and JSON body"
LEGACY_PAYLOAD_SETTING_KEY = "email_payload_template"

DEFAULT_METHOD = "POST"
ALLOWED_METHODS: tuple[str, ...] = ("POST", "PUT", "PATCH")
DELIVERY_KEYS: tuple[str, ...] = ("url", "method", "headers", "payload", "timeout_seconds")

MAX_URL_LENGTH = 2000
MAX_HEADERS = 20
MAX_HEADER_NAME_LENGTH = 64
MAX_HEADER_VALUE_LENGTH = 2000
MAX_TIMEOUT_SECONDS = 60
MIN_TIMEOUT_SECONDS = 1

TOKEN_PLACEHOLDER = "{{token}}"
HEADER_PLACEHOLDERS: tuple[str, ...] = ("token",)

HEADER_NAME_PATTERN = re.compile(r"[A-Za-z0-9-]+")


def default_headers() -> dict[str, str]:
    """The headers an instance used before this setting existed.

    The token is left as a placeholder so the settings page can show what will
    be sent without ever holding the secret itself.
    """
    headers = {"Content-Type": "application/json"}
    if settings.EMAIL_API_TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN_PLACEHOLDER}"
    return headers


def default_delivery_config() -> dict[str, Any]:
    """What the environment alone configures, as a complete document."""
    return {
        "url": settings.EMAIL_API_URL or "",
        "method": DEFAULT_METHOD,
        "headers": default_headers(),
        "payload": default_payload_template(),
        "timeout_seconds": settings.EMAIL_API_TIMEOUT_SECONDS,
    }


def resolve_delivery_config(stored: dict[str, Any] | None) -> dict[str, Any]:
    """The stored document with the environment filling whatever it omits."""
    defaults = default_delivery_config()
    if not stored:
        return defaults

    return {
        "url": _text(stored.get("url")) or defaults["url"],
        "method": _text(stored.get("method")) or DEFAULT_METHOD,
        "headers": _headers(stored.get("headers")) or defaults["headers"],
        "payload": _payload(stored.get("payload"), defaults["payload"]),
        "timeout_seconds": stored.get("timeout_seconds") or defaults["timeout_seconds"],
    }


def normalize_delivery_config(data: Any) -> dict[str, Any]:
    """Validate an edit, returning only what it asked for.

    Sparse on purpose: an omitted field keeps following the environment, so a
    deployment that never opens this page behaves exactly as it did before.
    """
    if not isinstance(data, dict) or not data:
        raise ValueError("delivery must be a JSON object")

    unknown = set(data) - set(DELIVERY_KEYS)
    if unknown:
        raise ValueError("unknown keys: " + ", ".join(sorted(unknown)))

    normalized: dict[str, Any] = {}

    if "url" in data:
        url = data["url"]
        if not isinstance(url, str):
            raise ValueError("url must be a string")
        url = url.strip()
        if url:
            if len(url) > MAX_URL_LENGTH:
                raise ValueError(f"url is longer than {MAX_URL_LENGTH} characters")
            if not url.startswith(("http://", "https://")):
                raise ValueError("url must start with http:// or https://")
            normalized["url"] = url

    if "method" in data:
        method = data["method"]
        if not isinstance(method, str):
            raise ValueError("method must be a string")
        method = method.strip().upper()
        if method not in ALLOWED_METHODS:
            raise ValueError("method must be one of: " + ", ".join(ALLOWED_METHODS))
        normalized["method"] = method

    if "headers" in data:
        normalized["headers"] = _normalized_headers(data["headers"])

    if "payload" in data:
        normalized["payload"] = normalize_payload_template(data["payload"])

    if "timeout_seconds" in data:
        timeout = data["timeout_seconds"]
        if isinstance(timeout, bool) or not isinstance(timeout, int | float):
            raise ValueError("timeout_seconds must be a number")
        if not MIN_TIMEOUT_SECONDS <= timeout <= MAX_TIMEOUT_SECONDS:
            raise ValueError(
                f"timeout_seconds must be between {MIN_TIMEOUT_SECONDS} and {MAX_TIMEOUT_SECONDS}"
            )
        normalized["timeout_seconds"] = timeout

    if not normalized:
        raise ValueError("delivery must set at least one of: " + ", ".join(DELIVERY_KEYS))

    return normalized


def render_headers(headers: dict[str, str]) -> dict[str, str]:
    """Fill the token placeholder with the environment's secret."""
    token = settings.EMAIL_API_TOKEN or ""
    return {
        name: PLACEHOLDER_PATTERN.sub(
            lambda match: token if match.group(1) == "token" else match.group(0),
            value,
        )
        for name, value in headers.items()
    }


def parse_delivery_config(raw: str | None) -> dict[str, Any]:
    """The stored document, or nothing when the row is empty or unusable."""
    if not raw:
        return {}
    try:
        stored = json.loads(raw)
    except ValueError:
        return {}
    if not isinstance(stored, dict):
        return {}
    try:
        return normalize_delivery_config(stored)
    except ValueError:
        return {}


async def load_delivery_config(db: AsyncSession) -> dict[str, Any]:
    """Read the setting, bridging the payload-only key older builds wrote."""
    stored = parse_delivery_config(await _setting_value(db, SETTING_KEY))
    if stored:
        return stored

    legacy = await _setting_value(db, LEGACY_PAYLOAD_SETTING_KEY)
    if legacy:
        return {"payload": parse_payload_template(legacy)}
    return {}


async def _setting_value(db: AsyncSession, key: str) -> str | None:
    result = await db.execute(
        select(SystemSetting.setting_value).where(
            SystemSetting.setting_key == key,
            SystemSetting.is_active.is_(True),
        )
    )
    return result.scalar_one_or_none()


def _text(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


def _headers(value: Any) -> dict[str, str]:
    if not isinstance(value, dict) or not value:
        return {}
    return {name: header for name, header in value.items() if isinstance(header, str)}


def _payload(value: Any, default: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(value, dict) or not value:
        return default
    try:
        return normalize_payload_template(value)
    except ValueError:
        return default


def _normalized_headers(data: Any) -> dict[str, str]:
    if not isinstance(data, dict):
        raise ValueError("headers must be a JSON object")
    if len(data) > MAX_HEADERS:
        raise ValueError(f"headers cannot exceed {MAX_HEADERS} entries")

    headers: dict[str, str] = {}
    for name, value in data.items():
        if not isinstance(name, str) or not isinstance(value, str):
            raise ValueError("header names and values must be strings")
        if (
            not name
            or len(name) > MAX_HEADER_NAME_LENGTH
            or not HEADER_NAME_PATTERN.fullmatch(name)
        ):
            raise ValueError("invalid header name: " + str(name))
        if len(value) > MAX_HEADER_VALUE_LENGTH:
            raise ValueError(f"header {name} is longer than {MAX_HEADER_VALUE_LENGTH} characters")
        for placeholder in PLACEHOLDER_PATTERN.findall(value):
            if placeholder not in HEADER_PLACEHOLDERS:
                raise ValueError(
                    "unknown header placeholder: {{"
                    + placeholder
                    + "}} (only {{token}} is available)"
                )
        headers[name] = value
    return headers
