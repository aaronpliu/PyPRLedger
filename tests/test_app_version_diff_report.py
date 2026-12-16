"""Tests for the CI-facing App Diff report endpoint and its HTML renderer.

The dependency source is answered from the canned data of the client, so no
third-party service is contacted. The renderer tests feed the response shape
directly, one hostile string included.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest

from src.api.v1.endpoints.app_version_diff import (
    get_app_version_diff_service,
    get_registry_service,
)
from src.core.database import get_db_session
from src.core.permissions import get_current_user_with_token, get_repository_access
from src.main import app
from src.models.auth_user import AuthUser
from src.schemas.app_version_diff import AppVersionDiffResponse
from src.schemas.release_diff import ReleaseCompareRequest, ReleaseCompareResponse
from src.services.app_diff_report import (
    render_app_diff_report,
    report_timestamp,
    resolve_report_timezone,
)
from src.services.app_version_diff_service import AppVersionDiffService
from src.services.dependency_graph_service import DependencyGraphService
from src.services.dependency_mock_data import MOCK_APP_NAME, MOCK_BRANCH, MOCK_TAG
from src.services.project_registry_service import ProjectRegistryService


class FakeCache:
    def __init__(self) -> None:
        self.stored: dict[str, Any] = {}

    async def get_json(self, key: str) -> Any:
        return self.stored.get(key)

    async def set_json(self, key: str, value: Any, expire: int | None = None) -> None:
        self.stored[key] = value


class FakeRegistry(ProjectRegistryService):
    async def get_app_name(self, project_key: str, repository_slug: str, db: Any) -> str:
        return MOCK_APP_NAME

    async def get_dependency_app_name(self, project_key: str, repository_slug: str, db: Any) -> str:
        return MOCK_APP_NAME


class FakeDiff:
    async def compare_releases(self, request: ReleaseCompareRequest) -> ReleaseCompareResponse:
        return ReleaseCompareResponse(
            project_key=request.project_key,
            repository_slug=request.repository_slug,
            git_provider="bitbucket_server",
            source_ref=request.source_ref,
            target_ref=request.target_ref,
            verdict="contained",
            scan_complete=True,
            added_count=4,
        )


@pytest.fixture
def authenticated_client(db_session):
    async def _current_user() -> AuthUser:
        return AuthUser(id=1, username="tester", email="tester@example.com")

    async def _db_session() -> Any:
        yield db_session

    app.dependency_overrides[get_current_user_with_token] = _current_user
    app.dependency_overrides[get_db_session] = _db_session
    app.dependency_overrides[get_registry_service] = lambda: FakeRegistry()
    app.dependency_overrides[get_repository_access] = lambda: {("CORE", "app")}
    app.dependency_overrides[get_app_version_diff_service] = lambda: AppVersionDiffService(
        cache=FakeCache(),
        graph_service=DependencyGraphService(cache=FakeCache()),
        diff_service=FakeDiff(),
    )
    yield
    for dependency in (
        get_current_user_with_token,
        get_db_session,
        get_registry_service,
        get_app_version_diff_service,
    ):
        app.dependency_overrides.pop(dependency, None)


def payload(*refs: str, **extra: Any) -> dict[str, Any]:
    return {
        "project_key": "CORE",
        "repository_slug": "app",
        "git_provider": "bitbucket_server",
        "refs": list(refs),
        **extra,
    }


async def test_report_endpoint_returns_html(async_client, authenticated_client) -> None:
    response = await async_client.post(
        "/api/v1/release/apps/diff/report", json=payload(MOCK_TAG, MOCK_BRANCH)
    )

    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("text/html")
    html = response.text
    assert MOCK_APP_NAME in html
    assert MOCK_TAG in html and MOCK_BRANCH in html
    # the report title names the compared releases
    title = f"App Diff - {MOCK_TAG} -&gt; {MOCK_BRANCH}"
    assert f"<title>{title}</title>" in html
    assert f"<h1>{title}</h1>" in html
    # the version matrix carries the application row
    assert "Version Matrix" in html
    # every pair gets its own section; the heading spells the refs with an arrow entity
    assert f"{MOCK_TAG} &rarr; {MOCK_BRANCH}" in html


async def test_report_endpoint_download_header(async_client, authenticated_client) -> None:
    response = await async_client.post(
        "/api/v1/release/apps/diff/report",
        params={"download": "true"},
        json=payload(MOCK_TAG, MOCK_BRANCH),
    )

    assert response.status_code == 200
    disposition = response.headers["content-disposition"]
    assert disposition.startswith('attachment; filename="app-diff-CORE-app-')
    assert disposition.endswith('.html"')


async def test_report_endpoint_json_format(async_client, authenticated_client) -> None:
    response = await async_client.post(
        "/api/v1/release/apps/diff/report",
        params={"format": "json"},
        json=payload(MOCK_TAG, MOCK_BRANCH),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["project_key"] == "CORE"
    assert [release["ref"] for release in body["releases"]] == [MOCK_TAG, MOCK_BRANCH]


async def test_report_endpoint_requires_granted_pair(async_client, authenticated_client) -> None:
    app.dependency_overrides[get_repository_access] = lambda: {("OTHER", "other")}
    response = await async_client.post(
        "/api/v1/release/apps/diff/report", json=payload(MOCK_TAG, MOCK_BRANCH)
    )
    assert response.status_code == 403


def test_renderer_escapes_hostile_values() -> None:
    result = AppVersionDiffResponse(
        project_key="CORE",
        repository_slug="app",
        app_name="<script>alert(1)</script>",
        git_provider="bitbucket_server",
        verdict="changed",
        summary={},
        releases=[{"ref": "v1.0.0", "released_at": None, "has_record": True}],
        rows=[
            {
                "kind": "application",
                "name": "<img src=x onerror=alert(2)>",
                "versions": ["1.0.0"],
                "moves": [None],
            }
        ],
        intervals=[],
        package_comparisons={"per_pair": 1, "page_total": 1, "batch": 1, "remaining": 0},
    )

    html = render_app_diff_report(result)
    assert "<script>alert" not in html
    assert "<img src=x" not in html
    assert "&lt;script&gt;" in html


def test_renderer_uses_the_registered_application_name_and_versions_in_the_title() -> None:
    result = AppVersionDiffResponse(
        project_key="CORE",
        repository_slug="app",
        app_name="Registered App",
        git_provider="bitbucket_server",
        verdict="changed",
        summary={},
        releases=[
            {"ref": "v1.0.0", "released_at": None, "has_record": True},
            {"ref": "v1.1.0", "released_at": None, "has_record": True},
        ],
        rows=[
            {
                "kind": "application",
                "name": "app",
                "versions": ["1.0.0", "1.1.0"],
                "moves": [None],
            }
        ],
        intervals=[],
        package_comparisons={"per_pair": 1, "page_total": 1, "batch": 1, "remaining": 0},
    )

    html = render_app_diff_report(result)

    assert "<title>App Diff - v1.0.0 -&gt; v1.1.0</title>" in html
    assert "<h1>App Diff - v1.0.0 -&gt; v1.1.0</h1>" in html
    assert '<td class="pkg self">Registered App</td>' in html
    assert '<td class="pkg self">app</td>' not in html


def test_renderer_highlights_missing_commits() -> None:
    result = AppVersionDiffResponse(
        project_key="CORE",
        repository_slug="app",
        app_name="App",
        git_provider="bitbucket_server",
        verdict="changed",
        summary={},
        releases=[
            {"ref": "v1.0.0", "released_at": None, "has_record": True},
            {"ref": "v1.1.0", "released_at": None, "has_record": True},
        ],
        rows=[],
        intervals=[
            {
                "source_ref": "v1.0.0",
                "target_ref": "v1.1.0",
                "complete": True,
                "summary": {},
                "dependencies_moved": True,
                "changes": [],
                "packages": [],
                "code": {
                    "verdict": "missing",
                    "scan_complete": True,
                    "added_count": 0,
                    "missing_count": 1,
                    "added_commits": [],
                    "missing_commits": [
                        {
                            "id": "abc123",
                            "display_id": "abc123",
                            "author_name": "Bob",
                            "author_username": None,
                            "author_email": None,
                            "author_timestamp": None,
                            "message": "Fix the parser",
                            "url": "https://git.example.com/CORE/app/commits/abc123",
                        }
                    ],
                    "truncated": False,
                    "unavailable": None,
                    "deferred": False,
                },
            }
        ],
        package_comparisons={"per_pair": 1, "page_total": 1, "batch": 1, "remaining": 0},
    )

    html = render_app_diff_report(result)
    # the not-contained commit is painted as a defect: red row, red heading
    assert "<h3>App</h3>" in html
    assert "<h3>Application</h3>" not in html
    assert "commit-tr missing" in html
    assert "Not contained (1)" in html
    assert "Fix the parser" in html
    # commit hashes stay readable while their repository URLs are hidden
    assert "abc123" in html
    assert "https://git.example.com/CORE/app/commits/abc123" not in html
    # the status badge and its counts share one centred line, and the report
    # follows the reader's light/dark preference
    assert '<p class="code-status">' in html
    assert ".code-status .status { margin: 0; }" in html
    assert "@media (prefers-color-scheme: dark)" in html


def test_report_timestamp_uses_the_displayed_timezone() -> None:
    utc = datetime(2026, 9, 29, 12, 0, tzinfo=UTC)

    assert resolve_report_timezone("Asia/Shanghai") == "Asia/Shanghai"
    assert report_timestamp(utc, tz_name="Asia/Shanghai") == "2026-09-29 20:00:00"
    assert report_timestamp(utc, fmt="%Y%m%d-%H%M%S", tz_name="Asia/Shanghai") == (
        "20260929-200000"
    )


def test_renderer_prints_generated_time_in_the_requested_timezone() -> None:
    result = AppVersionDiffResponse(
        project_key="CORE",
        repository_slug="app",
        app_name="App",
        git_provider="bitbucket_server",
        verdict="changed",
        summary={},
        releases=[{"ref": "v1.0.0", "released_at": None, "has_record": True}],
        rows=[],
        intervals=[],
        package_comparisons={"per_pair": 0, "page_total": 0, "batch": 0, "remaining": 0},
    )

    html = render_app_diff_report(
        result,
        generated_at=datetime(2026, 9, 29, 12, 0, tzinfo=UTC),
        tz_name="Asia/Shanghai",
    )

    assert "2026-09-29 20:00:00" in html


def test_renderer_prints_commit_dates_in_the_requested_timezone() -> None:
    moment = datetime(2026, 9, 29, 16, 0, tzinfo=UTC)
    result = AppVersionDiffResponse(
        project_key="CORE",
        repository_slug="app",
        app_name="App",
        git_provider="bitbucket_server",
        verdict="changed",
        summary={},
        releases=[{"ref": "v1.0.0", "released_at": None, "has_record": True}],
        rows=[],
        intervals=[
            {
                "source_ref": "v1.0.0",
                "target_ref": "v1.1.0",
                "complete": True,
                "summary": {},
                "dependencies_moved": True,
                "changes": [],
                "packages": [],
                "code": {
                    "verdict": "contained",
                    "scan_complete": True,
                    "added_count": 1,
                    "missing_count": 0,
                    "added_commits": [
                        {
                            "id": "abc123",
                            "display_id": "abc123",
                            "author_name": "Bob",
                            "author_username": None,
                            "author_email": None,
                            "author_timestamp": int(moment.timestamp() * 1000),
                            "message": "Fix the parser",
                            "url": None,
                        }
                    ],
                    "missing_commits": [],
                    "truncated": False,
                    "unavailable": None,
                    "deferred": False,
                },
            }
        ],
        package_comparisons={"per_pair": 1, "page_total": 1, "batch": 1, "remaining": 0},
    )

    html = render_app_diff_report(result, tz_name="Asia/Shanghai")

    # 16:00 UTC is already the next day in Shanghai, as it is in the UI.
    assert "2026-09-30" in html


async def test_report_endpoint_passes_timezone_to_renderer_and_filename(
    async_client, authenticated_client, monkeypatch
) -> None:
    seen: dict[str, str | None] = {}

    def _render(result, generated_at=None, tz_name=None) -> str:
        seen["tz"] = tz_name
        return "<html></html>"

    monkeypatch.setattr(
        "src.api.v1.endpoints.app_version_diff.render_app_diff_report", _render
    )
    monkeypatch.setattr(
        "src.api.v1.endpoints.app_version_diff.report_timestamp",
        lambda **kwargs: "20260929-200000",
    )

    response = await async_client.post(
        "/api/v1/release/apps/diff/report",
        params={"timezone": "Asia/Shanghai", "download": "true"},
        json=payload(MOCK_TAG, MOCK_BRANCH),
    )

    assert response.status_code == 200
    assert seen["tz"] == "Asia/Shanghai"
    assert "20260929-200000" in response.headers["content-disposition"]


async def test_report_endpoint_rejects_unknown_timezone(async_client, authenticated_client) -> None:
    response = await async_client.post(
        "/api/v1/release/apps/diff/report",
        params={"timezone": "Not/AZone"},
        json=payload(MOCK_TAG, MOCK_BRANCH),
    )

    assert response.status_code == 400
    assert "Not/AZone" in response.json()["detail"]
