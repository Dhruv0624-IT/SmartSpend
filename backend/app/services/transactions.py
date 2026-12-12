"""Filtering and sorting shared by the transaction list and the CSV export."""

from datetime import date

from fastapi import Query
from sqlalchemy import Select

from backend.app.models import Transaction
from backend.app.services.finance import end_exclusive, start_of_day


class TransactionFilters:
    """Query parameters accepted by the list and export endpoints.

    Used as a FastAPI dependency: ``filters: TransactionFilters = Depends()``.
    """

    def __init__(
        self,
        transaction_type: str | None = Query(
            default=None, description="'income' or 'expense'"
        ),
        category_id: int | None = Query(default=None),
        start_date: date | None = Query(default=None),
        end_date: date | None = Query(default=None),
        search: str | None = Query(
            default=None,
            max_length=100,
            description="Text to look for in description and merchant",
        ),
        payment_method: str | None = Query(default=None, max_length=50),
        min_amount: float | None = Query(default=None, ge=0),
        max_amount: float | None = Query(default=None, ge=0),
        sort_by: str = Query(default="date", pattern="^(date|amount)$"),
        order: str = Query(default="desc", pattern="^(asc|desc)$"),
    ):
        self.transaction_type = (
            transaction_type.strip().lower() if transaction_type else None
        )
        self.category_id = category_id
        self.start_date = start_date
        self.end_date = end_date
        self.search = search.strip() if search else None
        self.payment_method = payment_method
        self.min_amount = min_amount
        self.max_amount = max_amount
        self.sort_by = sort_by
        self.order = order


def apply_filters(stmt: Select, filters: TransactionFilters) -> Select:
    """Add the WHERE conditions for the given filters."""

    if filters.transaction_type:
        stmt = stmt.where(
            Transaction.transaction_type == filters.transaction_type
        )

    if filters.category_id is not None:
        stmt = stmt.where(Transaction.category_id == filters.category_id)

    if filters.start_date:
        stmt = stmt.where(
            Transaction.transaction_date >= start_of_day(filters.start_date)
        )

    if filters.end_date:
        stmt = stmt.where(
            Transaction.transaction_date < end_exclusive(filters.end_date)
        )

    if filters.search:
        stmt = stmt.where(
            Transaction.description.icontains(filters.search, autoescape=True)
            | Transaction.merchant.icontains(filters.search, autoescape=True)
        )

    if filters.payment_method:
        stmt = stmt.where(Transaction.payment_method == filters.payment_method)

    if filters.min_amount is not None:
        stmt = stmt.where(Transaction.amount >= filters.min_amount)

    if filters.max_amount is not None:
        stmt = stmt.where(Transaction.amount <= filters.max_amount)

    return stmt


def apply_sorting(stmt: Select, filters: TransactionFilters) -> Select:
    """Sort by date or amount; the id is a tie-breaker so paging is stable."""

    column = (
        Transaction.amount
        if filters.sort_by == "amount"
        else Transaction.transaction_date
    )

    if filters.order == "asc":
        return stmt.order_by(column.asc(), Transaction.id.asc())

    return stmt.order_by(column.desc(), Transaction.id.desc())
