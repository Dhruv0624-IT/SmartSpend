from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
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


router = APIRouter(
    prefix="/auth",
    tags=["Authentication"]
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

    existing_user = db.scalar(
        select(User).where(
            User.email == user_data.email
        )
    )


    if existing_user:

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email is already registered"
        )


    new_user = User(

        name=user_data.name,

        email=user_data.email,

        password_hash=
            hash_password(
                user_data.password
            ),

        currency=user_data.currency
    )


    db.add(new_user)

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
    db: Session = Depends(get_db)
):

    user = db.scalar(
        select(User).where(
            User.email == login_data.email
        )
    )


    if not user or not verify_password(
        login_data.password,
        user.password_hash
    ):

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={
                "WWW-Authenticate": "Bearer"
            }
        )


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
    current_user: User = Depends(
        get_current_user
    )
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

    current_user: User = Depends(
        get_current_user
    ),

    db: Session = Depends(get_db)
):

    # Check whether another account already
    # uses this email address.

    existing_user = db.scalar(
        select(User).where(
            User.email == user_data.email,
            User.id != current_user.id
        )
    )


    if existing_user:

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email is already registered"
        )


    # Update profile fields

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

    current_user: User = Depends(
        get_current_user
    ),

    db: Session = Depends(get_db)
):

    # Verify current password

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


    # Hash new password

    current_user.password_hash = hash_password(
        password_data.new_password
    )


    db.commit()


    return {
        "message": "Password changed successfully"
    }