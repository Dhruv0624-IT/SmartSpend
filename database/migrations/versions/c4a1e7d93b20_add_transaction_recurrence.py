"""add automatic recurrence to transactions

Adds three optional columns, so existing rows and existing data are not
changed in any way:

* recurrence                  - "weekly", "monthly" or "yearly" (or empty)
* recurrence_generated_until  - copies have been created up to this date
* recurring_parent_id         - on a generated copy, the original transaction

Revision ID: c4a1e7d93b20
Revises: ba2db964ee52
Create Date: 2026-12-11 10:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "c4a1e7d93b20"
down_revision: Union[str, Sequence[str], None] = "ba2db964ee52"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "transactions",
        sa.Column("recurrence", sa.String(length=10), nullable=True),
    )
    op.add_column(
        "transactions",
        sa.Column("recurrence_generated_until", sa.DateTime(), nullable=True),
    )
    op.add_column(
        "transactions",
        sa.Column("recurring_parent_id", sa.Integer(), nullable=True),
    )
    op.create_index(
        op.f("ix_transactions_recurring_parent_id"),
        "transactions",
        ["recurring_parent_id"],
        unique=False,
    )
    op.create_foreign_key(
        "fk_transactions_recurring_parent_id",
        "transactions",
        "transactions",
        ["recurring_parent_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_transactions_recurring_parent_id", "transactions", type_="foreignkey"
    )
    op.drop_index(
        op.f("ix_transactions_recurring_parent_id"), table_name="transactions"
    )
    op.drop_column("transactions", "recurring_parent_id")
    op.drop_column("transactions", "recurrence_generated_until")
    op.drop_column("transactions", "recurrence")
