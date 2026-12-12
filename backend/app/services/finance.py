"""Shared financial calculations.

The dashboard and analytics routes used to contain copies of the same
queries. Everything now lives here so a fix or improvement only has to be
made once.
"""

import calendar
from collections import defaultdict
from datetime import date, datetime, time, timedelta

from sqlalchemy import extract, func, select
from sqlalchemy.orm import Session

from backend.app.models import Budget, Category, Transaction

INCOME = "income"
EXPENSE = "expense"
UNCATEGORIZED = "Uncategorized"


# ---------------------------------------------------------------------
# Date helpers
# ---------------------------------------------------------------------

def start_of_day(value: datetime | date) -> datetime:
    """Midnight at the beginning of the given day."""
    day = value.date() if isinstance(value, datetime) else value
    return datetime.combine(day, time.min)


def end_exclusive(value: datetime | date) -> datetime:
    """Midnight at the *start of the next day*.

    Use with ``<`` so that the whole of the last day is included. Budget end
    dates are stored as midnight, so comparing with ``<= end_date`` would
    leave out anything spent later on the last day.
    """
    return start_of_day(value) + timedelta(days=1)


def month_bounds(day: date) -> tuple[date, date]:
    """First and last date of the month that contains ``day``."""
    last_day = calendar.monthrange(day.year, day.month)[1]
    return day.replace(day=1), day.replace(day=last_day)


def previous_month_start(day: date) -> date:
    first_of_month = day.replace(day=1)
    return (first_of_month - timedelta(days=1)).replace(day=1)


# ---------------------------------------------------------------------
# Totals
# ---------------------------------------------------------------------

def get_totals(
    db: Session,
    user_id: int,
    start: date | datetime | None = None,
    end: date | datetime | None = None,
) -> dict:
    """Income, expenses, balance and transaction count (optionally for a date range)."""

    stmt = (
        select(
            Transaction.transaction_type,
            func.coalesce(func.sum(Transaction.amount), 0),
            func.count(Transaction.id),
        )
        .where(Transaction.user_id == user_id)
        .group_by(Transaction.transaction_type)
    )

    if start is not None:
        stmt = stmt.where(Transaction.transaction_date >= start_of_day(start))

    if end is not None:
        stmt = stmt.where(Transaction.transaction_date < end_exclusive(end))

    income = 0.0
    expenses = 0.0
    count = 0

    for transaction_type, total, number in db.execute(stmt).all():
        count += number

        if transaction_type == INCOME:
            income = float(total)
        elif transaction_type == EXPENSE:
            expenses = float(total)

    return {
        "total_income": income,
        "total_expenses": expenses,
        "current_balance": income - expenses,
        "transaction_count": count,
    }


# ---------------------------------------------------------------------
# Category spending
# ---------------------------------------------------------------------

def get_category_spending(
    db: Session,
    user_id: int,
    start: date | datetime | None = None,
    end: date | datetime | None = None,
    recurring_only: bool = False,
) -> list[dict]:
    """Expense totals per category, biggest first.

    Expenses without a category are grouped under "Uncategorized" so the
    chart always adds up to the real total.
    """

    total = func.sum(Transaction.amount)

    stmt = (
        select(func.coalesce(Category.name, UNCATEGORIZED), total)
        .select_from(Transaction)
        .outerjoin(Category, Transaction.category_id == Category.id)
        .where(
            Transaction.user_id == user_id,
            Transaction.transaction_type == EXPENSE,
        )
        .group_by(Category.id, Category.name)
        .order_by(total.desc())
    )

    if recurring_only:
        stmt = stmt.where(Transaction.is_recurring.is_(True))

    if start is not None:
        stmt = stmt.where(Transaction.transaction_date >= start_of_day(start))

    if end is not None:
        stmt = stmt.where(Transaction.transaction_date < end_exclusive(end))

    return [
        {"category": name, "total": float(amount)}
        for name, amount in db.execute(stmt).all()
    ]


# ---------------------------------------------------------------------
# Monthly figures
# ---------------------------------------------------------------------

def get_monthly_cashflow(db: Session, user_id: int) -> list[dict]:
    """Income, expenses and net per calendar month (oldest first).

    Uses ``extract`` instead of a database specific date formatting function,
    so it behaves the same on PostgreSQL and SQLite.
    """

    year = extract("year", Transaction.transaction_date)
    month = extract("month", Transaction.transaction_date)

    rows = db.execute(
        select(
            year,
            month,
            Transaction.transaction_type,
            func.sum(Transaction.amount),
        )
        .where(Transaction.user_id == user_id)
        .group_by(year, month, Transaction.transaction_type)
        .order_by(year, month)
    ).all()

    months: dict[str, dict] = {}

    for y, m, transaction_type, total in rows:
        key = f"{int(y):04d}-{int(m):02d}"
        entry = months.setdefault(
            key,
            {"month": key, "income": 0.0, "expenses": 0.0, "net": 0.0},
        )

        if transaction_type == INCOME:
            entry["income"] = float(total)
        elif transaction_type == EXPENSE:
            entry["expenses"] = float(total)

    for entry in months.values():
        entry["net"] = round(entry["income"] - entry["expenses"], 2)

    return [months[key] for key in sorted(months)]


def get_monthly_spending(db: Session, user_id: int) -> list[dict]:
    """Expense total per month, for months that have any expenses."""

    return [
        {"month": entry["month"], "total": entry["expenses"]}
        for entry in get_monthly_cashflow(db, user_id)
        if entry["expenses"] > 0
    ]


# ---------------------------------------------------------------------
# Average daily spending
# ---------------------------------------------------------------------

def get_average_daily_spending(db: Session, user_id: int) -> dict:
    """Average spending per calendar day.

    The old version divided by the number of days *that had spending*, which
    made the average look much higher than it really was. Both numbers are
    returned now, and ``average_daily_spending`` uses calendar days between
    the first and the last expense.
    """

    total, first, last, spending_days = db.execute(
        select(
            func.coalesce(func.sum(Transaction.amount), 0),
            func.min(Transaction.transaction_date),
            func.max(Transaction.transaction_date),
            func.count(func.distinct(func.date(Transaction.transaction_date))),
        ).where(
            Transaction.user_id == user_id,
            Transaction.transaction_type == EXPENSE,
        )
    ).one()

    total = float(total)

    if not spending_days or first is None or last is None:
        return {
            "total_expenses": 0.0,
            "spending_days": 0,
            "calendar_days": 0,
            "average_daily_spending": 0.0,
            "average_per_spending_day": 0.0,
        }

    calendar_days = (last.date() - first.date()).days + 1

    return {
        "total_expenses": total,
        "spending_days": spending_days,
        "calendar_days": calendar_days,
        "average_daily_spending": round(total / calendar_days, 2),
        "average_per_spending_day": round(total / spending_days, 2),
    }


# ---------------------------------------------------------------------
# Budgets
# ---------------------------------------------------------------------

def get_budget_usage(
    db: Session,
    user_id: int,
    today: date | None = None,
) -> list[dict]:
    """How much of each budget has been used.

    Runs one query for all budgets (instead of one per budget) and adds up
    the amounts per budget in Python.
    """

    today = today or date.today()

    budgets = db.scalars(
        select(Budget).where(Budget.user_id == user_id).order_by(Budget.id)
    ).all()

    if not budgets:
        return []

    category_names = dict(
        db.execute(
            select(Category.id, Category.name).where(Category.user_id == user_id)
        ).all()
    )

    window_start = min(start_of_day(b.start_date) for b in budgets)
    window_end = max(end_exclusive(b.end_date) for b in budgets)

    spending = defaultdict(list)

    for category_id, when, amount in db.execute(
        select(
            Transaction.category_id,
            Transaction.transaction_date,
            Transaction.amount,
        ).where(
            Transaction.user_id == user_id,
            Transaction.transaction_type == EXPENSE,
            Transaction.category_id.in_({b.category_id for b in budgets}),
            Transaction.transaction_date >= window_start,
            Transaction.transaction_date < window_end,
        )
    ).all():
        spending[category_id].append((when, float(amount)))

    results = []

    for budget in budgets:
        low = start_of_day(budget.start_date)
        high = end_exclusive(budget.end_date)

        spent = sum(
            amount
            for when, amount in spending.get(budget.category_id, [])
            if low <= when < high
        )

        budget_amount = float(budget.amount)
        percentage = (spent / budget_amount * 100) if budget_amount > 0 else 0

        if spent > budget_amount:
            status = "exceeded"
        elif percentage >= budget.alert_percentage:
            status = "warning"
        else:
            status = "ok"

        results.append(
            {
                "budget_id": budget.id,
                "budget_name": budget.name,
                "category_id": budget.category_id,
                "category_name": category_names.get(budget.category_id),
                "budget_amount": budget_amount,
                "total_spent": round(spent, 2),
                "remaining_amount": round(budget_amount - spent, 2),
                "percentage_used": round(percentage, 2),
                "is_exceeded": spent > budget_amount,
                "alert_percentage": budget.alert_percentage,
                "status": status,
                "start_date": budget.start_date.isoformat(),
                "end_date": budget.end_date.isoformat(),
                "is_active": low <= start_of_day(today) < high,
            }
        )

    return results


def get_budget_alerts(budget_usage: list[dict], today: date | None = None) -> list[dict]:
    """Budgets that are close to, or over, their limit and not yet finished."""

    today = today or date.today()
    alerts = []

    for item in budget_usage:
        still_running = datetime.fromisoformat(item["end_date"]).date() >= today

        if item["status"] == "ok" or not still_running:
            continue

        if item["status"] == "exceeded":
            message = (
                f"You have gone over your '{item['budget_name']}' budget "
                f"by {abs(item['remaining_amount']):.2f}."
            )
        else:
            message = (
                f"You have used {item['percentage_used']:.0f}% of your "
                f"'{item['budget_name']}' budget."
            )

        alerts.append(
            {
                "budget_id": item["budget_id"],
                "budget_name": item["budget_name"],
                "status": item["status"],
                "percentage_used": item["percentage_used"],
                "message": message,
            }
        )

    return alerts


# ---------------------------------------------------------------------
# Recurring expenses
# ---------------------------------------------------------------------

def get_recurring_summary(db: Session, user_id: int) -> dict:
    total, count = db.execute(
        select(
            func.coalesce(func.sum(Transaction.amount), 0),
            func.count(Transaction.id),
        ).where(
            Transaction.user_id == user_id,
            Transaction.transaction_type == EXPENSE,
            Transaction.is_recurring.is_(True),
        )
    ).one()

    return {
        "total_recurring_expense": float(total),
        "recurring_transaction_count": count,
        "recurring_by_category": get_category_spending(
            db, user_id, recurring_only=True
        ),
    }


# ---------------------------------------------------------------------
# This month at a glance
# ---------------------------------------------------------------------

def get_month_overview(
    db: Session,
    user_id: int,
    today: date | None = None,
) -> dict:
    """This month so far, compared with last month, plus a month-end projection."""

    today = today or date.today()

    month_start, month_end = month_bounds(today)
    last_start, last_end = month_bounds(previous_month_start(today))

    current = get_totals(db, user_id, month_start, month_end)
    previous = get_totals(db, user_id, last_start, last_end)

    days_in_month = (month_end - month_start).days + 1
    days_elapsed = today.day

    spent = current["total_expenses"]
    projected = (
        round(spent / days_elapsed * days_in_month, 2)
        if days_elapsed > 0 and spent > 0
        else spent
    )

    previous_spent = previous["total_expenses"]
    change = (
        round((spent - previous_spent) / previous_spent * 100, 1)
        if previous_spent > 0
        else None
    )

    income = current["total_income"]
    savings_rate = (
        round((income - spent) / income * 100, 1) if income > 0 else None
    )

    return {
        "month": today.strftime("%Y-%m"),
        "income": current["total_income"],
        "expenses": spent,
        "net": current["total_income"] - spent,
        "savings_rate": savings_rate,
        "days_elapsed": days_elapsed,
        "days_in_month": days_in_month,
        "projected_month_end_expenses": projected,
        "previous_month": {
            "month": last_start.strftime("%Y-%m"),
            "income": previous["total_income"],
            "expenses": previous_spent,
        },
        "expense_change_percent": change,
        "top_categories": get_category_spending(
            db, user_id, month_start, month_end
        )[:5],
    }
