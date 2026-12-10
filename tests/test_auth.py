from tests.conftest import PASSWORD, make_user


def test_register_creates_default_categories(client, auth):
    categories = client.get("/categories/", headers=auth).json()
    names = {c["name"] for c in categories}

    assert {"Food", "Transport", "Salary"} <= names
    assert {c["type"] for c in categories} == {"expense", "income"}


def test_email_is_case_insensitive(client, auth):
    response = client.post(
        "/auth/register",
        json={
            "name": "Alice Again",
            "email": "ALICE@Example.com",
            "password": PASSWORD,
        },
    )

    assert response.status_code == 400

    # ...and logging in with different casing works.
    response = client.post(
        "/auth/login",
        json={"email": "Alice@EXAMPLE.com", "password": PASSWORD},
    )
    assert response.status_code == 200


def test_weak_and_overlong_passwords_are_rejected(client):
    for password in ["onlyletters", "12345678", "short1", "é" * 40 + "1"]:
        response = client.post(
            "/auth/register",
            json={"name": "Test", "email": "t@example.com", "password": password},
        )
        assert response.status_code == 422, password


def test_wrong_password_is_unauthorized(client, auth):
    response = client.post(
        "/auth/login",
        json={"email": "alice@example.com", "password": "WrongPass1"},
    )

    assert response.status_code == 401


def test_login_is_blocked_after_too_many_failures(client, auth):
    for _ in range(5):
        response = client.post(
            "/auth/login",
            json={"email": "alice@example.com", "password": "WrongPass1"},
        )
        assert response.status_code == 401

    # Even the right password is refused while blocked.
    response = client.post(
        "/auth/login",
        json={"email": "alice@example.com", "password": PASSWORD},
    )

    assert response.status_code == 429
    assert "Retry-After" in response.headers


def test_successful_login_resets_the_failure_count(client, auth):
    for _ in range(4):
        client.post(
            "/auth/login",
            json={"email": "alice@example.com", "password": "WrongPass1"},
        )

    ok = client.post(
        "/auth/login",
        json={"email": "alice@example.com", "password": PASSWORD},
    )
    assert ok.status_code == 200

    # Counter starts again, so 4 more failures are still allowed.
    for _ in range(4):
        response = client.post(
            "/auth/login",
            json={"email": "alice@example.com", "password": "WrongPass1"},
        )
        assert response.status_code == 401


def test_change_password(client, auth):
    response = client.put(
        "/auth/me/password",
        json={"current_password": PASSWORD, "new_password": "NewPassword456"},
        headers=auth,
    )
    assert response.status_code == 200

    response = client.post(
        "/auth/login",
        json={"email": "alice@example.com", "password": "NewPassword456"},
    )
    assert response.status_code == 200


def test_protected_routes_need_a_token(client):
    assert client.get("/transactions/").status_code in (401, 403)
    assert client.get("/dashboard/summary").status_code in (401, 403)
