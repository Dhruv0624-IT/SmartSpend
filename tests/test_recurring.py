from datetime import date, datetime, timedelta

from sqlalchemy import select

from backend.app.database import SessionLocal
from backend.app.models import Transaction, User
from backend.app.services.recurring import (
    add_months,
    generate_due_transactions,
    nth_occurrence,
)
from tests.conftest import PASSWORD, add_transaction, category_id


def user_id(email="alice@example.com"):
    with SessionLocal() as db:
        return db.scalar(select(User.id).where(User.email == email))


def insert_template(uid, when, recurrence="monthly", amount=500, **extra):
    """A template saved straight into the database (no 'start from today' rule)."""

    with SessionLocal() as db:
        template = Transaction(
            user_id=uid,
            amount=amount,
            transaction_type="expense",
            description="Rent",
            transaction_date=when,
            is_recurring=True,
            recurrence=recurrence,
            **extra,
        )
        db.add(template)
        db.commit()

        return template.id


def run_generator(uid, today):
    with SessionLocal() as db:
        created = generate_due_transactions(db, uid, today=today)
        db.commit()

        return created


def all_dates(uid):
    with SessionLocal() as db:
        return sorted(
            t.transaction_date.date()
            for t in db.scalars(select(Transaction).where(Transaction.user_id == uid))
        )


# ---------------------------------------------------------------------
# Date arithmetic
# ---------------------------------------------------------------------

def test_month_end_dates_do_not_drift():
    start = datetime(2026, 1, 31, 9, 30)

    assert add_months(start, 1) == datetime(2026, 2, 28, 9, 30)
    assert nth_occurrence(start, "monthly", 2) == datetime(2026, 3, 31, 9, 30)
    assert nth_occurrence(start, "monthly", 3) == datetime(2026, 4, 30, 9, 30)
    assert nth_occurrence(start, "monthly", 4) == datetime(2026, 5, 31, 9, 30)


def test_weekly_yearly_and_leap_day():
    assert nth_occurrence(datetime(2026, 3, 1), "weekly", 3) == datetime(2026, 3, 22)
    assert nth_occurrence(datetime(2028, 2, 29), "yearly", 1) == datetime(2029, 2, 28)
    assert nth_occurrence(datetime(2028, 2, 29), "yearly", 4) == datetime(2032, 2, 29)
    assert nth_occurrence(datetime(2026, 11, 15), "monthly", 3) == datetime(2027, 2, 15)


# ---------------------------------------------------------------------
# The generator
# ---------------------------------------------------------------------

def test_creates_each_due_repeat_once(client, auth):
    uid = user_id()
    insert_template(uid, datetime(2026, 1, 15))

    assert run_generator(uid, date(2026, 4, 20)) == 3   # Feb, Mar, Apr
    assert all_dates(uid) == [
        date(2026, 1, 15), date(2026, 2, 15), date(2026, 3, 15), date(2026, 4, 15),
    ]

    # Running it again straight away changes nothing.
    assert run_generator(uid, date(2026, 4, 20)) == 0
    assert len(all_dates(uid)) == 4


def test_repeat_that_is_not_due_yet_is_not_created(client, auth):
    uid = user_id()
    insert_template(uid, datetime(2026, 1, 15))

    assert run_generator(uid, date(2026, 2, 14)) == 0
    assert run_generator(uid, date(2026, 2, 15)) == 1      # due on the day itself


def test_new_repeats_are_added_later(client, auth):
    uid = user_id()
    insert_template(uid, datetime(2026, 1, 15))

    run_generator(uid, date(2026, 2, 20))
    assert run_generator(uid, date(2026, 5, 20)) == 3      # Mar, Apr, May


def test_a_deleted_copy_is_not_created_again(client, auth):
    uid = user_id()
    insert_template(uid, datetime(2026, 1, 15))
    run_generator(uid, date(2026, 3, 20))

    with SessionLocal() as db:
        copy = db.scalar(
            select(Transaction).where(
                Transaction.user_id == uid,
                Transaction.recurring_parent_id.is_not(None),
                Transaction.transaction_date == datetime(2026, 2, 15),
            )
        )
        db.delete(copy)
        db.commit()

    assert run_generator(uid, date(2026, 3, 20)) == 0
    assert date(2026, 2, 15) not in all_dates(uid)


def test_copies_inherit_the_details_and_link_to_the_original(client, auth):
    uid = user_id()
    food = category_id(client, auth, "Food")
    template_id = insert_template(
        uid, datetime(2026, 1, 1, 8, 0), recurrence="weekly", amount=250.5,
        category_id=food, merchant="Cafe", payment_method="UPI",
    )

    run_generator(uid, date(2026, 1, 9))

    with SessionLocal() as db:
        copy = db.scalar(
            select(Transaction).where(Transaction.recurring_parent_id == template_id)
        )

        assert copy.transaction_date == datetime(2026, 1, 8, 8, 0)
        assert float(copy.amount) == 250.5
        assert (copy.category_id, copy.merchant, copy.payment_method) == (food, "Cafe", "UPI")
        assert copy.is_recurring is True
        assert copy.recurrence is None            # copies do not repeat themselves


def test_only_the_users_own_templates_are_used(client, auth, other_auth):
    insert_template(user_id(), datetime(2026, 1, 15))

    assert run_generator(user_id("bob@example.com"), date(2026, 6, 1)) == 0
    assert all_dates(user_id("bob@example.com")) == []


def test_logging_in_creates_due_repeats(client, auth):
    insert_template(user_id(), datetime(2026, 1, 15))     # years in the past

    client.post("/auth/login", json={"email": "alice@example.com", "password": PASSWORD})

    assert len(client.get("/transactions/", headers=auth).json()) > 1


# ---------------------------------------------------------------------
# Through the API
# ---------------------------------------------------------------------

def test_recurrence_is_saved_and_implies_recurring(client, auth):
    created = add_transaction(client, auth, recurrence="Monthly")

    assert created["recurrence"] == "monthly"
    assert created["is_recurring"] is True


def test_invalid_recurrence_is_rejected_and_empty_means_none(client, auth):
    bad = client.post(
        "/transactions/",
        json={"amount": 5, "transaction_type": "expense",
              "transaction_date": "2026-01-01", "recurrence": "daily"},
        headers=auth,
    )
    assert bad.status_code == 422

    assert add_transaction(client, auth, recurrence="")["recurrence"] is None


def test_making_a_past_transaction_recurring_does_not_fill_in_the_past(client, auth):
    today = date.today()
    add_transaction(client, auth, transaction_date=str(today - timedelta(days=14)),
                    recurrence="weekly")

    response = client.post("/transactions/recurring/run", headers=auth)

    # Only today's repeat (14 days after the original = 2 weeks), not last week's.
    assert response.json() == {"created": 1}

    dates = sorted(t["transaction_date"][:10] for t in client.get("/transactions/", headers=auth).json())
    assert dates == [str(today - timedelta(days=14)), str(today)]

    assert client.post("/transactions/recurring/run", headers=auth).json() == {"created": 0}


def test_switching_repeating_on_and_off_with_an_update(client, auth):
    today = date.today()
    created = add_transaction(client, auth, transaction_date=str(today - timedelta(days=14)))
    url = f"/transactions/{created['id']}"

    on = client.put(url, json={"recurrence": "weekly"}, headers=auth).json()
    assert (on["recurrence"], on["is_recurring"]) == ("weekly", True)

    # Unticking "recurring" stops the repeating too.
    off = client.put(url, json={"is_recurring": False}, headers=auth).json()
    assert (off["recurrence"], off["is_recurring"]) == (None, False)
    assert client.post("/transactions/recurring/run", headers=auth).json() == {"created": 0}

    # Clearing the recurrence directly also works.
    client.put(url, json={"recurrence": "monthly"}, headers=auth)
    cleared = client.put(url, json={"recurrence": None}, headers=auth).json()
    assert cleared["recurrence"] is None


def test_editing_other_fields_keeps_the_repeat_setting(client, auth):
    created = add_transaction(client, auth, recurrence="yearly")

    updated = client.put(
        f"/transactions/{created['id']}", json={"amount": 999}, headers=auth
    ).json()

    assert updated["recurrence"] == "yearly"
    assert updated["is_recurring"] is True


def test_a_generated_copy_cannot_be_made_to_repeat(client, auth):
    uid = user_id()
    insert_template(uid, datetime(2026, 1, 15))
    run_generator(uid, date(2026, 2, 20))

    copies = [t for t in client.get("/transactions/", headers=auth).json()
              if t["recurring_parent_id"]]

    response = client.put(
        f"/transactions/{copies[0]['id']}", json={"recurrence": "weekly"}, headers=auth
    )

    assert response.status_code == 400
