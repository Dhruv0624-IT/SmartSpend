from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator


# Only these two values are understood by the totals, charts and forecasts.
# Anything else used to be accepted and then silently ignored in every total.
TransactionType = Literal["income", "expense"]


def _normalize_type(value):
    """Accept 'Expense', ' INCOME ' and so on."""
    if isinstance(value, str):
        return value.strip().lower()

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

    _lowercase_type = field_validator(
        "transaction_type", mode="before"
    )(_normalize_type)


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

    _lowercase_type = field_validator(
        "transaction_type", mode="before"
    )(_normalize_type)
