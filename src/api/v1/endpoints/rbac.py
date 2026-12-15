"""RBAC management API endpoints"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import settings
from src.core.database import get_db_session
from src.core.permissions import get_current_user_with_token
from src.models.auth_user import AuthUser
from src.models.role import Role
from src.models.system_setting import SystemSetting
from src.schemas.notification import (
    NOTIFICATION_PREFERENCE_SETTING_KEY,
    NOTIFICATION_PREFERENCE_TYPES,
    AdminNotificationPreferencesUpdate,
    default_notification_preferences,
    parse_notification_preferences,
)
from src.schemas.rbac import (
    RoleAssignmentRequest,
    RoleAssignmentResponse,
    RoleCreate,
    RoleResponse,
    RoleUpdate,
)
from src.services.confluence.client import has_credentials as has_confluence_credentials
from src.services.confluence.targets import (
    SETTING_DESCRIPTION as CONFLUENCE_SETTING_DESCRIPTION,
)
from src.services.confluence.targets import (
    SETTING_KEY as CONFLUENCE_SETTING_KEY,
)
from src.services.confluence.targets import (
    describe as describe_confluence_targets,
)
from src.services.confluence.targets import (
    instance_defaults as confluence_instance_defaults,
)
from src.services.confluence.targets import (
    normalize_targets as normalize_confluence_targets,
)
from src.services.confluence.targets import (
    parse_stored_targets as parse_confluence_targets,
)
from src.services.email import delivery as email_delivery
from src.services.email import payload as email_payload
from src.services.llm_service import (
    LLM_FEATURES,
    LlmFeature,
    env_llm_config,
    read_llm_setting_values,
    resolve_base_llm_config,
    resolve_llm_config,
)
from src.services.project_registry_service import ProjectRegistryService
from src.services.rbac_service import RBACService


logger = logging.getLogger(__name__)

router = APIRouter(prefix="/rbac")


def get_rbac_service(db: Annotated[AsyncSession, Depends(get_db_session)]) -> RBACService:
    """Dependency to get RBAC service instance"""
    return RBACService(db)


# Role Management Endpoints
@router.get(
    "/roles",
    response_model=list[RoleResponse],
    summary="Get all roles",
    description="List all available roles in the system",
)
async def list_roles(
    current_user: Annotated[AuthUser, Depends(get_current_user_with_token)],
    rbac_service: Annotated[RBACService, Depends(get_rbac_service)],
) -> list[RoleResponse]:
    """List all roles (requires manage roles or manage settings permission)"""
    # Check if user has permission to manage roles OR settings
    has_permission = await rbac_service.check_permission(current_user.id, "manage", "roles")
    if not has_permission:
        has_permission = await rbac_service.check_permission(current_user.id, "manage", "settings")

    if not has_permission:
        from src.core.exceptions import ForbiddenException

        raise ForbiddenException(message="You do not have permission to view roles")

    roles = await rbac_service.get_all_roles()
    return [
        RoleResponse(
            id=role.id,
            name=role.name,
            description=role.description,
            permissions=role.permissions,
            created_at=role.created_at.isoformat(),
        )
        for role in roles
    ]


@router.get(
    "/roles/{role_id}",
    response_model=RoleResponse,
    summary="Get role by ID",
    description="Get details of a specific role",
)
async def get_role(
    role_id: int,
    current_user: Annotated[AuthUser, Depends(get_current_user_with_token)],
    rbac_service: Annotated[RBACService, Depends(get_rbac_service)],
) -> RoleResponse:
    """Get role details (requires manage roles or manage settings permission)"""
    # Check if user has permission to manage roles OR settings
    has_permission = await rbac_service.check_permission(current_user.id, "manage", "roles")
    if not has_permission:
        has_permission = await rbac_service.check_permission(current_user.id, "manage", "settings")

    if not has_permission:
        from src.core.exceptions import ForbiddenException

        raise ForbiddenException(message="You do not have permission to view role details")

    role = await rbac_service.get_role_by_id(role_id)
    if not role:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Role not found")

    return RoleResponse(
        id=role.id,
        name=role.name,
        description=role.description,
        permissions=role.permissions,
        created_at=role.created_at.isoformat(),
    )


@router.post(
    "/roles",
    response_model=RoleResponse,
    summary="Create new role",
    description="Create a new role with custom permissions",
    status_code=status.HTTP_201_CREATED,
)
async def create_role(
    role_data: RoleCreate,
    current_user: Annotated[AuthUser, Depends(get_current_user_with_token)],
    rbac_service: Annotated[RBACService, Depends(get_rbac_service)],
) -> RoleResponse:
    """Create new role (requires system admin)"""
    await rbac_service.require_permission(current_user.id, "manage", "settings")

    # Check if role name already exists
    stmt = select(Role).where(Role.name == role_data.name)
    result = await rbac_service.db.execute(stmt)
    if result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Role '{role_data.name}' already exists",
        )

    # Create new role
    new_role = Role(
        name=role_data.name,
        description=role_data.description,
        permissions=role_data.permissions,
    )

    rbac_service.db.add(new_role)
    await rbac_service.db.commit()
    await rbac_service.db.refresh(new_role)

    return RoleResponse(
        id=new_role.id,
        name=new_role.name,
        description=new_role.description,
        permissions=new_role.permissions,
        created_at=new_role.created_at.isoformat(),
    )


@router.put(
    "/roles/{role_id}",
    response_model=RoleResponse,
    summary="Update role",
    description="Update role permissions and description",
)
async def update_role(
    role_id: int,
    role_data: RoleUpdate,
    current_user: Annotated[AuthUser, Depends(get_current_user_with_token)],
    rbac_service: Annotated[RBACService, Depends(get_rbac_service)],
) -> RoleResponse:
    """Update role (requires system admin)"""
    await rbac_service.require_permission(current_user.id, "manage", "settings")

    role = await rbac_service.get_role_by_id(role_id)
    if not role:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Role not found")

    # Update fields
    if role_data.description is not None:
        role.description = role_data.description
    if role_data.permissions is not None:
        role.permissions = role_data.permissions

    await rbac_service.db.commit()
    await rbac_service.db.refresh(role)

    return RoleResponse(
        id=role.id,
        name=role.name,
        description=role.description,
        permissions=role.permissions,
        created_at=role.created_at.isoformat(),
    )


# Role Assignment Endpoints
@router.get(
    "/users/{auth_user_id}/roles",
    response_model=list[RoleAssignmentResponse],
    summary="Get user roles",
    description="Get all roles assigned to a specific user",
)
async def get_user_roles(
    auth_user_id: int,
    current_user: Annotated[AuthUser, Depends(get_current_user_with_token)],
    rbac_service: Annotated[RBACService, Depends(get_rbac_service)],
) -> list[RoleAssignmentResponse]:
    """Get user's role assignments"""
    # Users can view their own roles, admins can view any user's roles
    if current_user.id != auth_user_id:
        await rbac_service.require_permission(current_user.id, "read", "users")

    assignments = await rbac_service.get_user_roles(auth_user_id)
    return [
        RoleAssignmentResponse(
            id=a["id"],
            auth_user_id=a["auth_user_id"],
            role_id=a["role_id"],
            role_name=a.get("role_name"),
            resource_type=a["resource_type"],
            resource_id=a["resource_id"],
            granted_by=a["granted_by"],
            expires_at=a["expires_at"],
            created_at=a["created_at"],
        )
        for a in assignments
    ]


@router.post(
    "/users/{auth_user_id}/roles",
    response_model=RoleAssignmentResponse,
    summary="Assign role to user",
    description="Assign a global role to a user",
    status_code=status.HTTP_201_CREATED,
)
async def assign_role_to_user(
    auth_user_id: int,
    assignment_data: RoleAssignmentRequest,
    current_user: Annotated[AuthUser, Depends(get_current_user_with_token)],
    rbac_service: Annotated[RBACService, Depends(get_rbac_service)],
) -> RoleAssignmentResponse:
    """Assign role to user (requires system admin or user management permission)"""
    await rbac_service.require_permission(current_user.id, "manage", "users")

    try:
        assignment = await rbac_service.assign_role(
            auth_user_id=auth_user_id,
            role_id=assignment_data.role_id,
            resource_type="global",
            resource_id=None,
            granted_by=current_user.id,
            expires_at=assignment_data.expires_at,
        )

        return RoleAssignmentResponse(
            id=assignment.id,
            auth_user_id=assignment.auth_user_id,
            role_id=assignment.role_id,
            resource_type=assignment.resource_type,
            resource_id=assignment.resource_id,
            granted_by=assignment.granted_by,
            expires_at=(assignment.expires_at.isoformat() if assignment.expires_at else None),
            created_at=assignment.created_at.isoformat(),
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        ) from e


@router.delete(
    "/users/{auth_user_id}/roles/{role_id}",
    summary="Revoke role from user",
    description="Remove a role assignment from a user",
)
async def revoke_role_from_user(
    auth_user_id: int,
    role_id: int,
    resource_type: str,
    current_user: Annotated[AuthUser, Depends(get_current_user_with_token)],
    rbac_service: Annotated[RBACService, Depends(get_rbac_service)],
    resource_id: str | None = Query(default=None),
) -> dict[str, str]:
    """Revoke role from user (requires system admin or user management permission)"""
    await rbac_service.require_permission(current_user.id, "manage", "users")

    # Normalize resource_id: treat empty string as None
    normalized_resource_id = resource_id if resource_id else None

    success = await rbac_service.revoke_role(
        auth_user_id=auth_user_id,
        role_id=role_id,
        resource_type=resource_type,
        resource_id=normalized_resource_id,
    )

    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Role assignment not found",
        )

    return {"message": "Role revoked successfully"}


# ============================================================================
# System Settings Endpoints
# ============================================================================


@router.get(
    "/settings/registration-enabled",
    response_model=dict,
    summary="Check if user registration is enabled",
    description="Returns whether new user registration is currently allowed (public endpoint)",
)
async def get_registration_enabled(
    rbac_service: Annotated[RBACService, Depends(get_rbac_service)],
) -> dict:
    """Check if registration is enabled (public endpoint, no auth required)"""
    try:
        value = await rbac_service.get_setting("registration_enabled", default_value="true")
        is_enabled = value.lower() == "true"
        return {"registration_enabled": is_enabled}
    except Exception as e:
        logger.error(f"Failed to get registration setting: {e}")
        # Default to enabled on error for availability
        return {"registration_enabled": True}


@router.put(
    "/settings/registration-enabled",
    response_model=dict,
    summary="Update registration enabled setting",
    description="Enable or disable new user registration (requires system admin)",
)
async def update_registration_enabled(
    setting_data: dict,
    current_user: Annotated[AuthUser, Depends(get_current_user_with_token)],
    rbac_service: Annotated[RBACService, Depends(get_rbac_service)],
) -> dict:
    """Update registration enabled setting (requires manage settings permission)"""
    # Check if user has permission to manage settings
    await rbac_service.require_permission(current_user.id, "manage", "settings")

    enabled = setting_data.get("registration_enabled", True)
    value_str = str(enabled).lower()

    try:
        await rbac_service.update_setting(
            setting_key="registration_enabled",
            setting_value=value_str,
            updated_by=current_user.id,
            description="Controls whether new user registration is allowed",
        )
        return {
            "message": "Registration setting updated successfully",
            "registration_enabled": enabled,
        }
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        ) from e
    except Exception as e:
        logger.error(f"Failed to update registration setting: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update registration setting: {str(e)}",
        ) from e


# ============================================================================
# JIRA Settings Endpoints
# ============================================================================


@router.get(
    "/settings/jira",
    response_model=dict,
    summary="Get JIRA ticket link settings",
    description=(
        "Base URL and project keys used to turn the JIRA ticket keys of commit "
        "messages and release notes into links. Empty when JIRA is not configured."
    ),
)
async def get_jira_settings(
    _current_user: Annotated[AuthUser, Depends(get_current_user_with_token)],
) -> dict:
    """JIRA link configuration (JIRA_BASE_URL / JIRA_PROJECT_KEYS of the backend)."""
    base_url = (settings.JIRA_BASE_URL or "").rstrip("/")
    project_keys = [
        key.strip().upper() for key in (settings.JIRA_PROJECT_KEYS or "").split(",") if key.strip()
    ]
    return {"base_url": base_url, "project_keys": project_keys}


# ============================================================================
# Banner Settings Endpoints
# ============================================================================


# ----------------------------------------------------------------------------
# Reviews page banners
#
# The banners are one JSON array under a single setting, because they are a
# collection: several can be scheduled at once and several can be within their
# window together. They used to be four scalar settings describing exactly one
# banner (enabled / content / start_date / end_date); those keys are still read
# when the array has never been written, so an installation that has not been
# re-saved keeps showing the banner it already had.
# ----------------------------------------------------------------------------

BANNER_SETTING_KEY = "banner_items"
LEGACY_BANNER_KEYS = (
    "banner_enabled",
    "banner_content",
    "banner_start_date",
    "banner_end_date",
)
BANNER_LEVELS = ("info", "warning", "success")
MAX_BANNERS = 20
MAX_BANNER_CONTENT_LENGTH = 500
MAX_BANNER_LINK_LENGTH = 500

FESTIVAL_SETTING_KEY = "festival_animation"
FESTIVAL_EFFECTS = ("christmas", "spring_festival", "mid_autumn", "new_year", "custom")
FESTIVAL_DURATION_RANGE = (5, 120)
FESTIVAL_SPEED_RANGE = (0.2, 3.0)
FESTIVAL_MAX_CUSTOM_COLORS = 6
FESTIVAL_MAX_ITEMS = 10


def _clamp_number(value: object, low: float, high: float, default: float) -> float:
    """Read one numeric knob, falling back to the default when it is absent or junk."""
    try:
        number = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default
    return max(low, min(high, number))


def _normalize_festival(raw: dict) -> dict:
    """Validate one festival animation config and fill the defaults it omits."""
    if not isinstance(raw, dict):
        raise ValueError("festival config must be an object")
    enabled = bool(raw.get("enabled", False))
    effect = raw.get("effect", "christmas")
    if effect not in FESTIVAL_EFFECTS:
        raise ValueError(f"effect must be one of {', '.join(FESTIVAL_EFFECTS)}")
    start_date = str(raw.get("start_date", "") or "").strip()
    end_date = str(raw.get("end_date", "") or "").strip()
    if enabled and (not start_date or not end_date):
        raise ValueError("start_date and end_date are required when enabled")
    if start_date and end_date and start_date > end_date:
        raise ValueError("start_date must not be after end_date")

    custom_name = str(raw.get("custom_name", "") or "").strip()[:60]
    custom_emoji = str(raw.get("custom_emoji", "") or "").strip()[:8]
    raw_colors = raw.get("custom_colors")
    custom_colors = []
    if isinstance(raw_colors, list):
        for color in raw_colors[:FESTIVAL_MAX_CUSTOM_COLORS]:
            if isinstance(color, str) and re.fullmatch(
                r"#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})", color
            ):
                custom_colors.append(color.lower())

    duration_low, duration_high = FESTIVAL_DURATION_RANGE
    speed_low, speed_high = FESTIVAL_SPEED_RANGE
    return {
        # A saved-without-id item gets one so the admin list and the overlay's
        # per-config replay mark can tell the entries apart.
        "id": str(raw.get("id") or "").strip() or f"festival-{uuid.uuid4().hex[:8]}",
        "enabled": enabled,
        "effect": effect,
        "start_date": start_date,
        "end_date": end_date,
        "duration_seconds": _clamp_number(
            raw.get("duration_seconds"), duration_low, duration_high, 15
        ),
        "speed": _clamp_number(raw.get("speed"), speed_low, speed_high, 1.0),
        "custom_name": custom_name,
        "custom_emoji": custom_emoji or ("🎉" if effect == "custom" else ""),
        "custom_colors": custom_colors,
    }


def _parse_stored_festivals(value: str) -> list[dict]:
    """Read the stored config as a list, tolerating every shape it has had.

    The setting started as a single object; anything unreadable is reported and
    treated as absent so a hand-edited row cannot take the settings page down.
    """
    if not value or not value.strip():
        return []
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError:
        logger.warning("Festival settings are not valid JSON; treating them as absent")
        return []
    # A stored single object is the pre-list shape; fold it into a one-item list.
    if isinstance(parsed, dict):
        parsed = [parsed]
    if not isinstance(parsed, list):
        logger.warning("Festival settings are not a list; treating them as absent")
        return []

    festivals: list[dict] = []
    for item in parsed:
        if not isinstance(item, dict):
            continue
        try:
            festivals.append(_normalize_festival(item))
        except ValueError as exc:
            logger.warning("Skipping an unusable stored festival: %s", exc)
    return festivals


def _stable_id(*parts: str) -> str:
    """A short id that is the same every time it is derived from the same parts."""
    digest = hashlib.sha1("|".join(parts).encode("utf-8")).hexdigest()
    return f"banner-{digest[:12]}"


def _validated_date(value: object) -> str:
    """Keep an ISO 8601 window bound, or empty for "no bound"."""
    text = str(value or "").strip()
    if not text:
        return ""
    try:
        # Element Plus writes a trailing Z, which fromisoformat takes from 3.11.
        datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"'{text}' is not a valid date") from exc
    return text


def _validated_link(value: object) -> str:
    """Keep an http(s) or site-relative link.

    The value ends up in an anchor's href, so a scheme like ``javascript:`` would
    be a scripting vector for whoever can edit settings.
    """
    text = str(value or "").strip()
    if not text:
        return ""
    if len(text) > MAX_BANNER_LINK_LENGTH:
        raise ValueError(f"a banner link is longer than {MAX_BANNER_LINK_LENGTH} characters")
    if text.startswith(("/", "https://", "http://")):
        return text
    raise ValueError("a banner link must be http(s) or start with /")


def _coerced_flag(value: object) -> bool:
    """Read a boolean that may arrive as the string the settings table stores."""
    if isinstance(value, str):
        return value.strip().lower() == "true"
    return bool(value)


def _normalize_banner(raw: object) -> dict:
    """Validate one banner and bound every field of it."""
    if not isinstance(raw, dict):
        raise ValueError("each banner must be an object")

    content = str(raw.get("content") or "").strip()
    if not content:
        raise ValueError("a banner needs content")
    if len(content) > MAX_BANNER_CONTENT_LENGTH:
        raise ValueError(f"banner content is longer than {MAX_BANNER_CONTENT_LENGTH} characters")

    level = str(raw.get("level") or "info").strip().lower()
    if level not in BANNER_LEVELS:
        level = "info"

    start_date = _validated_date(raw.get("start_date"))
    end_date = _validated_date(raw.get("end_date"))

    try:
        priority = int(raw.get("priority") or 0)
    except (TypeError, ValueError):
        priority = 0

    # A banner saved without an id gets one derived from what it says, so that
    # dismissing it survives until its wording changes.
    banner_id = str(raw.get("id") or "").strip()
    if not banner_id:
        banner_id = _stable_id(content, start_date, end_date)

    return {
        "id": banner_id,
        "enabled": _coerced_flag(raw.get("enabled", False)),
        "content": content,
        "start_date": start_date,
        "end_date": end_date,
        "level": level,
        "link_url": _validated_link(raw.get("link_url")),
        "link_label": str(raw.get("link_label") or "").strip()[:MAX_BANNER_LINK_LENGTH],
        "priority": priority,
    }


def _parse_stored_banners(value: str) -> list[dict] | None:
    """Read the stored array, or None when it has never been written.

    Anything unreadable is reported and treated as absent: the banners are display
    data, and a hand-edited row should not take the settings page down.
    """
    if not value or not value.strip():
        return None
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError:
        logger.warning("Banner settings are not valid JSON; falling back to the legacy keys")
        return None
    if not isinstance(parsed, list):
        logger.warning("Banner settings are not a list; falling back to the legacy keys")
        return None

    banners: list[dict] = []
    for item in parsed:
        if not isinstance(item, dict):
            continue
        try:
            banners.append(_normalize_banner(item))
        except ValueError as exc:
            logger.warning("Skipping an unusable stored banner: %s", exc)
    return banners


async def _banners_from_legacy_settings(rbac_service: RBACService) -> list[dict]:
    """Fold the four scalar settings into the list they preceded."""
    enabled = await rbac_service.get_setting(LEGACY_BANNER_KEYS[0], default_value="false")
    content = await rbac_service.get_setting(LEGACY_BANNER_KEYS[1], default_value="")
    start_date = await rbac_service.get_setting(LEGACY_BANNER_KEYS[2], default_value="")
    end_date = await rbac_service.get_setting(LEGACY_BANNER_KEYS[3], default_value="")
    if not content.strip():
        return []
    return [
        _normalize_banner(
            {
                "id": _stable_id(content, start_date, end_date),
                "enabled": enabled,
                "content": content,
                "start_date": start_date,
                "end_date": end_date,
            }
        )
    ]


@router.get(
    "/settings/banner",
    response_model=dict,
    summary="Get reviews page banner config",
    description="Returns the announcement banners of the reviews page, each with its own window",
)
async def get_banner_settings(
    rbac_service: Annotated[RBACService, Depends(get_rbac_service)],
) -> dict:
    """Get reviews page banner configuration"""
    try:
        stored = await rbac_service.get_setting(BANNER_SETTING_KEY, default_value="")
        banners = _parse_stored_banners(stored)
        if banners is None:
            banners = await _banners_from_legacy_settings(rbac_service)
        return {"banners": banners}
    except Exception as e:
        logger.error(f"Failed to get banner settings: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get banner settings",
        ) from e


@router.put(
    "/settings/banner",
    response_model=dict,
    summary="Update reviews page banner config",
    description="Replace the announcement banners of the reviews page. Requires manage settings permission.",
)
async def update_banner_settings(
    setting_data: dict,
    current_user: Annotated[AuthUser, Depends(get_current_user_with_token)],
    rbac_service: Annotated[RBACService, Depends(get_rbac_service)],
) -> dict:
    """Replace the reviews page banners"""
    await rbac_service.require_permission(current_user.id, "manage", "settings")

    try:
        raw_banners = setting_data.get("banners")
        if raw_banners is None:
            # A page that predates the list shape sends one banner's fields. Only a
            # complete one is accepted, so a partial write cannot wipe the list.
            if "content" not in setting_data:
                raise ValueError("banners is required")
            raw_banners = [setting_data]

        if not isinstance(raw_banners, list):
            raise ValueError("banners must be a list")
        if len(raw_banners) > MAX_BANNERS:
            raise ValueError(f"at most {MAX_BANNERS} banners are supported")

        banners = [_normalize_banner(item) for item in raw_banners]

        # The settings store only updates a row it already has, and reading one is
        # how it comes into existence (`RBACService.get_setting` creates it on a
        # miss). Without this, the first save on a fresh installation would fail.
        await rbac_service.get_setting(BANNER_SETTING_KEY, default_value="")

        await rbac_service.update_setting(
            setting_key=BANNER_SETTING_KEY,
            setting_value=json.dumps(banners, ensure_ascii=False),
            updated_by=current_user.id,
            description="Announcement banners of the reviews page, as a JSON array",
        )
        return {"message": "Banner settings updated successfully", "banners": banners}
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        ) from e
    except Exception as e:
        logger.error(f"Failed to update banner settings: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update banner settings: {str(e)}",
        ) from e


@router.get(
    "/settings/festival",
    response_model=dict,
    summary="Get festival animation configs",
    description="Returns the festival animation configs shown to every visitor. Public endpoint, no auth required.",
)
async def get_festival_settings(
    rbac_service: Annotated[RBACService, Depends(get_rbac_service)],
) -> dict:
    """Get festival animation configurations"""
    try:
        stored = await rbac_service.get_setting(FESTIVAL_SETTING_KEY, default_value="")
        return {"festivals": _parse_stored_festivals(stored)}
    except Exception as e:
        logger.error(f"Failed to get festival settings: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get festival settings",
        ) from e


@router.put(
    "/settings/festival",
    response_model=dict,
    summary="Update festival animation configs",
    description="Replace the festival animation config list. Requires manage settings permission.",
)
async def update_festival_settings(
    setting_data: dict,
    current_user: Annotated[AuthUser, Depends(get_current_user_with_token)],
    rbac_service: Annotated[RBACService, Depends(get_rbac_service)],
) -> dict:
    """Replace the festival animation configuration list"""
    await rbac_service.require_permission(current_user.id, "manage", "settings")

    try:
        raw_items = setting_data.get("festivals")
        if raw_items is None:
            # A page that predates the list shape sends one festival's fields.
            # Only a complete one is accepted, so a partial write cannot wipe
            # the list.
            if "effect" not in setting_data:
                raise ValueError("festivals is required")
            raw_items = [setting_data]

        if not isinstance(raw_items, list):
            raise ValueError("festivals must be a list")
        if len(raw_items) > FESTIVAL_MAX_ITEMS:
            raise ValueError(f"at most {FESTIVAL_MAX_ITEMS} festival entries are supported")

        festivals = [_normalize_festival(item) for item in raw_items]

        # The settings store only updates a row it already has, and reading one
        # is how it comes into existence (`RBACService.get_setting` creates it
        # on a miss). Without this, the first save on a fresh install fails.
        await rbac_service.get_setting(FESTIVAL_SETTING_KEY, default_value="")

        await rbac_service.update_setting(
            setting_key=FESTIVAL_SETTING_KEY,
            setting_value=json.dumps(festivals, ensure_ascii=False),
            updated_by=current_user.id,
            description="Festival animation configs, as a JSON array",
        )
        return {"message": "Festival settings updated successfully", "festivals": festivals}
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        ) from e
    except Exception as e:
        logger.error(f"Failed to update festival settings: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update festival settings: {str(e)}",
        ) from e


# ============================================================================
# Confluence Publishing Target Endpoints
# ============================================================================


# ----------------------------------------------------------------------------
# Where each repository publishes, per project and per repository.
#
# One instance holds several projects with several repositories each and the
# releases are published per repository, so the space and the parent page are
# configuration of a repository rather than of the instance. They are kept as one
# JSON setting - the shape the banners use - and resolved in tiers: a repository
# says what is particular to it, a project says what its repositories share, and
# the environment supplies what neither says. Reading the settings answers with
# the target each repository resolves to today, so the page shows the outcome
# rather than making an administrator work the fallback out.
# ----------------------------------------------------------------------------


async def _registered_repositories(db: AsyncSession) -> list[tuple[str, str, str | None]]:
    """Every registered repository, as the identity a target is keyed by."""
    entries = await ProjectRegistryService().list_all_projects(db)

    return [(entry.project_key, entry.repository_slug, entry.app_name) for entry in entries]


def _confluence_identities(
    config: dict, repositories: list[tuple[str, str, str | None]]
) -> list[tuple[str, str, str | None]]:
    """Every repository to report on: the registered ones, plus any that is not.

    A target can be set for a repository that was never registered, and one that
    is configured but not listed would look like it had done nothing at all.
    """
    identities = list(repositories)
    known = {(project_key, slug) for project_key, slug, _ in identities}

    for entry in config["repositories"]:
        identity = (entry["project_key"], entry["repository_slug"])
        if identity not in known:
            known.add(identity)
            identities.append((*identity, None))

    return identities


def _confluence_settings_payload(
    config: dict, repositories: list[tuple[str, str, str | None]]
) -> dict:
    """The configuration, and what every repository publishes to right now."""
    resolved = describe_confluence_targets(config, _confluence_identities(config, repositories))
    resolved.sort(key=lambda row: (row["project_key"], row["repository_slug"]))

    return {
        "instance": {
            **confluence_instance_defaults(),
            "base_url": (settings.CONFLUENCE_SERVER_BASE_URL or "").rstrip("/"),
            "has_credentials": has_confluence_credentials(),
        },
        "projects": config["projects"],
        "repositories": config["repositories"],
        "resolved": resolved,
    }


@router.get(
    "/settings/confluence",
    response_model=dict,
    summary="Get Confluence publishing targets",
    description=(
        "The space and parent page each project and repository publishes to, "
        "together with the target every repository resolves to. Requires manage "
        "settings permission."
    ),
)
async def get_confluence_settings(
    current_user: Annotated[AuthUser, Depends(get_current_user_with_token)],
    rbac_service: Annotated[RBACService, Depends(get_rbac_service)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> dict:
    """Get the Confluence publishing targets, as stored and as resolved"""
    await rbac_service.require_permission(current_user.id, "manage", "settings")

    try:
        stored = await rbac_service.get_setting(CONFLUENCE_SETTING_KEY, default_value="")
        config = parse_confluence_targets(stored)
        return _confluence_settings_payload(config, await _registered_repositories(db))
    except Exception as e:
        logger.error(f"Failed to get Confluence settings: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get Confluence settings: {str(e)}",
        ) from e


@router.put(
    "/settings/confluence",
    response_model=dict,
    summary="Update Confluence publishing targets",
    description=(
        "Replace the publishing targets of every project and repository. Requires "
        "manage settings permission."
    ),
)
async def update_confluence_settings(
    setting_data: dict,
    current_user: Annotated[AuthUser, Depends(get_current_user_with_token)],
    rbac_service: Annotated[RBACService, Depends(get_rbac_service)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> dict:
    """Replace the Confluence publishing targets"""
    await rbac_service.require_permission(current_user.id, "manage", "settings")

    try:
        # Both lists are written together, and every field is bounded here, so
        # what a sync reads later is always something this validated.
        config = normalize_confluence_targets(setting_data)

        # The settings store only updates a row it already has, and reading one is
        # how it comes into existence (`RBACService.get_setting` creates it on a
        # miss). Without this, the first save on a fresh installation would fail.
        await rbac_service.get_setting(CONFLUENCE_SETTING_KEY, default_value="")

        await rbac_service.update_setting(
            setting_key=CONFLUENCE_SETTING_KEY,
            setting_value=json.dumps(config, ensure_ascii=False),
            updated_by=current_user.id,
            description=CONFLUENCE_SETTING_DESCRIPTION,
        )

        return {
            "message": "Confluence settings updated successfully",
            **_confluence_settings_payload(config, await _registered_repositories(db)),
        }
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        ) from e
    except Exception as e:
        logger.error(f"Failed to update Confluence settings: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update Confluence settings: {str(e)}",
        ) from e


# ============================================================================
# Notification Preference Settings Endpoints
# ============================================================================


def _notification_preferences_payload(
    preferences: dict[str, dict[str, bool]],
) -> dict:
    """Return the catalog and the stored switches in one response."""
    return {
        "types": [
            {
                "notification_type": notification_type,
                "default_email_enabled": flags["email_enabled"],
            }
            for notification_type, flags in default_notification_preferences().items()
        ],
        "preferences": preferences,
    }


@router.get(
    "/settings/notification-preferences",
    response_model=dict,
    summary="Get system-wide notification preferences",
    description=(
        "Return the supported notification types and their system-wide channel "
        "switches. Requires manage settings permission."
    ),
)
async def get_notification_preferences(
    current_user: Annotated[AuthUser, Depends(get_current_user_with_token)],
    rbac_service: Annotated[RBACService, Depends(get_rbac_service)],
) -> dict:
    """Read the admin-managed preferences that gate email delivery."""
    await rbac_service.require_permission(current_user.id, "manage", "settings")

    try:
        stored = await rbac_service.get_setting(
            NOTIFICATION_PREFERENCE_SETTING_KEY,
            default_value=json.dumps(default_notification_preferences()),
        )
        return _notification_preferences_payload(parse_notification_preferences(stored))
    except Exception as e:
        logger.error(f"Failed to get notification preferences: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get notification preferences: {str(e)}",
        ) from e


@router.put(
    "/settings/notification-preferences",
    response_model=dict,
    summary="Update system-wide notification preferences",
    description=(
        "Replace the system-wide channel switches for every supported notification "
        "type. Requires manage settings permission."
    ),
)
async def update_notification_preferences(
    updates: AdminNotificationPreferencesUpdate,
    current_user: Annotated[AuthUser, Depends(get_current_user_with_token)],
    rbac_service: Annotated[RBACService, Depends(get_rbac_service)],
) -> dict:
    """Write the admin-managed preferences used when deciding whether to email."""
    await rbac_service.require_permission(current_user.id, "manage", "settings")

    unknown = set(updates.preferences) - set(NOTIFICATION_PREFERENCE_TYPES)
    if unknown:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown notification types: {', '.join(sorted(unknown))}",
        )

    preferences = default_notification_preferences()
    for notification_type, flags in updates.preferences.items():
        preferences[notification_type] = flags.model_dump()

    try:
        # The settings store only updates a row it already has; reading one is
        # how it comes into existence on a fresh installation.
        await rbac_service.get_setting(
            NOTIFICATION_PREFERENCE_SETTING_KEY,
            default_value=json.dumps(default_notification_preferences()),
        )
        await rbac_service.update_setting(
            setting_key=NOTIFICATION_PREFERENCE_SETTING_KEY,
            setting_value=json.dumps(preferences, ensure_ascii=False),
            updated_by=current_user.id,
            description="System-wide notification preferences managed by administrators",
        )
        return _notification_preferences_payload(preferences)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e
    except Exception as e:
        logger.error(f"Failed to update notification preferences: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update notification preferences: {str(e)}",
        ) from e


def _email_delivery_settings_payload(delivery: dict, is_custom: bool) -> dict:
    """The call the gateway will receive, and the words that can fill it."""
    return {
        "delivery": delivery,
        "default_delivery": email_delivery.default_delivery_config(),
        "placeholders": list(email_payload.PLACEHOLDERS),
        "header_placeholders": list(email_delivery.HEADER_PLACEHOLDERS),
        "is_custom": is_custom,
    }


@router.get(
    "/settings/email-delivery",
    response_model=dict,
    summary="Get the HTTP email gateway configuration",
    description=(
        "Return the URL, method, headers and JSON body the email gateway receives, "
        "the placeholders they may use, and the environment defaults. Requires "
        "manage settings permission."
    ),
)
async def get_email_delivery_settings(
    current_user: Annotated[AuthUser, Depends(get_current_user_with_token)],
    rbac_service: Annotated[RBACService, Depends(get_rbac_service)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> dict:
    """Read the admin-managed gateway document, resolved over the environment."""
    await rbac_service.require_permission(current_user.id, "manage", "settings")

    try:
        stored = await email_delivery.load_delivery_config(db)
        return _email_delivery_settings_payload(
            email_delivery.resolve_delivery_config(stored),
            bool(stored),
        )
    except Exception as e:
        logger.error(f"Failed to get email delivery settings: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get email delivery settings: {str(e)}",
        ) from e


@router.put(
    "/settings/email-delivery",
    response_model=dict,
    summary="Update the HTTP email gateway configuration",
    description=(
        "Replace the URL, method, headers and JSON body posted to the email "
        "gateway. Every placeholder is validated when saved. Requires manage "
        "settings permission."
    ),
)
async def update_email_delivery_settings(
    setting_data: dict,
    current_user: Annotated[AuthUser, Depends(get_current_user_with_token)],
    rbac_service: Annotated[RBACService, Depends(get_rbac_service)],
) -> dict:
    """Store a gateway document, rejecting anything that could not be sent."""
    await rbac_service.require_permission(current_user.id, "manage", "settings")

    try:
        stored = email_delivery.normalize_delivery_config(setting_data.get("delivery"))

        # The settings store only updates a row it already has; reading one is
        # how it comes into existence on a fresh installation.
        await rbac_service.get_setting(email_delivery.SETTING_KEY, default_value="")

        await rbac_service.update_setting(
            setting_key=email_delivery.SETTING_KEY,
            setting_value=json.dumps(stored, ensure_ascii=False),
            updated_by=current_user.id,
            description=email_delivery.SETTING_DESCRIPTION,
        )
        return _email_delivery_settings_payload(
            email_delivery.resolve_delivery_config(stored),
            True,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e
    except Exception as e:
        logger.error(f"Failed to update email delivery settings: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update email delivery settings: {str(e)}",
        ) from e


@router.delete(
    "/settings/email-delivery",
    response_model=dict,
    summary="Reset the HTTP email gateway configuration",
    description=(
        "Remove the saved document so the environment - EMAIL_API_* and the "
        "built-in body - supplies the call again. Requires manage settings "
        "permission."
    ),
)
async def reset_email_delivery_settings(
    current_user: Annotated[AuthUser, Depends(get_current_user_with_token)],
    rbac_service: Annotated[RBACService, Depends(get_rbac_service)],
) -> dict:
    """Return the call to the environment defaults by dropping the row."""
    await rbac_service.require_permission(current_user.id, "manage", "settings")

    try:
        await rbac_service.delete_setting(email_delivery.SETTING_KEY)
        await rbac_service.delete_setting(email_delivery.LEGACY_PAYLOAD_SETTING_KEY)
        return _email_delivery_settings_payload(
            email_delivery.resolve_delivery_config(None),
            False,
        )
    except Exception as e:
        logger.error(f"Failed to reset email delivery settings: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to reset email delivery settings: {str(e)}",
        ) from e


# ============================================================================
# LLM Proxy Settings Endpoints
# ============================================================================


def _optional_bool(value: str | None) -> bool | None:
    if value is None or value.strip() == "":
        return None
    return value.strip().lower() == "true"


def _feature_settings_payload(
    stored: dict[str, str], feature: LlmFeature
) -> dict:
    prefix = f"llm_{feature.value}"
    effective = resolve_llm_config(stored, feature)
    raw_use_base = stored.get(f"{prefix}_use_base")
    use_base = (
        True
        if raw_use_base is None or raw_use_base.strip() == ""
        else raw_use_base.strip().lower() == "true"
    )
    raw_override = stored.get(f"{prefix}_api_key_override")
    api_key_override = raw_override is not None and raw_override.strip().lower() == "true"
    return {
        "enabled": _optional_bool(stored.get(f"{prefix}_enabled")),
        "use_base": use_base,
        "model": stored.get(f"{prefix}_model", "") or "",
        "base_url": stored.get(f"{prefix}_base_url", "") or "",
        "has_api_key": bool(stored.get(f"{prefix}_api_key")),
        "api_key_override": api_key_override,
        "effective": {
            "enabled": effective.enabled,
            "model": effective.model,
            "base_url": effective.base_url,
            "has_api_key": bool(effective.api_key),
        },
    }


@router.get(
    "/settings/llm",
    response_model=dict,
    summary="Get LLM settings",
    description=(
        "Returns the base LLM configuration and each feature's effective configuration "
        "(without API keys). Requires manage settings permission."
    ),
)
async def get_llm_settings(
    rbac_service: Annotated[RBACService, Depends(get_rbac_service)],
    current_user: Annotated[AuthUser, Depends(get_current_user_with_token)],
) -> dict:
    """Get base and per-feature LLM settings (API keys excluded)."""
    await rbac_service.require_permission(current_user.id, "manage", "settings")

    try:
        stored = await read_llm_setting_values(rbac_service.db)
        env = env_llm_config()
        base_effective = resolve_base_llm_config(stored)
        base = {
            "enabled": base_effective.enabled,
            "model": base_effective.model,
            "base_url": base_effective.base_url,
            "has_api_key": bool(base_effective.api_key),
            "stored": {
                "enabled": _optional_bool(stored.get("llm_enabled")),
                "model": stored.get("llm_model", "") or "",
                "base_url": stored.get("llm_base_url", "") or "",
                "has_api_key": bool(stored.get("llm_api_key")),
            },
        }
        return {
            "enabled": base["enabled"],
            "model": base["model"],
            "base_url": base["base_url"],
            "has_api_key": base["has_api_key"],
            "base": base,
            "env": {
                "enabled": env.enabled,
                "model": env.model,
                "base_url": env.base_url,
                "has_api_key": bool(env.api_key),
            },
            "features": {
                feature.value: _feature_settings_payload(stored, feature)
                for feature in LLM_FEATURES
            },
        }
    except Exception as e:
        logger.error(f"Failed to get LLM settings: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get LLM settings: {str(e)}",
        ) from e


async def _set_llm_setting(
    rbac_service: RBACService,
    setting_key: str,
    setting_value: str,
    updated_by: int,
    description: str,
) -> None:
    existing = await rbac_service.db.execute(
        select(SystemSetting).where(SystemSetting.setting_key == setting_key)
    )
    if existing.scalar_one_or_none() is None:
        await rbac_service.get_setting(setting_key, default_value="")
    await rbac_service.update_setting(
        setting_key=setting_key,
        setting_value=setting_value,
        updated_by=updated_by,
        description=description,
    )


@router.put(
    "/settings/llm",
    response_model=dict,
    summary="Update LLM settings",
    description=(
        "Update the base LLM configuration and/or per-feature overrides. "
        "Requires manage settings permission."
    ),
)
async def update_llm_settings(
    setting_data: dict,
    current_user: Annotated[AuthUser, Depends(get_current_user_with_token)],
    rbac_service: Annotated[RBACService, Depends(get_rbac_service)],
) -> dict:
    """Update base LLM settings and per-feature overrides."""
    await rbac_service.require_permission(current_user.id, "manage", "settings")

    try:
        if "enabled" in setting_data:
            await _set_llm_setting(
                rbac_service,
                "llm_enabled",
                str(bool(setting_data["enabled"])).lower(),
                current_user.id,
                "Default LLM enabled state inherited by features",
            )
        if "model" in setting_data:
            await _set_llm_setting(
                rbac_service,
                "llm_model",
                str(setting_data["model"] or ""),
                current_user.id,
                "Default LLM model",
            )
        if "base_url" in setting_data:
            await _set_llm_setting(
                rbac_service,
                "llm_base_url",
                str(setting_data["base_url"] or ""),
                current_user.id,
                "Default LLM base URL",
            )
        if "api_key" in setting_data:
            await _set_llm_setting(
                rbac_service,
                "llm_api_key",
                str(setting_data["api_key"] or ""),
                current_user.id,
                "Default LLM API key (server-side only)",
            )

        features = setting_data.get("features")
        if features is not None:
            if not isinstance(features, dict):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="features must be an object",
                )
            for feature_name, payload in features.items():
                try:
                    feature = LlmFeature(feature_name)
                except ValueError as exc:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Unknown LLM feature: {feature_name}",
                    ) from exc
                if not isinstance(payload, dict):
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Feature settings for {feature_name} must be an object",
                    )
                prefix = f"llm_{feature.value}"
                label = feature.value
                if "enabled" in payload:
                    raw_enabled = payload["enabled"]
                    enabled_value = (
                        "" if raw_enabled is None else str(bool(raw_enabled)).lower()
                    )
                    await _set_llm_setting(
                        rbac_service,
                        f"{prefix}_enabled",
                        enabled_value,
                        current_user.id,
                        f"{label} LLM enabled override",
                    )
                if "use_base" in payload:
                    await _set_llm_setting(
                        rbac_service,
                        f"{prefix}_use_base",
                        str(bool(payload["use_base"])).lower(),
                        current_user.id,
                        f"{label} inherit base LLM",
                    )
                if "model" in payload:
                    await _set_llm_setting(
                        rbac_service,
                        f"{prefix}_model",
                        str(payload["model"] or ""),
                        current_user.id,
                        f"{label} LLM model override",
                    )
                if "base_url" in payload:
                    await _set_llm_setting(
                        rbac_service,
                        f"{prefix}_base_url",
                        str(payload["base_url"] or ""),
                        current_user.id,
                        f"{label} LLM base URL override",
                    )
                if "api_key" in payload:
                    await _set_llm_setting(
                        rbac_service,
                        f"{prefix}_api_key",
                        str(payload["api_key"] or ""),
                        current_user.id,
                        f"{label} LLM API key override",
                    )
                if "api_key_override" in payload:
                    await _set_llm_setting(
                        rbac_service,
                        f"{prefix}_api_key_override",
                        str(bool(payload["api_key_override"])).lower(),
                        current_user.id,
                        f"{label} LLM API key override switch",
                    )

        return {"message": "LLM settings updated successfully"}
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        ) from e
    except Exception as e:
        logger.error(f"Failed to update LLM settings: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update LLM settings: {str(e)}",
        ) from e
