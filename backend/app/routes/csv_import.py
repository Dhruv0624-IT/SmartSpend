import io
import json
import re
from collections import Counter

import pandas as pd
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.dependencies import get_current_user
from backend.app.models import User, Transaction, Category
from backend.app.services.csv_columns import (
    FIELDS,
    SIGN_OF_AMOUNT,
    apply_mapping,
    clean_columns,
    detect_mapping,
    guess_day_first,
)


router = APIRouter(
    prefix="/import",
    tags=["CSV Import"]
)


MAX_FILE_BYTES = 5 * 1024 * 1024   # 5 MB
MAX_ROWS = 10_000
MAX_ERRORS_REPORTED = 50
MAX_AMOUNT = 9_999_999_999.99      # fits the Numeric(12, 2) database column
PREVIEW_ROWS = 5

ALLOWED_TYPES = {"income", "expense"}


# ---------------------------------------------------------------------
# Reading the file
# ---------------------------------------------------------------------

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


async def _read_upload(file: UploadFile) -> pd.DataFrame:
    """Check the upload and read it into a table of text cells."""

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

    df = clean_columns(df)
    df.columns = [str(name).strip() for name in df.columns]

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

    return df


# ---------------------------------------------------------------------
# Reading single cells
# ---------------------------------------------------------------------

def _parse_number(raw: str | None) -> float | None:
    """A number from text like "₹1,250.50" or "Rs. 800"; None when empty."""

    if raw is None:
        return None

    cleaned = re.sub(r"[^\d.\-]", "", raw)

    if cleaned in ("", "-", ".", "-."):
        return None

    try:
        return round(float(cleaned), 2)

    except ValueError:
        raise ValueError(f"'{raw}' is not a number")


def _check_amount(amount: float) -> float:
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


def _read_amount_and_type(record: dict, has_split: bool, sign_of_amount: bool):
    """(amount, "income"/"expense") for one row, whichever way the file stores them."""

    # Separate Debit / Credit columns (typical bank statement).
    if has_split:
        debit = _parse_number(_clean(record.get("debit")))
        credit = _parse_number(_clean(record.get("credit")))

        debit = abs(debit) if debit else None
        credit = abs(credit) if credit else None

        if debit and credit:
            raise ValueError("both debit and credit have a value")

        if debit:
            return _check_amount(debit), "expense"

        if credit:
            return _check_amount(credit), "income"

        raise ValueError("no debit or credit amount")

    amount = _parse_number(_clean(record.get("amount")))

    if amount is None:
        raise ValueError("amount is missing")

    # One signed amount: negative means money going out.
    if sign_of_amount:
        return _check_amount(abs(amount)), ("expense" if amount < 0 else "income")

    transaction_type = (_clean(record.get("transaction_type")) or "").lower()

    if transaction_type not in ALLOWED_TYPES:
        raise ValueError("transaction_type must be 'income' or 'expense'")

    return _check_amount(amount), transaction_type


def _duplicate_key(when, amount, transaction_type, description, merchant):
    """What makes two transactions "the same" when checking for duplicates."""

    return (
        when.date(),
        round(float(amount), 2),
        transaction_type,
        (description or "").strip().lower(),
        (merchant or "").strip().lower(),
    )


def _parse_mapping(text: str | None) -> dict | None:
    if not text:
        return None

    try:
        mapping = json.loads(text)

    except json.JSONDecodeError:
        raise HTTPException(
            status_code=400,
            detail="mapping must be valid JSON, e.g. {\"transaction_date\": \"Txn Date\"}"
        )

    if not isinstance(mapping, dict) or not all(
        isinstance(key, str) and (value is None or isinstance(value, str))
        for key, value in mapping.items()
    ):
        raise HTTPException(
            status_code=400,
            detail="mapping must be an object of field names to column names (or null)"
        )

    return mapping


def _missing_columns(columns, sign_of_amount: bool) -> list[str]:
    """Required fields that the file does not provide."""

    columns = set(columns)
    has_split = "debit" in columns or "credit" in columns
    missing = []

    if "transaction_date" not in columns:
        missing.append("transaction_date")

    if "amount" not in columns and not has_split:
        missing.append("amount")

    if (
        "transaction_type" not in columns
        and not has_split
        and not sign_of_amount
    ):
        missing.append("transaction_type")

    return missing


# ---------------------------------------------------------------------
# Preview: what is in the file and how SmartSpend would read it
# ---------------------------------------------------------------------

@router.post("/csv/preview")
async def preview_csv(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user)
):
    """Look at a file before importing it. Saves nothing.

    Returns the column names, the first rows, and SmartSpend's guess of which
    column is the date, the amount and so on, so the page can let you correct
    the guess.
    """

    df = await _read_upload(file)

    columns = list(df.columns)
    suggested = detect_mapping(columns)

    date_column = suggested.get("transaction_date")

    return {
        "filename": file.filename,
        "total_rows": len(df),
        "columns": columns,
        "sample_rows": [
            {name: (_clean(value) or "")[:80] for name, value in row.items()}
            for row in df.head(PREVIEW_ROWS).to_dict("records")
        ],
        "fields": FIELDS,
        "suggested_mapping": suggested,
        "day_first_suggested": (
            guess_day_first(df[date_column]) if date_column else False
        ),
    }


# ---------------------------------------------------------------------
# Import
# ---------------------------------------------------------------------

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
    mapping: str | None = Query(
        default=None,
        description=(
            "Optional JSON that says which column is which, for example "
            "{\"transaction_date\": \"Txn Date\", \"debit\": \"Withdrawal Amt.\", "
            "\"credit\": \"Deposit Amt.\"}. Fields you leave out are detected "
            "automatically. Use \"__sign__\" for transaction_type when the "
            "sign of the amount tells income from expense."
        )
    ),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    df = await _read_upload(file)

    # ---------------------------------------------------------
    # Decide which column is which
    # ---------------------------------------------------------

    try:
        df, used_mapping, sign_of_amount = apply_mapping(
            df, _parse_mapping(mapping)
        )

    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))

    missing_columns = _missing_columns(df.columns, sign_of_amount)

    if missing_columns:
        raise HTTPException(
            status_code=400,
            detail={
                "message": "Missing required columns",
                "missing_columns": missing_columns,
                "detected_columns": [c for c in used_mapping.values() if c],
            }
        )

    has_split = "debit" in df.columns or "credit" in df.columns

    # ---------------------------------------------------------
    # Validate every row, remembering the row number for errors
    # ---------------------------------------------------------

    parsed_rows = []
    errors = []

    for position, record in enumerate(df.to_dict("records")):
        file_row = position + 2   # +1 for the header, +1 because files start at row 1

        try:
            amount, transaction_type = _read_amount_and_type(
                record, has_split, sign_of_amount
            )

            parsed_rows.append(
                {
                    "amount": amount,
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
