"""create event favorites

Revision ID: 1fdd989f71f6
Revises: 78bb72229251
Create Date: 2026-10-05 15:57:54.626708

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "1fdd989f71f6"
down_revision: Union[str, Sequence[str], None] = "78bb72229251"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""

    op.create_table(
        "event_favorites",
        sa.Column(
            "id",
            sa.UUID(),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            sa.UUID(),
            nullable=False,
        ),
        sa.Column(
            "event_id",
            sa.UUID(),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["event_id"],
            ["events.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "user_id",
            "event_id",
            name="uq_event_favorites_user_event",
        ),
    )

    op.create_index(
        "ix_event_favorites_user_id",
        "event_favorites",
        ["user_id"],
    )

    op.create_index(
        "ix_event_favorites_event_id",
        "event_favorites",
        ["event_id"],
    )


def downgrade() -> None:
    """Downgrade schema."""

    op.drop_index(
        "ix_event_favorites_event_id",
        table_name="event_favorites",
    )

    op.drop_index(
        "ix_event_favorites_user_id",
        table_name="event_favorites",
    )

    op.drop_table("event_favorites")