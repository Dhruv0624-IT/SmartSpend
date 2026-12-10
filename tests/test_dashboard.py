import calendar
from datetime import date, timedelta

import pytest

from tests.conftest import add_transaction, category_id


def create_budget(client, headers, category, amount, start, end, alert=80):
    response = client.post(
        "/budgets/",
        json={
            "category_id": category,
            "name": "Test budget",
            "amount": amount,
            "period": "monthly",
            "start_date": f"{start}T00:00:00Z",
            "end_date": f"{end}T00:00:00Z",
            "alert_percentage": alert,
        },
        headers=headers,
    )
    assert response.status_code == 201, response.text

    return response.json()


def test_summary_totals(client, auth):
    add_transaction(client, auth, amount=1000, transaction_type="income")
    add_transaction(client, auth, amount=300)
    add_transaction(client, auth, amount=200)

    summary = client.get("/analytics/summary", headers=auth).json()

    assert summary == {
        "total_income": 1000.0,
        "total_expenses": 500.0,
        "current_balance": 500.0,
        "transaction_count": 3,
    }
    assert client.get("/dashboard/summary", headers=auth).json()["summary"] == summary


def test_category_spending_includes_uncategorised(client, auth):
    food = category_id(client, auth, "Food")
    add_transaction(client, auth, amount=300, category_id=food)
    add_transaction(client, auth, amount=100)

    spending = client.get("/analytics/category-spending", headers=auth).json()

    assert spending == [
        {"category": "Food", "total": 300.0},
        {"category": "Uncategorized", "total": 100.0},
    ]


def test_monthly_spending_and_cashflow(client, auth):
    add_transaction(client, auth, amount=100, transaction_date="2026-01-10")
    add_transaction(client, auth, amount=50, transaction_date="2026-01-20")
    add_transaction(client, auth, amount=70, transaction_date="2026-02-03")
    add_transaction(client, auth, amount=900, transaction_type="income", transaction_date="2026-02-01")

    assert client.get("/analytics/monthly-spending", headers=auth).json() == [
        {"month": "2026-01", "total": 150.0},
        {"month": "2026-02", "total": 70.0},
    ]

    cashflow = client.get("/analytics/monthly-cashflow", headers=auth).json()
    assert cashflow[1] == {"month": "2026-02", "income": 900.0, "expenses": 70.0, "net": 830.0}


def test_average_daily_spending_uses_calendar_days(client, auth):
    # 300 spent on only 2 days that are 10 calendar days apart.
    add_transaction(client, auth, amount=100, transaction_date="2026-01-01")
    add_transaction(client, auth, amount=200, transaction_date="2026-01-10")

    result = client.get("/analytics/average-daily-spending", headers=auth).json()

    assert result["calendar_days"] == 10
    assert result["spending_days"] == 2
    assert result["average_daily_spending"] == 30.0
    assert result["average_per_spending_day"] == 150.0


def test_average_daily_spending_with_no_data(client, auth):
    result = client.get("/analytics/average-daily-spending", headers=auth).json()

    assert result["average_daily_spending"] == 0.0


def test_budget_includes_spending_later_on_the_last_day(client, auth):
    food = category_id(client, auth, "Food")
    create_budget(client, auth, food, 1000, "2026-01-01", "2026-01-31")

    add_transaction(client, auth, amount=400, category_id=food, transaction_date="2026-01-31T18:45:00")
    add_transaction(client, auth, amount=999, category_id=food, transaction_date="2026-02-01T00:00:00")  # outside

    usage = client.get("/analytics/budget-usage", headers=auth).json()[0]

    assert usage["total_spent"] == 400.0
    assert usage["remaining_amount"] == 600.0
    assert usage["status"] == "ok"


@pytest.mark.parametrize(
    "spent, status",
    [(500, "ok"), (800, "warning"), (1000, "warning"), (1001, "exceeded")],
)
def test_budget_status(client, auth, spent, status):
    food = category_id(client, auth, "Food")
    create_budget(client, auth, food, 1000, "2026-01-01", "2026-01-31", alert=80)
    add_transaction(client, auth, amount=spent, category_id=food, transaction_date="2026-01-15")

    usage = client.get("/analytics/budget-usage", headers=auth).json()[0]

    assert usage["status"] == status
    assert usage["is_exceeded"] == (status == "exceeded")


def test_budget_ignores_other_categories_and_income(client, auth):
    food = category_id(client, auth, "Food")
    travel = category_id(client, auth, "Travel")
    create_budget(client, auth, food, 1000, "2026-01-01", "2026-01-31")

    add_transaction(client, auth, amount=100, category_id=travel, transaction_date="2026-01-10")
    add_transaction(client, auth, amount=100, category_id=food, transaction_type="income", transaction_date="2026-01-10")

    assert client.get("/analytics/budget-usage", headers=auth).json()[0]["total_spent"] == 0.0


def test_dashboard_alerts_only_for_running_budgets(client, auth):
    food = category_id(client, auth, "Food")
    travel = category_id(client, auth, "Travel")
    today = date.today()

    # Running budget, over its limit -> alert.
    create_budget(client, auth, food, 100, today - timedelta(days=5), today + timedelta(days=5))
    add_transaction(client, auth, amount=150, category_id=food, transaction_date=str(today))

    # Finished budget, also over -> no alert.
    create_budget(client, auth, travel, 100, "2025-01-01", "2025-01-31")
    add_transaction(client, auth, amount=150, category_id=travel, transaction_date="2025-01-10")

    alerts = client.get("/dashboard/summary", headers=auth).json()["alerts"]

    assert len(alerts) == 1
    assert alerts[0]["status"] == "exceeded"
    assert "gone over" in alerts[0]["message"]


def test_month_overview_projection_and_comparison(client, auth):
    today = date.today()
    this_month_start = today.replace(day=1)
    last_month_day = (this_month_start - timedelta(days=1)).replace(day=15)

    add_transaction(client, auth, amount=3000, transaction_type="income", transaction_date=str(this_month_start))
    add_transaction(client, auth, amount=600, transaction_date=str(this_month_start))
    add_transaction(client, auth, amount=400, transaction_date=str(last_month_day))

    overview = client.get("/analytics/month-overview", headers=auth).json()

    days_in_month = calendar.monthrange(today.year, today.month)[1]

    assert overview["month"] == today.strftime("%Y-%m")
    assert overview["income"] == 3000.0
    assert overview["expenses"] == 600.0
    assert overview["previous_month"]["expenses"] == 400.0
    assert overview["expense_change_percent"] == 50.0
    assert overview["savings_rate"] == 80.0
    assert overview["days_in_month"] == days_in_month
    assert overview["projected_month_end_expenses"] == round(600 / today.day * days_in_month, 2)


def test_month_overview_with_no_data(client, auth):
    overview = client.get("/analytics/month-overview", headers=auth).json()

    assert overview["expenses"] == 0.0
    assert overview["projected_month_end_expenses"] == 0.0
    assert overview["expense_change_percent"] is None
    assert overview["savings_rate"] is None


def test_recurring_summary(client, auth):
    food = category_id(client, auth, "Food")
    add_transaction(client, auth, amount=100, is_recurring=True, category_id=food)
    add_transaction(client, auth, amount=50)

    result = client.get("/analytics/recurring-expenses", headers=auth).json()

    assert result["total_recurring_expense"] == 100.0
    assert result["recurring_transaction_count"] == 1
    assert result["recurring_by_category"] == [{"category": "Food", "total": 100.0}]
