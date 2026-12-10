from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.dependencies import get_current_user
from backend.app.models import User
from backend.app.services import finance

router = APIRouter(
    prefix="/analytics",
    tags=["Analytics"]
)


# All calculations live in backend/app/services/finance.py so the dashboard
# and the analytics page always show the same numbers.


@router.get("/summary")
def get_financial_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """All-time income, expenses, balance and transaction count."""

    return finance.get_totals(db, current_user.id)


@router.get("/category-spending")
def get_category_spending(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Expenses per category (uncategorised expenses are included)."""

    return finance.get_category_spending(db, current_user.id)


@router.get("/monthly-spending")
def get_monthly_spending(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Expenses per month."""

    return finance.get_monthly_spending(db, current_user.id)


@router.get("/monthly-cashflow")
def get_monthly_cashflow(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Income, expenses and net savings per month."""

    return finance.get_monthly_cashflow(db, current_user.id)


@router.get("/month-overview")
def get_month_overview(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """This month so far vs last month, with a month-end spending projection."""

    return finance.get_month_overview(db, current_user.id)


@router.get("/average-daily-spending")
def get_average_daily_spending(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Average spending per calendar day (see the notes in the service)."""

    return finance.get_average_daily_spending(db, current_user.id)


@router.get("/budget-usage")
def get_budget_usage(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """How much of each budget has been used."""

    return finance.get_budget_usage(db, current_user.id)


@router.get("/recurring-expenses")
def get_recurring_expenses(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Totals for expenses marked as recurring."""

    return finance.get_recurring_summary(db, current_user.id)
