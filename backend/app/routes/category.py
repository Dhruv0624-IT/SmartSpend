from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.models import Category, User
from backend.app.schemas.category import (
    CategoryCreate,
    CategoryResponse,
    CategoryUpdate,
)
from backend.app.dependencies import get_current_user
from backend.app.services.defaults import create_default_categories


router = APIRouter(
    prefix="/categories",
    tags=["Categories"]
)


def _name_taken(
    db: Session,
    user_id: int,
    name: str,
    ignore_id: int | None = None,
) -> bool:
    """True if the user already has a category with this name.

    The comparison ignores upper/lower case, so "Food" and "food" count as
    the same category (the CSV import also matches names that way).
    """

    stmt = select(Category.id).where(
        Category.user_id == user_id,
        func.lower(Category.name) == name.strip().lower()
    )

    if ignore_id is not None:
        stmt = stmt.where(Category.id != ignore_id)

    return db.scalar(stmt) is not None


@router.post(
    "/",
    response_model=CategoryResponse,
    status_code=status.HTTP_201_CREATED
)
def create_category(
    category_data: CategoryCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if _name_taken(db, current_user.id, category_data.name):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Category already exists"
        )

    new_category = Category(
        user_id=current_user.id,
        name=category_data.name,
        type=category_data.type,
        icon=category_data.icon
    )

    db.add(new_category)
    db.commit()
    db.refresh(new_category)

    return new_category


@router.post(
    "/defaults",
    response_model=list[CategoryResponse],
    status_code=status.HTTP_201_CREATED
)
def add_default_categories(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Add the standard starter categories the user does not have yet.

    Handy for accounts created before default categories existed. Returns
    only the categories that were added (an empty list if nothing was missing).
    """

    created = create_default_categories(db, current_user.id)

    db.commit()

    for category in created:
        db.refresh(category)

    return created


@router.get(
    "/",
    response_model=list[CategoryResponse]
)
def get_categories(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    categories = db.scalars(
        select(Category)
        .where(Category.user_id == current_user.id)
        .order_by(Category.name)
    ).all()

    return categories


@router.get(
    "/{category_id}",
    response_model=CategoryResponse
)
def get_category(
    category_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    category = db.scalar(
        select(Category).where(
            Category.id == category_id,
            Category.user_id == current_user.id
        )
    )

    if not category:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Category not found"
        )

    return category


@router.put(
    "/{category_id}",
    response_model=CategoryResponse
)
def update_category(
    category_id: int,
    category_data: CategoryUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    category = db.scalar(
        select(Category).where(
            Category.id == category_id,
            Category.user_id == current_user.id
        )
    )

    if not category:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Category not found"
        )

    if category_data.name is not None:
        # Renaming used to skip the duplicate check.
        if _name_taken(
            db,
            current_user.id,
            category_data.name,
            ignore_id=category.id
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Category already exists"
            )

        category.name = category_data.name

    if category_data.type is not None:
        category.type = category_data.type

    if category_data.icon is not None:
        category.icon = category_data.icon

    db.commit()
    db.refresh(category)

    return category


@router.delete(
    "/{category_id}",
    status_code=status.HTTP_204_NO_CONTENT
)
def delete_category(
    category_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    category = db.scalar(
        select(Category).where(
            Category.id == category_id,
            Category.user_id == current_user.id
        )
    )

    if not category:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Category not found"
        )

    db.delete(category)
    db.commit()

    return None
