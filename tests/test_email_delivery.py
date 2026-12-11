import asyncio
import base64
import json
from unittest.mock import AsyncMock

import httpx
import pytest
from prometheus_client import CollectorRegistry
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import settings
from src.models.auth_user import AuthUser
from src.models.system_setting import SystemSetting
from src.models.user import User
from src.schemas.notification import (
    NOTIFICATION_PREFERENCE_SETTING_KEY,
    NotificationCreate,
    default_notification_preferences,
)
from src.schemas.notification import (
    TestNotificationRequest as NotificationRequestSchema,
)
from src.services.email.api_provider import HttpEmailApiProvider
from src.services.email.base import EmailDeliveryError
from src.services.email.factory import get_email_provider
from src.services.email.models import EmailAttachment, EmailMessage, EmailSendResult
from src.services.email.service import EmailService
from src.services.email.smtp_provider import SmtpEmailProvider
from src.services.notification_service import NotificationService
from src.utils.metrics import MetricsCollector


@pytest.fixture(autouse=True)
def _email_provider_configured(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("src.services.notification_service.smtp_configured", lambda: True)


def test_smtp_takes_priority(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "SMTP_HOST", "smtp.internal")
    monkeypatch.setattr(settings, "EMAIL_FROM", "no-reply@x.com")
    monkeypatch.setattr(settings, "EMAIL_API_URL", "https://mail.internal/generic/email")

    assert isinstance(get_email_provider(), SmtpEmailProvider)


def test_api_selected_without_smtp(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "SMTP_HOST", None)
    monkeypatch.setattr(settings, "EMAIL_FROM", None)
    monkeypatch.setattr(settings, "EMAIL_API_URL", "https://mail.internal/generic/email")

    assert isinstance(get_email_provider(), HttpEmailApiProvider)


def test_no_provider_configured(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "SMTP_HOST", None)
    monkeypatch.setattr(settings, "EMAIL_FROM", None)
    monkeypatch.setattr(settings, "EMAIL_API_URL", None)

    assert get_email_provider() is None


@pytest.mark.asyncio
async def test_api_provider_posts_expected_payload(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "EMAIL_API_URL", "https://mail.internal/generic/email")
    monkeypatch.setattr(settings, "EMAIL_API_TOKEN", "secret-token")
    monkeypatch.setattr(settings, "EMAIL_API_MAIL_FROM", "sender@x.com")
    monkeypatch.setattr(settings, "EMAIL_API_REQUESTED_BY", "PyPRLedger")

    captured: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["headers"] = dict(request.headers)
        captured["json"] = json.loads(request.content)
        return httpx.Response(200, json={"ok": True})

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        provider = HttpEmailApiProvider(client)
        result = await provider.send(
            EmailMessage(
                recipients=["a@x.com", "b@y.com"],
                subject="xxx report",
                html_body="<h1>report</h1>",
                attachments=[EmailAttachment(filename="report.html", content="YWJj")],
            )
        )

    assert result.status == "sent"
    assert captured["headers"]["authorization"] == "Bearer secret-token"
    assert captured["json"] == {
        "recipientList": "a@x.com,b@y.com",
        "mailFrom": "sender@x.com",
        "subject": "xxx report",
        "mailBody": base64.b64encode(b"<h1>report</h1>").decode(),
        "rawMailBodyFormat": 1,
        "isMailBodyHtml": True,
        "Base64Attachments": [{"filename": "report.html", "content": "YWJj"}],
        "requestedBy": "PyPRLedger",
    }


@pytest.mark.asyncio
async def test_api_provider_retries_server_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "EMAIL_API_URL", "https://mail.internal/generic/email")
    monkeypatch.setattr("src.services.email.api_provider.RETRY_BACKOFF_SECONDS", 0)

    attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            return httpx.Response(503)
        return httpx.Response(200)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        result = await HttpEmailApiProvider(client).send(
            EmailMessage(recipients=["a@x.com"], subject="s", html_body="<p>b</p>")
        )

    assert result.status == "sent"
    assert attempts == 2


@pytest.mark.asyncio
async def test_api_provider_does_not_retry_client_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "EMAIL_API_URL", "https://mail.internal/generic/email")
    monkeypatch.setattr("src.services.email.api_provider.RETRY_BACKOFF_SECONDS", 0)

    attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        return httpx.Response(400)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(EmailDeliveryError):
            await HttpEmailApiProvider(client).send(
                EmailMessage(recipients=["a@x.com"], subject="s", html_body="<p>b</p>")
            )

    assert attempts == 1


@pytest.mark.asyncio
async def test_email_service_skips_without_provider(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "src.services.email.service.get_email_provider", lambda _payload_template=None: None
    )
    service = EmailService(metrics=MetricsCollector(registry=CollectorRegistry()))

    result = await service.send(
        EmailMessage(recipients=["a@x.com"], subject="s", html_body="<p>b</p>")
    )

    assert result.status == "skipped"


@pytest.mark.asyncio
async def test_email_notification_uses_user_address_and_does_not_raise(
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db_session.add(
        User(
            user_id=1,
            username="email_user",
            display_name="Email User",
            email_address="email_user@x.com",
        )
    )
    await db_session.flush()

    service = NotificationService(metrics=MetricsCollector(registry=CollectorRegistry()))
    send = AsyncMock()
    monkeypatch.setattr(service.email_service, "send", send)

    result = await service.create_notification(
        db_session,
        NotificationCreate(
            user_id="email_user",
            type="review_assigned",
            title="Review assigned",
            message="PR #1 is waiting",
            channel="email",
        ),
    )

    if service._email_tasks:
        await asyncio.gather(*service._email_tasks)

    assert result.channel == "email"
    send.assert_awaited_once()
    message = send.await_args.args[0]
    assert message.recipients == ["email_user@x.com"]


@pytest.mark.asyncio
async def test_email_notification_failure_does_not_break_creation(
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db_session.add(
        User(
            user_id=2,
            username="email_fail",
            display_name="Email Fail",
            email_address="email_fail@x.com",
        )
    )
    await db_session.flush()

    service = NotificationService(metrics=MetricsCollector(registry=CollectorRegistry()))
    send = AsyncMock(side_effect=RuntimeError("boom"))
    monkeypatch.setattr(service.email_service, "send", send)

    result = await service.create_notification(
        db_session,
        NotificationCreate(
            user_id="email_fail",
            type="review_assigned",
            title="Review assigned",
            message="PR #2 is waiting",
            channel="email",
        ),
    )

    if service._email_tasks:
        await asyncio.gather(*service._email_tasks)

    assert result.user_id == "email_fail"


def test_test_notification_request_accepts_email_channel() -> None:
    request = NotificationRequestSchema(channel="email")

    assert request.channel == "email"


@pytest.mark.asyncio
async def test_email_notification_falls_back_to_the_login_account_address(
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db_session.add(
        AuthUser(username="login_only", email="login_only@x.com", password_hash="hashed")
    )
    await db_session.flush()

    service = NotificationService(metrics=MetricsCollector(registry=CollectorRegistry()))
    send = AsyncMock()
    monkeypatch.setattr(service.email_service, "send", send)

    await service.create_notification(
        db_session,
        NotificationCreate(
            user_id="login_only",
            type="test_email",
            title="Test email",
            message="This is a test message",
            channel="email",
        ),
    )

    if service._email_tasks:
        await asyncio.gather(*service._email_tasks)

    send.assert_awaited_once()
    assert send.await_args.args[0].recipients == ["login_only@x.com"]


@pytest.mark.asyncio
async def test_email_notification_respects_admin_preference(
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db_session.add(
        User(
            user_id=3,
            username="no_email",
            display_name="No Email",
            email_address="no_email@x.com",
        )
    )
    preferences = default_notification_preferences()
    preferences["review_assigned"]["email_enabled"] = False
    db_session.add(
        SystemSetting(
            setting_key=NOTIFICATION_PREFERENCE_SETTING_KEY,
            setting_value=json.dumps(preferences),
        )
    )
    await db_session.flush()

    service = NotificationService(metrics=MetricsCollector(registry=CollectorRegistry()))
    send = AsyncMock()
    monkeypatch.setattr(service.email_service, "send", send)

    result = await service.create_notification(
        db_session,
        NotificationCreate(
            user_id="no_email",
            type="review_assigned",
            title="Review assigned",
            message="PR #3 is waiting",
            channel="email",
        ),
    )

    if service._email_tasks:
        await asyncio.gather(*service._email_tasks)

    assert result.channel == "in_app"
    send.assert_not_awaited()
    assert (
        service.metrics.registry.get_sample_value(
            "notification_created_total",
            {"type": "review_assigned", "priority": "normal", "channel": "in_app"},
        )
        == 1
    )


@pytest.mark.asyncio
async def test_email_notification_without_an_address_stays_in_app(
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db_session.add(AuthUser(username="no_address", email=None, password_hash="hashed"))
    await db_session.flush()

    service = NotificationService(metrics=MetricsCollector(registry=CollectorRegistry()))
    send = AsyncMock()
    monkeypatch.setattr(service.email_service, "send", send)

    result = await service.create_notification(
        db_session,
        NotificationCreate(
            user_id="no_address",
            type="test_email",
            title="Test email",
            message="This is a test message",
            channel="email",
        ),
    )

    if service._email_tasks:
        await asyncio.gather(*service._email_tasks)

    assert result.channel == "in_app"
    send.assert_not_awaited()


@pytest.mark.asyncio
async def test_email_notification_without_a_provider_stays_in_app(
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db_session.add(
        User(
            user_id=11,
            username="no_provider",
            display_name="No Provider",
            email_address="no_provider@x.com",
        )
    )
    await db_session.flush()

    service = NotificationService(metrics=MetricsCollector(registry=CollectorRegistry()))
    send = AsyncMock()
    monkeypatch.setattr(service.email_service, "send", send)
    monkeypatch.setattr("src.services.notification_service.smtp_configured", lambda: False)
    monkeypatch.setattr(
        "src.services.notification_service.api_configured", lambda _delivery=None: False
    )

    result = await service.create_notification(
        db_session,
        NotificationCreate(
            user_id="no_provider",
            type="review_assigned",
            title="Review assigned",
            message="PR #4 is waiting",
            channel="email",
        ),
    )

    if service._email_tasks:
        await asyncio.gather(*service._email_tasks)

    assert result.channel == "in_app"
    send.assert_not_awaited()


SCENARIO_EMAILS = [
    (
        "review_assigned",
        "New Review Assigned: PR #42",
        "You have been assigned to review PR #42 in PROJ/repo",
    ),
    (
        "review_completed",
        "Review Completed: PR #42",
        "bob has completed their review of PR #42 in PROJ/repo",
    ),
    (
        "delegation_expiry",
        "Delegation expiring: review_admin",
        (
            "The review_admin role delegated to you by alice expires at "
            "2026-12-31. Ask alice to extend it if you still need access."
        ),
    ),
    (
        "pat_expiry",
        "Personal access token expiring",
        "Token 'ci' expires in 3 days. Rotate it in Personal Access Tokens.",
    ),
    (
        "system_alert",
        "AI review failed: PR #42",
        (
            "AI review ingestion failed for PR #42 in PROJ/repo: timeout. "
            "The raw record was saved and can be retried from Failed Review Records."
        ),
    ),
]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("notification_type", "title", "message"),
    SCENARIO_EMAILS,
    ids=[case[0] for case in SCENARIO_EMAILS],
)
async def test_each_scenario_emails_its_own_subject_and_body(
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
    notification_type: str,
    title: str,
    message: str,
) -> None:
    db_session.add(
        User(
            user_id=10,
            username="scenario_user",
            display_name="Scenario User",
            email_address="scenario_user@x.com",
        )
    )
    await db_session.flush()

    service = NotificationService(metrics=MetricsCollector(registry=CollectorRegistry()))
    send = AsyncMock()
    monkeypatch.setattr(service.email_service, "send", send)

    result = await service.create_notification(
        db_session,
        NotificationCreate(
            user_id="scenario_user",
            type=notification_type,
            title=title,
            message=message,
            channel="email",
        ),
    )

    if service._email_tasks:
        await asyncio.gather(*service._email_tasks)

    assert result.channel == "email"
    send.assert_awaited_once()
    sent = send.await_args.args[0]
    assert sent.subject == title
    assert sent.text_body == message
    assert sent.requested_by == notification_type


def test_the_email_body_lists_the_scenario_facts() -> None:
    from src.services.notification_service import _render_email_body

    html_body, text_body = _render_email_body(
        NotificationCreate(
            user_id="someone",
            type="review_assigned",
            title="New Review Assigned: PR #42",
            message="You have been assigned to review PR #42 in PROJ/repo",
            channel="email",
            email_details={"Pull request": "#42", "Repository": "repo"},
        )
    )

    assert "Pull request: #42" in text_body
    assert "Repository: repo" in text_body
    assert '<th align="left">Pull request</th><td>#42</td>' in html_body


def test_the_email_body_escapes_the_facts_it_is_given() -> None:
    from src.services.notification_service import _render_email_body

    html_body, _ = _render_email_body(
        NotificationCreate(
            user_id="someone",
            type="system_alert",
            title="AI review failed",
            message="see the record",
            channel="email",
            email_details={"Repository": "<script>alert(1)</script>"},
        )
    )

    assert "<script>" not in html_body
    assert "&lt;script&gt;" in html_body


@pytest.mark.asyncio
async def test_test_notification_reports_the_provider_answer(
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db_session.add(
        User(user_id=3, username="test_mailer", display_name="Test", email_address="t@x.com")
    )
    await db_session.flush()

    service = NotificationService(metrics=MetricsCollector(registry=CollectorRegistry()))
    monkeypatch.setattr(
        service.email_service,
        "send",
        AsyncMock(
            return_value=EmailSendResult(provider="http_api", status="sent", detail="status=200")
        ),
    )

    result = await service.create_test_notification(
        db_session,
        NotificationCreate(
            user_id="test_mailer",
            type="test_email",
            title="Test Email",
            message="hello",
            channel="email",
        ),
    )

    assert result.email_status == "sent"
    assert result.email_detail == "status=200"


@pytest.mark.asyncio
async def test_test_notification_reports_a_failed_delivery(
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db_session.add(
        User(user_id=4, username="test_fail", display_name="Test", email_address="f@x.com")
    )
    await db_session.flush()

    service = NotificationService(metrics=MetricsCollector(registry=CollectorRegistry()))
    monkeypatch.setattr(
        service.email_service,
        "send",
        AsyncMock(side_effect=EmailDeliveryError("email API returned status 400")),
    )

    result = await service.create_test_notification(
        db_session,
        NotificationCreate(
            user_id="test_fail",
            type="test_email",
            title="Test Email",
            message="hello",
            channel="email",
        ),
    )

    assert result.email_status == "failed"
    assert "400" in (result.email_detail or "")


@pytest.mark.asyncio
async def test_test_notification_says_why_no_email_went_out(
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db_session.add(
        User(user_id=5, username="test_skip", display_name="Test", email_address="s@x.com")
    )
    await db_session.flush()

    monkeypatch.setattr("src.services.notification_service.smtp_configured", lambda: False)
    monkeypatch.setattr(settings, "EMAIL_API_URL", None)

    service = NotificationService(metrics=MetricsCollector(registry=CollectorRegistry()))

    result = await service.create_test_notification(
        db_session,
        NotificationCreate(
            user_id="test_skip",
            type="test_email",
            title="Test Email",
            message="hello",
            channel="email",
        ),
    )

    assert result.email_status == "skipped"
    assert result.email_detail == "no email provider is configured"
    assert result.channel == "in_app"
