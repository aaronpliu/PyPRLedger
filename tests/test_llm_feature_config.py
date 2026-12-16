"""Per-feature LLM configuration: feature override -> base LLM -> environment."""

from __future__ import annotations

from collections.abc import Mapping
from types import SimpleNamespace

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.v1.endpoints.rbac import get_llm_settings, update_llm_settings
from src.core.config import settings
from src.models.system_setting import SystemSetting
from src.services.llm_service import (
    LlmFeature,
    env_llm_config,
    load_llm_config,
    resolve_llm_config,
)
from src.services.rbac_service import RBACService


def set_env(
    monkeypatch: pytest.MonkeyPatch,
    *,
    enabled: bool = False,
    model: str = "",
    base_url: str = "",
    api_key: str = "",
) -> None:
    monkeypatch.setattr(settings, "LLM_PROXY_ENABLED", enabled)
    monkeypatch.setattr(settings, "LLM_DEFAULT_MODEL", model)
    monkeypatch.setattr(settings, "LLM_DEFAULT_BASE_URL", base_url)
    monkeypatch.setattr(settings, "LLM_DEFAULT_API_KEY", api_key)


def base_rows(**overrides: str) -> dict[str, str]:
    rows: dict[str, str] = {
        "llm_enabled": "true",
        "llm_model": "base-model",
        "llm_base_url": "https://base.local/v1",
        "llm_api_key": "base-key",
    }
    rows.update(overrides)
    return rows


def test_the_environment_is_the_fallback_for_every_feature(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    set_env(
        monkeypatch,
        enabled=True,
        model="env-model",
        base_url="https://env.local/v1",
        api_key="env-key",
    )

    for feature in LlmFeature:
        config = resolve_llm_config({}, feature)
        assert config.enabled is True
        assert config.model == "env-model"
        assert config.base_url == "https://env.local/v1"
        assert config.api_key == "env-key"
    assert env_llm_config().model == "env-model"


def test_features_inherit_the_base_llm_by_default(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    set_env(monkeypatch, enabled=False, model="env-model")

    for feature in LlmFeature:
        config = resolve_llm_config(base_rows(), feature)
        assert config.enabled is True
        assert config.model == "base-model"
        assert config.base_url == "https://base.local/v1"
        assert config.api_key == "base-key"


def test_a_feature_can_override_the_base_llm(monkeypatch: pytest.MonkeyPatch) -> None:
    set_env(monkeypatch)
    stored = base_rows(
        llm_release_note_summary_use_base="false",
        llm_release_note_summary_model="notes-model",
        llm_release_note_summary_base_url="https://notes.local/v1",
        llm_release_note_summary_api_key_override="true",
        llm_release_note_summary_api_key="notes-key",
    )

    notes = resolve_llm_config(stored, LlmFeature.RELEASE_NOTE_SUMMARY)
    agent = resolve_llm_config(stored, LlmFeature.PAGE_AGENT)

    assert notes.model == "notes-model"
    assert notes.base_url == "https://notes.local/v1"
    assert notes.api_key == "notes-key"
    # The other feature still inherits the base.
    assert agent.model == "base-model"
    assert agent.base_url == "https://base.local/v1"
    assert agent.api_key == "base-key"


def test_custom_connection_fields_fall_back_to_the_base(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    set_env(monkeypatch)
    stored = base_rows(
        llm_page_agent_use_base="false",
        llm_page_agent_model="agent-model",
    )

    agent = resolve_llm_config(stored, LlmFeature.PAGE_AGENT)

    assert agent.model == "agent-model"
    assert agent.base_url == "https://base.local/v1"
    assert agent.api_key == "base-key"


def test_a_feature_can_choose_a_provider_without_an_api_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    set_env(monkeypatch)
    stored = base_rows(
        llm_page_agent_use_base="false",
        llm_page_agent_base_url="http://localhost:8000/v1",
        llm_page_agent_api_key_override="true",
        llm_page_agent_api_key="",
    )

    agent = resolve_llm_config(stored, LlmFeature.PAGE_AGENT)

    assert agent.base_url == "http://localhost:8000/v1"
    assert agent.api_key == ""


def test_enabled_can_be_overridden_per_feature(monkeypatch: pytest.MonkeyPatch) -> None:
    set_env(monkeypatch, enabled=True)
    stored = base_rows(
        llm_enabled="true",
        llm_page_agent_enabled="false",
        llm_release_note_summary_enabled="true",
    )

    assert resolve_llm_config(stored, LlmFeature.PAGE_AGENT).enabled is False
    assert resolve_llm_config(stored, LlmFeature.RELEASE_NOTE_SUMMARY).enabled is True

    # Turning the base default off does not stop an explicitly enabled feature.
    stored = base_rows(
        llm_enabled="false",
        llm_release_note_summary_enabled="true",
    )
    assert resolve_llm_config(stored, LlmFeature.PAGE_AGENT).enabled is False
    assert resolve_llm_config(stored, LlmFeature.RELEASE_NOTE_SUMMARY).enabled is True


def test_an_unset_base_enabled_falls_back_to_the_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    set_env(monkeypatch, enabled=True)

    stored = base_rows()
    stored.pop("llm_enabled")

    assert resolve_llm_config(stored, LlmFeature.PAGE_AGENT).enabled is True


async def _store(db: AsyncSession, key: str, value: str) -> None:
    db.add(SystemSetting(setting_key=key, setting_value=value, is_active=True))
    await db.commit()


async def test_load_reads_the_requested_feature(
    monkeypatch: pytest.MonkeyPatch, db_session: AsyncSession
) -> None:
    set_env(monkeypatch)
    for key, value in base_rows(
        llm_page_agent_enabled="false",
        llm_release_note_summary_use_base="false",
        llm_release_note_summary_model="notes-model",
    ).items():
        await _store(db_session, key, value)

    agent = await load_llm_config(db_session, LlmFeature.PAGE_AGENT)
    notes = await load_llm_config(db_session, LlmFeature.RELEASE_NOTE_SUMMARY)

    assert agent.enabled is False
    assert agent.model == "base-model"
    assert notes.enabled is True
    assert notes.model == "notes-model"


def test_resolution_does_not_mutate_the_stored_map(monkeypatch: pytest.MonkeyPatch) -> None:
    set_env(monkeypatch)
    stored: Mapping[str, str] = base_rows()

    resolve_llm_config(stored, LlmFeature.PAGE_AGENT)

    assert stored["llm_model"] == "base-model"


async def test_admin_settings_roundtrip_and_redaction(
    monkeypatch: pytest.MonkeyPatch,
    db_session: AsyncSession,
    redis_client: object,
) -> None:
    set_env(monkeypatch)
    service = RBACService(db_session)

    async def allow(*args: object, **kwargs: object) -> bool:
        return True

    monkeypatch.setattr(service, "require_permission", allow)
    user = SimpleNamespace(id=7)

    await update_llm_settings(
        {
            "enabled": True,
            "model": "base-model",
            "base_url": "https://base.local/v1",
            "api_key": "base-key",
            "features": {
                "page_agent": {"enabled": False},
                "release_note_summary": {
                    "use_base": False,
                    "model": "notes-model",
                    "api_key_override": True,
                    "api_key": "notes-key",
                },
            },
        },
        user,
        service,
    )

    result = await get_llm_settings(service, user)

    assert result["base"]["stored"] == {
        "enabled": True,
        "model": "base-model",
        "base_url": "https://base.local/v1",
        "has_api_key": True,
    }
    assert result["features"]["page_agent"]["enabled"] is False
    assert result["features"]["page_agent"]["effective"]["enabled"] is False
    assert result["features"]["page_agent"]["effective"]["model"] == "base-model"
    assert result["features"]["release_note_summary"]["effective"]["enabled"] is True
    assert result["features"]["release_note_summary"]["effective"]["model"] == "notes-model"
    assert result["features"]["release_note_summary"]["effective"]["has_api_key"] is True
    assert "base-key" not in str(result)
    assert "notes-key" not in str(result)

    await update_llm_settings(
        {"features": {"page_agent": {"use_base": False, "model": "agent-model"}}},
        user,
        service,
    )
    result = await get_llm_settings(service, user)

    assert result["features"]["page_agent"]["use_base"] is False
    assert result["features"]["page_agent"]["effective"]["model"] == "agent-model"
    assert result["features"]["release_note_summary"]["effective"]["model"] == "notes-model"
