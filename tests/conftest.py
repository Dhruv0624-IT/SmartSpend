"""Shared test setup.

The tests run against a throw-away SQLite file, so they need no PostgreSQL
and never touch your real data.
"""

import os
import tempfile

# These must be set BEFORE the app is imported (it reads them at import time).
os.environ["SECRET_KEY"] = "test-secret-key-only-for-automated-tests-0123456789"

# By default a temporary SQLite file is used. To run the same tests against
# a real PostgreSQL database (it will be emptied!), set TEST_DATABASE_URL, e.g.
#   TEST_DATABASE_URL=postgresql://user:pass@localhost/smartspend_test pytest
if os.environ.get("TEST_DATABASE_URL"):
    os.environ["DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]
else:
    _db_file = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    _db_file.close()
    os.environ["DATABASE_URL"] = f"sqlite:///{_db_file.name}"

import pytest
from fastapi.testclient import TestClient

from backend.app.database import Base, engine
from backend.app.main import app
from backend.app.rate_limit import login_limiter

PASSWORD = "Password123"


@pytest.fixture(autouse=True)
def clean_database():
    """Fresh empty tables for every test."""

    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    login_limiter.clear()

    yield


@pytest.fixture
def client():
    return TestClient(app)


def make_user(client, email="alice@example.com", name="Alice"):
    """Register a user and return the Authorization headers for them."""

    response = client.post(
        "/auth/register",
        json={"name": name, "email": email, "password": PASSWORD},
    )
    assert response.status_code == 201, response.text

    response = client.post(
        "/auth/login",
        json={"email": email, "password": PASSWORD},
    )
    assert response.status_code == 200, response.text

    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
def auth(client):
    return make_user(client)


@pytest.fixture
def other_auth(client):
    return make_user(client, email="bob@example.com", name="Bob")


def category_id(client, headers, name):
    """Id of one of the user's categories, by name."""

    categories = client.get("/categories/", headers=headers).json()

    return next(c["id"] for c in categories if c["name"] == name)


def add_transaction(client, headers, **overrides):
    payload = {
        "amount": 100,
        "transaction_type": "expense",
        "transaction_date": "2026-01-15",
    }
    payload.update(overrides)

    response = client.post("/transactions/", json=payload, headers=headers)
    assert response.status_code == 201, response.text

    return response.json()
