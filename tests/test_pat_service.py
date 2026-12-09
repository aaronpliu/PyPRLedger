"""Tests for PATService expired token cleanup"""

from __future__ import annotations

import asyncio
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.auth_user import AuthUser
from src.models.notification import Notification
from src.models.personal_access_token import PersonalAccessToken
from src.models.user import User
from src.services.pat_service import PATService
from src.utils.timezone import get_current_time


async def _add_token(
    db: AsyncSession,
    name: str,
    expires_at,
    is_active: bool = True,
) -> PersonalAccessToken:
    token = PersonalAccessToken(
        auth_user_id=1,
        name=name,
        token_hash=f"hash-{name}",
        prefix=f"pat_{name}"[:12],
        expires_at=expires_at,
        is_active=is_active,
    )
    db.add(token)
    await db.flush()
    return token


async def _remaining_names(db: AsyncSession) -> list[str]:
    result = await db.execute(select(PersonalAccessToken.name).order_by(PersonalAccessToken.name))
    return list(result.scalars().all())


async def test_cleanup_deletes_tokens_expired_over_30_days(db_session: AsyncSession) -> None:
    """Tokens whose expiry passed >30 days ago are deleted regardless of is_active."""
    now = get_current_time()
    await _add_token(db_session, "old-expired-active", now - timedelta(days=100))
    await _add_token(db_session, "old-expired-inactive", now - timedelta(days=60), is_active=False)
    await _add_token(db_session, "recent-expired", now - timedelta(days=10))
    await _add_token(db_session, "future", now + timedelta(days=30))
    await _add_token(db_session, "never-expires", None)
    await db_session.commit()

    deleted = await PATService(db_session).cleanup_expired_tokens()

    assert deleted == 2
    remaining = await _remaining_names(db_session)
    assert remaining == ["future", "never-expires", "recent-expired"]


async def test_cleanup_respects_custom_threshold(db_session: AsyncSession) -> None:
    """older_than_days parameter controls the retention window."""
    now = get_current_time()
    await _add_token(db_session, "forty-five-days", now - timedelta(days=45))
    await db_session.commit()

    service = PATService(db_session)

    # Not yet eligible under a 60-day window
    assert await service.cleanup_expired_tokens(older_than_days=60) == 0
    assert await _remaining_names(db_session) == ["forty-five-days"]

    # Eligible under the default 30-day window
    assert await service.cleanup_expired_tokens() == 1
    assert await _remaining_names(db_session) == []


async def test_cleanup_keeps_recently_expired_and_active_tokens(db_session: AsyncSession) -> None:
    """Tokens still within the grace period or not expired survive cleanup."""
    now = get_current_time()
    await _add_token(db_session, "expired-yesterday", now - timedelta(days=1))
    await _add_token(db_session, "active-far-future", now + timedelta(days=365))
    await db_session.commit()

    assert await PATService(db_session).cleanup_expired_tokens() == 0
    remaining = await _remaining_names(db_session)
    assert remaining == ["active-far-future", "expired-yesterday"]


async def test_validate_handles_naive_expires_at(db_session: AsyncSession) -> None:
    """A MySQL database hands the expiry back naive; the comparison must not raise.

    Reproduces "can't compare offset-naive and offset-aware datetimes": the
    column is written timezone-aware but plain DATETIME storage returns it
    naive, and PAT authentication crashed on every such comparison.
    """
    import secrets

    service = PATService(db_session)
    now = get_current_time().replace(tzinfo=None)

    valid_raw = "pat_" + secrets.token_urlsafe(32)
    expired_raw = "pat_" + secrets.token_urlsafe(32)
    await _add_token(db_session, "naive-valid", now + timedelta(days=30))
    # rewrite the hash to match the raw token we will authenticate with
    result = await db_session.execute(
        select(PersonalAccessToken).where(PersonalAccessToken.name == "naive-valid")
    )
    valid_row = result.scalar_one()
    valid_row.token_hash = service._hash_token(valid_raw)
    valid_row.prefix = valid_raw[:12]

    await _add_token(db_session, "naive-expired", now - timedelta(days=1))
    result = await db_session.execute(
        select(PersonalAccessToken).where(PersonalAccessToken.name == "naive-expired")
    )
    expired_row = result.scalar_one()
    expired_row.token_hash = service._hash_token(expired_raw)
    expired_row.prefix = expired_raw[:12]
    await db_session.commit()

    # naive expiry in the future: authentication goes through, no TypeError
    assert await service.validate_token(valid_raw) is not None
    # naive expiry in the past: reported as expired, no TypeError
    assert await service.validate_token(expired_raw) is None


async def test_notify_expiring_tokens_is_idempotent(db_session: AsyncSession, monkeypatch) -> None:
    monkeypatch.setattr("src.services.notification_service.smtp_configured", lambda: True)
    now = get_current_time()
    db_session.add(
        AuthUser(
            id=1,
            username="pat_user",
            email="pat_user@example.com",
            password_hash="hash",
        )
    )
    db_session.add(
        User(
            user_id=1,
            username="pat_user",
            display_name="PAT User",
            email_address="pat_user@example.com",
        )
    )
    await db_session.flush()
    await _add_token(db_session, "expiring-soon", now + timedelta(days=3))

    service = PATService(db_session)
    assert await service.notify_expiring_tokens() == 1
    await asyncio.sleep(0)

    notifications = (
        (await db_session.execute(select(Notification).where(Notification.type == "pat_expiry")))
        .scalars()
        .all()
    )
    assert len(notifications) == 1
    assert notifications[0].channel == "email"

    assert await service.notify_expiring_tokens() == 0
