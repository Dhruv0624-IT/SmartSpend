from pydantic import BaseModel, EmailStr, Field


class UserRegister(BaseModel):
    name: str = Field(
        min_length=2,
        max_length=100
    )

    email: EmailStr

    password: str = Field(
        min_length=8,
        max_length=72
    )

    currency: str = Field(
        default="INR",
        max_length=10
    )


class UserResponse(BaseModel):
    id: int
    name: str
    email: EmailStr
    currency: str

    model_config = {
        "from_attributes": True
    }


class UserLogin(BaseModel):
    email: EmailStr

    password: str = Field(
        min_length=8,
        max_length=72
    )


class TokenResponse(BaseModel):
    access_token: str
    token_type: str


# ==================================================
# Update Profile
# ==================================================

class UserUpdate(BaseModel):

    name: str = Field(
        min_length=2,
        max_length=100
    )

    email: EmailStr

    currency: str = Field(
        min_length=1,
        max_length=10
    )


# ==================================================
# Change Password
# ==================================================

class PasswordChange(BaseModel):

    current_password: str = Field(
        min_length=8,
        max_length=72
    )

    new_password: str = Field(
        min_length=8,
        max_length=72
    )