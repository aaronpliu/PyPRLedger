"""Tests for the notification endpoints' routing and list contract.

`GET /notifications/preferences` shares its first segment with the
single-notification routes. Those used to accept any segment, so "preferences"
was read as a notification id and every visit to the preferences page answered
422. The single-notification routes now live under an explicit `/items/{id}`
segment, so a literal sub-path can never be mistaken for an id: no endpoint
depends on declaration order or on a pattern to tell them apart. These tests pin
that shape.

The list cap (page_size <= 100) is pinned here too: the frontend window grows by
page, and it has to keep asking within this limit.

The service is faked so these tests stay about routing and validation; what the
service does with a valid call is covered by test_notification_service.py.
"""

from __future__ import annotations

from datetime import datetime

import pytest
from httpx import AsyncClient

from src.api.v1.endpoints.notifications import get_notification_service, router
from src.core.database import get_db_session
from src.core.permissions import get_current_user_with_token
from src.main import app
from src.models.auth_user import AuthUser
from src.schemas.notification import (
    NotificationCreate,
    NotificationListResponse,
    NotificationResponse,
)


NOTIFICATIONS_URL = "/api/v1/notifications"


class _RecordingService:
    def __init__(self) -> None:
        self.preferences_calls: list[str] = []
        self.lookup_calls: list[int] = []
        self.list_page_sizes: list[int] = []
        self.created_notifications: list[NotificationCreate] = []

    def get_preference_types(self):
        return [
            {
                "notification_type": "review_assigned",
                "default_in_app_enabled": True,
                "default_email_enabled": True,
                "default_slack_enabled": False,
            }
        ]

    async def create_notification(self, db, notification_data: NotificationCreate):
        self.created_notifications.append(notification_data)
        return NotificationResponse(
            id=1,
            user_id=notification_data.user_id,
            type=notification_data.type,
            title=notification_data.title,
            message=notification_data.message,
            related_id=notification_data.related_id,
            related_type=notification_data.related_type,
            priority=notification_data.priority,
            channel=notification_data.channel,
            is_read=False,
            created_at=datetime.now(),
            expires_at=None,
            read_at=None,
        )

    async def get_preferences(self, db, user_id: str):
        self.preferences_calls.append(user_id)
        return []

    async def get_notification_by_id(self, db, notification_id: int, user_id: str):
        self.lookup_calls.append(notification_id)
        raise ValueError(f"Notification {notification_id} not found")

    async def get_user_notifications(
        self, db, user_id: str, page: int, page_size: int, is_read, notification_type, priority
    ) -> NotificationListResponse:
        self.list_page_sizes.append(page_size)
        return NotificationListResponse(items=[], total=0, page=page, page_size=page_size)


@pytest.fixture
def notifications_client(async_client: AsyncClient):
    service = _RecordingService()

    async def _service() -> _RecordingService:
        return service

    async def _current_user() -> AuthUser:
        return AuthUser(id=1, username="tester", email="tester@example.com")

    async def _db_session():
        yield None

    app.dependency_overrides[get_notification_service] = _service
    app.dependency_overrides[get_current_user_with_token] = _current_user
    app.dependency_overrides[get_db_session] = _db_session
    yield async_client, service
    app.dependency_overrides.pop(get_notification_service, None)
    app.dependency_overrides.pop(get_current_user_with_token, None)
    app.dependency_overrides.pop(get_db_session, None)


async def test_preferences_path_is_not_swallowed_by_the_id_route(notifications_client):
    client, service = notifications_client

    response = await client.get(f"{NOTIFICATIONS_URL}/preferences")

    assert response.status_code == 200, response.text
    assert response.json() == []
    assert service.preferences_calls == ["tester"]
    assert service.lookup_calls == []


def test_no_route_captures_its_neighbours_path():
    """Every sub-path starts with a literal, so no endpoint can own another's URL."""

    sub_paths = [route.path.removeprefix("/notifications/") for route in router.routes]
    assert sub_paths

    for sub_path in sub_paths:
        first_segment = sub_path.split("/", 1)[0]
        assert not first_segment.startswith("{"), f"{sub_path} starts with a path parameter"


async def test_item_path_reads_a_single_notification(notifications_client):
    client, service = notifications_client

    response = await client.get(f"{NOTIFICATIONS_URL}/items/42")

    assert service.lookup_calls == [42]
    assert response.status_code == 404, response.text


async def test_a_bare_segment_is_not_captured_by_the_item_route(notifications_client):
    client, service = notifications_client

    response = await client.get(f"{NOTIFICATIONS_URL}/not-a-number")

    assert response.status_code == 404, response.text
    assert service.lookup_calls == []


async def test_list_page_size_stays_capped_at_a_hundred(notifications_client):
    client, service = notifications_client

    accepted = await client.get(f"{NOTIFICATIONS_URL}/", params={"page_size": 100})
    rejected = await client.get(f"{NOTIFICATIONS_URL}/", params={"page_size": 200})

    assert accepted.status_code == 200, accepted.text
    assert service.list_page_sizes == [100]
    assert rejected.status_code == 422
    assert rejected.json()["detail"]["errors"][0]["field"] == "query.page_size"


async def test_test_notification_honors_requested_channel(notifications_client):
    client, service = notifications_client

    response = await client.post(
        f"{NOTIFICATIONS_URL}/test",
        json={"channel": "email", "title": "Test email"},
    )

    assert response.status_code == 200, response.text
    assert service.created_notifications[0].channel == "email"


async def test_preference_types_route_is_not_swallowed(notifications_client):
    client, _ = notifications_client

    response = await client.get(f"{NOTIFICATIONS_URL}/preference-types")

    assert response.status_code == 200, response.text
    assert response.json()[0]["notification_type"] == "review_assigned"
