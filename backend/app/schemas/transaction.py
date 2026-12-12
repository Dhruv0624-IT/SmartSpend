from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator


# Only these two values are understood by the totals, charts and forecasts.
# Anything else used to be accepted and then silently ignored in every total.
TransactionType = Literal["income", "expense"]

# How often a transaction repeats by itself (empty = it does not).
Recurrence = Literal["weekly", "monthly", "yearly"]


def _normalize_type(value):
    """Accept 'Expense', ' INCOME ' and so on."""
    if isinstance(value, str):
        return value.strip().lower()

    return value


def _normalize_recurrence(value):
    """Accept 'Monthly'; an empty string means 'does not repeat'."""
    if isinstance(value, str):
        return value.strip().lower() or None

    return value


class TransactionCreate(BaseModel):
    category_id: int | None = None
    amount: float = Field(gt=0)
    transaction_type: TransactionType
    description: str | None = Field(default=None, max_length=255)
    merchant: str | None = Field(default=None, max_length=150)
    transaction_date: datetime
    payment_method: str | None = Field(default=None, max_length=50)
    is_recurring: bool = False
    recurrence: Recurrence | None = None

    _lowercase_type = field_validator(
        "transaction_type", mode="before"
    )(_normalize_type)

    _clean_recurrence = field_validator(
        "recurrence", mode="before"
    )(_normalize_recurrence)

    @model_validator(mode="after")
    def repeating_means_recurring(self):
        # A transaction that repeats is, by definition, recurring.
        if self.recurrence:
            self.is_recurring = True

        return self


class TransactionResponse(BaseModel):
    id: int
    user_id: int
    category_id: int | None
    amount: float
    # Plain string on purpose: rows saved before validation existed must
    # still be readable.
    transaction_type: str
    description: str | None
    merchant: str | None
    transaction_date: datetime
    payment_method: str | None
    is_recurring: bool
    recurrence: str | None = None
    recurring_parent_id: int | None = None

    model_config = {
        "from_attributes": True
    }


class TransactionUpdate(BaseModel):
    category_id: int | None = None
    amount: float | None = Field(default=None, gt=0)
    transaction_type: TransactionType | None = None
    description: str | None = Field(default=None, max_length=255)
    merchant: str | None = Field(default=None, max_length=150)
    transaction_date: datetime | None = None
    payment_method: str | None = Field(default=None, max_length=50)
    is_recurring: bool | None = None
    recurrence: Recurrence | None = None

    _lowercase_type = field_validator(
        "transaction_type", mode="before"
    )(_normalize_type)

    _clean_recurrence = field_validator(
        "recurrence", mode="before"
    )(_normalize_recurrence)
