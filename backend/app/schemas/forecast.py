# ============================================================
# SMARTSPEND - FORECAST SCHEMAS
# ============================================================

from datetime import datetime

from pydantic import BaseModel, ConfigDict


# ============================================================
# BASE FORECAST
# ============================================================

class ForecastBase(BaseModel):

    category_id: int | None = None

    forecast_date: datetime

    predicted_amount: float

    model_name: str

    confidence_score: float | None = None

    mae: float | None = None

    rmse: float | None = None


# ============================================================
# CREATE FORECAST
# ============================================================

class ForecastCreate(
    ForecastBase
):
    pass


# ============================================================
# UPDATE FORECAST
# ============================================================

class ForecastUpdate(BaseModel):

    category_id: int | None = None

    forecast_date: datetime | None = None

    predicted_amount: float | None = None

    model_name: str | None = None

    confidence_score: float | None = None

    mae: float | None = None

    rmse: float | None = None


# ============================================================
# FORECAST RESPONSE
# ============================================================

class ForecastResponse(
    ForecastBase
):

    id: int

    user_id: int

    created_at: datetime

    model_config = ConfigDict(
        from_attributes=True
    )


# ============================================================
# MODEL METRICS
# ============================================================

class ModelMetrics(BaseModel):

    mae: float

    rmse: float


# ============================================================
# ML FORECAST GENERATION RESPONSE
# ============================================================

class ForecastGenerationResponse(
    BaseModel
):

    forecast: ForecastResponse

    model_comparison: dict[
        str,
        ModelMetrics
    ]

    message: str