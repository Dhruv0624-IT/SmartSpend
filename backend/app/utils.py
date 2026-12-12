"""Small helpers shared across the backend."""

from datetime import datetime, timezone


def utcnow() -> datetime:
    """Current UTC time as a naive datetime.

    The database columns are plain ``DateTime`` (no timezone), so we store
    naive UTC values. This replaces the deprecated ``datetime.utcnow()``.
    """
    return datetime.now(timezone.utc).replace(tzinfo=None)
