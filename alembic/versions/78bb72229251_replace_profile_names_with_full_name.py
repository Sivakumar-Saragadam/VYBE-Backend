"""replace profile names with full name

Revision ID: 78bb72229251
Revises: dd07fc6975b9
Create Date: 2026-09-15 23:53:44.240523

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "78bb72229251"
down_revision: Union[str, Sequence[str], None] = "dd07fc6975b9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "user_profiles",
        sa.Column(
            "full_name",
            sa.String(length=200),
            nullable=False,
        ),
    )

    op.drop_column(
        "user_profiles",
        "first_name",
    )

    op.drop_column(
        "user_profiles",
        "last_name",
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.add_column(
        "user_profiles",
        sa.Column(
            "first_name",
            sa.String(length=100),
            nullable=False,
        ),
    )

    op.add_column(
        "user_profiles",
        sa.Column(
            "last_name",
            sa.String(length=100),
            nullable=True,
        ),
    )

    op.drop_column(
        "user_profiles",
        "full_name",
    )