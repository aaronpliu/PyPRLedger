"""The HTTP email call is a setting, not a dict in the provider.

The gateway is third-party: a vendor that moves the URL, changes the method,
replaces the auth header or renames a body field must be followed by editing a
document, not by a release. These tests pin the vocabulary that document may
use, the environment fallbacks it inherits, and the fact that what leaves the
process is the saved document.
"""

from __future__ import annotations

import asyncio
import base64
import json

import httpx
import pytest
from httpx import AsyncClient
from prometheus_client import CollectorRegistry
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.v1.endpoints.rbac import get_rbac_service
from src.core.config import settings
from src.core.database import get_db_session
from src.core.permissions import get_current_user_with_token
from src.main import app
from src.models.auth_user import AuthUser
from src.models.system_setting import SystemSetting
from src.models.user import User
from src.schemas.notification import NotificationCreate
from src.services.email.api_provider import HttpEmailApiProvider
from src.services.email.delivery import (
    LEGACY_PAYLOAD_SETTING_KEY,
    SETTING_KEY,
    load_delivery_config,
    normalize_delivery_config,
    parse_delivery_config,
    render_headers,
    resolve_delivery_config,
)
from src.services.email.models import EmailAttachment, EmailMessage
from src.services.email.payload import (
    DEFAULT_PAYLOAD_TEMPLATE,
    normalize_payload_template,
    parse_payload_template,
    render_payload,
)
from src.services.notification_service import NotificationService
from src.services.rbac_service import RBACService
from src.utils.metrics import MetricsCollector


URL = "/api/v1/rbac/settings/email-delivery"


def _message() -> EmailMessage:
    return EmailMessage(
        recipients=["a@x.com", "b@x.com"],
        subject="PR #1 assigned",
        html_body="<p>Hello</p>",
        text_body="Hello",
        attachments=[EmailAttachment(filename="notes.txt", content="YQ==")],
        requested_by="review_assigned",
    )


# --- the body vocabulary ------------------------------------------------------


def test_the_built_in_body_is_the_previous_hardcoded_one() -> None:
    payload = render_payload(DEFAULT_PAYLOAD_TEMPLATE, _message())

    assert payload == {
        "recipientList": "a@x.com,b@x.com",
        "mailFrom": settings.EMAIL_API_MAIL_FROM or settings.EMAIL_FROM or "no-reply@localhost",
        "subject": "PR #1 assigned",
        "mailBody": base64.b64encode(b"<p>Hello</p>").decode("ascii"),
        "rawMailBodyFormat": 1,
        "isMailBodyHtml": True,
        "Base64Attachments": [{"filename": "notes.txt", "content": "YQ=="}],
        "requestedBy": "review_assigned",
    }


def test_a_whole_value_placeholder_keeps_its_type() -> None:
    template = {"list": "{{to_list_json}}", "count": 2, "nested": {"body": "{{text}}"}}

    assert render_payload(template, _message()) == {
        "list": ["a@x.com", "b@x.com"],
        "count": 2,
        "nested": {"body": "Hello"},
    }


def test_a_placeholder_inside_a_string_interpolates() -> None:
    payload = render_payload({"subject": "PyPRLedger: {{subject}} for {{to}}"}, _message())

    assert payload == {"subject": "PyPRLedger: PR #1 assigned for a@x.com,b@x.com"}


@pytest.mark.parametrize(
    "template",
    [
        {"body": "{{unknown_name}}"},
        {"body": "{{to"},
        {},
        [{"body": "{{to}}"}],
    ],
)
def test_a_body_that_cannot_be_filled_is_rejected(template) -> None:
    with pytest.raises(ValueError):
        normalize_payload_template(template)


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "not json",
        "[]",
        "null",
        "{}",
        json.dumps({"body": "{{nope}}"}),
        json.dumps({"body": "{{to"}),
    ],
)
def test_a_broken_stored_body_falls_back_to_the_built_in_one(raw: str) -> None:
    assert parse_payload_template(raw) == DEFAULT_PAYLOAD_TEMPLATE


# --- the call itself ----------------------------------------------------------


@pytest.mark.parametrize(
    "delivery",
    [
        {"url": "ftp://mail.internal/x"},
        {"url": "https://mail.internal/" + "x" * 2100},
        {"method": "DELETE"},
        {"method": 3},
        {"headers": ["Content-Type"]},
        {"headers": {"Bad Header": "x"}},
        {"headers": {"X-Api-Key": "{{secret}}"}},
        {"payload": {"body": "{{nope}}"}},
        {"timeout_seconds": 0},
        {"success_statuses": [200]},
    ],
)
def test_a_delivery_that_could_not_be_sent_is_rejected(delivery) -> None:
    with pytest.raises(ValueError):
        normalize_delivery_config({"url": "https://mail.internal/mail", **delivery})


def test_an_empty_document_is_rejected() -> None:
    with pytest.raises(ValueError):
        normalize_delivery_config({})


def test_a_sparse_document_inherits_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "EMAIL_API_URL", "https://env.internal/mail")
    monkeypatch.setattr(settings, "EMAIL_API_TOKEN", "env-token")
    monkeypatch.setattr(settings, "EMAIL_API_TIMEOUT_SECONDS", 7)

    resolved = resolve_delivery_config({"url": "https://vendor.internal/mail"})

    assert resolved["url"] == "https://vendor.internal/mail"
    assert resolved["method"] == "POST"
    assert resolved["headers"] == {
        "Content-Type": "application/json",
        "Authorization": "Bearer {{token}}",
    }
    assert resolved["payload"] == DEFAULT_PAYLOAD_TEMPLATE
    assert resolved["timeout_seconds"] == 7


def test_headers_fill_the_token_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "EMAIL_API_TOKEN", "s3cret")

    assert render_headers({"X-Api-Key": "{{token}}", "Accept": "application/json"}) == {
        "X-Api-Key": "s3cret",
        "Accept": "application/json",
    }


@pytest.mark.parametrize("raw", ["", "not json", "[]", json.dumps({"method": "DELETE"})])
def test_an_unusable_stored_document_yields_nothing(raw: str) -> None:
    assert parse_delivery_config(raw) == {}


@pytest.mark.asyncio
async def test_the_provider_calls_the_configured_endpoint(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "EMAIL_API_TOKEN", "s3cret")

    captured: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["method"] = request.method
        captured["url"] = str(request.url)
        captured["headers"] = dict(request.headers)
        captured["json"] = json.loads(request.content)
        return httpx.Response(200)

    delivery = {
        "url": "https://vendor.internal/v2/messages",
        "method": "PUT",
        "headers": {"X-Api-Key": "{{token}}", "Content-Type": "application/json"},
        "payload": {"to": "{{to_list_json}}", "body": "{{html}}"},
        "timeout_seconds": 5,
    }

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        await HttpEmailApiProvider(client=client, delivery=delivery).send(_message())

    assert captured["method"] == "PUT"
    assert captured["url"] == "https://vendor.internal/v2/messages"
    assert captured["headers"]["x-api-key"] == "s3cret"
    assert captured["json"] == {"to": ["a@x.com", "b@x.com"], "body": "<p>Hello</p>"}


@pytest.mark.asyncio
async def test_a_saved_document_is_what_leaves_the_process(
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db_session.add(
        User(user_id=41, username="delivery_user", display_name="Delivery", email_address="d@x.com")
    )
    db_session.add(
        SystemSetting(
            setting_key=SETTING_KEY,
            setting_value=json.dumps(
                {
                    "url": "https://vendor.internal/mail",
                    "headers": {"X-Token": "{{token}}"},
                    "payload": {
                        "rcpt": "{{to}}",
                        "title": "{{subject}}",
                        "tag": "{{requested_by}}",
                    },
                }
            ),
        )
    )
    await db_session.flush()
    monkeypatch.setattr(settings, "EMAIL_API_TOKEN", "s3cret")

    captured: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["headers"] = dict(request.headers)
        captured["json"] = json.loads(request.content)
        return httpx.Response(200)

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))

    def provider_factory(delivery=None):
        return HttpEmailApiProvider(client=client, delivery=delivery)

    monkeypatch.setattr("src.services.email.service.get_email_provider", provider_factory)

    service = NotificationService(metrics=MetricsCollector(registry=CollectorRegistry()))
    await service.create_notification(
        db_session,
        NotificationCreate(
            user_id="delivery_user",
            type="review_assigned",
            title="Review assigned",
            message="PR #1 is waiting",
            channel="email",
        ),
    )

    if service._email_tasks:
        await asyncio.gather(*service._email_tasks)
    await client.aclose()

    assert captured["url"] == "https://vendor.internal/mail"
    assert captured["headers"]["x-token"] == "s3cret"
    assert captured["json"] == {
        "rcpt": "d@x.com",
        "title": "Review assigned",
        "tag": "review_assigned",
    }


@pytest.mark.asyncio
async def test_a_payload_saved_under_the_old_key_still_applies(db_session: AsyncSession) -> None:
    db_session.add(
        SystemSetting(
            setting_key=LEGACY_PAYLOAD_SETTING_KEY,
            setting_value=json.dumps({"body": "{{html}}"}),
        )
    )
    await db_session.flush()

    stored = await load_delivery_config(db_session)

    assert stored == {"payload": {"body": "{{html}}"}}
    assert resolve_delivery_config(stored)["payload"] == {"body": "{{html}}"}


# --- the settings endpoint ----------------------------------------------------


@pytest.fixture
def delivery_client(async_client: AsyncClient, db_session):
    class _GuardedService(RBACService):
        def __init__(self) -> None:
            self.db = db_session

        async def require_permission(self, user_id, action, resource_type, resource_id=None):
            return None

    service = _GuardedService()

    async def _service() -> _GuardedService:
        return service

    async def _current_user() -> AuthUser:
        return AuthUser(id=1, username="tester", email="tester@example.com")

    async def _db_session():
        yield db_session

    app.dependency_overrides[get_rbac_service] = _service
    app.dependency_overrides[get_current_user_with_token] = _current_user
    app.dependency_overrides[get_db_session] = _db_session
    yield async_client
    app.dependency_overrides.pop(get_rbac_service, None)
    app.dependency_overrides.pop(get_current_user_with_token, None)
    app.dependency_overrides.pop(get_db_session, None)


@pytest.mark.asyncio
async def test_the_settings_endpoint_round_trips_the_document(
    delivery_client: AsyncClient,
) -> None:
    initial = await delivery_client.get(URL)
    assert initial.status_code == 200, initial.text
    assert initial.json()["delivery"]["method"] == "POST"
    assert initial.json()["is_custom"] is False
    assert "attachments_json" in initial.json()["placeholders"]
    assert initial.json()["header_placeholders"] == ["token"]

    document = {
        "url": "https://vendor.internal/mail",
        "method": "put",
        "headers": {"X-Api-Key": "{{token}}"},
        "payload": {"to": "{{to}}", "subject": "{{subject}}"},
        "timeout_seconds": 20,
    }
    written = await delivery_client.put(URL, json={"delivery": document})

    assert written.status_code == 200, written.text
    saved = written.json()["delivery"]
    assert saved["url"] == "https://vendor.internal/mail"
    assert saved["method"] == "PUT"
    assert saved["headers"] == {"X-Api-Key": "{{token}}"}
    assert saved["payload"] == {"to": "{{to}}", "subject": "{{subject}}"}
    assert saved["timeout_seconds"] == 20

    reread = await delivery_client.get(URL)
    assert reread.json()["delivery"] == saved
    assert reread.json()["is_custom"] is True

    rejected = await delivery_client.put(
        URL, json={"delivery": {"url": "ftp://vendor.internal/mail"}}
    )

    assert rejected.status_code == 400
    assert "http://" in rejected.json()["detail"]
    assert (await delivery_client.get(URL)).json()["delivery"] == saved


@pytest.mark.asyncio
async def test_resetting_returns_the_call_to_the_environment(
    delivery_client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "EMAIL_API_URL", "https://env.internal/mail")
    monkeypatch.setattr(settings, "EMAIL_API_TOKEN", None)

    await delivery_client.put(URL, json={"delivery": {"url": "https://vendor.internal/mail"}})
    assert (await delivery_client.get(URL)).json()["is_custom"] is True

    reset = await delivery_client.delete(URL)

    assert reset.status_code == 200
    assert reset.json()["is_custom"] is False
    assert reset.json()["delivery"]["url"] == "https://env.internal/mail"

    reread = await delivery_client.get(URL)
    assert reread.json()["is_custom"] is False
    assert reread.json()["delivery"]["url"] == "https://env.internal/mail"

    again = await delivery_client.put(URL, json={"delivery": {"url": "https://vendor.internal/v2"}})
    assert again.status_code == 200
    assert again.json()["delivery"]["url"] == "https://vendor.internal/v2"
