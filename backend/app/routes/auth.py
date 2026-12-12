import logging

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.models import User

from backend.app.schemas.auth import (
    UserRegister,
    UserResponse,
    UserLogin,
    TokenResponse,
    UserUpdate,
    PasswordChange,
)

from backend.app.security import (
    hash_password,
    verify_password,
    create_access_token,
)

from backend.app.dependencies import get_current_user
from backend.app.rate_limit import login_limiter
from backend.app.services.defaults import create_default_categories
from backend.app.services.recurring import generate_due_transactions

logger = logging.getLogger("smartspend.auth")


router = APIRouter(
    prefix="/auth",
    tags=["Authentication"]
)


def _find_user_by_email(db: Session, email: str) -> User | None:
    """Look a user up ignoring upper/lower case in the email address."""

    return db.scalar(
        select(User).where(
            func.lower(User.email) == email.lower()
        )
    )


# ==================================================
# REGISTER
# ==================================================

@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED
)
def register_user(
    user_data: UserRegister,
    db: Session = Depends(get_db)
):

    if _find_user_by_email(db, user_data.email):

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email is already registered"
        )

    new_user = User(
        name=user_data.name,
        email=user_data.email,
        password_hash=hash_password(user_data.password),
        currency=user_data.currency
    )

    db.add(new_user)
    db.flush()

    # Give every new account a ready-to-use set of categories.
    create_default_categories(db, new_user.id)

    db.commit()
    db.refresh(new_user)

    return new_user


# ==================================================
# LOGIN
# ==================================================

@router.post(
    "/login",
    response_model=TokenResponse
)
def login_user(
    login_data: UserLogin,
    request: Request,
    db: Session = Depends(get_db)
):

    client_ip = request.client.host if request.client else "unknown"
    limiter_key = f"{client_ip}|{login_data.email}"

    wait_seconds = login_limiter.seconds_until_allowed(limiter_key)

    if wait_seconds:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=(
                "Too many failed login attempts. "
                f"Please try again in {wait_seconds} seconds."
            ),
            headers={"Retry-After": str(wait_seconds)}
        )

    user = _find_user_by_email(db, login_data.email)

    if not user or not verify_password(
        login_data.password,
        user.password_hash
    ):

        login_limiter.record_failure(limiter_key)

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={
                "WWW-Authenticate": "Bearer"
            }
        )

    login_limiter.reset(limiter_key)

    # Create any repeating transactions (rent, subscriptions ...) that came
    # due since the last visit. A problem here must never block the login.
    try:
        generate_due_transactions(db, user.id)
        db.commit()

    except Exception:
        db.rollback()
        logger.exception("Could not create recurring transactions for user %s", user.id)

    access_token = create_access_token(
        data={
            "sub": str(user.id)
        }
    )

    return {
        "access_token": access_token,
        "token_type": "bearer"
    }


# ==================================================
# GET CURRENT USER
# ==================================================

@router.get(
    "/me",
    response_model=UserResponse
)
def get_my_profile(
    current_user: User = Depends(get_current_user)
):

    return current_user


# ==================================================
# UPDATE PROFILE
# ==================================================

@router.put(
    "/me",
    response_model=UserResponse
)
def update_my_profile(
    user_data: UserUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    # Check whether another account already uses this email address.
    existing_user = db.scalar(
        select(User).where(
            func.lower(User.email) == user_data.email.lower(),
            User.id != current_user.id
        )
    )

    if existing_user:

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email is already registered"
        )

    current_user.name = user_data.name
    current_user.email = user_data.email
    current_user.currency = user_data.currency

    db.commit()
    db.refresh(current_user)

    return current_user


# ==================================================
# CHANGE PASSWORD
# ==================================================

@router.put(
    "/me/password"
)
def change_my_password(
    password_data: PasswordChange,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    if not verify_password(
        password_data.current_password,
        current_user.password_hash
    ):

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect"
        )

    # Prevent using the same password
    if verify_password(
        password_data.new_password,
        current_user.password_hash
    ):

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password must be different from the current password"
        )

    current_user.password_hash = hash_password(
        password_data.new_password
    )

    db.commit()

    return {
        "message": "Password changed successfully"
    }
