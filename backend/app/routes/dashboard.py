from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.dependencies import get_current_user
from backend.app.models import User
from backend.app.services import finance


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

    recurring = finance.get_recurring_summary(db, user_id)
    budget_usage = finance.get_budget_usage(db, user_id)

    return {
        # All-time totals
        "summary": finance.get_totals(db, user_id),

        "category_spending": finance.get_category_spending(db, user_id),

        "recurring_expenses": {
            "total_recurring_expense": recurring["total_recurring_expense"],
            "recurring_transaction_count": recurring["recurring_transaction_count"],
        },

        "budget_usage": budget_usage,

        # New: this month vs last month, plus a month-end projection
        "this_month": finance.get_month_overview(db, user_id),

        # New: budgets that are close to, or over, their limit
        "alerts": finance.get_budget_alerts(budget_usage),
    }
