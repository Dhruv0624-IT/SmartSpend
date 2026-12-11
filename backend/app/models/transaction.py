from datetime import datetime

from sqlalchemy import (
    String,
    DateTime,
    ForeignKey,
    Numeric,
    Boolean,
)
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.database import Base
from backend.app.utils import utcnow


class Transaction(Base):
    __tablename__ = "transactions"

    id: Mapped[int] = mapped_column(
        primary_key=True,
        index=True
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    category_id: Mapped[int | None] = mapped_column(
        ForeignKey("categories.id", ondelete="SET NULL"),
        nullable=True,
        index=True
    )

    amount: Mapped[float] = mapped_column(
        Numeric(12, 2),
        nullable=False
    )

    transaction_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False
    )

    description: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True
    )

    merchant: Mapped[str | None] = mapped_column(
        String(150),
        nullable=True
    )

    transaction_date: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False
    )

    payment_method: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True
    )

    is_recurring: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False
    )

    # --- Automatic repeating --------------------------------------------
    # "weekly", "monthly" or "yearly" on the ORIGINAL transaction (the
    # template). Empty means it does not repeat by itself.
    recurrence: Mapped[str | None] = mapped_column(
        String(10),
        nullable=True
    )

    # Copies are created up to this date. Moving forward only means a copy
    # that you delete is never created again.
    recurrence_generated_until: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True
    )

    # On a generated copy: the template it came from.
    recurring_parent_id: Mapped[int | None] = mapped_column(
        ForeignKey("transactions.id", ondelete="SET NULL"),
        nullable=True,
        index=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=utcnow,
        nullable=False
    )