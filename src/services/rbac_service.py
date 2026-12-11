"""RBAC (Role-Based Access Control) service for permission management"""

from __future__ import annotations

import logging
from datetime import UTC
from typing import TYPE_CHECKING

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.exceptions import ForbiddenException, ValidationException
from src.models.rbac import UserRoleAssignment
from src.models.role import Role
from src.models.system_setting import SystemSetting
from src.utils.log import redact_setting_value
from src.utils.timezone import get_current_time, utc_to_local


if TYPE_CHECKING:
    from datetime import datetime

logger = logging.getLogger(__name__)


class RBACService:
    """Service class for RBAC permission checks and management"""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def check_permission(
        self,
        auth_user_id: int,
        action: str,
        resource_type: str,
        resource_id: str | None = None,
    ) -> bool:
        """Check if user has permission to perform action on resource

        Only global role assignments grant permissions. Project and repository
        visibility is decided by the repository access grants instead.

        Args:
            auth_user_id: User ID
            action: Action to check (read, create, update, delete, manage)
            resource_type: Resource type (reviews, scores, projects, repositories, users, etc.)
            resource_id: Deprecated; retained for signature compatibility

        Returns:
            True if user has permission, False otherwise
        """
        # Get all active role assignments for user
        stmt = (
            select(UserRoleAssignment)
            .join(Role, UserRoleAssignment.role_id == Role.id)
            .where(
                UserRoleAssignment.auth_user_id == auth_user_id,
            )
        )
        result = await self.db.execute(stmt)
        assignments = result.scalars().all()

        logger.debug(
            f"Checking permission: user={auth_user_id}, action={action}, "
            f"resource_type={resource_type}, found {len(assignments)} assignments"
        )

        # Log all assignments for debugging
        for a in assignments:
            logger.debug(
                f"  [ALL] Assignment ID: {a.id}, role_id: {a.role_id}, "
                f"is_delegated: {a.is_delegated}, "
                f"delegation_status: {a.delegation_status if a.is_delegated else 'N/A'}, "
                f"expires_at: {a.expires_at}"
            )

        # Filter out expired/inactive assignments
        now = get_current_time()

        def is_assignment_active(assignment) -> bool:
            """Check if assignment is active and not revoked/expired"""
            # For delegated roles, check delegation_status
            if assignment.is_delegated:
                # Only 'active' status grants permissions
                if assignment.delegation_status != "active":
                    logger.debug(
                        f"Delegation {assignment.id} is not active: status={assignment.delegation_status}"
                    )
                    return False

            # Check expiration time
            if not assignment.expires_at:
                return True

            expires_at = assignment.expires_at
            # If expires_at is naive (no timezone), assume it's UTC
            if expires_at.tzinfo is None:
                expires_at = expires_at.replace(tzinfo=UTC)

            is_not_expired = expires_at > now
            if not is_not_expired:
                logger.debug(f"Assignment {assignment.id} has expired: {expires_at}")

            return is_not_expired

        active_assignments = [a for a in assignments if is_assignment_active(a)]

        logger.debug(f"Active assignments after filtering: {len(active_assignments)}")
        for a in active_assignments:
            logger.debug(
                f"  - Assignment ID: {a.id}, role_id: {a.role_id}, "
                f"is_delegated: {a.is_delegated}, "
                f"delegation_status: {a.delegation_status if a.is_delegated else 'N/A'}"
            )

        if not active_assignments:
            logger.warning(f"User {auth_user_id} has no active role assignments")
            return False

        # Only global role assignments grant permissions. Project and repository
        # visibility is decided by the repository access grants instead.
        global_assignments = [
            a
            for a in active_assignments
            if a.resource_type == "global" and (a.resource_id is None or a.resource_id == "")
        ]

        logger.debug(f"Global assignments: found {len(global_assignments)}")

        for assignment in global_assignments:
            role_stmt = select(Role).where(Role.id == assignment.role_id)
            role_result = await self.db.execute(role_stmt)
            role = role_result.scalar_one_or_none()

            if not role:
                continue

            permissions = role.permissions
            if isinstance(permissions, str):
                import json

                permissions = json.loads(permissions)

            logger.debug(
                f"Checking role '{role.name}' (ID: {role.id}): "
                f"permissions={list(permissions.keys())}"
            )

            resource_permissions = permissions.get(resource_type, [])

            if action in resource_permissions:
                logger.info(
                    f"✓ Permission granted: user={auth_user_id}, "
                    f"action={action}, resource_type={resource_type}, "
                    f"role={role.name}"
                )
                return True

        logger.warning(
            f"✗ Permission denied: user={auth_user_id}, action={action}, "
            f"resource_type={resource_type}"
        )
        return False

    async def require_permission(
        self,
        auth_user_id: int,
        action: str,
        resource_type: str,
        resource_id: str | None = None,
    ) -> None:
        """Require permission or raise ForbiddenException

        Args:
            auth_user_id: User ID
            action: Action to check
            resource_type: Resource type
            resource_id: Resource identifier

        Raises:
            ForbiddenException: If user doesn't have permission
        """
        has_permission = await self.check_permission(
            auth_user_id, action, resource_type, resource_id
        )

        if not has_permission:
            raise ForbiddenException(
                message=f"No permission to {action} {resource_type}",
                detail={
                    "action": action,
                    "resource_type": resource_type,
                    "resource_id": resource_id,
                },
            )

    async def get_user_roles(
        self, auth_user_id: int, resource_type: str | None = None
    ) -> list[dict]:
        """Get all active roles assigned to user

        Args:
            auth_user_id: User ID
            resource_type: Optional filter by resource type

        Returns:
            List of role assignments with role details (excludes revoked/expired delegations)
        """
        from datetime import UTC

        stmt = (
            select(UserRoleAssignment, Role)
            .join(Role, UserRoleAssignment.role_id == Role.id)
            .where(UserRoleAssignment.auth_user_id == auth_user_id)
        )

        if resource_type:
            stmt = stmt.where(UserRoleAssignment.resource_type == resource_type)

        result = await self.db.execute(stmt)
        assignments = result.all()

        now = get_current_time()

        # Filter out inactive assignments
        def is_assignment_active(assignment) -> bool:
            """Check if assignment is active and not revoked/expired"""
            # For delegated roles, check delegation_status
            if assignment.is_delegated:
                # Only 'active' status grants permissions
                if assignment.delegation_status != "active":
                    return False

            # Check expiration time
            if assignment.expires_at:
                expires_at = assignment.expires_at
                # If expires_at is naive (no timezone), assume it's UTC
                if expires_at.tzinfo is None:
                    expires_at = expires_at.replace(tzinfo=UTC)

                if expires_at <= now:
                    return False

            return True

        # Filter and return only active assignments
        active_assignments = [
            (assignment, role)
            for assignment, role in assignments
            if is_assignment_active(assignment)
        ]

        return [
            {
                "id": assignment.id,
                "auth_user_id": assignment.auth_user_id,
                "role_id": assignment.role_id,
                "role_name": role.name,
                "resource_type": assignment.resource_type,
                "resource_id": assignment.resource_id,
                "granted_by": assignment.granted_by,
                "expires_at": (
                    utc_to_local(assignment.expires_at).isoformat()
                    if assignment.expires_at
                    else None
                ),
                "created_at": utc_to_local(assignment.created_at).isoformat(),
            }
            for assignment, role in active_assignments
        ]

    async def assign_role(
        self,
        auth_user_id: int,
        role_id: int,
        resource_type: str,
        resource_id: str | None = None,
        granted_by: int | None = None,
        expires_at: datetime | None = None,
    ) -> UserRoleAssignment:
        """Assign a role to user

        Args:
            auth_user_id: User to assign role to
            role_id: Role ID
            resource_type: Resource scope (global, project, repository)
            resource_id: Resource identifier (optional for global, empty string treated as None)
            granted_by: User who granted the role
            expires_at: Optional expiration time

        Returns:
            Created UserRoleAssignment

        Raises:
            ForbiddenException: If assignment already exists
        """
        if resource_type != "global":
            raise ValidationException(
                message="Only global role assignments are supported; manage project visibility through repository access grants"
            )

        normalized_resource_id = None

        # Check if assignment already exists
        stmt = select(UserRoleAssignment).where(
            UserRoleAssignment.auth_user_id == auth_user_id,
            UserRoleAssignment.role_id == role_id,
            UserRoleAssignment.resource_type == resource_type,
            UserRoleAssignment.resource_id == normalized_resource_id,
        )
        result = await self.db.execute(stmt)
        existing = result.scalar_one_or_none()

        if existing:
            raise ForbiddenException(
                message="Role assignment already exists",
                detail={
                    "auth_user_id": auth_user_id,
                    "role_id": role_id,
                    "resource_type": resource_type,
                },
            )

        # Create new assignment
        assignment = UserRoleAssignment(
            auth_user_id=auth_user_id,
            role_id=role_id,
            resource_type=resource_type,
            resource_id=normalized_resource_id,
            granted_by=granted_by,
            expires_at=expires_at,
        )

        self.db.add(assignment)
        await self.db.commit()
        await self.db.refresh(assignment)

        return assignment

    async def revoke_role(
        self,
        auth_user_id: int,
        role_id: int,
        resource_type: str,
        resource_id: str | None = None,
    ) -> bool:
        """Revoke a role from user

        Args:
            auth_user_id: User to revoke role from
            role_id: Role ID
            resource_type: Resource scope
            resource_id: Resource identifier (None or empty string treated as NULL)

        Returns:
            True if role was revoked, False if not found
        """
        # Normalize resource_id: treat empty string as None for consistent matching
        normalized_resource_id = resource_id if resource_id else None

        stmt = select(UserRoleAssignment).where(
            UserRoleAssignment.auth_user_id == auth_user_id,
            UserRoleAssignment.role_id == role_id,
            UserRoleAssignment.resource_type == resource_type,
            UserRoleAssignment.resource_id == normalized_resource_id,
        )
        result = await self.db.execute(stmt)
        assignment = result.scalar_one_or_none()

        if not assignment:
            return False

        # The system admin role is a protected assignment: it keeps the platform
        # manageable and is only given by hand, so no revoke may take it away.
        role_result = await self.db.execute(select(Role).where(Role.id == role_id))
        role = role_result.scalar_one_or_none()
        if role and role.name == "system_admin":
            raise ForbiddenException(
                message="The system_admin role cannot be revoked. "
                "Deactivate the user or transfer the role to another administrator instead."
            )

        await self.db.delete(assignment)
        await self.db.commit()

        return True

    async def get_all_roles(self) -> list[Role]:
        """Get all available roles

        Returns:
            List of all roles
        """
        stmt = select(Role).order_by(Role.id)
        result = await self.db.execute(stmt)
        return result.scalars().all()

    async def get_role_by_id(self, role_id: int) -> Role | None:
        """Get role by ID

        Args:
            role_id: Role ID

        Returns:
            Role object or None
        """
        stmt = select(Role).where(Role.id == role_id)
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    # ========================================================================
    # Delegation Methods
    # ========================================================================

    async def delegate_role(
        self,
        delegator_id: int,
        delegatee_id: int,
        role_id: int,
        resource_type: str,
        resource_id: str | None,
        delegation_scope: dict,
        starts_at: datetime,
        expires_at: datetime,
        reason: str | None = None,
    ) -> UserRoleAssignment:
        """Delegate a role from senior user to junior user

        Rules:
        1. Delegator must have the role with same resource_type/resource_id
        2. delegation_scope must be subset of delegator's permissions
        3. starts_at < expires_at
        4. No delegation chains (delegatee cannot re-delegate)
        5. Cannot delegate across different resource types

        Args:
            delegator_id: User who delegates the role
            delegatee_id: User who receives the delegated role
            role_id: Role to delegate
            resource_type: Resource type (must match delegator's)
            resource_id: Resource identifier
            delegation_scope: Specific permissions to delegate
            starts_at: Delegation start time
            expires_at: Delegation end time
            reason: Reason for delegation

        Returns:
            Created UserRoleAssignment with delegation info

        Raises:
            ForbiddenException: If validation fails
            ValueError: If time range is invalid
        """
        from datetime import UTC
        from datetime import datetime as dt

        now = dt.now(UTC)

        if resource_type != "global" or resource_id:
            raise ValidationException(
                message="Only global role delegations are supported; manage project visibility through repository access grants"
            )
        resource_id = None

        # 1. Validate time range
        if starts_at >= expires_at:
            raise ValueError("expires_at must be after starts_at")

        # 2. Check delegator has the role with same resource scope
        delegator_has_role = await self._check_user_has_role(
            delegator_id, role_id, resource_type, resource_id
        )

        if not delegator_has_role:
            raise ForbiddenException(
                message="Delegator does not have this role with the specified resource scope",
                detail={
                    "delegator_id": delegator_id,
                    "role_id": role_id,
                    "resource_type": resource_type,
                    "resource_id": resource_id,
                },
            )

        # 3. Validate delegation_scope is subset of delegator's permissions
        logger.info(f"Validating delegation scope for user {delegator_id}, role {role_id}")

        delegator_permissions = await self._get_user_permissions_for_role(
            delegator_id, role_id, resource_type, resource_id
        )

        logger.info(f"Delegator permissions: {delegator_permissions}")
        logger.info(f"Requested delegation scope: {delegation_scope}")

        if not self._is_permission_subset(delegation_scope, delegator_permissions):
            logger.error(
                f"Permission subset validation failed:\n"
                f"  Requested: {delegation_scope}\n"
                f"  Available: {delegator_permissions}"
            )
            raise ForbiddenException(
                message="Cannot delegate permissions you don't have",
                detail={
                    "requested_scope": delegation_scope,
                    "available_permissions": delegator_permissions,
                },
            )

        # 4. Check if delegatee already has this role (direct assignment or active delegation)
        # This prevents duplicate role assignments
        stmt = select(UserRoleAssignment).where(
            and_(
                UserRoleAssignment.auth_user_id == delegatee_id,
                UserRoleAssignment.role_id == role_id,
                UserRoleAssignment.resource_type == resource_type,
                UserRoleAssignment.resource_id == resource_id,
            )
        )
        result = await self.db.execute(stmt)
        existing_assignments = result.scalars().all()

        # Check for active direct assignment
        for assignment in existing_assignments:
            if not assignment.is_delegated:
                raise ForbiddenException(
                    message="User already has this role directly assigned",
                    detail={
                        "delegatee_id": delegatee_id,
                        "role_id": role_id,
                        "assignment_id": assignment.id,
                        "note": "Cannot delegate a role that the user already has.",
                    },
                )

        # Check for active delegation from same delegator
        for assignment in existing_assignments:
            if assignment.is_delegated and assignment.delegator_id == delegator_id:
                if assignment.delegation_status in ["active", "pending"]:
                    raise ForbiddenException(
                        message="Delegation already exists and is active",
                        detail={"assignment_id": assignment.id},
                    )

        # 4.5. Prevent delegation chains: delegatee cannot re-delegate delegated roles
        # Check if delegatee already has this role via delegation (not direct assignment)
        delegatee_assignments_stmt = select(UserRoleAssignment).where(
            and_(
                UserRoleAssignment.auth_user_id == delegatee_id,
                UserRoleAssignment.role_id == role_id,
                UserRoleAssignment.is_delegated == True,
                UserRoleAssignment.delegation_status.in_(["active", "pending"]),
            )
        )
        delegatee_result = await self.db.execute(delegatee_assignments_stmt)
        delegatee_delegations = delegatee_result.scalars().all()

        if delegatee_delegations:
            # Find which delegator gave this role to the delegatee
            for delegation in delegatee_delegations:
                if delegation.delegator_id != delegator_id:
                    raise ForbiddenException(
                        message="Cannot create delegation chain: delegatee already has this role from another user",
                        detail={
                            "delegatee_id": delegatee_id,
                            "role_id": role_id,
                            "existing_delegator_id": delegation.delegator_id,
                        },
                    )

        # 5. Determine initial status
        delegation_status = "pending" if starts_at > now else "active"

        # 6. Create delegation assignment
        assignment = UserRoleAssignment(
            auth_user_id=delegatee_id,
            role_id=role_id,
            resource_type=resource_type,
            resource_id=resource_id,
            granted_by=delegator_id,
            delegator_id=delegator_id,
            is_delegated=True,
            delegation_status=delegation_status,
            delegation_scope=delegation_scope,
            delegation_reason=reason,
            starts_at=starts_at,
            expires_at=expires_at,
        )

        self.db.add(assignment)
        await self.db.commit()
        await self.db.refresh(assignment)

        logger.info(
            f"Created delegation: {delegator_id} -> {delegatee_id}, "
            f"role={role_id}, status={delegation_status}"
        )

        # TODO: Send notification to delegatee
        # - Email notification (integrate with third-party email service)
        # - In-site message (when message module is available)
        # await self._send_delegation_notification(delegatee_id, delegator_id, role_id, starts_at, expires_at)

        return assignment

    async def revoke_delegation(
        self,
        assignment_id: int,
        revoked_by: int,
        reason: str | None = None,
    ) -> bool:
        """Revoke a delegation

        Args:
            assignment_id: The delegation assignment ID
            revoked_by: User who is revoking (must be delegator or admin)
            reason: Reason for revocation

        Returns:
            True if revoked, False if not found

        Raises:
            ForbiddenException: If user doesn't have permission to revoke
        """
        from datetime import UTC
        from datetime import datetime as dt

        stmt = select(UserRoleAssignment).where(
            and_(
                UserRoleAssignment.id == assignment_id,
                UserRoleAssignment.is_delegated == True,
            )
        )
        result = await self.db.execute(stmt)
        assignment = result.scalar_one_or_none()

        if not assignment:
            return False

        # Check if already revoked/expired
        if assignment.delegation_status in ["revoked", "expired"]:
            logger.warning(f"Delegation {assignment_id} is already {assignment.delegation_status}")
            return False

        # Only delegator or admin can revoke
        if assignment.delegator_id != revoked_by:
            is_admin = await self.check_permission(revoked_by, "manage", "roles")
            if not is_admin:
                raise ForbiddenException(message="Only delegator or admin can revoke delegation")

        # Update status
        now = dt.now(UTC)
        assignment.delegation_status = "revoked"
        assignment.revoked_by = revoked_by
        assignment.revoked_at = now

        await self.db.commit()

        logger.info(
            f"Revoked delegation {assignment_id}: {assignment.delegator_id} -> "
            f"{assignment.auth_user_id}, revoked_by={revoked_by}"
        )

        # TODO: Send revocation notification
        # await self._send_revocation_notification(assignment.auth_user_id, revoked_by, reason)

        return True

    async def get_delegations(
        self,
        delegator_id: int | None = None,
        delegatee_id: int | None = None,
        delegator_username: str | None = None,
        delegatee_username: str | None = None,
        status: str | None = None,
        include_expired: bool = False,
    ) -> list[dict]:
        """Get delegation list with filters

        Args:
            delegator_id: Filter by delegator user ID
            delegatee_id: Filter by delegatee user ID
            delegator_username: Filter by delegator username (partial match)
            delegatee_username: Filter by delegatee username (partial match)
            status: Filter by status (active/expired/revoked/pending)
            include_expired: Include expired/revoked delegations

        Returns:
            List of delegation records with role details and usernames
        """
        from src.models.auth_user import AuthUser

        stmt = (
            select(UserRoleAssignment, Role)
            .join(Role, UserRoleAssignment.role_id == Role.id)
            .where(UserRoleAssignment.is_delegated == True)
        )

        if delegator_id:
            stmt = stmt.where(UserRoleAssignment.delegator_id == delegator_id)
        if delegatee_id:
            stmt = stmt.where(UserRoleAssignment.auth_user_id == delegatee_id)

        # Handle username-based filtering
        if delegator_username or delegatee_username:
            # Join with AuthUser to filter by username
            stmt = stmt.join(AuthUser, UserRoleAssignment.delegator_id == AuthUser.id, isouter=True)

            if delegator_username:
                stmt = stmt.where(AuthUser.username.ilike(f"%{delegator_username}%"))

            if delegatee_username:
                # Need another join for delegatee
                from sqlalchemy.orm import aliased

                delegatee_auth_user = aliased(AuthUser)
                stmt = stmt.join(
                    delegatee_auth_user,
                    UserRoleAssignment.auth_user_id == delegatee_auth_user.id,
                    isouter=True,
                )
                stmt = stmt.where(delegatee_auth_user.username.ilike(f"%{delegatee_username}%"))

        if status:
            stmt = stmt.where(UserRoleAssignment.delegation_status == status)

        # By default, exclude expired/revoked unless explicitly requested
        if not include_expired and not status:
            stmt = stmt.where(UserRoleAssignment.delegation_status.in_(["active", "pending"]))

        stmt = stmt.order_by(UserRoleAssignment.created_at.desc())

        result = await self.db.execute(stmt)
        delegations = result.all()

        # Collect all unique user IDs (delegators and delegatees)
        user_ids = set()
        for assignment, _ in delegations:
            user_ids.add(assignment.delegator_id)
            user_ids.add(assignment.auth_user_id)  # delegatee

        # Fetch usernames and display_names in batch
        # AuthUser doesn't have display_name, so we need to join with User table
        user_info_map = {}
        if user_ids:
            # Join AuthUser with User to get display_name
            from src.models.user import User as BitbucketUser

            user_stmt = (
                select(AuthUser, BitbucketUser)
                .outerjoin(BitbucketUser, AuthUser.user_id == BitbucketUser.id)
                .where(AuthUser.id.in_(user_ids))
            )
            user_result = await self.db.execute(user_stmt)
            user_pairs = user_result.all()

            for auth_user, bitbucket_user in user_pairs:
                user_info_map[auth_user.id] = {
                    "username": auth_user.username,
                    "display_name": bitbucket_user.display_name if bitbucket_user else "",
                }

        return [
            {
                "id": assignment.id,
                "auth_user_id": assignment.auth_user_id,  # delegatee
                "delegatee_username": user_info_map.get(assignment.auth_user_id, {}).get(
                    "username", f"User {assignment.auth_user_id}"
                ),
                "delegatee_display_name": user_info_map.get(assignment.auth_user_id, {}).get(
                    "display_name", ""
                ),
                "role_id": assignment.role_id,
                "role_name": role.name,
                "resource_type": assignment.resource_type,
                "resource_id": assignment.resource_id,
                "granted_by": assignment.granted_by,
                "delegator_id": assignment.delegator_id,
                "delegator_username": user_info_map.get(assignment.delegator_id, {}).get(
                    "username", f"User {assignment.delegator_id}"
                ),
                "delegator_display_name": user_info_map.get(assignment.delegator_id, {}).get(
                    "display_name", ""
                ),
                "is_delegated": assignment.is_delegated,
                "delegation_status": assignment.delegation_status,
                "delegation_scope": assignment.delegation_scope,
                "delegation_reason": assignment.delegation_reason,
                "starts_at": utc_to_local(assignment.starts_at).isoformat()
                if assignment.starts_at
                else None,
                "expires_at": utc_to_local(assignment.expires_at).isoformat()
                if assignment.expires_at
                else None,
                "revoked_by": assignment.revoked_by,
                "revoked_at": utc_to_local(assignment.revoked_at).isoformat()
                if assignment.revoked_at
                else None,
                "created_at": utc_to_local(assignment.created_at).isoformat(),
            }
            for assignment, role in delegations
        ]

    async def update_expired_delegations(self) -> int:
        """Update status of expired delegations

        This should be called periodically (e.g., via cron job) to mark
        expired delegations as 'expired'.

        Returns:
            Number of delegations updated
        """
        from datetime import UTC
        from datetime import datetime as dt

        now = dt.now(UTC)

        stmt = select(UserRoleAssignment).where(
            and_(
                UserRoleAssignment.is_delegated == True,
                UserRoleAssignment.delegation_status == "active",
                UserRoleAssignment.expires_at <= now,
            )
        )
        result = await self.db.execute(stmt)
        expired_assignments = result.scalars().all()

        count = 0
        for assignment in expired_assignments:
            assignment.delegation_status = "expired"
            count += 1

        if count > 0:
            await self.db.commit()
            logger.info(f"Marked {count} delegations as expired")

            # The people involved just lost (or lost access they granted):
            # tell both sides rather than leaving them to discover it
            await self._notify_delegation_parties(
                expired_assignments,
                priority="normal",
            )

        return count

    async def notify_expiring_delegations(self, days: int = 7) -> int:
        """Notify delegatees and delegators about delegations about to expire

        Delegated access silently lapsing is a classic "why can't I review
        anymore" support ticket; a warning a week out gives both sides time
        to extend or plan. Idempotent: any delegation already warned about in
        the look-back window is skipped, so the background task can call this
        on every cycle without spamming.

        Args:
            days: Warn when expiry falls within this many days

        Returns:
            Number of delegations warned about
        """
        from datetime import UTC, timedelta
        from datetime import datetime as dt

        now = dt.now(UTC)

        stmt = (
            select(UserRoleAssignment)
            .where(
                and_(
                    UserRoleAssignment.is_delegated == True,
                    UserRoleAssignment.delegation_status == "active",
                    UserRoleAssignment.expires_at.is_not(None),
                    UserRoleAssignment.expires_at > now,
                    UserRoleAssignment.expires_at <= now + timedelta(days=days),
                )
            )
            .join(Role, UserRoleAssignment.role_id == Role.id)
            .order_by(UserRoleAssignment.expires_at)
        )
        result = await self.db.execute(stmt)
        expiring = result.scalars().all()

        if not expiring:
            return 0

        already_notified = await self._notified_delegation_ids()
        to_warn = [a for a in expiring if str(a.id) not in already_notified]
        if not to_warn:
            return 0

        await self._notify_delegation_parties(to_warn, priority="high")
        logger.info(f"Sent expiry warnings for {len(to_warn)} delegations")
        return len(to_warn)

    async def _notified_delegation_ids(self) -> set[str]:
        """related_ids of delegations that already received an expiry notice
        recently - the dedupe key that lets the background task run freely"""
        from datetime import UTC, timedelta
        from datetime import datetime as dt

        from src.models.notification import Notification

        # Retention is far longer than the warning window, so looking back a
        # month reliably covers every delegation still inside it
        since = dt.now(UTC) - timedelta(days=31)
        stmt = select(Notification.related_id).where(
            and_(
                Notification.type == "delegation_expiry",
                Notification.related_type == "delegation",
                Notification.created_at >= since,
            )
        )
        result = await self.db.execute(stmt)
        return {rid for (rid,) in result.all() if rid}

    async def _notify_delegation_parties(
        self,
        assignments: list[UserRoleAssignment],
        priority: str,
    ) -> int:
        """Send a delegation_expiry notification to each delegatee and delegator

        Returns:
            Number of notifications created
        """
        from src.models.auth_user import AuthUser
        from src.schemas.notification import NotificationCreate
        from src.services.notification_service import NotificationService

        if not assignments:
            return 0

        # Role names and usernames come from joins; fetch them in bulk so a
        # batch of expiring delegations costs three queries, not nine
        role_ids = {a.role_id for a in assignments}
        roles_result = await self.db.execute(select(Role).where(Role.id.in_(role_ids)))
        role_names = {r.id: r.name for r in roles_result.scalars().all()}

        user_ids = {a.auth_user_id for a in assignments}
        user_ids.update(a.delegator_id for a in assignments if a.delegator_id)
        users_result = await self.db.execute(
            select(AuthUser.id, AuthUser.username).where(AuthUser.id.in_(user_ids))
        )
        usernames = dict(users_result.all())

        notification_service = NotificationService()
        created = 0
        for assignment in assignments:
            role_name = role_names.get(assignment.role_id, f"role #{assignment.role_id}")
            delegatee = usernames.get(assignment.auth_user_id, "unknown")
            delegator = usernames.get(assignment.delegator_id, "unknown")
            expires = (
                assignment.expires_at.replace(tzinfo=None).isoformat()
                if assignment.expires_at
                else "unknown"
            )

            recipients = [
                (
                    usernames.get(assignment.auth_user_id),
                    f"Delegation expiring: {role_name}"
                    if priority == "high"
                    else f"Delegation expired: {role_name}",
                    (
                        f"The {role_name} role delegated to you by {delegator} "
                        f"expires at {expires}. Ask {delegator} to extend it if you still need access."
                        if priority == "high"
                        else (
                            f"The {role_name} role delegated to you by {delegator} "
                            f"has expired. Your delegated access is no longer active."
                        )
                    ),
                    {
                        "Role": role_name,
                        "Delegated by": delegator,
                        "Expires at": expires,
                    },
                ),
                (
                    usernames.get(assignment.delegator_id) if assignment.delegator_id else None,
                    f"Delegation expiring: {role_name}"
                    if priority == "high"
                    else f"Delegation expired: {role_name}",
                    (
                        f"The {role_name} role you delegated to {delegatee} "
                        f"expires at {expires}. Extend or revoke it in Delegation Management."
                        if priority == "high"
                        else (
                            f"The {role_name} role you delegated to {delegatee} "
                            f"has expired and is no longer active."
                        )
                    ),
                    {
                        "Role": role_name,
                        "Delegatee": delegatee,
                        "Expires at": expires,
                    },
                ),
            ]

            # Notification.user_id is a username (FK to user.username), so an
            # unknown/missing username simply means there is nobody to tell
            for username, title, message, details in recipients:
                if not username:
                    continue
                try:
                    await notification_service.create_notification(
                        self.db,
                        NotificationCreate(
                            user_id=username,
                            type="delegation_expiry",
                            title=title,
                            message=message,
                            related_id=str(assignment.id),
                            related_type="delegation",
                            priority=priority,
                            channel="email",
                            email_details=details,
                        ),
                    )
                    created += 1
                except Exception as e:
                    # A notification must never break the cleanup loop
                    logger.warning(
                        f"Failed to send delegation expiry notification to {username}: {e}"
                    )

        if created > 0:
            # The status flip was already committed; the notices about it are
            # committed here so a later rollback cannot erase them
            await self.db.commit()

        return created

    async def activate_pending_delegations(self) -> int:
        """Activate pending delegations whose start time has been reached

        This should be called periodically (e.g., via background task) to mark
        pending delegations as 'active' when their starts_at time is reached.

        Returns:
            Number of delegations activated
        """
        from datetime import UTC
        from datetime import datetime as dt

        now = dt.now(UTC)

        stmt = select(UserRoleAssignment).where(
            and_(
                UserRoleAssignment.is_delegated == True,
                UserRoleAssignment.delegation_status == "pending",
                UserRoleAssignment.starts_at <= now,
            )
        )
        result = await self.db.execute(stmt)
        pending_assignments = result.scalars().all()

        count = 0
        for assignment in pending_assignments:
            assignment.delegation_status = "active"
            count += 1

        if count > 0:
            await self.db.commit()
            logger.info(f"Activated {count} pending delegations")

        return count

    # ========================================================================
    # Delegation Helper Methods
    # ========================================================================

    async def _check_user_has_role(
        self,
        user_id: int,
        role_id: int,
        resource_type: str,
        resource_id: str | None,
    ) -> bool:
        """Check if user has a specific role with given resource scope

        For 'global' resource type, resource_id should be NULL or empty string.
        Both NULL and empty string are treated as equivalent for global scope.
        """
        from sqlalchemy import or_

        # Build conditions
        conditions = [
            UserRoleAssignment.auth_user_id == user_id,
            UserRoleAssignment.role_id == role_id,
            UserRoleAssignment.resource_type == resource_type,
        ]

        # Handle resource_id matching (None and '' are equivalent for global)
        if resource_type == "global":
            # For global scope, match both NULL and empty string
            conditions.append(
                or_(
                    UserRoleAssignment.resource_id.is_(None),
                    UserRoleAssignment.resource_id == "",
                )
            )
        else:
            # For project/repository, exact match required
            conditions.append(UserRoleAssignment.resource_id == resource_id)

        stmt = select(UserRoleAssignment).where(and_(*conditions))
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none() is not None

    async def _get_user_permissions_for_role(
        self,
        user_id: int,
        role_id: int,
        resource_type: str,
        resource_id: str | None,
    ) -> dict:
        """Get permissions for a user's specific role assignment

        First verifies that the user actually has this role with the specified
        resource scope, then returns the role's permissions.
        """
        logger.debug(
            f"Getting permissions for user {user_id}, role {role_id}, "
            f"resource_type={resource_type}, resource_id={resource_id}"
        )

        # 1. Verify user has this role with the specified resource scope
        has_role = await self._check_user_has_role(user_id, role_id, resource_type, resource_id)

        logger.debug(f"User {user_id} has role {role_id}: {has_role}")

        if not has_role:
            logger.warning(
                f"User {user_id} does not have role {role_id} with "
                f"resource_type={resource_type}, resource_id={resource_id}"
            )
            return {}

        # 2. Get role definition and return its permissions
        stmt = select(Role).where(Role.id == role_id)
        result = await self.db.execute(stmt)
        role = result.scalar_one_or_none()

        if not role:
            logger.error(f"Role {role_id} not found in database")
            return {}

        permissions = role.permissions
        if isinstance(permissions, str):
            import json

            permissions = json.loads(permissions)

        logger.info(
            f"✓ User {user_id} has role '{role.name}' (ID: {role_id}) with permissions: {list(permissions.keys())}"
        )
        return permissions

    def _is_permission_subset(self, subset: dict, superset: dict) -> bool:
        """Check if subset permissions are within superset

        Args:
            subset: Requested permissions to delegate
            superset: Available permissions from delegator

        Returns:
            True if all subset permissions exist in superset
        """
        for resource, actions in subset.items():
            if resource not in superset:
                return False
            if not set(actions).issubset(set(superset[resource])):
                return False
        return True

    # ========================================================================
    # System Settings Management
    # ========================================================================

    async def get_setting(self, setting_key: str, default_value: str = "true") -> str:
        """Get system setting value with Redis cache and database fallback

        This method implements a hybrid storage approach:
        1. Try to read from Redis cache (fast)
        2. If cache miss, read from MySQL database (persistent)
        3. If database record doesn't exist, create it with default value
        4. Cache the result in Redis for future reads

        Args:
            setting_key: The setting identifier (e.g., 'registration_enabled')
            default_value: Default value if setting doesn't exist

        Returns:
            The setting value as string
        """
        from src.utils.redis import get_redis_client

        redis_client = get_redis_client()
        cache_key = f"system:settings:{setting_key}"

        try:
            # Step 1: Try Redis cache first
            cached_value = await redis_client.get(cache_key)
            if cached_value is not None:
                logger.debug(
                    f"Cache hit for setting '{setting_key}': "
                    f"{redact_setting_value(setting_key, cached_value)}"
                )
                return cached_value

            # Step 2: Cache miss - read from database
            logger.debug(f"Cache miss for setting '{setting_key}', reading from database")
            stmt = select(SystemSetting).where(
                SystemSetting.setting_key == setting_key,
                SystemSetting.is_active == True,
            )
            result = await self.db.execute(stmt)
            setting = result.scalar_one_or_none()

            if setting:
                # Found in database - cache it
                value = setting.setting_value
                await redis_client.setex(cache_key, 86400 * 365, value)  # Cache for 1 year
                logger.info(
                    f"Loaded setting '{setting_key}' from database: "
                    f"{redact_setting_value(setting_key, value)}"
                )
                return value

            # Step 3: Setting doesn't exist - create with default value
            logger.info(
                f"Setting '{setting_key}' not found, creating with default: "
                f"{redact_setting_value(setting_key, default_value)}"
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
            await redis_client.setex(cache_key, 86400 * 365, default_value)
            logger.info(
                f"Created and cached default setting '{setting_key}': "
                f"{redact_setting_value(setting_key, default_value)}"
            )
            return default_value

        except Exception as e:
            logger.error(f"Failed to get setting '{setting_key}': {e}")
            # Fallback to default value on error
            return default_value

    async def update_setting(
        self,
        setting_key: str,
        setting_value: str,
        updated_by: int | None = None,
        description: str | None = None,
    ) -> SystemSetting:
        """Update system setting in both database and Redis cache

        This ensures consistency between persistent storage and cache.
        Updates are atomic: database is updated first, then cache.

        Args:
            setting_key: The setting identifier
            setting_value: New value for the setting
            updated_by: ID of the user making the change (for audit trail)
            description: Optional description update

        Returns:
            The updated SystemSetting object

        Raises:
            ValueError: If setting_key doesn't exist
        """
        from src.utils.redis import get_redis_client

        redis_client = get_redis_client()
        cache_key = f"system:settings:{setting_key}"

        # Step 1: Update database
        stmt = select(SystemSetting).where(SystemSetting.setting_key == setting_key)
        result = await self.db.execute(stmt)
        setting = result.scalar_one_or_none()

        if not setting:
            raise ValueError(f"Setting '{setting_key}' does not exist")

        old_value = setting.setting_value
        setting.setting_value = setting_value
        if updated_by is not None:
            setting.updated_by = updated_by
        if description is not None:
            setting.description = description

        await self.db.commit()
        await self.db.refresh(setting)

        # The audit line is written before the cache refresh and independently of
        # it: the database is already committed, and a cache failure must not also
        # erase the record of who changed what.
        logger.info(
            f"Updated setting '{setting_key}': "
            f"'{redact_setting_value(setting_key, old_value)}' -> "
            f"'{redact_setting_value(setting_key, setting_value)}' (by user {updated_by})"
        )

        # Step 2: Update Redis cache
        try:
            await redis_client.setex(cache_key, 86400 * 365, setting_value)
        except Exception as e:
            logger.error(f"Failed to update Redis cache for setting '{setting_key}': {e}")
            # Database is already updated, so we continue but log the error

        return setting

    async def delete_setting(self, setting_key: str) -> bool:
        """Remove a setting, returning it to whatever supplies its default.

        The cache is dropped with the row: leaving a cached copy behind would
        keep answering with a value the database no longer holds.
        """
        from src.utils.redis import get_redis_client

        stmt = select(SystemSetting).where(SystemSetting.setting_key == setting_key)
        result = await self.db.execute(stmt)
        setting = result.scalar_one_or_none()

        if setting is None:
            return False

        await self.db.delete(setting)
        await self.db.commit()

        try:
            await get_redis_client().delete(f"system:settings:{setting_key}")
        except Exception as e:
            logger.error(f"Failed to clear Redis cache for setting '{setting_key}': {e}")

        logger.info(f"Deleted setting '{setting_key}'")
        return True
