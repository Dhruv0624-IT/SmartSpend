from datetime import datetime

from pydantic import BaseModel, Field


class BudgetCreate(BaseModel):
    category_id: int
    name: str = Field(min_length=2, max_length=100)
    amount: float = Field(gt=0)
    period: str = Field(min_length=3, max_length=20)
    start_date: datetime
    end_date: datetime
    alert_percentage: int = Field(default=80, ge=1, le=100)


class BudgetResponse(BaseModel):
    id: int
    user_id: int
    category_id: int
    name: str
    amount: float
    period: str
    start_date: datetime
    end_date: datetime
    alert_percentage: int

    model_config = {
        "from_attributes": True
    }


class BudgetUpdate(BaseModel):
    category_id: int | None = None
    name: str | None = Field(default=None, min_length=2, max_length=100)
    amount: float | None = Field(default=None, gt=0)
    period: str | None = Field(default=None, min_length=3, max_length=20)
    start_date: datetime | None = None
    end_date: datetime | None = None
    alert_percentage: int | None = Field(default=None, ge=1, le=100)