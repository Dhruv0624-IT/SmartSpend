from datetime import datetime

from sqlalchemy import String, DateTime, Numeric, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.database import Base
from backend.app.utils import utcnow


class Forecast(Base):
    __tablename__ = "forecasts"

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

    forecast_date: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False
    )

    predicted_amount: Mapped[float] = mapped_column(
        Numeric(12, 2),
        nullable=False
    )

    model_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    confidence_score: Mapped[float | None] = mapped_column(
        Numeric(5, 2),
        nullable=True
    )

    # Model evaluation metrics
    mae: Mapped[float | None] = mapped_column(
        Numeric(12, 2),
        nullable=True
    )

    rmse: Mapped[float | None] = mapped_column(
        Numeric(12, 2),
        nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=utcnow,
        nullable=False
    )