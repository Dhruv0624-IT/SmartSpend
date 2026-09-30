from datetime import datetime

from pydantic import BaseModel, Field


class SavingsGoalCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    target_amount: float = Field(gt=0)
    current_amount: float = Field(default=0, ge=0)
    deadline: datetime | None = None
    description: str | None = Field(default=None, max_length=255)


class SavingsGoalResponse(BaseModel):
    id: int
    user_id: int
    name: str
    target_amount: float
    current_amount: float
    deadline: datetime | None
    description: str | None

    model_config = {"from_attributes": True}


class SavingsGoalUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=150)
    target_amount: float | None = Field(default=None, gt=0)
    current_amount: float | None = Field(default=None, ge=0)
    deadline: datetime | None = None
    description: str | None = Field(default=None, max_length=255)