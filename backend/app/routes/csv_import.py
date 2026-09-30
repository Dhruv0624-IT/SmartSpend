import io

import pandas as pd
from fastapi import APIRouter, Depends, File, UploadFile, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.dependencies import get_current_user
from backend.app.models import User, Transaction, Category


router = APIRouter(
    prefix="/import",
    tags=["CSV Import"]
)


@router.post("/csv")
async def import_csv(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # Check file extension
    if not file.filename.lower().endswith(".csv"):
        raise HTTPException(
            status_code=400,
            detail="Only CSV files are allowed"
        )

    # Read uploaded file
    contents = await file.read()

    try:
        text = contents.decode("utf-8-sig")

        df = pd.read_csv(
            io.StringIO(text),
            sep=","
        )

        # Remove unwanted index columns
        df = df.loc[
            :,
            ~df.columns.astype(str).str.lower().str.startswith("unnamed")
        ]

        # Clean column names
        df.columns = (
            df.columns
            .astype(str)
            .str.strip()
            .str.lower()
        )

    except Exception as e:
        raise HTTPException(
            status_code=400,
            detail=f"Unable to read CSV file: {str(e)}"
        )

    # Required columns
    required_columns = [
        "amount",
        "transaction_type",
        "transaction_date",
        "category"
    ]

    missing_columns = [
        column
        for column in required_columns
        if column not in df.columns
    ]

    if missing_columns:
        raise HTTPException(
            status_code=400,
            detail={
                "message": "Missing required columns",
                "missing_columns": missing_columns,
                "detected_columns": list(df.columns)
            }
        )

    # Validate transaction types
    allowed_types = ["income", "expense"]

    df["transaction_type"] = (
        df["transaction_type"]
        .astype(str)
        .str.strip()
        .str.lower()
    )

    invalid_types = df[
        ~df["transaction_type"].isin(allowed_types)
    ]

    if not invalid_types.empty:
        raise HTTPException(
            status_code=400,
            detail="transaction_type must be either 'income' or 'expense'"
        )

    # Convert amount to numeric
    df["amount"] = pd.to_numeric(
        df["amount"],
        errors="coerce"
    )

    if df["amount"].isna().any():
        raise HTTPException(
            status_code=400,
            detail="Amount contains invalid values"
        )

    if (df["amount"] <= 0).any():
        raise HTTPException(
            status_code=400,
            detail="Amount must be greater than 0"
        )

    # Convert transaction date
    df["transaction_date"] = pd.to_datetime(
        df["transaction_date"],
        errors="coerce"
    )

    if df["transaction_date"].isna().any():
        raise HTTPException(
            status_code=400,
            detail="transaction_date contains invalid dates"
        )

    # Clean category names
    df["category"] = (
        df["category"]
        .astype(str)
        .str.strip()
    )

    # Optional columns
    optional_columns = [
        "description",
        "merchant",
        "payment_method"
    ]

    for column in optional_columns:
        if column not in df.columns:
            df[column] = None

    # Get user's categories
    user_categories = db.scalars(
        select(Category).where(
            Category.user_id == current_user.id
        )
    ).all()

    category_map = {
        category.name.strip().lower(): category.id
        for category in user_categories
    }

    # Check that all CSV categories exist
    missing_categories = []

    for category_name in df["category"].unique():
        category_key = str(category_name).strip().lower()

        if category_key not in category_map:
            missing_categories.append(str(category_name))

    if missing_categories:
        raise HTTPException(
            status_code=400,
            detail={
                "message": "One or more categories do not exist",
                "missing_categories": missing_categories
            }
        )

    # Create transaction records
    transactions = []

    for _, row in df.iterrows():

        category_key = str(row["category"]).strip().lower()
        category_id = category_map[category_key]

        transaction = Transaction(
            user_id=current_user.id,
            category_id=category_id,
            amount=float(row["amount"]),
            transaction_type=row["transaction_type"],
            description=(
                None
                if pd.isna(row["description"])
                else str(row["description"])
            ),
            merchant=(
                None
                if pd.isna(row["merchant"])
                else str(row["merchant"])
            ),
            transaction_date=row["transaction_date"].to_pydatetime(),
            payment_method=(
                None
                if pd.isna(row["payment_method"])
                else str(row["payment_method"])
            ),
            is_recurring=False
        )

        transactions.append(transaction)

    # Save transactions to database
    try:
        db.add_all(transactions)
        db.commit()

    except Exception:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Failed to save imported transactions"
        )

    return {
        "message": "CSV imported successfully",
        "filename": file.filename,
        "imported_rows": len(transactions),
        "user_id": current_user.id,
        "categories_mapped": True
    }