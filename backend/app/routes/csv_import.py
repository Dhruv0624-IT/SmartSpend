import io
import re
from collections import Counter

import pandas as pd
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.dependencies import get_current_user
from backend.app.models import User, Transaction, Category


router = APIRouter(
    prefix="/import",
    tags=["CSV Import"]
)


MAX_FILE_BYTES = 5 * 1024 * 1024   # 5 MB
MAX_ROWS = 10_000
MAX_ERRORS_REPORTED = 50
MAX_AMOUNT = 9_999_999_999.99      # fits the Numeric(12, 2) database column

REQUIRED_COLUMNS = [
    "amount",
    "transaction_type",
    "transaction_date",
    "category",
]

# Other names commonly used in exported bank / app statements.
COLUMN_ALIASES = {
    "date": "transaction_date",
    "type": "transaction_type",
    "payment method": "payment_method",
    "payment_mode": "payment_method",
    "narration": "description",
    "note": "description",
    "notes": "description",
}

ALLOWED_TYPES = {"income", "expense"}


def _clean(value) -> str | None:
    """Stripped text, or None for empty cells."""

    if value is None or (not isinstance(value, str) and pd.isna(value)):
        return None

    text = str(value).strip()

    return text or None


def _decode(contents: bytes) -> str:
    """Decode the upload. Excel on Windows often saves as cp1252, not UTF-8."""

    try:
        return contents.decode("utf-8-sig")
    except UnicodeDecodeError:
        return contents.decode("cp1252", errors="replace")


def _parse_amount(raw: str | None) -> float:
    if raw is None:
        raise ValueError("amount is missing")

    # Allow things like "₹1,250.50" or "Rs. 800".
    cleaned = re.sub(r"[^\d.\-]", "", raw)

    try:
        amount = round(float(cleaned), 2)
    except ValueError:
        raise ValueError(f"amount '{raw}' is not a number")

    if amount <= 0:
        raise ValueError("amount must be greater than 0")

    if amount > MAX_AMOUNT:
        raise ValueError("amount is too large")

    return amount


def _parse_date(raw: str | None, day_first: bool):
    if raw is None:
        raise ValueError("transaction_date is missing")

    parsed = pd.to_datetime(raw, errors="coerce", dayfirst=day_first)

    if pd.isna(parsed):
        raise ValueError(f"transaction_date '{raw}' is not a valid date")

    return parsed.to_pydatetime()


def _duplicate_key(when, amount, transaction_type, description, merchant):
    """What makes two transactions "the same" when checking for duplicates."""

    return (
        when.date(),
        round(float(amount), 2),
        transaction_type,
        (description or "").strip().lower(),
        (merchant or "").strip().lower(),
    )


@router.post("/csv")
async def import_csv(
    file: UploadFile = File(...),
    skip_duplicates: bool = Query(
        default=True,
        description="Skip rows that are already saved (same date, amount, type, description and merchant)"
    ),
    create_missing_categories: bool = Query(
        default=False,
        description="Create categories found in the file that you do not have yet"
    ),
    day_first: bool = Query(
        default=False,
        description="Read dates like 03/04/2026 as 3 April (day first) instead of March 4"
    ),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(
            status_code=400,
            detail="Only CSV files are allowed"
        )

    contents = await file.read(MAX_FILE_BYTES + 1)

    if len(contents) > MAX_FILE_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"File is too large (maximum {MAX_FILE_BYTES // (1024 * 1024)} MB)"
        )

    # ---------------------------------------------------------
    # Read the file
    # ---------------------------------------------------------

    try:
        df = pd.read_csv(
            io.StringIO(_decode(contents)),
            dtype=str,
            keep_default_na=False,
        )

    except Exception as error:
        raise HTTPException(
            status_code=400,
            detail=f"Unable to read CSV file: {error}"
        )

    # Remove unwanted index columns and tidy the column names
    df = df.loc[
        :,
        ~df.columns.astype(str).str.lower().str.startswith("unnamed")
    ]

    df.columns = [
        COLUMN_ALIASES.get(name.strip().lower(), name.strip().lower())
        for name in df.columns.astype(str)
    ]

    missing_columns = [
        column for column in REQUIRED_COLUMNS if column not in df.columns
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

    if df.empty:
        raise HTTPException(
            status_code=400,
            detail="The CSV file has no rows"
        )

    if len(df) > MAX_ROWS:
        raise HTTPException(
            status_code=400,
            detail=f"Too many rows ({len(df)}). Please import at most {MAX_ROWS} at a time."
        )

    # ---------------------------------------------------------
    # Validate every row, remembering the row number for errors
    # ---------------------------------------------------------

    parsed_rows = []
    errors = []

    for position, record in enumerate(df.to_dict("records")):
        file_row = position + 2   # +1 for the header, +1 because files start at row 1

        try:
            transaction_type = (_clean(record.get("transaction_type")) or "").lower()

            if transaction_type not in ALLOWED_TYPES:
                raise ValueError("transaction_type must be 'income' or 'expense'")

            parsed_rows.append(
                {
                    "amount": _parse_amount(_clean(record.get("amount"))),
                    "transaction_type": transaction_type,
                    "transaction_date": _parse_date(
                        _clean(record.get("transaction_date")), day_first
                    ),
                    "category": _clean(record.get("category")),
                    "description": (_clean(record.get("description")) or "")[:255] or None,
                    "merchant": (_clean(record.get("merchant")) or "")[:150] or None,
                    "payment_method": (_clean(record.get("payment_method")) or "")[:50] or None,
                }
            )

        except ValueError as error:
            errors.append({"row": file_row, "error": str(error)})

    if errors:
        raise HTTPException(
            status_code=400,
            detail={
                "message": "Some rows are invalid. Nothing was imported.",
                "total_errors": len(errors),
                "errors": errors[:MAX_ERRORS_REPORTED]
            }
        )

    # ---------------------------------------------------------
    # Match categories
    # ---------------------------------------------------------

    category_map = {
        category.name.strip().lower(): category.id
        for category in db.scalars(
            select(Category).where(Category.user_id == current_user.id)
        ).all()
    }

    missing = {}   # lower-case name -> (display name, type of its first row)

    for row in parsed_rows:
        name = row["category"]

        if name and name.lower() not in category_map:
            missing.setdefault(name.lower(), (name, row["transaction_type"]))

    created_categories = []

    if missing and not create_missing_categories:
        raise HTTPException(
            status_code=400,
            detail={
                "message": "One or more categories do not exist",
                "missing_categories": [name for name, _ in missing.values()],
                "hint": "Create them first, or retry with create_missing_categories=true"
            }
        )

    for key, (name, category_type) in missing.items():
        new_category = Category(
            user_id=current_user.id,
            name=name[:100],
            type=category_type
        )
        db.add(new_category)
        db.flush()

        category_map[key] = new_category.id
        created_categories.append(new_category.name)

    # ---------------------------------------------------------
    # Skip rows that are already saved
    # ---------------------------------------------------------

    existing_counts = Counter()

    if skip_duplicates:
        first_day = min(row["transaction_date"] for row in parsed_rows).date()
        last_day = max(row["transaction_date"] for row in parsed_rows).date()

        for existing in db.scalars(
            select(Transaction).where(
                Transaction.user_id == current_user.id,
                Transaction.transaction_date >= pd.Timestamp(first_day).to_pydatetime(),
                Transaction.transaction_date < pd.Timestamp(last_day).to_pydatetime() + pd.Timedelta(days=1),
            )
        ).all():
            existing_counts[
                _duplicate_key(
                    existing.transaction_date,
                    existing.amount,
                    existing.transaction_type,
                    existing.description,
                    existing.merchant,
                )
            ] += 1

    # ---------------------------------------------------------
    # Save
    # ---------------------------------------------------------

    transactions = []
    skipped_duplicates = 0

    for row in parsed_rows:
        if skip_duplicates:
            key = _duplicate_key(
                row["transaction_date"],
                row["amount"],
                row["transaction_type"],
                row["description"],
                row["merchant"],
            )

            # Each saved transaction can only "use up" one matching row, so
            # two genuine identical purchases in one file are still imported.
            if existing_counts[key] > 0:
                existing_counts[key] -= 1
                skipped_duplicates += 1
                continue

        transactions.append(
            Transaction(
                user_id=current_user.id,
                category_id=category_map.get(row["category"].lower()) if row["category"] else None,
                amount=row["amount"],
                transaction_type=row["transaction_type"],
                description=row["description"],
                merchant=row["merchant"],
                transaction_date=row["transaction_date"],
                payment_method=row["payment_method"],
                is_recurring=False
            )
        )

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
        "skipped_duplicates": skipped_duplicates,
        "categories_created": created_categories,
    }
