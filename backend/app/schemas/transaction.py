from datetime import datetime

from pydantic import BaseModel, Field


class TransactionCreate(BaseModel):
    category_id: int | None = None
    amount: float = Field(gt=0)
    transaction_type: str = Field(min_length=3, max_length=20)
    description: str | None = Field(default=None, max_length=255)
    merchant: str | None = Field(default=None, max_length=150)
    transaction_date: datetime
    payment_method: str | None = Field(default=None, max_length=50)
    is_recurring: bool = False


class TransactionResponse(BaseModel):
    id: int
    user_id: int
    category_id: int | None
    amount: float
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
    transaction_type: str | None = Field(
        default=None,
        min_length=3,
        max_length=20
    )
    description: str | None = Field(default=None, max_length=255)
    merchant: str | None = Field(default=None, max_length=150)
    transaction_date: datetime | None = None
    payment_method: str | None = Field(default=None, max_length=50)
    is_recurring: bool | None = None
    