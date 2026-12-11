"""The aggregate release note endpoints are repository-scoped.

Both routes take `CurrentRepositoryAccess`, and the grant is the only thing that
makes a note readable: a caller authenticated with a personal access token from
a CI pipeline sees the applications it was granted, and nothing else. The
service is faked here, so these tests stay about the gate rather than about what
a note contains - that is covered by test_aggregate_release_note_service.py.
"""

from __future__ import annotations

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.v1.endpoints.release_aggregate_note import (
    get_aggregate_release_note_service,
)
from src.core.database import get_db_session
from src.core.permissions import get_current_user_with_token, get_repository_access
from src.main import app
from src.models.auth_user import AuthUser
from src.schemas.aggregate_release_note import (
    AggregateNotePlanResponse,
    AggregateReleaseNoteResponse,
    AggregateReleaseNoteSummary,
)
from src.schemas.release_diff import ReleaseCompareResponse


AGGREGATE_URL = "/api/v1/release/aggregate-note"
GRANTED = ("PROJ", "my-repo")


class _RecordingService:
    def __init__(self) -> None:
        self.builds = 0
        self.plans = 0

    async def build(self, payload, db) -> AggregateReleaseNoteResponse:
        self.builds += 1
        return AggregateReleaseNoteResponse(
            app_name=payload.app_name or "my-app",
            project_key=payload.project_key,
            repository_slug=payload.repository_slug,
            source_ref=payload.source_ref,
            target_ref=payload.target_ref,
            application=ReleaseCompareResponse(
                project_key=payload.project_key,
                repository_slug=payload.repository_slug,
                git_provider="github_enterprise",
                source_ref=payload.source_ref,
                target_ref=payload.target_ref,
            ),
            summary=AggregateReleaseNoteSummary(),
        )

    async def plan(self, payload, db) -> AggregateNotePlanResponse:
        self.plans += 1
        return AggregateNotePlanResponse(
            app_name=payload.app_name or "my-app",
            source_ref=payload.source_ref,
            target_ref=payload.target_ref,
        )


@pytest.fixture
def aggregate_client(async_client: AsyncClient, db_session: AsyncSession):
    service = _RecordingService()

    async def _current_user() -> AuthUser:
        return AuthUser(id=7, username="ci", email="ci@example.com")

    async def _db_session():
        yield db_session

    app.dependency_overrides[get_current_user_with_token] = _current_user
    app.dependency_overrides[get_db_session] = _db_session
    app.dependency_overrides[get_repository_access] = lambda: {GRANTED}
    app.dependency_overrides[get_aggregate_release_note_service] = lambda: service
    yield async_client, service
    app.dependency_overrides.pop(get_current_user_with_token, None)
    app.dependency_overrides.pop(get_db_session, None)
    app.dependency_overrides.pop(get_repository_access, None)
    app.dependency_overrides.pop(get_aggregate_release_note_service, None)


def _payload(project_key: str = GRANTED[0], repository_slug: str = GRANTED[1]) -> dict:
    return {
        "project_key": project_key,
        "repository_slug": repository_slug,
        "app_name": "my-app",
        "source_ref": "v1.0.0",
        "target_ref": "v1.1.0",
        "summarize": True,
        "include_commits": True,
    }


async def test_a_granted_application_is_built(aggregate_client) -> None:
    client, service = aggregate_client

    response = await client.post(f"{AGGREGATE_URL}/build", json=_payload())

    assert response.status_code == 200, response.text
    assert service.builds == 1
    assert response.json()["target_ref"] == "v1.1.0"


async def test_an_ungranted_repository_is_refused(aggregate_client) -> None:
    client, service = aggregate_client

    response = await client.post(
        f"{AGGREGATE_URL}/build", json=_payload(repository_slug="someone-elses-repo")
    )

    assert response.status_code == 403, response.text
    assert service.builds == 0


async def test_the_plan_is_refused_without_a_grant(aggregate_client) -> None:
    client, service = aggregate_client

    response = await client.post(
        f"{AGGREGATE_URL}/plan", json=_payload(repository_slug="someone-elses-repo")
    )

    assert response.status_code == 403, response.text
    assert service.plans == 0


async def test_a_granted_application_gets_a_plan(aggregate_client) -> None:
    client, service = aggregate_client

    response = await client.post(f"{AGGREGATE_URL}/plan", json=_payload())

    assert response.status_code == 200, response.text
    assert service.plans == 1
