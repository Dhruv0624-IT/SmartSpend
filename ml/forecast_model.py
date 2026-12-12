# ============================================================
# SMARTSPEND - FORECASTING MODEL
# ============================================================

from datetime import timedelta

import numpy as np
import pandas as pd

from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    r2_score,
)
from sklearn.model_selection import TimeSeriesSplit


try:
    from xgboost import XGBRegressor

    XGBOOST_AVAILABLE = True

except ImportError:

    XGBOOST_AVAILABLE = False


# ============================================================
# FEATURE CREATION
# ============================================================

def create_features(df: pd.DataFrame) -> pd.DataFrame:

    data = df.copy()

    # --------------------------------------------------------
    # Convert transaction dates to datetime
    # --------------------------------------------------------

    data["transaction_date"] = pd.to_datetime(
        data["transaction_date"]
    )

    # --------------------------------------------------------
    # Normalize timestamps to midnight
    # --------------------------------------------------------

    data["transaction_date"] = (
        data["transaction_date"]
        .dt.normalize()
    )

    # --------------------------------------------------------
    # Sort transactions chronologically
    # --------------------------------------------------------

    data = (
        data
        .sort_values("transaction_date")
        .reset_index(drop=True)
    )

    # ========================================================
    # DAILY EXPENSE AGGREGATION
    # ========================================================

    daily = (
        data
        .groupby("transaction_date")["amount"]
        .sum()
        .reset_index()
    )

    # ========================================================
    # CREATE CONTINUOUS CALENDAR
    # ========================================================

    start_date = daily["transaction_date"].min()

    end_date = daily["transaction_date"].max()

    full_dates = pd.date_range(
        start=start_date,
        end=end_date,
        freq="D"
    )

    daily = (
        daily
        .set_index("transaction_date")
        .reindex(full_dates, fill_value=0)
        .rename_axis("transaction_date")
        .reset_index()
    )

    # ========================================================
    # ENSURE NUMERIC AMOUNT
    # ========================================================

    daily["amount"] = pd.to_numeric(
        daily["amount"],
        errors="coerce"
    ).fillna(0.0)

    # ========================================================
    # CALENDAR FEATURES
    # ========================================================

    daily["day_number"] = np.arange(
        len(daily)
    )

    daily["day_of_week"] = (
        daily["transaction_date"]
        .dt.dayofweek
    )

    daily["day_of_month"] = (
        daily["transaction_date"]
        .dt.day
    )

    daily["month"] = (
        daily["transaction_date"]
        .dt.month
    )

    daily["week_of_year"] = (
        daily["transaction_date"]
        .dt.isocalendar()
        .week
        .astype(int)
    )

    daily["is_weekend"] = (
        daily["day_of_week"] >= 5
    ).astype(int)

    # ========================================================
    # LAG FEATURES
    # ========================================================

    daily["lag_1"] = (
        daily["amount"]
        .shift(1)
    )

    daily["lag_2"] = (
        daily["amount"]
        .shift(2)
    )

    daily["lag_3"] = (
        daily["amount"]
        .shift(3)
    )

    daily["lag_7"] = (
        daily["amount"]
        .shift(7)
    )

    # ========================================================
    # ROLLING FEATURES
    # ========================================================

    daily["rolling_3"] = (
        daily["amount"]
        .shift(1)
        .rolling(3)
        .mean()
    )

    daily["rolling_7"] = (
        daily["amount"]
        .shift(1)
        .rolling(7)
        .mean()
    )

    # ========================================================
    # REMOVE ROWS WHERE FEATURES ARE UNAVAILABLE
    # ========================================================

    daily = (
        daily
        .dropna()
        .reset_index(drop=True)
    )

    return daily


# ============================================================
# RMSE
# ============================================================

def calculate_rmse(
    y_true,
    y_pred
):

    return float(
        np.sqrt(
            mean_squared_error(
                y_true,
                y_pred
            )
        )
    )


# ============================================================
# CONFIDENCE SCORE
# ============================================================

def calculate_confidence(
    y_true,
    y_pred
):

    # --------------------------------------------------------
    # Confidence cannot be meaningfully calculated with fewer
    # than 2 validation observations.
    # --------------------------------------------------------

    if len(y_true) < 2:

        return 0.0

    try:

        r2 = r2_score(
            y_true,
            y_pred
        )

        # ----------------------------------------------------
        # Convert R² into a simple presentation score.
        #
        # IMPORTANT:
        # This is NOT a probability of correctness.
        # ----------------------------------------------------

        confidence = max(
            0.0,
            min(
                100.0,
                r2 * 100
            )
        )

        return float(
            round(
                confidence,
                2
            )
        )

    except Exception:

        return 0.0


# ============================================================
# MODEL DEFINITIONS
# ============================================================

def build_models():

    models = {

        "Linear Regression":
            LinearRegression(),

        "Random Forest":
            RandomForestRegressor(

                n_estimators=200,

                max_depth=8,

                random_state=42,

                n_jobs=-1
            )
    }

    # --------------------------------------------------------
    # XGBoost
    # --------------------------------------------------------

    if XGBOOST_AVAILABLE:

        models[
            "XGBoost"
        ] = XGBRegressor(

            n_estimators=200,

            max_depth=5,

            learning_rate=0.05,

            subsample=0.8,

            colsample_bytree=0.8,

            objective="reg:squarederror",

            random_state=42,

            n_jobs=4
        )

    return models


# ============================================================
# VALIDATION FOLD COUNT
# ============================================================

def get_validation_splits(
    sample_count: int
):

    # --------------------------------------------------------
    # We want several chronological validation windows.
    #
    # For small datasets:
    #     2 folds
    #
    # For larger datasets:
    #     up to 3 folds
    #
    # TimeSeriesSplit guarantees that future observations are
    # never used to train a model before they are validated.
    # --------------------------------------------------------

    if sample_count < 5:

        raise ValueError(
            "Not enough historical data for "
            "time-series validation."
        )

    if sample_count >= 9:

        return 3

    return 2


# ============================================================
# MAIN FORECAST FUNCTION
# ============================================================

def generate_forecast(
    transactions,
    forecast_days=1
):

    # ========================================================
    # VALIDATE INPUT
    # ========================================================

    if (
        transactions is None
        or len(transactions) == 0
    ):

        raise ValueError(
            "No transaction data available for forecasting."
        )

    # ========================================================
    # CONVERT TRANSACTIONS TO DATAFRAME
    # ========================================================

    rows = []

    for transaction in transactions:

        rows.append(
            {
                "amount": float(
                    transaction.amount
                ),

                "transaction_type":
                    transaction.transaction_type,

                "transaction_date":
                    transaction.transaction_date
            }
        )

    df = pd.DataFrame(
        rows
    )

    # ========================================================
    # ONLY EXPENSES ARE USED
    # ========================================================

    df = df[
        df["transaction_type"]
        .astype(str)
        .str.lower()
        == "expense"
    ].copy()

    if df.empty:

        raise ValueError(
            "No expense transactions available for forecasting."
        )

    # ========================================================
    # CREATE FEATURES
    # ========================================================

    data = create_features(
        df
    )

    # ========================================================
    # MINIMUM DATA VALIDATION
    # ========================================================

    if len(data) < 5:

        # The first 7 days are used up building the "last week" features,
        # so the model needs at least 12 days of history in total.
        first_day = pd.to_datetime(df["transaction_date"]).min()
        last_day = pd.to_datetime(df["transaction_date"]).max()
        days_of_history = (last_day.normalize() - first_day.normalize()).days + 1

        raise ValueError(
            "Not enough historical expense data for time-series "
            f"forecasting. You have {days_of_history} day(s) of expense "
            "history; at least 12 days are needed. Please add more "
            "transactions or import your past statements."
        )

    # ========================================================
    # FEATURE COLUMNS
    # ========================================================

    feature_columns = [

        "day_number",

        "day_of_week",

        "day_of_month",

        "month",

        "week_of_year",

        "is_weekend",

        "lag_1",

        "lag_2",

        "lag_3",

        "lag_7",

        "rolling_3",

        "rolling_7"
    ]

    X = data[
        feature_columns
    ]

    y = data[
        "amount"
    ]

    # ========================================================
    # TIME-SERIES CROSS VALIDATION
    # ========================================================

    n_splits = get_validation_splits(
        len(data)
    )

    # --------------------------------------------------------
    # TimeSeriesSplit preserves chronological order.
    #
    # Example:
    #
    # Fold 1:
    # Train -> older data
    # Test  -> next period
    #
    # Fold 2:
    # Train -> older + previous validation period
    # Test  -> next period
    #
    # Fold 3:
    # Train -> even more history
    # Test  -> latest period
    #
    # This is more appropriate for forecasting than randomly
    # shuffling the data.
    # --------------------------------------------------------

    time_splitter = TimeSeriesSplit(
        n_splits=n_splits
    )

    # ========================================================
    # MODEL DEFINITIONS
    # ========================================================

    models = build_models()

    # ========================================================
    # MODEL VALIDATION RESULTS
    # ========================================================

    model_results = {}

    out_of_fold_predictions = {}

    # ========================================================
    # TRAIN + VALIDATE EACH MODEL
    # ========================================================

    for model_name, model_template in models.items():

        try:

            actual_values = []

            predicted_values = []

            fold_metrics = []

            # ------------------------------------------------
            # Each model gets a fresh model instance for every
            # fold to avoid carrying learned state between
            # validation windows.
            # ------------------------------------------------

            for (
                train_indices,
                validation_indices
            ) in time_splitter.split(X):

                X_train = X.iloc[
                    train_indices
                ]

                X_test = X.iloc[
                    validation_indices
                ]

                y_train = y.iloc[
                    train_indices
                ]

                y_test = y.iloc[
                    validation_indices
                ]

                # --------------------------------------------
                # Create a fresh model
                # --------------------------------------------

                model = build_models()[
                    model_name
                ]

                # --------------------------------------------
                # Train only on historical observations
                # --------------------------------------------

                model.fit(
                    X_train,
                    y_train
                )

                # --------------------------------------------
                # Predict the next chronological observations
                # --------------------------------------------

                predictions = model.predict(
                    X_test
                )

                # --------------------------------------------
                # Store predictions for combined validation
                # --------------------------------------------

                actual_values.extend(
                    y_test.tolist()
                )

                predicted_values.extend(
                    predictions.tolist()
                )

                # --------------------------------------------
                # Fold metrics
                # --------------------------------------------

                fold_mae = mean_absolute_error(
                    y_test,
                    predictions
                )

                fold_rmse = calculate_rmse(
                    y_test,
                    predictions
                )

                fold_metrics.append(
                    {
                        "mae": float(
                            fold_mae
                        ),

                        "rmse": float(
                            fold_rmse
                        )
                    }
                )

            # ==================================================
            # COMBINED OUT-OF-FOLD METRICS
            # ==================================================

            combined_mae = mean_absolute_error(
                actual_values,
                predicted_values
            )

            combined_rmse = calculate_rmse(
                actual_values,
                predicted_values
            )

            model_results[
                model_name
            ] = {

                "mae":
                    round(
                        float(
                            combined_mae
                        ),
                        2
                    ),

                "rmse":
                    round(
                        float(
                            combined_rmse
                        ),
                        2
                    ),

                "validation_folds":
                    len(fold_metrics),

                "validation_observations":
                    len(actual_values)
            }

            out_of_fold_predictions[
                model_name
            ] = {

                "actual":
                    actual_values,

                "predicted":
                    predicted_values
            }

        except Exception as error:

            print(
                f"Model failed: "
                f"{model_name}: {error}"
            )

    # ========================================================
    # ENSURE AT LEAST ONE MODEL WORKED
    # ========================================================

    if not model_results:

        raise ValueError(
            "All forecasting models failed."
        )

    # ========================================================
    # SELECT MODEL WITH LOWEST RMSE
    # ========================================================

    selected_model_name = min(

        model_results,

        key=lambda name:
            model_results[name]["rmse"]
    )

    selected_metrics = (
        model_results[
            selected_model_name
        ]
    )

    # ========================================================
    # COMBINED VALIDATION CONFIDENCE
    # ========================================================

    selected_predictions = (
        out_of_fold_predictions[
            selected_model_name
        ]
    )

    confidence_score = (
        calculate_confidence(

            selected_predictions[
                "actual"
            ],

            selected_predictions[
                "predicted"
            ]
        )
    )

    # ========================================================
    # RETRAIN SELECTED MODEL ON ALL AVAILABLE DATA
    # ========================================================

    final_models = build_models()

    final_model = final_models[
        selected_model_name
    ]

    final_model.fit(
        X,
        y
    )

    # ========================================================
    # BUILD FUTURE DATE
    # ========================================================

    last_date = (
        data["transaction_date"]
        .max()
    )

    future_date = (
        last_date
        +
        timedelta(
            days=forecast_days
        )
    )

    # ========================================================
    # LAST 7 DAYS
    # ========================================================

    last_amounts = list(
        data["amount"].tail(7)
    )

    if len(last_amounts) < 7:

        last_amounts = (
            [0.0]
            *
            (
                7
                -
                len(last_amounts)
            )
            +
            last_amounts
        )

    # ========================================================
    # FUTURE ROLLING FEATURES
    # ========================================================

    rolling_3 = float(
        np.mean(
            last_amounts[-3:]
        )
    )

    rolling_7 = float(
        np.mean(
            last_amounts[-7:]
        )
    )

    # ========================================================
    # FUTURE FEATURE ROW
    # ========================================================

    future_day_number = (
        len(data)
    )

    future_features = pd.DataFrame(
        [
            {

                "day_number":
                    future_day_number,

                "day_of_week":
                    future_date.dayofweek,

                "day_of_month":
                    future_date.day,

                "month":
                    future_date.month,

                "week_of_year":
                    int(
                        future_date
                        .isocalendar()
                        .week
                    ),

                "is_weekend":
                    int(
                        future_date.dayofweek
                        >= 5
                    ),

                "lag_1":
                    float(
                        last_amounts[-1]
                    ),

                "lag_2":
                    float(
                        last_amounts[-2]
                    ),

                "lag_3":
                    float(
                        last_amounts[-3]
                    ),

                "lag_7":
                    float(
                        last_amounts[-7]
                    ),

                "rolling_3":
                    rolling_3,

                "rolling_7":
                    rolling_7
            }
        ]
    )

    future_features = (
        future_features[
            feature_columns
        ]
    )

    # ========================================================
    # GENERATE FORECAST
    # ========================================================

    prediction = (
        final_model.predict(
            future_features
        )[0]
    )

    # ========================================================
    # PREVENT NEGATIVE PREDICTION
    # ========================================================

    prediction = max(
        0.0,
        float(prediction)
    )

    # ========================================================
    # VALIDATION INFORMATION
    # ========================================================

    validation_observations = (
        selected_metrics[
            "validation_observations"
        ]
    )

    validation_folds = (
        selected_metrics[
            "validation_folds"
        ]
    )

    # ========================================================
    # MESSAGE
    # ========================================================

    message = (
        f"{selected_model_name} was selected "
        f"based on the lowest validation RMSE. "
        f"Time-series cross-validation used "
        f"{validation_folds} validation fold(s) "
        f"and {validation_observations} "
        f"out-of-sample observation(s)."
    )

    # ========================================================
    # RESPONSE
    # ========================================================

    return {

        "predicted_amount":
            round(
                prediction,
                2
            ),

        "forecast_date":
            future_date.to_pydatetime(),

        "model_name":
            selected_model_name,

        "confidence_score":
            confidence_score,

        "mae":
            selected_metrics[
                "mae"
            ],

        "rmse":
            selected_metrics[
                "rmse"
            ],

        "model_comparison":
            model_results,

        "message":
            message
    }