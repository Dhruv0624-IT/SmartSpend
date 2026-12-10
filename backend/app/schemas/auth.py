from pydantic import BaseModel, EmailStr, Field, field_validator


def _check_password_bytes(value: str) -> str:
    # bcrypt only looks at the first 72 *bytes*; accented or non-English
    # characters take more than one byte each.
    if len(value.encode("utf-8")) > 72:
        raise ValueError("Password is too long (maximum 72 bytes)")

    return value


def _check_password_strength(value: str) -> str:
    _check_password_bytes(value)

    if not any(char.isalpha() for char in value) or not any(
        char.isdigit() for char in value
    ):
        raise ValueError("Password must contain at least one letter and one number")

    return value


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

    @field_validator("email")
    @classmethod
    def lowercase_email(cls, value: str) -> str:
        return value.lower()

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        return value.strip()

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        return _check_password_strength(value)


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

    # Only checked loosely here: the real check is comparing with the hash,
    # and a wrong password should just say "Invalid email or password".
    password: str = Field(
        min_length=1,
        max_length=128
    )

    @field_validator("email")
    @classmethod
    def lowercase_email(cls, value: str) -> str:
        return value.lower()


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

    @field_validator("email")
    @classmethod
    def lowercase_email(cls, value: str) -> str:
        return value.lower()


# ==================================================
# Change Password
# ==================================================

class PasswordChange(BaseModel):

    current_password: str = Field(
        min_length=1,
        max_length=128
    )

    new_password: str = Field(
        min_length=8,
        max_length=72
    )

    @field_validator("new_password")
    @classmethod
    def validate_new_password(cls, value: str) -> str:
        return _check_password_strength(value)
