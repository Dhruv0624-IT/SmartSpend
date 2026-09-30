from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.dependencies import get_current_user

from backend.app.models.forecast import Forecast
from backend.app.models.transaction import Transaction

from backend.app.schemas.forecast import (
    ForecastCreate,
    ForecastUpdate,
    ForecastResponse,
    ForecastGenerationResponse,
)

from ml.forecast_model import generate_forecast


router = APIRouter(
    prefix="/forecasts",
    tags=["Forecasts"]
)


# ============================================================
# GET ALL FORECASTS
# ============================================================

@router.get(
    "/",
    response_model=list[ForecastResponse]
)
def get_forecasts(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):

    forecasts = (
        db.query(Forecast)
        .filter(
            Forecast.user_id == current_user.id
        )
        .order_by(
            Forecast.forecast_date.asc()
        )
        .all()
    )

    return forecasts


# ============================================================
# GET SINGLE FORECAST
# ============================================================

@router.get(
    "/{forecast_id}",
    response_model=ForecastResponse
)
def get_forecast(
    forecast_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):

    forecast = (
        db.query(Forecast)
        .filter(
            Forecast.id == forecast_id,
            Forecast.user_id == current_user.id
        )
        .first()
    )

    if not forecast:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Forecast not found."
        )

    return forecast


# ============================================================
# CREATE FORECAST
# ============================================================

@router.post(
    "/",
    response_model=ForecastResponse,
    status_code=status.HTTP_201_CREATED
)
def create_forecast(
    forecast_data: ForecastCreate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):

    forecast = Forecast(
        user_id=current_user.id,
        category_id=forecast_data.category_id,
        forecast_date=forecast_data.forecast_date,
        predicted_amount=forecast_data.predicted_amount,
        model_name=forecast_data.model_name,
        confidence_score=forecast_data.confidence_score,
        mae=forecast_data.mae,
        rmse=forecast_data.rmse,
    )

    db.add(forecast)
    db.commit()
    db.refresh(forecast)

    return forecast


# ============================================================
# UPDATE FORECAST
# ============================================================

@router.put(
    "/{forecast_id}",
    response_model=ForecastResponse
)
def update_forecast(
    forecast_id: int,
    forecast_data: ForecastUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):

    forecast = (
        db.query(Forecast)
        .filter(
            Forecast.id == forecast_id,
            Forecast.user_id == current_user.id
        )
        .first()
    )

    if not forecast:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Forecast not found."
        )

    update_data = forecast_data.model_dump(
        exclude_unset=True
    )

    for field, value in update_data.items():
        setattr(
            forecast,
            field,
            value
        )

    db.commit()
    db.refresh(forecast)

    return forecast


# ============================================================
# DELETE FORECAST
# ============================================================

@router.delete(
    "/{forecast_id}"
)
def delete_forecast(
    forecast_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):

    forecast = (
        db.query(Forecast)
        .filter(
            Forecast.id == forecast_id,
            Forecast.user_id == current_user.id
        )
        .first()
    )

    if not forecast:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Forecast not found."
        )

    db.delete(forecast)
    db.commit()

    return {
        "message": "Forecast deleted successfully."
    }


# ============================================================
# GENERATE ML FORECAST
# ============================================================

@router.post(
    "/generate",
    response_model=ForecastGenerationResponse
)
def generate_ml_forecast(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):

    # --------------------------------------------------------
    # Get user's expense transactions
    # --------------------------------------------------------

    transactions = (
        db.query(Transaction)
        .filter(
            Transaction.user_id == current_user.id,
            Transaction.transaction_type == "expense"
        )
        .order_by(
            Transaction.transaction_date.asc()
        )
        .all()
    )

    # --------------------------------------------------------
    # Check transaction history
    # --------------------------------------------------------

    if not transactions:

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "No expense transactions found. "
                "Add some expenses before generating a forecast."
            )
        )

    # --------------------------------------------------------
    # Generate forecast
    # --------------------------------------------------------

    try:

        result = generate_forecast(
            transactions
        )

    except ValueError as error:

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error)
        )

    except Exception as error:

        print(
            "Forecast generation error:",
            error
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=(
                "An unexpected error occurred "
                "while generating the forecast."
            )
        )

    # --------------------------------------------------------
    # Save selected forecast
    # --------------------------------------------------------

    forecast = Forecast(

        user_id=current_user.id,

        category_id=None,

        forecast_date=
            result["forecast_date"],

        predicted_amount=
            result["predicted_amount"],

        model_name=
            result["model_name"],

        confidence_score=
            result["confidence_score"],

        mae=
            result["mae"],

        rmse=
            result["rmse"],

    )

    db.add(forecast)
    db.commit()
    db.refresh(forecast)

    # --------------------------------------------------------
    # Return complete response
    # --------------------------------------------------------

    return {

        "forecast": forecast,

        "model_comparison":
            result["model_comparison"],

        "message":
            result["message"]

    }