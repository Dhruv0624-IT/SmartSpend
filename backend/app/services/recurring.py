"""Automatic repeating transactions (rent, subscriptions, salary ...).

A transaction can be given a ``recurrence`` of "weekly", "monthly" or
"yearly". That original is the *template*. Every time ``generate_due_transactions``
runs, it creates a copy of the template for each repeat date that has
arrived and does not exist yet.

How duplicates are avoided
--------------------------
The template remembers ``recurrence_generated_until``: the date of the last
copy that was created. A run only creates copies *after* that date, then
moves it forward. So

* running it twice in a row creates nothing the second time, and
* if you delete a copy by hand it is not created again.

Repeat dates are always worked out from the template's own date (the 3rd
repeat of a monthly 31 January is 30 April, the 4th is 31 May), so a short
month never makes the day drift earlier for good.
"""

import calendar
import logging
from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models import Transaction
from backend.app.services.finance import end_exclusive, start_of_day

logger = logging.getLogger("smartspend.recurring")

RECURRENCES = ("weekly", "monthly", "yearly")

# Safety limits, so a mistake can never create thousands of rows.
MAX_COPIES_PER_TEMPLATE_PER_RUN = 400
MAX_STEPS = 6000


def add_months(value: datetime, months: int) -> datetime:
    """Move a date forward by whole months, keeping the day when possible."""

    index = value.month - 1 + months
    year = value.year + index // 12
    month = index % 12 + 1
    day = min(value.day, calendar.monthrange(year, month)[1])

    return value.replace(year=year, month=month, day=day)


def nth_occurrence(anchor: datetime, recurrence: str, n: int) -> datetime:
    """The date of the n-th repeat (n = 1 is the first repeat after the original)."""

    if recurrence == "weekly":
        return anchor + timedelta(weeks=n)

    if recurrence == "monthly":
        return add_months(anchor, n)

    if recurrence == "yearly":
        return add_months(anchor, 12 * n)

    raise ValueError(f"Unknown recurrence: {recurrence}")


def initial_generated_until(transaction_date: datetime, today: date | None = None) -> datetime:
    """Where copy creation starts when a transaction is first made recurring.

    Past repeats are NOT filled in (that could duplicate entries the user
    already typed in by hand). Repeats from today onwards are created.
    """

    today = today or date.today()

    # One second before today starts, so a repeat at exactly midnight today counts.
    start = start_of_day(today) - timedelta(seconds=1)

    return max(transaction_date, start)


def generate_due_transactions(
    db: Session,
    user_id: int,
    today: date | None = None,
) -> int:
    """Create the copies that are due for this user. Returns how many were made.

    Does not commit; the caller decides when to commit.
    """

    today = today or date.today()
    limit = end_exclusive(today)   # repeats before this moment are due

    templates = db.scalars(
        select(Transaction).where(
            Transaction.user_id == user_id,
            Transaction.recurrence.is_not(None),
            Transaction.recurring_parent_id.is_(None),
        )
    ).all()

    created = 0

    for template in templates:

        if template.recurrence not in RECURRENCES:
            logger.warning(
                "Transaction %s has an unknown recurrence %r; skipped",
                template.id, template.recurrence,
            )
            continue

        pointer = template.recurrence_generated_until or template.transaction_date
        newest = None
        made = 0

        for n in range(1, MAX_STEPS):

            when = nth_occurrence(template.transaction_date, template.recurrence, n)

            if when >= limit or made >= MAX_COPIES_PER_TEMPLATE_PER_RUN:
                break

            if when <= pointer:
                continue

            db.add(
                Transaction(
                    user_id=template.user_id,
                    category_id=template.category_id,
                    amount=template.amount,
                    transaction_type=template.transaction_type,
                    description=template.description,
                    merchant=template.merchant,
                    transaction_date=when,
                    payment_method=template.payment_method,
                    is_recurring=True,
                    recurring_parent_id=template.id,
                )
            )

            newest = when
            made += 1

        if newest is not None:
            template.recurrence_generated_until = newest
            created += made

    if created:
        db.flush()

    return created
