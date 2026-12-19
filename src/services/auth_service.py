"""Authentication service for handling login, registration, and user management"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

from jwt import ExpiredSignatureError, InvalidTokenError
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import settings
from src.core.exceptions import (
    AccountLockedException,
    AppException,
    ErrorCode,
    InvalidCredentialsException,
    InvalidTokenException,
    NotFoundException,
    TokenExpiredException,
    UserInactiveException,
)
from src.models.auth_user import AuthUser
from src.models.user import User
from src.schemas.auth import (
    AuthSessionResponse,
    LoginRequest,
    RegisterRequest,
    SessionDeviceInfo,
    TokenResponse,
    UserinfoResponse,
)
from src.utils.jwt import create_access_token, decode_access_token
from src.utils.password import hash_password, verify_password
from src.utils.redis import get_redis_client
from src.utils.timezone import get_current_time


logger = logging.getLogger(__name__)


REFRESH_SESSION_KEY_PREFIX = "auth:refresh_session"
LOGIN_FAILURE_KEY_PREFIX = "auth:login_failures"


class AuthService:
    """Service class for authentication operations"""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.redis_client = get_redis_client()

    @staticmethod
    def _get_refresh_session_key(session_id: str) -> str:
        return f"{REFRESH_SESSION_KEY_PREFIX}:{session_id}"

    @staticmethod
    def _get_login_failure_key(username: str) -> str:
        # Usernames are matched case-sensitively at login, but the lockout key
        # is lower-cased so `Alice` and `alice` share one counter.
        return f"{LOGIN_FAILURE_KEY_PREFIX}:{username.strip().lower()}"

    async def _ensure_login_not_locked(self, username: str) -> None:
        """Raise when this username has too many recent failures.

        Redis is the store, so the counter is shared by every API worker. A
        Redis outage must not lock everybody out of the product: log it and
        let the request through, the rate limiter still applies.
        """
        try:
            raw = await self.redis_client.get(self._get_login_failure_key(username))
        except Exception as exc:  # pragma: no cover - infrastructure failure
            logger.warning("Login lockout check skipped, Redis unavailable: %s", exc)
            return

        failures = int(raw or 0)
        if failures >= settings.LOGIN_MAX_FAILED_ATTEMPTS:
            raise AccountLockedException(retry_after_minutes=settings.LOGIN_LOCKOUT_MINUTES)

    async def _record_login_failure(self, username: str) -> None:
        """Count one failed attempt and start/refresh the lockout window."""
        key = self._get_login_failure_key(username)
        try:
            failures = await self.redis_client.incr(key)
            if failures == 1:
                await self.redis_client.expire(key, settings.LOGIN_LOCKOUT_MINUTES * 60)
            elif failures >= settings.LOGIN_MAX_FAILED_ATTEMPTS:
                # Keep the window from expiring mid-lockout.
                await self.redis_client.expire(key, settings.LOGIN_LOCKOUT_MINUTES * 60)
        except Exception as exc:  # pragma: no cover - infrastructure failure
            logger.warning("Could not record login failure for %s: %s", username, exc)

    async def _clear_login_failures(self, username: str) -> None:
        """Reset the counter after a successful login."""
        try:
            await self.redis_client.delete(self._get_login_failure_key(username))
        except Exception as exc:  # pragma: no cover - infrastructure failure
            logger.warning("Could not clear login failures for %s: %s", username, exc)

    @staticmethod
    def _hash_token(token: str) -> str:
        return hashlib.sha256(token.encode("utf-8")).hexdigest()

    @staticmethod
    def _generate_session_id() -> str:
        return uuid4().hex

    @staticmethod
    def _build_refresh_token(session_id: str) -> str:
        return f"{session_id}.{secrets.token_urlsafe(48)}"

    @staticmethod
    def _extract_session_id_from_refresh_token(refresh_token: str) -> str:
        session_id, separator, _ = refresh_token.partition(".")
        if not session_id or not separator:
            raise InvalidTokenException("Invalid refresh token")
        return session_id

    @staticmethod
    def _get_refresh_expires_in_seconds() -> int:
        return settings.REFRESH_TOKEN_IDLE_TIMEOUT_MINUTES * 60

    @staticmethod
    def _serialize_device(device: SessionDeviceInfo | None) -> dict[str, Any] | None:
        return None if device is None else device.model_dump(mode="json", exclude_none=True)

    @staticmethod
    def _deserialize_device(raw: Any) -> SessionDeviceInfo | None:
        """Read back a stored device record, tolerating anything written by hand."""
        if not isinstance(raw, dict):
            return None
        try:
            return SessionDeviceInfo.model_validate(raw)
        except ValidationError:
            return None

    async def _store_refresh_session(
        self,
        auth_user: AuthUser,
        session_id: str,
        refresh_token: str,
        created_at: str | None = None,
        ip_address: str | None = None,
        user_agent: str | None = None,
        device: SessionDeviceInfo | None = None,
    ) -> None:
        now = get_current_time().isoformat()
        session_data = {
            "auth_user_id": auth_user.id,
            "username": auth_user.username,
            "refresh_token_hash": self._hash_token(refresh_token),
            "created_at": created_at or now,
            "last_activity_at": now,
            "ip_address": ip_address,
            "user_agent": user_agent,
            "device": self._serialize_device(device),
        }
        await self.redis_client.setex(
            self._get_refresh_session_key(session_id),
            self._get_refresh_expires_in_seconds(),
            json.dumps(session_data),
        )

    async def _get_refresh_session(self, session_id: str) -> dict[str, Any] | None:
        session_data = await self.redis_client.get(self._get_refresh_session_key(session_id))
        if not session_data:
            return None
        try:
            return json.loads(session_data)
        except json.JSONDecodeError as exc:
            logger.warning("Failed to decode refresh session for session_id=%s", session_id)
            await self.redis_client.delete(self._get_refresh_session_key(session_id))
            raise InvalidTokenException("Invalid refresh session") from exc

    async def _delete_refresh_session(self, session_id: str) -> None:
        await self.redis_client.delete(self._get_refresh_session_key(session_id))

    async def _write_refresh_session_data(
        self,
        session_id: str,
        session_data: dict[str, Any],
        expires_in_seconds: int,
    ) -> None:
        await self.redis_client.setex(
            self._get_refresh_session_key(session_id),
            expires_in_seconds,
            json.dumps(session_data),
        )

    @staticmethod
    def _parse_datetime(value: str) -> datetime:
        parsed = datetime.fromisoformat(value)
        if parsed.tzinfo is None:
            return parsed.replace(tzinfo=UTC)
        return parsed

    async def _create_token_response(
        self,
        auth_user: AuthUser,
        session_id: str,
        created_at: str | None = None,
        ip_address: str | None = None,
        user_agent: str | None = None,
        device: SessionDeviceInfo | None = None,
    ) -> TokenResponse:
        refresh_token = self._build_refresh_token(session_id)
        await self._store_refresh_session(
            auth_user,
            session_id,
            refresh_token,
            created_at=created_at,
            ip_address=ip_address,
            user_agent=user_agent,
            device=device,
        )
        access_token = create_access_token(
            subject=auth_user.id,
            expires_delta=timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
            extra_data={
                "username": auth_user.username,
                "sid": session_id,
                "typ": "access",
            },
        )
        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            token_type="bearer",
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            refresh_expires_in=self._get_refresh_expires_in_seconds(),
        )

    async def _get_auth_user_by_id(self, auth_user_id: int) -> AuthUser:
        stmt = select(AuthUser).where(AuthUser.id == auth_user_id)
        result = await self.db.execute(stmt)
        auth_user = result.scalar_one_or_none()
        if not auth_user:
            raise InvalidTokenException("Authenticated user not found")
        if not auth_user.is_active:
            raise UserInactiveException(username=auth_user.username)
        return auth_user

    async def get_user_by_id(self, auth_user_id: int) -> AuthUser:
        """Load an active user by id.

        Used by the SSE stream, where the caller proved its identity with a
        ticket instead of a token.
        """
        return await self._get_auth_user_by_id(auth_user_id)

    async def authenticate(
        self,
        login_data: LoginRequest,
        ip_address: str | None = None,
        user_agent: str | None = None,
        device: SessionDeviceInfo | None = None,
    ) -> TokenResponse:
        """Authenticate user with username and password

        Args:
            login_data: Login credentials

        Returns:
            TokenResponse with JWT token

        Raises:
            InvalidCredentialsException: If credentials are invalid
            UserInactiveException: If user account is inactive
            AccountLockedException: If too many recent attempts failed
        """
        # Refuse early when this username is inside its lockout window
        await self._ensure_login_not_locked(login_data.username)

        # Find auth user by username
        stmt = select(AuthUser).where(AuthUser.username == login_data.username)
        result = await self.db.execute(stmt)
        auth_user = result.scalar_one_or_none()

        if not auth_user:
            # Count unknown usernames too, so enumeration gains nothing and
            # guessing against a real name is not cheaper than a fake one.
            await self._record_login_failure(login_data.username)
            raise InvalidCredentialsException()

        # Verify password
        if not verify_password(login_data.password, auth_user.password_hash):
            await self._record_login_failure(login_data.username)
            raise InvalidCredentialsException()

        # Check if user is active
        if not auth_user.is_active:
            raise UserInactiveException(username=login_data.username)

        # Successful login clears the failure counter for this username
        await self._clear_login_failures(login_data.username)

        # Auto-associate with Bitbucket user if not already linked
        if not auth_user.user_id:
            linked = await self._auto_link_git_user(auth_user)
            # Only upgrade role if successfully linked to a Bitbucket user
            if linked:
                await self._upgrade_linked_user_role(auth_user.id)

        # Update last login time
        auth_user.last_login_at = get_current_time()
        await self.db.commit()

        return await self._create_token_response(
            auth_user,
            self._generate_session_id(),
            ip_address=ip_address,
            user_agent=user_agent,
            device=device,
        )

    async def admin_reset_password(
        self,
        auth_user_id: int,
        new_password: str,
        force_change: bool = True,
    ) -> bool:
        """Admin reset password for a user

        Args:
            auth_user_id: The user ID to reset password for
            new_password: New initial password
            force_change: Force user to change password on next login

        Returns:
            True if password reset successfully

        Raises:
            NotFoundException: If user not found
        """
        # Get auth user
        auth_user = await self._get_auth_user_by_id(auth_user_id)
        if not auth_user:
            raise NotFoundException(resource="AuthUser", identifier=str(auth_user_id))

        # Hash and set new password
        auth_user.password_hash = hash_password(new_password)
        auth_user.must_change_password = force_change
        await self.db.commit()

        logger.info(
            f"Admin reset password for user {auth_user.username} (force_change={force_change})"
        )
        return True

    async def _get_system_setting(self, setting_key: str, default_value: str = "true") -> str:
        """Get system setting value with Redis cache and database fallback

        This implements the same hybrid approach as RBACService to avoid circular dependencies.

        Args:
            setting_key: The setting identifier (e.g., 'registration_enabled')
            default_value: Default value if setting doesn't exist

        Returns:
            The setting value as string
        """
        from src.models.system_setting import SystemSetting

        cache_key = f"system:settings:{setting_key}"

        try:
            # Step 1: Try Redis cache first
            cached_value = await self.redis_client.get(cache_key)
            if cached_value is not None:
                logger.debug(f"[AuthService] Cache hit for setting '{setting_key}': {cached_value}")
                return cached_value

            # Step 2: Cache miss - read from database
            logger.debug(
                f"[AuthService] Cache miss for setting '{setting_key}', reading from database"
            )
            stmt = select(SystemSetting).where(
                SystemSetting.setting_key == setting_key,
                SystemSetting.is_active == True,
            )
            result = await self.db.execute(stmt)
            setting = result.scalar_one_or_none()

            if setting:
                # Found in database - cache it
                value = setting.setting_value
                await self.redis_client.setex(cache_key, 86400 * 365, value)  # Cache for 1 year
                logger.info(f"[AuthService] Loaded setting '{setting_key}' from database: {value}")
                return value

            # Step 3: Setting doesn't exist - create with default value
            logger.info(
                f"[AuthService] Setting '{setting_key}' not found, creating with default: {default_value}"
            )
            new_setting = SystemSetting(
                setting_key=setting_key,
                setting_value=default_value,
                description=f"Auto-created system setting: {setting_key}",
                is_active=True,
            )
            self.db.add(new_setting)
            await self.db.commit()
            await self.db.refresh(new_setting)

            # Cache the default value
            await self.redis_client.setex(cache_key, 86400 * 365, default_value)
            logger.info(
                f"[AuthService] Created and cached default setting '{setting_key}': {default_value}"
            )
            return default_value

        except Exception as e:
            logger.error(f"[AuthService] Failed to get setting '{setting_key}': {e}")
            raise

    async def register(
        self,
        register_data: RegisterRequest,
        ip_address: str | None = None,
        user_agent: str | None = None,
        device: SessionDeviceInfo | None = None,
    ) -> TokenResponse:
        """Register a new user

        Args:
            register_data: Registration data

        Returns:
            TokenResponse with JWT token

        Raises:
            AppException: If username already exists or registration is disabled
        """
        # Check if registration is enabled using hybrid DB+Redis approach
        try:
            reg_enabled_value = await self._get_system_setting("registration_enabled", "true")
            if reg_enabled_value.lower() == "false":
                logger.warning(
                    f"Registration attempt while disabled - IP: {ip_address}, Username: {register_data.username}"
                )
                raise AppException(
                    code=ErrorCode.VALIDATION_ERROR,
                    message="User registration is currently disabled",
                    status_code=403,
                )
        except AppException:
            raise
        except Exception as e:
            logger.error(
                f"Failed to check registration setting: {e}. Defaulting to DISABLED for security."
            )
            raise AppException(
                code=ErrorCode.SERVICE_UNAVAILABLE,
                message="Registration service temporarily unavailable",
                status_code=503,
            ) from e

        # Check if username already exists
        stmt = select(AuthUser).where(AuthUser.username == register_data.username)
        result = await self.db.execute(stmt)
        existing_user = result.scalar_one_or_none()

        if existing_user:
            raise AppException(
                code=ErrorCode.RESOURCE_ALREADY_EXISTS,
                message=f"Username '{register_data.username}' already exists",
                status_code=400,
            )

        existing_user_count = int(
            (await self.db.execute(select(func.count()).select_from(AuthUser))).scalar_one()
        )

        # Try to find matching Bitbucket user
        git_user = None
        if register_data.username:
            stmt = select(User).where(User.username == register_data.username)
            result = await self.db.execute(stmt)
            git_user = result.scalar_one_or_none()

        # If git user exists, mark them as reviewer
        if git_user and not git_user.is_reviewer:
            git_user.is_reviewer = True
            logger.info(
                f"Marked existing git user '{git_user.username}' as reviewer during registration"
            )
            # Flush the git user update to ensure it's persisted before creating auth_user
            await self.db.flush()

        # Create new auth user
        hashed_password = hash_password(register_data.password)
        new_auth_user = AuthUser(
            username=register_data.username,
            email=register_data.email,
            password_hash=hashed_password,
            user_id=git_user.id if git_user else None,
            is_active=True,
        )

        self.db.add(new_auth_user)
        await self.db.commit()
        await self.db.refresh(new_auth_user)

        # Auto-assign role based on Bitbucket user association
        has_git_user = git_user is not None
        if existing_user_count == 0:
            await self._assign_role(new_auth_user.id, "system_admin")
            logger.info(f"First registered user {new_auth_user.username} became system_admin")
        else:
            await self._assign_default_role(new_auth_user.id, has_git_user)

        return await self._create_token_response(
            new_auth_user,
            self._generate_session_id(),
            ip_address=ip_address,
            user_agent=user_agent,
            device=device,
        )

    async def refresh_tokens(
        self,
        refresh_token: str,
        ip_address: str | None = None,
        user_agent: str | None = None,
        device: SessionDeviceInfo | None = None,
    ) -> TokenResponse:
        """Refresh access and refresh tokens using a valid refresh session.

        The idle timeout is NOT extended by token refresh. The remaining
        Redis TTL is preserved so the session expires after the configured
        idle period regardless of how many times the access token is rotated.
        """
        session_id = self._extract_session_id_from_refresh_token(refresh_token)
        session_key = self._get_refresh_session_key(session_id)

        # Capture remaining TTL BEFORE any writes — this is the idle deadline
        remaining_ttl = await self.redis_client.ttl(session_key)

        session_data = await self._get_refresh_session(session_id)
        if not session_data:
            raise TokenExpiredException("Session expired due to inactivity")

        expected_hash = session_data.get("refresh_token_hash")
        if not expected_hash or not hmac.compare_digest(
            expected_hash, self._hash_token(refresh_token)
        ):
            await self._delete_refresh_session(session_id)
            raise InvalidTokenException("Invalid refresh token")

        auth_user = await self._get_auth_user_by_id(int(session_data["auth_user_id"]))
        response = await self._create_token_response(
            auth_user,
            session_id,
            created_at=session_data.get("created_at"),
            ip_address=session_data.get("ip_address") or ip_address,
            user_agent=session_data.get("user_agent") or user_agent,
            # Storing the session rebuilds it, so the device record has to be
            # carried across explicitly or the first token refresh would drop it.
            device=self._deserialize_device(session_data.get("device")) or device,
        )

        # Restore the original remaining TTL — refresh must NOT extend idle timeout.
        # _create_token_response resets it to the full timeout; correct that here.
        if remaining_ttl > 0:
            await self.redis_client.expire(session_key, remaining_ttl)

        return response

    async def logout(self, token: str | None = None, refresh_token: str | None = None) -> None:
        """Invalidate the refresh session for the current login session."""
        session_id: str | None = None

        if refresh_token:
            try:
                session_id = self._extract_session_id_from_refresh_token(refresh_token)
            except InvalidTokenException:
                session_id = None

        if not session_id and token:
            try:
                payload = decode_access_token(token)
                session_id = payload.get("sid")
            except InvalidTokenError:
                session_id = None

        if session_id:
            await self._delete_refresh_session(session_id)

    async def get_session_id_from_token(self, token: str) -> str:
        """Extract the session id from an access token."""
        try:
            payload = decode_access_token(token)
            if payload.get("typ") != "access":
                raise InvalidTokenException("Invalid token type")
            session_id = payload.get("sid")
            if not session_id:
                raise InvalidTokenException("Session missing from token")
            return session_id
        except ExpiredSignatureError as exc:
            raise TokenExpiredException() from exc
        except InvalidTokenError as exc:
            raise InvalidTokenException() from exc

    async def sync_session_client_context(
        self,
        token: str,
        ip_address: str | None = None,
        user_agent: str | None = None,
        device: SessionDeviceInfo | None = None,
    ) -> None:
        """Backfill client metadata for the active session without extending TTL."""
        session_id = await self.get_session_id_from_token(token)
        session_data = await self._get_refresh_session(session_id)
        if not session_data:
            return

        expires_in_seconds = await self.redis_client.ttl(self._get_refresh_session_key(session_id))
        if expires_in_seconds <= 0:
            return

        updated = False
        if ip_address and session_data.get("ip_address") != ip_address:
            session_data["ip_address"] = ip_address
            updated = True
        if user_agent and session_data.get("user_agent") != user_agent:
            session_data["user_agent"] = user_agent
            updated = True
        if device is not None:
            incoming = self._serialize_device(device)
            stored = session_data.get("device")
            # Client hints are the accurate source, so an approximate record must
            # never replace one; the upgrade in the other direction is welcome,
            # as is refreshing a record that is already precise.
            stored_is_precise = isinstance(stored, dict) and stored.get("source") == "client-hints"
            if stored != incoming and (device.source == "client-hints" or not stored_is_precise):
                session_data["device"] = incoming
                updated = True

        if updated:
            await self._write_refresh_session_data(session_id, session_data, expires_in_seconds)

    async def touch_session(self, token: str) -> None:
        """Extend the idle deadline for an active JWT session.

        Called by the frontend activity heartbeat when real user input is
        detected. Resets the Redis TTL to the full idle timeout so active
        users are never force-logged-out, while sessions with no user
        activity still expire after ``REFRESH_TOKEN_IDLE_TIMEOUT_MINUTES``.

        This is the ONLY path that extends the idle deadline — token refresh
        and ordinary API traffic intentionally do NOT touch the TTL, so
        background polling (e.g. notification stats, SSE-triggered reloads)
        cannot keep an idle session alive.

        Args:
            token: JWT access token of the active session.

        Raises:
            TokenExpiredException: If the refresh session no longer exists
                (the user was idle past the configured timeout).
            InvalidTokenException: If the token is not a valid access token.
        """
        session_id = await self.get_session_id_from_token(token)
        session_data = await self._get_refresh_session(session_id)
        if not session_data:
            raise TokenExpiredException("Session expired due to inactivity")

        session_data["last_activity_at"] = get_current_time().isoformat()
        await self._write_refresh_session_data(
            session_id,
            session_data,
            self._get_refresh_expires_in_seconds(),
        )

    async def list_sessions(
        self,
        auth_user_id: int | None = None,
        username: str | None = None,
        current_session_id: str | None = None,
    ) -> list[AuthSessionResponse]:
        """List active refresh sessions, optionally filtered by auth user or username."""
        session_keys = await self.redis_client.keys(f"{REFRESH_SESSION_KEY_PREFIX}:*")
        sessions: list[AuthSessionResponse] = []

        for session_key in session_keys:
            session_id = session_key.removeprefix(f"{REFRESH_SESSION_KEY_PREFIX}:")
            session_data = await self._get_refresh_session(session_id)
            if not session_data:
                continue

            session_auth_user_id = int(session_data["auth_user_id"])
            session_username = session_data.get("username", "")

            # Apply filters
            if auth_user_id is not None and session_auth_user_id != auth_user_id:
                continue

            if username is not None and username.lower() not in session_username.lower():
                continue

            expires_in_seconds = await self.redis_client.ttl(session_key)
            if expires_in_seconds < 0:
                continue

            sessions.append(
                AuthSessionResponse(
                    session_id=session_id,
                    auth_user_id=session_auth_user_id,
                    username=session_username,
                    ip_address=session_data.get("ip_address"),
                    user_agent=session_data.get("user_agent"),
                    device=self._deserialize_device(session_data.get("device")),
                    created_at=self._parse_datetime(session_data["created_at"]),
                    last_activity_at=self._parse_datetime(session_data["last_activity_at"]),
                    expires_in_seconds=expires_in_seconds,
                    is_current=session_id == current_session_id,
                )
            )

        sessions.sort(key=lambda session: session.last_activity_at, reverse=True)
        return sessions

    async def revoke_session(self, session_id: str) -> None:
        """Revoke a refresh session by session id."""
        deleted_count = await self.redis_client.delete(self._get_refresh_session_key(session_id))
        if deleted_count == 0:
            raise NotFoundException(message=f"Session {session_id} not found")

    async def revoke_user_session(self, auth_user_id: int, session_id: str) -> None:
        """Revoke a session only if it belongs to the specified user."""
        session_data = await self._get_refresh_session(session_id)
        if not session_data:
            raise NotFoundException(message=f"Session {session_id} not found")
        if int(session_data["auth_user_id"] or 0) != auth_user_id:
            raise InvalidTokenException("Session does not belong to the current user")
        await self._delete_refresh_session(session_id)

    async def get_current_user(self, token: str) -> AuthUser:
        """Get current authenticated user from JWT token

        Args:
            token: JWT access token

        Returns:
            AuthUser object

        Raises:
            InvalidCredentialsException: If token is invalid
        """
        try:
            payload = decode_access_token(token)
            if payload.get("typ") != "access":
                raise InvalidTokenException("Invalid token type")
            user_id: str = payload.get("sub")
            session_id: str | None = payload.get("sid")
            if user_id is None:
                raise InvalidTokenException()
            if not session_id:
                raise InvalidTokenException("Session missing from token")
        except ExpiredSignatureError as e:
            raise TokenExpiredException() from e
        except InvalidTokenError as e:
            raise InvalidTokenException() from e

        session_data = await self._get_refresh_session(session_id)
        if not session_data:
            raise TokenExpiredException("Session expired due to inactivity")

        return await self._get_auth_user_by_id(int(user_id))

    async def get_user_info(self, auth_user: AuthUser) -> UserinfoResponse:
        """Get user information for response

        Args:
            auth_user: Authenticated user

        Returns:
            UserinfoResponse with user details including roles
        """
        # Get user roles
        from src.services.rbac_service import RBACService

        rbac_service = RBACService(self.db)
        role_assignments = await rbac_service.get_user_roles(auth_user.id)

        # Extract unique role names
        roles = list({assignment["role_name"] for assignment in role_assignments})

        git_username = None
        if auth_user.user_id:
            stmt = select(User).where(User.id == auth_user.user_id)
            result = await self.db.execute(stmt)
            git_user = result.scalar_one_or_none()
            if git_user:
                git_username = git_user.username

        return UserinfoResponse(
            id=auth_user.id,
            username=auth_user.username,
            email=auth_user.email,
            is_active=auth_user.is_active,
            git_user_id=auth_user.user_id,
            git_username=git_username,
            avatar_url=auth_user.avatar_url,
            last_login_at=auth_user.last_login_at,
            created_at=auth_user.created_at,
            must_change_password=auth_user.must_change_password,
            roles=roles,
        )

    async def change_password(
        self,
        auth_user: AuthUser,
        old_password: str,
        new_password: str,
    ) -> bool:
        """Change user password

        Args:
            auth_user: Authenticated user
            old_password: Current password (ignored if must_change_password is True)
            new_password: New password

        Returns:
            True if password changed successfully

        Raises:
            InvalidCredentialsException: If old password is incorrect (unless must_change_password is True)
        """
        # Skip old password verification if user must change password (admin reset scenario)
        if not auth_user.must_change_password:
            # Verify old password for normal password change
            if not verify_password(old_password, auth_user.password_hash):
                raise InvalidCredentialsException()

        # Hash and update new password
        auth_user.password_hash = hash_password(new_password)
        # Clear the must_change_password flag after successful password change
        auth_user.must_change_password = False
        await self.db.commit()

        logger.info(f"User {auth_user.username} changed password successfully")
        return True

    async def _auto_link_git_user(self, auth_user: AuthUser) -> bool:
        """Auto-link auth user with Bitbucket user by username

        Args:
            auth_user: Auth user to link

        Returns:
            True if successfully linked, False otherwise
        """
        stmt = select(User).where(User.username == auth_user.username)
        result = await self.db.execute(stmt)
        git_user = result.scalar_one_or_none()

        if git_user:
            auth_user.user_id = git_user.id
            await self.db.commit()
            logger.info(f"Auto-linked auth_user {auth_user.id} with Bitbucket user {git_user.id}")
            return True

        logger.debug(f"No Bitbucket user found for username: {auth_user.username}")
        return False

    async def admin_create_user(self, register_data: RegisterRequest) -> AuthUser:
        """Create a new auth user as admin (bypasses registration_enabled check)

        Unlike register(), this does NOT generate tokens or check registration_enabled.
        Used by system admins to create users from the admin UI.

        Args:
            register_data: Registration data with username, email, password

        Returns:
            AuthUser: The newly created auth user

        Raises:
            AppException: If username already exists
        """
        # Check if username already exists
        stmt = select(AuthUser).where(AuthUser.username == register_data.username)
        result = await self.db.execute(stmt)
        existing_user = result.scalar_one_or_none()

        if existing_user:
            raise AppException(
                code=ErrorCode.RESOURCE_ALREADY_EXISTS,
                message=f"Username '{register_data.username}' already exists",
                status_code=400,
            )

        # Create new auth user
        hashed = hash_password(register_data.password)
        new_auth_user = AuthUser(
            username=register_data.username,
            email=register_data.email,
            password_hash=hashed,
            is_active=True,
            must_change_password=True,
        )

        self.db.add(new_auth_user)
        await self.db.commit()
        await self.db.refresh(new_auth_user)

        # Assign default role
        await self._assign_default_role(new_auth_user.id, has_git_user=False)

        return new_auth_user

    async def _assign_default_role(self, auth_user_id: int, has_git_user: bool) -> None:
        """Assign default role to newly registered user

        Args:
            auth_user_id: The newly created auth user ID
            has_git_user: Whether a matching Bitbucket user was found
        """
        role_name = "reviewer" if has_git_user else "viewer"
        assigned = await self._assign_role(auth_user_id, role_name)
        if assigned:
            logger.info(
                f"Auto-assigned {role_name} role to user {auth_user_id} "
                f"(has_git_user={has_git_user})"
            )

    async def _assign_role(self, auth_user_id: int, role_name: str) -> bool:
        """Assign a predefined global role to a user.

        Args:
            auth_user_id: The auth user ID to assign the role to
            role_name: Name of the role to assign

        Returns:
            True when the role was assigned, False when the role is missing
        """
        from src.models.role import Role
        from src.services.rbac_service import RBACService

        rbac_service = RBACService(self.db)

        stmt = select(Role).where(Role.name == role_name)
        result = await self.db.execute(stmt)
        role = result.scalar_one_or_none()

        if not role:
            logger.warning(f"{role_name} role not found, skipping auto-assignment")
            return False

        try:
            await rbac_service.assign_role(
                auth_user_id=auth_user_id,
                role_id=role.id,
                resource_type="global",
                resource_id=None,
                granted_by=None,
            )
            return True
        except Exception as e:
            logger.error(f"Failed to assign {role_name} role to user {auth_user_id}: {e}")
            return False

    async def _upgrade_linked_user_role(self, auth_user_id: int) -> None:
        """Upgrade user role from viewer to reviewer after Bitbucket user association

        This is called when an auth_user gets linked to a Bitbucket user during login.
        Only upgrades if the user currently has 'viewer' role and doesn't have 'reviewer'.

        Args:
            auth_user_id: The auth user ID to upgrade
        """
        from sqlalchemy import and_

        from src.models.rbac import UserRoleAssignment
        from src.models.role import Role
        from src.services.rbac_service import RBACService

        rbac_service = RBACService(self.db)

        # Get viewer and reviewer roles
        stmt = select(Role).where(Role.name.in_(["viewer", "reviewer"]))
        result = await self.db.execute(stmt)
        roles = {r.name: r for r in result.scalars().all()}

        viewer_role = roles.get("viewer")
        reviewer_role = roles.get("reviewer")

        if not viewer_role or not reviewer_role:
            logger.warning("Viewer or reviewer role not found, skipping upgrade")
            return

        # Check if user has viewer role
        stmt = select(UserRoleAssignment).where(
            and_(
                UserRoleAssignment.auth_user_id == auth_user_id,
                UserRoleAssignment.role_id == viewer_role.id,
                UserRoleAssignment.resource_type == "global",
            )
        )
        result = await self.db.execute(stmt)
        viewer_assignment = result.scalar_one_or_none()

        if not viewer_assignment:
            logger.debug(f"User {auth_user_id} doesn't have viewer role, no upgrade needed")
            return

        # Check if already has reviewer role (avoid duplicate)
        stmt = select(UserRoleAssignment).where(
            and_(
                UserRoleAssignment.auth_user_id == auth_user_id,
                UserRoleAssignment.role_id == reviewer_role.id,
                UserRoleAssignment.resource_type == "global",
            )
        )
        result = await self.db.execute(stmt)
        reviewer_assignment = result.scalar_one_or_none()

        if reviewer_assignment:
            logger.info(f"User {auth_user_id} already has reviewer role")
            # Remove viewer role since they have reviewer
            await self.db.delete(viewer_assignment)
            await self.db.commit()
            logger.info(f"Removed redundant viewer role from user {auth_user_id}")
            return

        try:
            # Remove viewer role
            await self.db.delete(viewer_assignment)

            # Assign reviewer role
            await rbac_service.assign_role(
                auth_user_id=auth_user_id,
                role_id=reviewer_role.id,
                resource_type="global",
                resource_id=None,
                granted_by=None,  # System assigned
            )
            await self.db.commit()

            logger.info(f"Upgraded user {auth_user_id} from viewer to reviewer role")

            # Log audit trail for role upgrade during login
            await self._log_login_role_upgrade_audit(auth_user_id)
        except Exception as e:
            await self.db.rollback()
            logger.error(f"Failed to upgrade role for user {auth_user_id}: {e}")

    async def _log_login_role_upgrade_audit(self, auth_user_id: int) -> None:
        """Log audit trail for role upgrade during login

        Args:
            auth_user_id: The auth user ID that was upgraded
        """
        try:
            from src.services.audit_service import AuditService

            audit_service = AuditService(self.db)
            await audit_service.log_action(
                auth_user_id=None,  # System action
                action="auto_upgrade_role_on_login",
                resource_type="users",
                resource_id=str(auth_user_id),
                old_values={"role": "viewer"},
                new_values={"role": "reviewer", "reason": "git_user_linked_on_login"},
            )
        except Exception as e:
            logger.warning(f"Failed to log login role upgrade audit: {e}")
