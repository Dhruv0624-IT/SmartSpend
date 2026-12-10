from pydantic import BaseModel, Field, field_validator


def _strip(value):
    return value.strip() if isinstance(value, str) else value


class CategoryCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    type: str = Field(min_length=3, max_length=20)
    icon: str | None = Field(default=None, max_length=50)

    _strip_name = field_validator("name", mode="before")(_strip)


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

    _strip_name = field_validator("name", mode="before")(_strip)
