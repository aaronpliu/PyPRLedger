"""The settings store must never write a credential into the log.

Every read and write of a system setting logs its key and value, which is what
makes the line useful for support and what used to put an LLM API key in
``logs/app.log``: the settings page reads ``llm_api_key`` on every visit, so the
key was printed at INFO level on each load. A key whose name says it holds a
credential is masked; ordinary settings stay readable.
"""

from __future__ import annotations

import logging

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from src.services.rbac_service import RBACService
from src.utils.log import REDACTED, redact_setting_value


SECRET = "sk-5a8adc96bca249c9917b219002c819d9"


def _logged(caplog: pytest.LogCaptureFixture) -> str:
    """What the settings service itself logged.

    The driver and ORM log their statements at DEBUG too, and in this harness
    that dump includes the bound parameters; the audit line is what ships to
    ``logs/app.log``, so that is what these tests read.
    """
    return "\n".join(
        record.getMessage()
        for record in caplog.records
        if record.name == "src.services.rbac_service"
    )


async def _store(db_session: AsyncSession, key: str, value: str) -> None:
    """Put a value in the settings store the way the application does.

    A setting comes into existence by being read; update only touches rows that
    already exist.
    """
    service = RBACService(db_session)
    await service.get_setting(key, default_value="")
    await service.update_setting(setting_key=key, setting_value=value)


async def test_a_saved_api_key_never_reaches_the_log(
    db_session: AsyncSession, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG, logger="src.services.rbac_service")

    await _store(db_session, "llm_api_key", SECRET)

    logged = _logged(caplog)
    assert SECRET not in logged
    assert REDACTED in logged


async def test_a_read_api_key_never_reaches_the_log(
    db_session: AsyncSession, caplog: pytest.LogCaptureFixture
) -> None:
    await _store(db_session, "llm_api_key", SECRET)
    caplog.clear()
    caplog.set_level(logging.DEBUG, logger="src.services.rbac_service")

    stored = await RBACService(db_session).get_setting("llm_api_key")

    assert stored == SECRET
    assert SECRET not in _logged(caplog)


async def test_the_replaced_value_is_masked_as_well(
    db_session: AsyncSession, caplog: pytest.LogCaptureFixture
) -> None:
    await _store(db_session, "llm_api_key", "sk-old-value")
    caplog.clear()
    caplog.set_level(logging.DEBUG, logger="src.services.rbac_service")

    await _store(db_session, "llm_api_key", "sk-new-value")

    logged = _logged(caplog)
    assert "sk-old-value" not in logged
    assert "sk-new-value" not in logged


async def test_an_ordinary_setting_stays_readable(
    db_session: AsyncSession, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO, logger="src.services.rbac_service")

    await _store(db_session, "llm_model", "deepseek-flash")

    assert "'deepseek-flash'" in _logged(caplog)


@pytest.mark.parametrize(
    "setting_key",
    [
        "llm_api_key",
        "llm_page_agent_api_key",
        "llm_release_note_summary_api_key",
        "webhook_secret",
        "smtp_password",
        "github_token",
        "aws_credential",
    ],
)
def test_a_key_naming_a_credential_is_masked(setting_key: str) -> None:
    assert redact_setting_value(setting_key, "value") == REDACTED


@pytest.mark.parametrize(
    "setting_key",
    ["llm_model", "llm_base_url", "notification_preferences", "banner_items"],
)
def test_an_ordinary_key_is_left_alone(setting_key: str) -> None:
    assert redact_setting_value(setting_key, "value") == "value"


def test_a_cleared_credential_reads_as_cleared() -> None:
    assert redact_setting_value("llm_api_key", "") == ""
