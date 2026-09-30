from fastapi import APIRouter, Depends
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.dependencies import get_current_user
from backend.app.models import Transaction, User, Category, Budget

router = APIRouter(
    prefix="/analytics",
    tags=["Analytics"]
)


# ---------------------------------------------------------
# 1. Financial Summary
# ---------------------------------------------------------

@router.get("/summary")
def get_financial_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # Total income
    total_income = db.scalar(
        select(func.coalesce(func.sum(Transaction.amount), 0))
        .where(
            Transaction.user_id == current_user.id,
            Transaction.transaction_type == "income"
        )
    )

    # Total expenses
    total_expenses = db.scalar(
        select(func.coalesce(func.sum(Transaction.amount), 0))
        .where(
            Transaction.user_id == current_user.id,
            Transaction.transaction_type == "expense"
        )
    )

    # Total transactions
    transaction_count = db.scalar(
        select(func.count(Transaction.id))
        .where(
            Transaction.user_id == current_user.id
        )
    )

    # Current balance
    current_balance = total_income - total_expenses

    return {
        "total_income": float(total_income),
        "total_expenses": float(total_expenses),
        "current_balance": float(current_balance),
        "transaction_count": transaction_count
    }


# ---------------------------------------------------------
# 2. Category Spending
# ---------------------------------------------------------

@router.get("/category-spending")
def get_category_spending(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    results = db.execute(
        select(
            Category.name,
            func.sum(Transaction.amount)
        )
        .join(
            Transaction,
            Transaction.category_id == Category.id
        )
        .where(
            Transaction.user_id == current_user.id,
            Transaction.transaction_type == "expense"
        )
        .group_by(
            Category.id,
            Category.name
        )
        .order_by(
            func.sum(Transaction.amount).desc()
        )
    ).all()

    return [
        {
            "category": category_name,
            "total": float(total)
        }
        for category_name, total in results
    ]


# ---------------------------------------------------------
# 3. Monthly Spending
# ---------------------------------------------------------

@router.get("/monthly-spending")
def get_monthly_spending(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    month_expression = func.to_char(
        Transaction.transaction_date,
        "YYYY-MM"
    )

    results = db.execute(
        select(
            month_expression.label("month"),
            func.sum(Transaction.amount).label("total")
        )
        .where(
            Transaction.user_id == current_user.id,
            Transaction.transaction_type == "expense"
        )
        .group_by(month_expression)
        .order_by(month_expression)
    ).all()

    return [
        {
            "month": month,
            "total": float(total)
        }
        for month, total in results
    ]

    # ---------------------------------------------------------
# 4. Average Daily Spending
# ---------------------------------------------------------

@router.get("/average-daily-spending")
def get_average_daily_spending(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    total_expenses = db.scalar(
        select(
            func.coalesce(
                func.sum(Transaction.amount),
                0
            )
        )
        .where(
            Transaction.user_id == current_user.id,
            Transaction.transaction_type == "expense"
        )
    )

    spending_days = db.scalar(
        select(
            func.count(
                func.distinct(
                    func.date(Transaction.transaction_date)
                )
            )
        )
        .where(
            Transaction.user_id == current_user.id,
            Transaction.transaction_type == "expense"
        )
    )

    if spending_days == 0:
        average_daily_spending = 0
    else:
        average_daily_spending = total_expenses / spending_days

    return {
        "total_expenses": float(total_expenses),
        "spending_days": spending_days,
        "average_daily_spending": round(
            float(average_daily_spending),
            2
        )
    }
    # ---------------------------------------------------------
# 5. Budget Usage
# ---------------------------------------------------------

@router.get("/budget-usage")
def get_budget_usage(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    budgets = db.execute(
        select(Budget)
        .where(
            Budget.user_id == current_user.id
        )
        .order_by(Budget.id)
    ).scalars().all()

    results = []

    for budget in budgets:

        total_spent = db.scalar(
            select(
                func.coalesce(
                    func.sum(Transaction.amount),
                    0
                )
            )
            .where(
                Transaction.user_id == current_user.id,
                Transaction.category_id == budget.category_id,
                Transaction.transaction_type == "expense",
                Transaction.transaction_date >= budget.start_date,
                Transaction.transaction_date <= budget.end_date
            )
        )

        total_spent = float(total_spent)
        budget_amount = float(budget.amount)

        remaining_amount = budget_amount - total_spent

        if budget_amount > 0:
            percentage_used = (
                total_spent / budget_amount
            ) * 100
        else:
            percentage_used = 0

        results.append({
            "budget_id": budget.id,
            "budget_name": budget.name,
            "category_id": budget.category_id,
            "budget_amount": budget_amount,
            "total_spent": round(total_spent, 2),
            "remaining_amount": round(remaining_amount, 2),
            "percentage_used": round(percentage_used, 2),
            "is_exceeded": total_spent > budget_amount
        })

    return results

# ---------------------------------------------------------
# 6. Recurring Expense Analytics
# ---------------------------------------------------------

@router.get("/recurring-expenses")
def get_recurring_expenses(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # Total recurring expenses
    total_recurring_expense = db.scalar(
        select(
            func.coalesce(
                func.sum(Transaction.amount),
                0
            )
        )
        .where(
            Transaction.user_id == current_user.id,
            Transaction.transaction_type == "expense",
            Transaction.is_recurring == True
        )
    )

    # Number of recurring expense transactions
    recurring_transaction_count = db.scalar(
        select(
            func.count(Transaction.id)
        )
        .where(
            Transaction.user_id == current_user.id,
            Transaction.transaction_type == "expense",
            Transaction.is_recurring == True
        )
    )

    # Recurring expenses by category
    results = db.execute(
        select(
            Category.name,
            func.sum(Transaction.amount)
        )
        .join(
            Transaction,
            Transaction.category_id == Category.id
        )
        .where(
            Transaction.user_id == current_user.id,
            Transaction.transaction_type == "expense",
            Transaction.is_recurring == True
        )
        .group_by(
            Category.id,
            Category.name
        )
        .order_by(
            func.sum(Transaction.amount).desc()
        )
    ).all()

    recurring_by_category = [
        {
            "category": category_name,
            "total": float(total)
        }
        for category_name, total in results
    ]

    return {
        "total_recurring_expense": float(
            total_recurring_expense
        ),
        "recurring_transaction_count": recurring_transaction_count,
        "recurring_by_category": recurring_by_category
    }
