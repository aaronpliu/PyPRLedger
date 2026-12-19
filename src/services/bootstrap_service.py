"""Bootstrap initialization for the first system administrator."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import settings
from src.models.auth_user import AuthUser
from src.models.rbac import UserRoleAssignment
from src.models.role import Role
from src.utils.log import get_logger
from src.utils.password import hash_password, validate_password_strength


logger = get_logger(__name__)

SYSTEM_ADMIN_ROLE = "system_admin"


async def has_direct_system_admin(db: AsyncSession) -> bool:
    """Return whether any active direct system_admin assignment exists."""
    stmt = (
        select(AuthUser.id)
        .join(UserRoleAssignment, UserRoleAssignment.auth_user_id == AuthUser.id)
        .join(Role, Role.id == UserRoleAssignment.role_id)
        .where(
            Role.name == SYSTEM_ADMIN_ROLE,
            UserRoleAssignment.is_delegated.is_(False),
        )
        .limit(1)
    )
    result = await db.execute(stmt)
    return result.scalar_one_or_none() is not None


async def ensure_bootstrap_admin(db: AsyncSession) -> AuthUser | None:
    """Create the environment-configured initial system_admin when none exists.

    Runs at startup and is idempotent: once a direct system_admin exists the
    environment credentials are ignored. The created account must change its
    password on first login.
    """
    username = settings.INITIAL_ADMIN_USERNAME.strip()
    password = settings.INITIAL_ADMIN_PASSWORD
    email = settings.INITIAL_ADMIN_EMAIL.strip() or None

    if not username and not password:
        return None

    if not username or not password:
        logger.warning(
            "Initial admin bootstrap skipped: set both INITIAL_ADMIN_USERNAME "
            "and INITIAL_ADMIN_PASSWORD"
        )
        return None

    if await has_direct_system_admin(db):
        logger.info("Initial admin bootstrap skipped: a system_admin already exists")
        return None

    validate_password_strength(password)

    role = (
        await db.execute(select(Role).where(Role.name == SYSTEM_ADMIN_ROLE))
    ).scalar_one_or_none()
    if role is None:
        raise RuntimeError(
            "system_admin role not found; run database migrations before starting the application"
        )

    existing_user = (
        await db.execute(select(AuthUser).where(AuthUser.username == username))
    ).scalar_one_or_none()
    if existing_user is not None:
        raise RuntimeError(
            f"INITIAL_ADMIN_USERNAME '{username}' already exists but no system_admin is assigned; "
            "choose another username or restore the admin role manually"
        )

    admin = AuthUser(
        username=username,
        email=email,
        password_hash=hash_password(password),
        is_active=True,
        must_change_password=True,
    )
    db.add(admin)
    await db.flush()

    db.add(
        UserRoleAssignment(
            auth_user_id=admin.id,
            role_id=role.id,
            resource_type="global",
            resource_id=None,
            granted_by=None,
        )
    )
    await db.commit()
    await db.refresh(admin)

    logger.info(
        "Initial system_admin created from environment configuration", extra={"username": username}
    )
    return admin
