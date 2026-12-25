"""add code purpose and attempts, event reports, user blocks

Revision ID: a3f1c9d27b54
Revises: 1fdd989f71f6
Create Date: 2026-12-25 18:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "a3f1c9d27b54"
down_revision: Union[str, Sequence[str], None] = "1fdd989f71f6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema.

    Everything is additive with server defaults, so the previous version of
    the API keeps working while this is rolled out.
    """
    op.add_column(
        "email_verifications",
        sa.Column(
            "purpose",
            sa.String(length=20),
            server_default="verify_email",
            nullable=False,
        ),
    )
    op.add_column(
        "email_verifications",
        sa.Column(
            "attempts",
            sa.Integer(),
            server_default="0",
            nullable=False,
        ),
    )

    op.create_table(
        "event_reports",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("reporter_id", sa.UUID(), nullable=False),
        sa.Column("event_id", sa.UUID(), nullable=False),
        sa.Column("reason", sa.String(length=50), nullable=False),
        sa.Column("details", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["reporter_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["event_id"], ["events.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "reporter_id",
            "event_id",
            name="uq_event_reports_reporter_event",
        ),
    )
    op.create_index("ix_event_reports_reporter_id", "event_reports", ["reporter_id"])
    op.create_index("ix_event_reports_event_id", "event_reports", ["event_id"])

    op.create_table(
        "user_blocks",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("blocker_id", sa.UUID(), nullable=False),
        sa.Column("blocked_id", sa.UUID(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["blocker_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["blocked_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "blocker_id",
            "blocked_id",
            name="uq_user_blocks_blocker_blocked",
        ),
    )
    op.create_index("ix_user_blocks_blocker_id", "user_blocks", ["blocker_id"])
    op.create_index("ix_user_blocks_blocked_id", "user_blocks", ["blocked_id"])


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("user_blocks")
    op.drop_table("event_reports")
    # Reset codes must not become valid email verification codes.
    op.execute("DELETE FROM email_verifications WHERE purpose <> 'verify_email'")
    op.drop_column("email_verifications", "attempts")
    op.drop_column("email_verifications", "purpose")
