from pydantic import BaseModel, Field


class CategoryCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    type: str = Field(min_length=3, max_length=20)
    icon: str | None = Field(default=None, max_length=50)


class CategoryResponse(BaseModel):
    id: int
    user_id: int
    name: str
    type: str
    icon: str | None

    model_config = {
        "from_attributes": True
    }


class CategoryUpdate(BaseModel):
    name: str | None = Field(
        default=None,
        min_length=2,
        max_length=100
    )

    type: str | None = Field(
        default=None,
        min_length=3,
        max_length=20
    )

    icon: str | None = Field(
        default=None,
        max_length=50
    )
    