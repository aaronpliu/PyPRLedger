from __future__ import annotations


"""Service for managing multi-reviewer pull request reviews"""

import json
import logging
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import and_, case, desc, exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.core.exceptions import ReviewNotFoundException
from src.core.repository_access import repository_pair_condition
from src.models.project_registry import ProjectRegistry
from src.models.pull_request import (
    PullRequestReviewAssignment,
    PullRequestReviewBase,
    PullRequestScore,
    UserPinnedReview,
)
from src.models.user import User
from src.schemas.notification import NotificationCreate
from src.schemas.review import (
    AnalyticsReviewerItem,
    AnalyticsReviewItem,
    AssignReviewerRequest,
    ReviewBaseResponse,
    ReviewWithAssignmentsResponse,
)
from src.services.insights_service import invalidate_insights_cache
from src.services.notification_service import NotificationService
from src.services.project_registry_service import ProjectRegistryService
from src.services.repository_access_service import RepositoryAccessService
from src.services.sse_broker import publish_stream_event
from src.utils.ai_review_utils import extract_issue_severities
from src.utils.metrics import MetricsCollector, metrics
from src.utils.redis import get_redis_client
from src.utils.timezone import get_current_time


logger = logging.getLogger(__name__)


class MultiReviewerService:
    """Service for managing reviews with multiple reviewers"""

    def __init__(
        self,
        metrics_collector: MetricsCollector | None = None,
        allowed_pairs: set[tuple[str, str]] | None = None,
    ):
        self.metrics = metrics_collector or metrics
        self._notification_service: NotificationService | None = None
        self._allowed_pairs = allowed_pairs

    @property
    def notification_service(self) -> NotificationService:
        """Lazy initialization of notification service"""
        if self._notification_service is None:
            try:
                from src.utils.redis import get_redis_client, init_redis

                # Try to initialize Redis if not already done
                try:
                    get_redis_client()
                except RuntimeError:
                    # Redis not initialized yet, try to initialize it
                    logger.info("Initializing Redis for notifications")
                    init_redis()

                self._notification_service = NotificationService()
            except Exception as e:
                # Redis not available, create service without caching
                logger.warning(f"Redis not available, notifications will work without caching: {e}")
                self._notification_service = NotificationService.__new__(NotificationService)
                self._notification_service.metrics = self.metrics

                # Mock redis client that does nothing
                class MockRedis:
                    async def get(self, key):
                        return None

                    async def setex(self, key, ttl, value):
                        pass

                    async def delete(self, key):
                        pass

                    async def incr(self, key):
                        pass

                    async def expireat(self, key, timestamp):
                        pass

                self._notification_service.redis_client = MockRedis()
        return self._notification_service

    async def get_reviews(
        self,
        db: AsyncSession,
        page: int = 1,
        page_size: int = 20,
        project_key: str | None = None,
        reviewer: str | None = None,
        visible_to_username: str | None = None,
        status: str | None = None,
        app_names: list[str] | None = None,
        pull_request_user: str | None = None,
        severity: str | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
        hide_archived: bool = False,
        pinned_only: bool = False,
        current_user_id: int | None = None,
        search_query: str | None = None,
    ) -> tuple[list[ReviewWithAssignmentsResponse], int]:
        """
        Get list of reviews with their assignments

        Args:
            db: Database session
            page: Page number (1-indexed)
            page_size: Number of items per page
            project_key: Filter by project key
            reviewer: Filter by reviewer username
            visible_to_username: Filter for visibility (PR author or reviewer)
            status: Filter by PR status
            app_names: List of app names to filter by (resolved via project_registry)
            pull_request_user: Filter by PR author username
            severity: Filter by AI issue severity (critical, high, medium, low)
            date_from: Filter reviews created after this date
            date_to: Filter reviews created before this date (inclusive)
            search_query: Search across PR ID, reviewer, project, repo

        Returns:
            Tuple of (reviews, total_count)
        """
        # Build base query
        stmt = select(PullRequestReviewBase).options(
            selectinload(PullRequestReviewBase.project),  # Load project for PR URL
            selectinload(PullRequestReviewBase.assignments).selectinload(
                PullRequestReviewAssignment.reviewer_rel
            ),
            selectinload(PullRequestReviewBase.assignments).selectinload(
                PullRequestReviewAssignment.assigned_by_rel
            ),
            selectinload(PullRequestReviewBase.pull_request_user_rel),
        )
        pair_condition = repository_pair_condition(
            PullRequestReviewBase.project_key,
            PullRequestReviewBase.repository_slug,
            self._allowed_pairs,
        )
        if pair_condition is not None:
            stmt = stmt.where(pair_condition)

        # Handle app_name filtering via registry lookup
        if app_names:
            # Get all (project_key, repository_slug) pairs for requested apps
            registry_query = select(
                ProjectRegistry.project_key,
                ProjectRegistry.repository_slug,
            ).where(ProjectRegistry.app_name.in_(app_names))
            registry_result = await db.execute(registry_query)
            project_repo_pairs = registry_result.all()

            if project_repo_pairs:
                # Build OR condition for all matching pairs
                app_conditions = [
                    and_(
                        PullRequestReviewBase.project_key == pk,
                        PullRequestReviewBase.repository_slug == rs,
                    )
                    for pk, rs in project_repo_pairs
                ]
                stmt = stmt.where(or_(*app_conditions))
            else:
                # No projects registered to these apps, return empty result
                return [], 0

        # Apply other filters
        if project_key:
            stmt = stmt.where(PullRequestReviewBase.project_key == project_key)
        if status:
            stmt = stmt.where(PullRequestReviewBase.pull_request_status == status)
        if pull_request_user:
            stmt = stmt.where(PullRequestReviewBase.pull_request_user == pull_request_user)
        if reviewer:
            # Check if filtering for unassigned (special value)
            if reviewer == "__unassigned__":
                # Show reviews with NO assignments at all
                stmt = stmt.where(
                    ~exists(
                        select(1).where(
                            PullRequestReviewAssignment.review_base_id == PullRequestReviewBase.id
                        )
                    )
                )
            else:
                # Filter by specific reviewer username
                stmt = stmt.join(PullRequestReviewBase.assignments).where(
                    PullRequestReviewAssignment.reviewer == reviewer
                )
        if visible_to_username:
            stmt = stmt.outerjoin(PullRequestReviewBase.assignments).where(
                or_(
                    PullRequestReviewBase.pull_request_user == visible_to_username,
                    PullRequestReviewAssignment.reviewer == visible_to_username,
                )
            )

        # Apply severity filter (check AI review issues in JSON field)
        if severity:
            stmt = stmt.where(
                func.JSON_CONTAINS(
                    PullRequestReviewBase.ai_suggestions,
                    json.dumps({"issues": [{"severity": severity}]}),
                )
            )

        # Apply date range filters
        if date_from:
            stmt = stmt.where(PullRequestReviewBase.created_date >= date_from)
        if date_to:
            # Add 1 day for inclusive end-of-day filtering
            adjusted_date_to = date_to + timedelta(days=1)
            stmt = stmt.where(PullRequestReviewBase.created_date < adjusted_date_to)

        # Apply pinned_only filter — only show reviews pinned by current user
        if pinned_only and current_user_id is not None:
            pinned_subquery = (
                select(UserPinnedReview.review_id)
                .where(UserPinnedReview.user_id == current_user_id)
                .subquery()
            )
            stmt = stmt.where(PullRequestReviewBase.id.in_(pinned_subquery))

        # Apply hide_archived filter — hide reviews where ALL assignees have completed
        if hide_archived:
            has_incomplete = (
                select(1)
                .where(
                    and_(
                        PullRequestReviewAssignment.review_base_id == PullRequestReviewBase.id,
                        PullRequestReviewAssignment.assignment_status != "completed",
                    )
                )
                .correlate(PullRequestReviewBase)
                .exists()
            )
            has_any_assignment = (
                select(1)
                .where(PullRequestReviewAssignment.review_base_id == PullRequestReviewBase.id)
                .correlate(PullRequestReviewBase)
                .exists()
            )
            # Keep reviews with incomplete assignments OR with no assignments at all
            stmt = stmt.where(or_(has_incomplete, ~has_any_assignment))

        # Apply search_query filter (search across PR ID, project, repo, reviewer)
        if search_query:
            search_term = f"%{search_query.lower()}%"
            stmt = stmt.where(
                or_(
                    PullRequestReviewBase.pull_request_id.ilike(search_term),
                    PullRequestReviewBase.project_key.ilike(search_term),
                    PullRequestReviewBase.repository_slug.ilike(search_term),
                    exists(
                        select(1).where(
                            and_(
                                PullRequestReviewAssignment.review_base_id
                                == PullRequestReviewBase.id,
                                PullRequestReviewAssignment.reviewer.ilike(search_term),
                            )
                        )
                    ),
                )
            )

        # Get total count
        count_stmt = select(func.count()).select_from(stmt.subquery())
        total_result = await db.execute(count_stmt)
        total = total_result.scalar() or 0

        # Apply pagination with priority sorting: a review nobody has been put on
        # comes first. A reviewer who has been assigned but has not started yet is
        # still a reviewer - that is exactly what the automatic rules write - so the
        # test is whether the review carries any assignment at all, not how far
        # along one of them is.
        has_any_assignment = (
            select(1)
            .where(PullRequestReviewAssignment.review_base_id == PullRequestReviewBase.id)
            .correlate(PullRequestReviewBase)  # Explicitly correlate with outer query
            .exists()
        )

        priority_case = case(
            (~has_any_assignment, 0),  # Nobody assigned = priority 0
            else_=1,  # Someone assigned = priority 1
        )

        stmt = stmt.order_by(priority_case, desc(PullRequestReviewBase.created_date))
        stmt = stmt.offset((page - 1) * page_size).limit(page_size)

        result = await db.execute(stmt)
        bases = result.scalars().unique().all()

        # Collect unique project-repo pairs for batch app_name resolution
        project_repo_pairs = [(base.project_key, base.repository_slug) for base in bases]

        # Batch resolve app_names
        registry_service = ProjectRegistryService()
        app_name_mapping = await registry_service.get_app_names_batch(project_repo_pairs, db)

        # If current_user_id provided, fetch pinned review IDs for this user
        pinned_ids: set[int] = set()
        if current_user_id is not None:
            try:
                pin_stmt = select(UserPinnedReview.review_id).where(
                    UserPinnedReview.user_id == current_user_id
                )
                pin_result = await db.execute(pin_stmt)
                pinned_ids = {row[0] for row in pin_result.all()}
            except Exception as e:
                logger.warning(f"Failed to fetch pinned reviews: {str(e)}")

        # Batch query which reviews have scores (by composite key)
        review_keys = {(b.pull_request_id, b.project_key, b.repository_slug) for b in bases}
        scored_keys: set[tuple[str, str, str]] = set()
        if review_keys:
            score_stmt = (
                select(
                    PullRequestScore.pull_request_id,
                    PullRequestScore.project_key,
                    PullRequestScore.repository_slug,
                )
                .where(PullRequestScore.active == True)  # noqa: E712
                .where(
                    or_(
                        *(
                            and_(
                                PullRequestScore.pull_request_id == pid,
                                PullRequestScore.project_key == pk,
                                PullRequestScore.repository_slug == rs,
                            )
                            for pid, pk, rs in review_keys
                        )
                    )
                )
                .distinct()
            )
            score_result = await db.execute(score_stmt)
            scored_keys = {(row[0], row[1], row[2]) for row in score_result.all()}

        # Convert to response models with app_name
        reviews = []
        for base in bases:
            # Get base dict from model
            base_dict = base.to_dict()

            # Add project information for PR URL generation
            if hasattr(base, "project") and base.project:
                base_dict["project"] = base.project.to_dict()

            # Add pull_request_user_info if available
            if base.pull_request_user_rel:
                base_dict["pull_request_user_info"] = {
                    "username": base.pull_request_user_rel.username,
                    "display_name": base.pull_request_user_rel.display_name,
                }

            # Process assignments
            assignments = []
            completed = 0
            pending = 0

            for assignment in base.assignments:
                assign_dict = assignment.to_dict()

                # Add reviewer info
                if assignment.reviewer_rel:
                    assign_dict["reviewer_info"] = {
                        "username": assignment.reviewer_rel.username,
                        "display_name": assignment.reviewer_rel.display_name,
                    }

                # Add assigned_by info
                if assignment.assigned_by_rel:
                    assign_dict["assigned_by_info"] = {
                        "username": assignment.assigned_by_rel.username,
                        "display_name": assignment.assigned_by_rel.display_name,
                    }

                assignments.append(assign_dict)

                if assignment.assignment_status == "completed":
                    completed += 1
                else:
                    pending += 1

            # Add app_name from project registry
            pair_key = (base.project_key, base.repository_slug)
            base_dict["app_name"] = app_name_mapping.get(pair_key, "Unknown")

            # Add is_pinned_by_me flag
            base_dict["is_pinned_by_me"] = base.id in pinned_ids

            # Check if this review has any scores
            has_scores = (
                base.pull_request_id,
                base.project_key,
                base.repository_slug,
            ) in scored_keys

            # Create response object
            review_response = ReviewWithAssignmentsResponse(
                **base_dict,
                reviewers=assignments,
                total_reviewers=len(assignments),
                completed_reviewers=completed,
                pending_reviewers=pending,
                has_scores=has_scores,
            )
            reviews.append(review_response)

        return reviews, total

    async def get_analytics_reviews(
        self,
        db: AsyncSession,
        page: int = 1,
        page_size: int = 1000,
        project_key: str | None = None,
        reviewer: str | None = None,
        app_names: list[str] | None = None,
        pull_request_user: str | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
    ) -> tuple[list[AnalyticsReviewItem], int]:
        """Fetch slim review records for analytics aggregation.

        Returns the same filtered dataset as get_reviews(), but only the
        columns needed for chart aggregation — excluding heavy fields such as
        git_code_diff, the full ai_suggestions JSON and metadata — so that
        large result sets can be transferred in far fewer, larger pages.
        """
        # Project only the columns required for analytics aggregation
        stmt = select(
            PullRequestReviewBase.id,
            PullRequestReviewBase.pull_request_id,
            PullRequestReviewBase.project_key,
            PullRequestReviewBase.repository_slug,
            PullRequestReviewBase.source_branch,
            PullRequestReviewBase.target_branch,
            PullRequestReviewBase.pull_request_status,
            PullRequestReviewBase.pull_request_user,
            PullRequestReviewBase.created_date,
            PullRequestReviewBase.ai_suggestions,
        )

        # Handle app_name filtering via registry lookup (mirrors get_reviews)
        if app_names:
            registry_query = select(
                ProjectRegistry.project_key,
                ProjectRegistry.repository_slug,
            ).where(ProjectRegistry.app_name.in_(app_names))
            registry_result = await db.execute(registry_query)
            project_repo_pairs = registry_result.all()

            if project_repo_pairs:
                app_conditions = [
                    and_(
                        PullRequestReviewBase.project_key == pk,
                        PullRequestReviewBase.repository_slug == rs,
                    )
                    for pk, rs in project_repo_pairs
                ]
                stmt = stmt.where(or_(*app_conditions))
            else:
                return [], 0

        # Apply filters (mirrors get_reviews)
        if project_key:
            stmt = stmt.where(PullRequestReviewBase.project_key == project_key)
        if pull_request_user:
            stmt = stmt.where(PullRequestReviewBase.pull_request_user == pull_request_user)
        if reviewer:
            if reviewer == "__unassigned__":
                stmt = stmt.where(
                    ~exists(
                        select(1).where(
                            PullRequestReviewAssignment.review_base_id == PullRequestReviewBase.id
                        )
                    )
                )
            else:
                stmt = stmt.join(PullRequestReviewBase.assignments).where(
                    PullRequestReviewAssignment.reviewer == reviewer
                )
        if date_from:
            stmt = stmt.where(PullRequestReviewBase.created_date >= date_from)
        if date_to:
            stmt = stmt.where(PullRequestReviewBase.created_date < date_to + timedelta(days=1))

        # Total count
        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = (await db.execute(count_stmt)).scalar() or 0

        # Stable ordering for pagination (id tiebreaker keeps pages consistent)
        stmt = stmt.order_by(
            desc(PullRequestReviewBase.created_date),
            desc(PullRequestReviewBase.id),
        )
        stmt = stmt.offset((page - 1) * page_size).limit(page_size)

        rows = (await db.execute(stmt)).all()
        if not rows:
            return [], total

        review_base_ids = [row.id for row in rows]

        # Batch load assignments (reviewer + display name + status only)
        assign_stmt = (
            select(
                PullRequestReviewAssignment.review_base_id,
                PullRequestReviewAssignment.reviewer,
                PullRequestReviewAssignment.assignment_status,
                User.username.label("user_username"),
                User.display_name.label("user_display_name"),
            )
            .outerjoin(User, User.username == PullRequestReviewAssignment.reviewer)
            .where(PullRequestReviewAssignment.review_base_id.in_(review_base_ids))
        )
        assign_rows = (await db.execute(assign_stmt)).all()

        assignments_by_base: dict[int, list[AnalyticsReviewerItem]] = {}
        for assign_row in assign_rows:
            base_id = assign_row.review_base_id
            reviewer_name = assign_row.reviewer
            reviewer_info = None
            if reviewer_name:
                reviewer_info = {
                    "username": reviewer_name,
                    "display_name": assign_row.user_display_name,
                }
            assignments_by_base.setdefault(base_id, []).append(
                AnalyticsReviewerItem(
                    reviewer=reviewer_name,
                    reviewer_info=reviewer_info,
                    assignment_status=assign_row.assignment_status or "assigned",
                )
            )

        # Batch resolve app names
        project_repo_pairs = [(row.project_key, row.repository_slug) for row in rows]
        registry_service = ProjectRegistryService()
        app_name_mapping = await registry_service.get_app_names_batch(project_repo_pairs, db)

        # Batch check which reviews have active scores
        review_keys = {(row.pull_request_id, row.project_key, row.repository_slug) for row in rows}
        scored_keys: set[tuple[str, str, str]] = set()
        if review_keys:
            score_stmt = (
                select(
                    PullRequestScore.pull_request_id,
                    PullRequestScore.project_key,
                    PullRequestScore.repository_slug,
                )
                .where(PullRequestScore.active == True)  # noqa: E712
                .where(
                    or_(
                        *(
                            and_(
                                PullRequestScore.pull_request_id == pid,
                                PullRequestScore.project_key == pk,
                                PullRequestScore.repository_slug == rs,
                            )
                            for pid, pk, rs in review_keys
                        )
                    )
                )
                .distinct()
            )
            score_result = await db.execute(score_stmt)
            scored_keys = {(row[0], row[1], row[2]) for row in score_result.all()}

        # Assemble slim items
        items: list[AnalyticsReviewItem] = []
        for row in rows:
            pair_key = (row.project_key, row.repository_slug)
            review_key = (row.pull_request_id, row.project_key, row.repository_slug)
            items.append(
                AnalyticsReviewItem(
                    id=row.id,
                    pull_request_id=row.pull_request_id,
                    project_key=row.project_key,
                    repository_slug=row.repository_slug,
                    app_name=app_name_mapping.get(pair_key, "Unknown"),
                    pull_request_user=row.pull_request_user,
                    source_branch=row.source_branch,
                    target_branch=row.target_branch,
                    pull_request_status=row.pull_request_status,
                    created_date=row.created_date,
                    has_scores=review_key in scored_keys,
                    issue_severities=self._extract_issue_severities(row.ai_suggestions),
                    reviewers=assignments_by_base.get(row.id, []),
                )
            )

        return items, total

    @staticmethod
    def _extract_issue_severities(ai_suggestions: dict[str, Any] | None) -> list[str]:
        """Extract issue severity strings from AI suggestions (keeps payload slim)"""
        return extract_issue_severities(ai_suggestions)

    async def get_review_by_id(
        self, db: AsyncSession, review_id: int
    ) -> ReviewWithAssignmentsResponse:
        """Get a single review with all assignments"""
        stmt = (
            select(PullRequestReviewBase)
            .options(
                selectinload(PullRequestReviewBase.project),  # Load project for PR URL
                selectinload(PullRequestReviewBase.assignments).selectinload(
                    PullRequestReviewAssignment.reviewer_rel
                ),
                selectinload(PullRequestReviewBase.assignments).selectinload(
                    PullRequestReviewAssignment.assigned_by_rel
                ),
                selectinload(PullRequestReviewBase.pull_request_user_rel),
            )
            .where(PullRequestReviewBase.id == review_id)
        )

        result = await db.execute(stmt)
        base = result.scalar_one_or_none()

        if not base:
            raise ReviewNotFoundException(review_id=str(review_id))
        if (
            self._allowed_pairs is not None
            and (
                base.project_key,
                base.repository_slug,
            )
            not in self._allowed_pairs
        ):
            raise ReviewNotFoundException(review_id=str(review_id))

        response = self._base_to_response(base)

        # Check if this review has any scores
        score_stmt = (
            select(func.count())
            .select_from(PullRequestScore)
            .where(
                and_(
                    PullRequestScore.pull_request_id == base.pull_request_id,
                    PullRequestScore.project_key == base.project_key,
                    PullRequestScore.repository_slug == base.repository_slug,
                    PullRequestScore.active == True,  # noqa: E712
                )
            )
        )
        score_count = (await db.execute(score_stmt)).scalar() or 0
        response.has_scores = score_count > 0

        return response

    async def create_review_base(
        self, db: AsyncSession, review_data: dict[str, Any]
    ) -> ReviewBaseResponse:
        """Create a new review base record"""
        base = PullRequestReviewBase(**review_data)
        db.add(base)
        await db.flush()
        await db.refresh(base)

        return ReviewBaseResponse.model_validate(base)

    async def assign_reviewer(
        self,
        db: AsyncSession,
        review_base_id: int,
        assignment_data: AssignReviewerRequest,
        assigned_by: str | None = None,
        granted_by_id: int | None = None,
    ) -> dict[str, Any]:
        """Assign a reviewer to a review"""
        # The reviewer must be able to see the repository they are assigned to.
        # Grant it (idempotent) to the git user and any linked system user, the
        # same mechanism that grants a PR author its repository; otherwise the
        # assignment would succeed but stay invisible in the reviewer's tasks.
        base_result = await db.execute(
            select(
                PullRequestReviewBase.project_key,
                PullRequestReviewBase.repository_slug,
            ).where(PullRequestReviewBase.id == review_base_id)
        )
        base_row = base_result.first()
        if not base_row:
            raise ReviewNotFoundException(review_id=str(review_base_id))
        await RepositoryAccessService(db).ensure_author_grants(
            project_key=base_row.project_key,
            repository_slug=base_row.repository_slug,
            username=assignment_data.reviewer,
            granted_by=granted_by_id,
        )

        # Check if assignment already exists
        stmt = select(PullRequestReviewAssignment).where(
            and_(
                PullRequestReviewAssignment.review_base_id == review_base_id,
                PullRequestReviewAssignment.reviewer == assignment_data.reviewer,
            )
        )
        result = await db.execute(stmt)
        existing = result.scalar_one_or_none()

        if existing:
            return {"message": "Reviewer already assigned", "assignment": existing.to_dict()}

        # Create new assignment
        assignment = PullRequestReviewAssignment(
            review_base_id=review_base_id,
            reviewer=assignment_data.reviewer,
            assigned_by=assigned_by,
            assigned_date=get_current_time(),
            assignment_status=assignment_data.assignment_status,
        )
        db.add(assignment)
        await db.flush()
        await db.refresh(assignment)

        # Load reviewer info
        await db.refresh(assignment, ["reviewer_rel"])

        # Dispatch notification (synchronous to ensure it completes before returning)
        try:
            await self._dispatch_review_assigned_notification(
                db=db,
                reviewer_username=assignment_data.reviewer,
                review_base_id=review_base_id,
                assigned_by=assigned_by,
            )
        except Exception as e:
            # Log error but don't fail the assignment
            logger.error(f"Failed to dispatch notification: {e}", exc_info=True)

        return {
            "message": "Reviewer assigned successfully",
            "assignment": assignment.to_dict(),
        }

    async def remove_reviewer(self, db: AsyncSession, review_base_id: int, reviewer: str) -> bool:
        """Remove a reviewer assignment"""
        stmt = select(PullRequestReviewAssignment).where(
            and_(
                PullRequestReviewAssignment.review_base_id == review_base_id,
                PullRequestReviewAssignment.reviewer == reviewer,
            )
        )
        result = await db.execute(stmt)
        assignment = result.scalar_one_or_none()

        if not assignment:
            return False

        await db.delete(assignment)
        return True

    async def update_assignment_status(
        self,
        db: AsyncSession,
        assignment_id: int,
        status: str,
        comments: str | None = None,
    ) -> dict[str, Any]:
        """Update assignment status"""
        stmt = select(PullRequestReviewAssignment).where(
            PullRequestReviewAssignment.id == assignment_id
        )
        result = await db.execute(stmt)
        assignment = result.scalar_one_or_none()

        if not assignment:
            raise ReviewNotFoundException(review_id=str(assignment_id))

        assignment.assignment_status = status
        if comments is not None:
            assignment.reviewer_comments = comments
        assignment.updated_date = get_current_time()

        await db.flush()
        await db.refresh(assignment)

        # The status moved without a review being written, so the review events
        # alone would leave a watching page stale; say so under its own name.
        base_result = await db.execute(
            select(PullRequestReviewBase).where(
                PullRequestReviewBase.id == assignment.review_base_id
            )
        )
        base = base_result.scalar_one_or_none()
        if base:
            await publish_stream_event(
                "assignment_updated",
                payload={
                    "review_id": base.id,
                    "project_key": base.project_key,
                    "repository_slug": base.repository_slug,
                    "pull_request_id": base.pull_request_id,
                    "created_date": base.created_date,
                },
            )
            # The reading is stale the moment this status lands; clear the cache
            # so the refetch the event triggers comes back with it.
            await invalidate_insights_cache(
                get_redis_client(), base.project_key, base.repository_slug
            )

        # Dispatch notification if assignment is completed
        if status == "completed":
            try:
                await self._dispatch_review_completed_notification(
                    db=db,
                    assignment=assignment,
                )
            except Exception as e:
                logger.error(f"Failed to dispatch completion notification: {e}", exc_info=True)

        return {"message": "Status updated", "assignment": assignment.to_dict()}

    async def delete_review(self, db: AsyncSession, review_base_id: int) -> bool:
        """Delete a review and all its assignments (cascade)"""
        stmt = select(PullRequestReviewBase).where(PullRequestReviewBase.id == review_base_id)
        result = await db.execute(stmt)
        base = result.scalar_one_or_none()

        if not base:
            return False

        await db.delete(base)  # Cascade will delete assignments
        return True

    def _base_to_response(self, base: PullRequestReviewBase) -> ReviewWithAssignmentsResponse:
        """Convert base model to response with assignments"""
        base_dict = base.to_dict()

        # Add project information for PR URL generation
        if hasattr(base, "project") and base.project:
            base_dict["project"] = base.project.to_dict()

        if base.pull_request_user_rel:
            base_dict["pull_request_user_info"] = {
                "username": base.pull_request_user_rel.username,
                "display_name": base.pull_request_user_rel.display_name,
            }

        # Process assignments
        assignments = []
        completed = 0
        pending = 0

        for assignment in base.assignments:
            assign_dict = assignment.to_dict()

            # Add reviewer info
            if assignment.reviewer_rel:
                assign_dict["reviewer_info"] = {
                    "username": assignment.reviewer_rel.username,
                    "display_name": assignment.reviewer_rel.display_name,
                }

            # Add assigned_by info
            if assignment.assigned_by_rel:
                assign_dict["assigned_by_info"] = {
                    "username": assignment.assigned_by_rel.username,
                    "display_name": assignment.assigned_by_rel.display_name,
                }

            assignments.append(assign_dict)

            if assignment.assignment_status == "completed":
                completed += 1
            else:
                pending += 1

        return ReviewWithAssignmentsResponse(
            **base_dict,
            reviewers=assignments,
            total_reviewers=len(assignments),
            completed_reviewers=completed,
            pending_reviewers=pending,
        )

    async def _dispatch_review_assigned_notification(
        self,
        db: AsyncSession,
        reviewer_username: str,
        review_base_id: int,
        assigned_by: str | None = None,
    ) -> None:
        """Dispatch notification when a reviewer is assigned (async, non-blocking)"""
        try:
            # Get review base info
            stmt = select(PullRequestReviewBase).where(PullRequestReviewBase.id == review_base_id)
            result = await db.execute(stmt)
            review_base = result.scalar_one_or_none()

            if not review_base:
                logger.warning(f"Review base {review_base_id} not found for notification")
                return

            # Create notification
            notification_data = NotificationCreate(
                user_id=reviewer_username,
                type="review_assigned",
                title=f"New Review Assigned: PR #{review_base.pull_request_id}",
                message=(
                    f"You have been assigned to review PR #{review_base.pull_request_id} "
                    f"in {review_base.project_key}/{review_base.repository_slug}"
                ),
                related_id=str(review_base.pull_request_id),
                related_type="pull_request",
                priority="high",
                channel="email",
                email_details={
                    "Pull request": f"#{review_base.pull_request_id}",
                    "Project": review_base.project_key,
                    "Repository": review_base.repository_slug,
                    "Reviewer": reviewer_username,
                    **({"Assigned by": assigned_by} if assigned_by else {}),
                },
            )

            await self.notification_service.create_notification(
                db=db, notification_data=notification_data
            )

            logger.info(
                f"Notification dispatched: reviewer={reviewer_username}, "
                f"pr_id={review_base.pull_request_id}"
            )
        except Exception as e:
            # Don't fail the assignment if notification fails
            logger.error(f"Failed to dispatch review assignment notification: {e}", exc_info=True)

    async def _dispatch_review_completed_notification(
        self,
        db: AsyncSession,
        assignment: PullRequestReviewAssignment,
    ) -> None:
        """Dispatch notification when a reviewer completes their assignment (async, non-blocking)"""
        try:
            # Get review base info
            stmt = select(PullRequestReviewBase).where(
                PullRequestReviewBase.id == assignment.review_base_id
            )
            result = await db.execute(stmt)
            review_base = result.scalar_one_or_none()

            if not review_base:
                logger.warning(
                    f"Review base {assignment.review_base_id} not found for notification"
                )
                return

            # Notify the PR author (if we can determine who created the PR)
            # For now, we'll notify all other reviewers on this PR
            stmt = (
                select(PullRequestReviewAssignment)
                .where(PullRequestReviewAssignment.review_base_id == assignment.review_base_id)
                .where(PullRequestReviewAssignment.reviewer != assignment.reviewer)
            )
            result = await db.execute(stmt)
            other_assignments = result.scalars().all()

            # Also notify review admins (we'd need to query for users with review_admin role)
            # For simplicity, just notify other reviewers for now

            for other_assignment in other_assignments:
                notification_data = NotificationCreate(
                    user_id=other_assignment.reviewer,
                    type="review_completed",
                    title=f"Review Completed: PR #{review_base.pull_request_id}",
                    message=(
                        f"{assignment.reviewer} has completed their review of PR #{review_base.pull_request_id} "
                        f"in {review_base.project_key}/{review_base.repository_slug}"
                    ),
                    related_id=str(review_base.pull_request_id),
                    related_type="pull_request",
                    priority="normal",
                    channel="email",
                    email_details={
                        "Pull request": f"#{review_base.pull_request_id}",
                        "Project": review_base.project_key,
                        "Repository": review_base.repository_slug,
                        "Completed by": assignment.reviewer,
                    },
                )

                await self.notification_service.create_notification(
                    db=db, notification_data=notification_data
                )

            logger.info(
                f"Notification dispatched: {len(other_assignments)} reviewers notified, "
                f"completed_by={assignment.reviewer}, pr_id={review_base.pull_request_id}"
            )
        except Exception as e:
            # Don't fail the status update if notification fails
            logger.error(f"Failed to dispatch review completion notification: {e}", exc_info=True)
