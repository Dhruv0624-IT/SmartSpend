"""Starter categories created for every new account."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models import Category

# (name, type, icon)
DEFAULT_CATEGORIES = [
    ("Food", "expense", "🍔"),
    ("Groceries", "expense", "🛒"),
    ("Transport", "expense", "🚗"),
    ("Utilities", "expense", "💡"),
    ("Rent", "expense", "🏠"),
    ("Shopping", "expense", "🛍️"),
    ("Health", "expense", "💊"),
    ("Entertainment", "expense", "🎬"),
    ("Education", "expense", "📚"),
    ("Travel", "expense", "✈️"),
    ("Other", "expense", "📦"),
    ("Salary", "income", "💼"),
    ("Freelance", "income", "💻"),
    ("Investments", "income", "📈"),
    ("Other Income", "income", "💰"),
]


def create_default_categories(db: Session, user_id: int) -> list[Category]:
    """Add the starter categories the user does not have yet.

    Safe to call more than once: names are compared case-insensitively, so
    nothing is duplicated. Returns only the categories that were created.
    The caller is responsible for committing.
    """

    existing = {
        name.lower()
        for name in db.scalars(
            select(Category.name).where(Category.user_id == user_id)
        ).all()
    }

    created = []

    for name, category_type, icon in DEFAULT_CATEGORIES:
        if name.lower() in existing:
            continue

        category = Category(
            user_id=user_id,
            name=name,
            type=category_type,
            icon=icon,
        )
        db.add(category)
        created.append(category)

    return created
