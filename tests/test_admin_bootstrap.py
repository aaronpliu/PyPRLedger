"""Tests for first-time system administrator bootstrap."""

from __future__ import annotations

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import settings
from src.models.auth_user import AuthUser
from src.models.rbac import UserRoleAssignment
from src.models.role import Role
from src.schemas.auth import RegisterRequest
from src.services.auth_service import AuthService
from src.services.bootstrap_service import ensure_bootstrap_admin
from src.utils.password import verify_password


@pytest.fixture
async def default_roles(db: AsyncSession) -> dict[str, Role]:
    roles = {}
    for name in ("viewer", "reviewer", "system_admin"):
        role = Role(
            name=name,
            description=f"{name} role",
            permissions={},
        )
        db.add(role)
        await db.flush()
        roles[name] = role
    await db.commit()
    return roles


async def _user_roles(db: AsyncSession, auth_user_id: int) -> list[str]:
    stmt = (
        select(Role.name)
        .join(UserRoleAssignment, UserRoleAssignment.role_id == Role.id)
        .where(UserRoleAssignment.auth_user_id == auth_user_id)
    )
    result = await db.execute(stmt)
    return [row[0] for row in result.all()]


async def _user_count(db: AsyncSession) -> int:
    return int((await db.execute(select(func.count()).select_from(AuthUser))).scalar_one())


def _configure_admin(monkeypatch: pytest.MonkeyPatch, **values: str) -> None:
    for key, value in values.items():
        monkeypatch.setattr(settings, f"INITIAL_ADMIN_{key}", value)


class TestFirstUserBootstrap:
    async def test_first_registered_user_becomes_system_admin(
        self, db: AsyncSession, default_roles: dict[str, Role]
    ) -> None:
        service = AuthService(db)

        first = await service.register(
            RegisterRequest(
                username="founder",
                email="founder@example.com",
                password="StrongPass1!",
            )
        )
        assert first.access_token

        first_user = (
            await db.execute(select(AuthUser).where(AuthUser.username == "founder"))
        ).scalar_one()
        assert await _user_roles(db, first_user.id) == ["system_admin"]

        await service.register(
            RegisterRequest(
                username="teammate",
                email="teammate@example.com",
                password="StrongPass1!",
            )
        )
        second_user = (
            await db.execute(select(AuthUser).where(AuthUser.username == "teammate"))
        ).scalar_one()
        assert await _user_roles(db, second_user.id) == ["viewer"]

    async def test_first_registration_is_not_admin_when_bootstrap_admin_exists(
        self,
        db: AsyncSession,
        default_roles: dict[str, Role],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        _configure_admin(
            monkeypatch,
            USERNAME="root",
            PASSWORD="StrongPass1!",
            EMAIL="root@example.com",
        )
        admin = await ensure_bootstrap_admin(db)
        assert admin is not None

        await AuthService(db).register(
            RegisterRequest(
                username="member",
                email="member@example.com",
                password="StrongPass1!",
            )
        )
        member = (
            await db.execute(select(AuthUser).where(AuthUser.username == "member"))
        ).scalar_one()
        assert "system_admin" not in await _user_roles(db, member.id)


class TestEnvironmentAdminBootstrap:
    async def test_creates_system_admin_with_forced_password_change(
        self,
        db: AsyncSession,
        default_roles: dict[str, Role],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        _configure_admin(
            monkeypatch,
            USERNAME="initial-admin",
            PASSWORD="StrongPass1!",
            EMAIL="admin@example.com",
        )

        admin = await ensure_bootstrap_admin(db)

        assert admin is not None
        assert admin.username == "initial-admin"
        assert admin.email == "admin@example.com"
        assert admin.is_active is True
        assert admin.must_change_password is True
        assert verify_password("StrongPass1!", admin.password_hash)
        assert await _user_roles(db, admin.id) == ["system_admin"]

    async def test_is_idempotent_once_admin_exists(
        self,
        db: AsyncSession,
        default_roles: dict[str, Role],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        _configure_admin(
            monkeypatch,
            USERNAME="initial-admin",
            PASSWORD="StrongPass1!",
            EMAIL="admin@example.com",
        )
        first = await ensure_bootstrap_admin(db)
        assert first is not None

        _configure_admin(
            monkeypatch,
            USERNAME="another-admin",
            PASSWORD="StrongPass2!",
            EMAIL="another@example.com",
        )
        second = await ensure_bootstrap_admin(db)

        assert second is None
        assert await _user_count(db) == 1

    async def test_skips_when_system_admin_already_assigned(
        self,
        db: AsyncSession,
        default_roles: dict[str, Role],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        existing = AuthUser(
            username="existing-admin",
            email="existing@example.com",
            password_hash="hash",
            is_active=True,
        )
        db.add(existing)
        await db.flush()
        db.add(
            UserRoleAssignment(
                auth_user_id=existing.id,
                role_id=default_roles["system_admin"].id,
                resource_type="global",
                resource_id=None,
            )
        )
        await db.commit()

        _configure_admin(
            monkeypatch,
            USERNAME="initial-admin",
            PASSWORD="StrongPass1!",
            EMAIL="admin@example.com",
        )

        assert await ensure_bootstrap_admin(db) is None
        assert await _user_count(db) == 1

    async def test_skips_when_credentials_not_configured(
        self,
        db: AsyncSession,
        default_roles: dict[str, Role],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        _configure_admin(monkeypatch, USERNAME="", PASSWORD="", EMAIL="")

        assert await ensure_bootstrap_admin(db) is None
        assert await _user_count(db) == 0

    async def test_skips_when_only_one_credential_is_configured(
        self,
        db: AsyncSession,
        default_roles: dict[str, Role],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        _configure_admin(monkeypatch, USERNAME="initial-admin", PASSWORD="", EMAIL="")

        assert await ensure_bootstrap_admin(db) is None
        assert await _user_count(db) == 0

    async def test_rejects_password_outside_policy(
        self,
        db: AsyncSession,
        default_roles: dict[str, Role],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        _configure_admin(
            monkeypatch,
            USERNAME="initial-admin",
            PASSWORD="weakpassword",
            EMAIL="admin@example.com",
        )

        with pytest.raises(ValueError):
            await ensure_bootstrap_admin(db)
        assert await _user_count(db) == 0

    async def test_rejects_existing_username_without_admin_role(
        self,
        db: AsyncSession,
        default_roles: dict[str, Role],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        db.add(
            AuthUser(
                username="initial-admin",
                email="existing@example.com",
                password_hash="hash",
                is_active=True,
            )
        )
        await db.commit()

        _configure_admin(
            monkeypatch,
            USERNAME="initial-admin",
            PASSWORD="StrongPass1!",
            EMAIL="admin@example.com",
        )

        with pytest.raises(RuntimeError, match="already exists"):
            await ensure_bootstrap_admin(db)

    async def test_rejects_missing_system_admin_role(
        self,
        db: AsyncSession,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        _configure_admin(
            monkeypatch,
            USERNAME="initial-admin",
            PASSWORD="StrongPass1!",
            EMAIL="admin@example.com",
        )

        with pytest.raises(RuntimeError, match="system_admin role not found"):
            await ensure_bootstrap_admin(db)
