"""Detach notification.user_id from the business user table

A notification is addressed to a username, but that username may name either a
business user synced from a git provider or a login account in ``auth_user``.
The foreign key to ``user.username`` only admitted the first, so the admin
"send test email" action - which addresses the caller's login account - failed
with error 1452 whenever that account had never been synced from a provider.

The column stays a username; only the constraint goes. Recipients are looked up
where one is actually needed (the email address), and both deletion paths now
remove their own notification rows, since the database no longer cascades.

Revision ID: 042
Revises: 041
Create Date: 2026-12-09 00:00:00.000000
"""

from collections.abc import Sequence

from alembic import op


# revision identifiers, used by Alembic.
revision: str = "042"
down_revision: str | None = "041"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


TABLE = "notification"
# The only foreign key 018 put on this table, so MySQL named it ibfk_1.
RECIPIENT_CONSTRAINT = "notification_ibfk_1"
RESTORED_CONSTRAINT = "fk_notification_user_username"


def upgrade() -> None:
    """Drop the constraint; the column keeps holding the recipient username."""
    op.drop_constraint(RECIPIENT_CONSTRAINT, TABLE, type_="foreignkey")


def downgrade() -> None:
    """Restore the constraint over the rows that can still satisfy it.

    Rows addressed to a login account with no business user cannot satisfy the
    constraint, and there is no business user to map them to, so they go.
    """
    op.execute(
        """DELETE n FROM notification n
           LEFT JOIN user u ON n.user_id = u.username
           WHERE u.username IS NULL"""
    )
    op.create_foreign_key(
        RESTORED_CONSTRAINT,
        TABLE,
        "user",
        ["user_id"],
        ["username"],
        ondelete="CASCADE",
    )
