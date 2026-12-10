import csv
import io
from datetime import date

from fastapi import APIRouter, Depends, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.dependencies import get_current_user
from backend.app.models import Category, Transaction, User
from backend.app.services.transactions import (
    TransactionFilters,
    apply_filters,
    apply_sorting,
)


router = APIRouter(
    prefix="/export",
    tags=["Export"]
)


# Same columns as the import endpoint, so an exported file can be imported
# again (for example into another account). "is_recurring" is extra and
# simply ignored by the import.
CSV_COLUMNS = [
    "amount",
    "transaction_type",
    "transaction_date",
    "description",
    "merchant",
    "payment_method",
    "category",
    "is_recurring",
]


def _safe_text(value) -> str:
    """Protect against CSV/formula injection.

    A cell that starts with = + - or @ can run as a formula when the file is
    opened in Excel or Google Sheets. Putting a quote in front makes it plain text.
    """

    if value is None:
        return ""

    text = str(value)

    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text

    return text


@router.get("/csv")
def export_transactions_csv(
    filters: TransactionFilters = Depends(),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Download transactions as a CSV file.

    Accepts the same filters as ``GET /transactions`` (dates, type,
    category, search ...), so you can export just what you are looking at.
    """

    stmt = apply_sorting(
        apply_filters(
            select(Transaction, Category.name)
            .outerjoin(Category, Transaction.category_id == Category.id)
            .where(Transaction.user_id == current_user.id),
            filters
        ),
        filters
    )

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(CSV_COLUMNS)

    for transaction, category_name in db.execute(stmt).all():
        when = transaction.transaction_date

        writer.writerow(
            [
                f"{float(transaction.amount):.2f}",
                transaction.transaction_type,
                when.date().isoformat() if when.time().isoformat() == "00:00:00" else when.isoformat(sep=" "),
                _safe_text(transaction.description),
                _safe_text(transaction.merchant),
                _safe_text(transaction.payment_method),
                _safe_text(category_name),
                "true" if transaction.is_recurring else "false",
            ]
        )

    # The BOM lets Excel open the file as UTF-8 (needed for the rupee sign etc.).
    content = "﻿" + buffer.getvalue()

    filename = f"smartspend_transactions_{date.today().isoformat()}.csv"

    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"'
        }
    )
