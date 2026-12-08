"""Admin-only, system-wide notification preferences.

These switches are deliberately not user-editable: a user who leaves email off
must not miss an important notice. The settings live in `system_settings`, so
reading them back through the endpoint is a genuine store round trip; only the
permission check is opened in the fixture.
"""

from __future__ import annotations

import pytest
from httpx import AsyncClient

from src.api.v1.endpoints.rbac import get_rbac_service
from src.core.database import get_db_session
from src.core.exceptions import ForbiddenException
from src.core.permissions import get_current_user_with_token
from src.main import app
from src.models.auth_user import AuthUser
from src.services.rbac_service import RBACService


URL = "/api/v1/rbac/settings/notification-preferences"


@pytest.fixture
def preferences_client(async_client: AsyncClient, db_session):
    class _GuardedService(RBACService):
        allow = True

        def __init__(self) -> None:
            self.db = db_session

        async def require_permission(self, user_id, action, resource_type, resource_id=None):
            if not self.allow:
                raise ForbiddenException("Only system administrators can change preferences")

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
    yield async_client, service
    app.dependency_overrides.pop(get_rbac_service, None)
    app.dependency_overrides.pop(get_current_user_with_token, None)
    app.dependency_overrides.pop(get_db_session, None)


async def test_admin_can_read_and_replace_global_preferences(preferences_client) -> None:
    client, _ = preferences_client

    initial = await client.get(URL)
    assert initial.status_code == 200, initial.text
    body = initial.json()
    assert {item["notification_type"] for item in body["types"]} == {
        "review_assigned",
        "review_completed",
        "delegation_expiry",
        "pat_expiry",
        "system_alert",
    }
    assert body["preferences"]["pat_expiry"]["email_enabled"] is True

    payload = {
        "preferences": {
            "pat_expiry": {
                "channel_enabled": True,
                "email_enabled": False,
                "in_app_enabled": True,
                "slack_enabled": False,
            }
        }
    }
    written = await client.put(URL, json=payload)
    assert written.status_code == 200, written.text
    assert written.json()["preferences"]["pat_expiry"]["email_enabled"] is False

    reread = await client.get(URL)
    assert reread.json()["preferences"]["pat_expiry"]["email_enabled"] is False
    # Types omitted from a write keep their stored defaults.
    assert reread.json()["preferences"]["review_assigned"]["email_enabled"] is True


async def test_unknown_notification_type_is_rejected(preferences_client) -> None:
    client, _ = preferences_client

    response = await client.put(
        URL,
        json={"preferences": {"unknown_type": {"email_enabled": False}}},
    )

    assert response.status_code == 400


async def test_a_non_admin_cannot_read_or_write(preferences_client) -> None:
    client, service = preferences_client
    service.allow = False

    assert (await client.get(URL)).status_code == 403
    assert (
        await client.put(
            URL,
            json={"preferences": {"pat_expiry": {"email_enabled": False}}},
        )
    ).status_code == 403
