"""create categories table

Revision ID: 1d2f931c6d66
Revises: e92118e5b872
Create Date: 2026-09-08 23:02:33.773969
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "1d2f931c6d66"
down_revision: Union[str, Sequence[str], None] = "e92118e5b872"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "categories",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("type", sa.String(length=20), nullable=False),
        sa.Column("icon", sa.String(length=50), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_index(
        op.f("ix_categories_id"),
        "categories",
        ["id"],
        unique=False,
    )

    op.create_index(
        op.f("ix_categories_user_id"),
        "categories",
        ["user_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_categories_user_id"),
        table_name="categories",
    )

    op.drop_index(
        op.f("ix_categories_id"),
        table_name="categories",
    )

    op.drop_table("categories")