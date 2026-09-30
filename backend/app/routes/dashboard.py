from fastapi import APIRouter, Depends
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.dependencies import get_current_user
from backend.app.models import (
    User,
    Transaction,
    Category,
    Budget
)


router = APIRouter(
    prefix="/dashboard",
    tags=["Dashboard"]
)


@router.get("/summary")
def dashboard_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    user_id = current_user.id

    # -------------------------
    # Basic financial summary
    # -------------------------

    total_income = db.scalar(
        select(func.coalesce(func.sum(Transaction.amount), 0))
        .where(
            Transaction.user_id == user_id,
            Transaction.transaction_type == "income"
        )
    )

    total_expenses = db.scalar(
        select(func.coalesce(func.sum(Transaction.amount), 0))
        .where(
            Transaction.user_id == user_id,
            Transaction.transaction_type == "expense"
        )
    )

    transaction_count = db.scalar(
        select(func.count(Transaction.id))
        .where(Transaction.user_id == user_id)
    )

    current_balance = total_income - total_expenses

    # -------------------------
    # Category spending
    # -------------------------

    category_rows = db.execute(
        select(
            Category.name,
            func.sum(Transaction.amount)
        )
        .join(
            Transaction,
            Transaction.category_id == Category.id
        )
        .where(
            Transaction.user_id == user_id,
            Transaction.transaction_type == "expense"
        )
        .group_by(Category.name)
        .order_by(func.sum(Transaction.amount).desc())
    ).all()

    category_spending = [
        {
            "category": name,
            "total": float(total)
        }
        for name, total in category_rows
    ]

    # -------------------------
    # Recurring expenses
    # -------------------------

    recurring_total = db.scalar(
        select(func.coalesce(func.sum(Transaction.amount), 0))
        .where(
            Transaction.user_id == user_id,
            Transaction.transaction_type == "expense",
            Transaction.is_recurring == True
        )
    )

    recurring_count = db.scalar(
        select(func.count(Transaction.id))
        .where(
            Transaction.user_id == user_id,
            Transaction.transaction_type == "expense",
            Transaction.is_recurring == True
        )
    )

    # -------------------------
    # Budget usage
    # -------------------------

    budgets = db.scalars(
        select(Budget)
        .where(Budget.user_id == user_id)
    ).all()

    budget_usage = []

    for budget in budgets:

        spent = db.scalar(
            select(
                func.coalesce(func.sum(Transaction.amount), 0)
            )
            .where(
                Transaction.user_id == user_id,
                Transaction.category_id == budget.category_id,
                Transaction.transaction_type == "expense",
                Transaction.transaction_date >= budget.start_date,
                Transaction.transaction_date <= budget.end_date
            )
        )

        spent = float(spent)
        budget_amount = float(budget.amount)

        percentage_used = (
            (spent / budget_amount) * 100
            if budget_amount > 0
            else 0
        )

        budget_usage.append(
            {
                "budget_id": budget.id,
                "budget_name": budget.name,
                "category_id": budget.category_id,
                "budget_amount": budget_amount,
                "total_spent": spent,
                "remaining_amount": budget_amount - spent,
                "percentage_used": round(percentage_used, 2),
                "is_exceeded": spent > budget_amount
            }
        )

    # -------------------------
    # Final dashboard response
    # -------------------------

    return {
        "summary": {
            "total_income": float(total_income),
            "total_expenses": float(total_expenses),
            "current_balance": float(current_balance),
            "transaction_count": transaction_count
        },
        "category_spending": category_spending,
        "recurring_expenses": {
            "total_recurring_expense": float(recurring_total),
            "recurring_transaction_count": recurring_count
        },
        "budget_usage": budget_usage
    }