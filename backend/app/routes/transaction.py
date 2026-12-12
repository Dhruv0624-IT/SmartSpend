import logging
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.models import Transaction, Category, User
from backend.app.schemas.transaction import (
    TransactionCreate,
    TransactionResponse,
    TransactionUpdate,
)
from backend.app.dependencies import get_current_user
from backend.app.services.recurring import (
    generate_due_transactions,
    initial_generated_until,
)
from backend.app.services.transactions import (
    TransactionFilters,
    apply_filters,
    apply_sorting,
)

logger = logging.getLogger("smartspend.transactions")


router = APIRouter(
    prefix="/transactions",
    tags=["Transactions"]
)


def _ensure_category_belongs_to_user(
    db: Session,
    category_id: int | None,
    user_id: int
) -> None:
    """Raise 404 if the category does not exist or belongs to someone else."""

    if category_id is None:
        return

    category = db.scalar(
        select(Category).where(
            Category.id == category_id,
            Category.user_id == user_id
        )
    )

    if not category:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Category not found"
        )


@router.post(
    "/",
    response_model=TransactionResponse,
    status_code=status.HTTP_201_CREATED
)
def create_transaction(
    transaction_data: TransactionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    _ensure_category_belongs_to_user(
        db,
        transaction_data.category_id,
        current_user.id
    )

    new_transaction = Transaction(
        user_id=current_user.id,
        category_id=transaction_data.category_id,
        amount=transaction_data.amount,
        transaction_type=transaction_data.transaction_type,
        description=transaction_data.description,
        merchant=transaction_data.merchant,
        transaction_date=transaction_data.transaction_date,
        payment_method=transaction_data.payment_method,
        is_recurring=transaction_data.is_recurring,
        recurrence=transaction_data.recurrence
    )

    if new_transaction.recurrence:
        new_transaction.recurrence_generated_until = initial_generated_until(
            new_transaction.transaction_date
        )

    db.add(new_transaction)
    db.commit()
    db.refresh(new_transaction)

    return new_transaction


@router.get(
    "/",
    response_model=list[TransactionResponse]
)
def get_transactions(
    response: Response,
    filters: TransactionFilters = Depends(),
    limit: int | None = Query(
        default=None,
        ge=1,
        le=1000,
        description="Maximum number of rows to return (default: all)"
    ),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """List the user's transactions.

    Supports filtering (type, category, dates, text search, payment method,
    amount range), sorting and paging. Without any parameters it behaves
    as before and returns every transaction, newest first. The total number
    of rows matching the filters is sent in the ``X-Total-Count`` header.
    """

    base = apply_filters(
        select(Transaction).where(Transaction.user_id == current_user.id),
        filters
    )

    total = db.scalar(
        select(func.count()).select_from(base.order_by(None).subquery())
    )

    stmt = apply_sorting(base, filters).offset(offset)

    if limit is not None:
        stmt = stmt.limit(limit)

    response.headers["X-Total-Count"] = str(total)

    return db.scalars(stmt).all()


@router.get("/summary")
def get_transactions_summary(
    filters: TransactionFilters = Depends(),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Totals for every transaction that matches the filters.

    Takes the same filters as the list. The Transactions page uses it for
    its summary cards, so the cards cover ALL matching rows, not just the
    page of rows that is currently shown.
    """

    stmt = apply_filters(
        select(
            Transaction.transaction_type,
            func.coalesce(func.sum(Transaction.amount), 0),
            func.count(Transaction.id),
        )
        .where(Transaction.user_id == current_user.id)
        .group_by(Transaction.transaction_type),
        filters
    )

    income = 0.0
    expenses = 0.0
    count = 0

    for transaction_type, total, number in db.execute(stmt).all():
        count += number

        if transaction_type == "income":
            income = float(total)
        elif transaction_type == "expense":
            expenses = float(total)

    return {
        "total_income": income,
        "total_expenses": expenses,
        "current_balance": income - expenses,
        "transaction_count": count,
    }


@router.post("/recurring/run")
def run_recurring_transactions(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Create the repeating transactions that are due (rent, subscriptions ...).

    Safe to call as often as you like: a repeat that already exists is never
    created twice. It also runs automatically when you log in.
    """

    created = generate_due_transactions(db, current_user.id)

    db.commit()

    return {"created": created}


@router.get(
    "/{transaction_id}",
    response_model=TransactionResponse
)
def get_transaction(
    transaction_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    transaction = db.scalar(
        select(Transaction).where(
            Transaction.id == transaction_id,
            Transaction.user_id == current_user.id
        )
    )

    if not transaction:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transaction not found"
        )

    return transaction


@router.put(
    "/{transaction_id}",
    response_model=TransactionResponse
)
def update_transaction(
    transaction_id: int,
    transaction_data: TransactionUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    transaction = db.scalar(
        select(Transaction).where(
            Transaction.id == transaction_id,
            Transaction.user_id == current_user.id
        )
    )

    if not transaction:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transaction not found"
        )

    _ensure_category_belongs_to_user(
        db,
        transaction_data.category_id,
        current_user.id
    )

    update_data = transaction_data.model_dump(
        exclude_unset=True
    )

    if transaction.recurring_parent_id is not None and update_data.get("recurrence"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "This transaction was created automatically. "
                "Change the original transaction to make it repeat."
            )
        )

    previous_recurrence = transaction.recurrence

    for field, value in update_data.items():
        setattr(transaction, field, value)

    if "recurrence" in update_data and transaction.recurrence:
        # Repeating means recurring.
        transaction.is_recurring = True

        if previous_recurrence is None:
            # Just switched on: start from today, do not fill in the past.
            transaction.recurrence_generated_until = initial_generated_until(
                transaction.transaction_date
            )

    elif "recurrence" in update_data or update_data.get("is_recurring") is False:
        # Switched off (or "recurring" was unticked): stop repeating.
        transaction.recurrence = None
        transaction.recurrence_generated_until = None

    db.commit()
    db.refresh(transaction)

    return transaction


@router.delete(
    "/{transaction_id}",
    status_code=status.HTTP_204_NO_CONTENT
)
def delete_transaction(
    transaction_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    transaction = db.scalar(
        select(Transaction).where(
            Transaction.id == transaction_id,
            Transaction.user_id == current_user.id
        )
    )

    if not transaction:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transaction not found"
        )

    db.delete(transaction)
    db.commit()

    return None
