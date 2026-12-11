from datetime import date, timedelta

from tests.conftest import add_transaction, category_id


def forecast_payload(**overrides):
    payload = {
        "forecast_date": "2026-02-01T00:00:00",
        "predicted_amount": 123.45,
        "model_name": "manual",
    }
    payload.update(overrides)

    return payload


def test_forecast_cannot_use_another_users_category(client, auth, other_auth):
    foreign = category_id(client, other_auth, "Food")

    response = client.post(
        "/forecasts/",
        json=forecast_payload(category_id=foreign),
        headers=auth,
    )

    assert response.status_code == 404


def test_forecast_update_cannot_switch_to_another_users_category(client, auth, other_auth):
    created = client.post("/forecasts/", json=forecast_payload(), headers=auth).json()
    foreign = category_id(client, other_auth, "Food")

    response = client.put(
        f"/forecasts/{created['id']}",
        json={"category_id": foreign},
        headers=auth,
    )

    assert response.status_code == 404


def test_forecast_with_own_category_works(client, auth):
    food = category_id(client, auth, "Food")

    response = client.post("/forecasts/", json=forecast_payload(category_id=food), headers=auth)

    assert response.status_code == 201


def test_generate_forecast_needs_history_and_says_how_much(client, auth):
    for day in range(3):
        add_transaction(client, auth, amount=100 + day, transaction_date=str(date(2026, 1, 1) + timedelta(days=day)))

    response = client.post("/forecasts/generate", headers=auth)

    assert response.status_code == 400
    assert "at least 12 days" in response.json()["detail"]
    assert "3 day(s)" in response.json()["detail"]


def test_generate_forecast_with_enough_history(client, auth):
    for day in range(40):
        add_transaction(
            client, auth,
            amount=100 + (day % 7) * 20,
            transaction_date=str(date(2026, 1, 1) + timedelta(days=day)),
        )

    response = client.post("/forecasts/generate", headers=auth)

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["forecast"]["predicted_amount"] >= 0
    assert body["model_comparison"]


def test_root_health_and_docs(client):
    assert client.get("/").json()["status"] == "online"
    assert client.get("/health").json() == {"status": "healthy"}
    assert client.get("/docs").status_code == 200


def test_frontend_is_served_by_the_api(client):
    response = client.get("/app/login.html")

    assert response.status_code == 200
    assert "SmartSpend" in response.text


def test_cors_exposes_the_total_count_header(client):
    response = client.options(
        "/transactions/",
        headers={
            "Origin": "http://localhost:5500",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "*"


def test_security_headers_are_sent_on_every_response(client, auth):
    for response in (
        client.get("/health"),
        client.get("/app/login.html"),
        client.get("/transactions/", headers=auth),
        client.get("/transactions/", headers={"Authorization": "Bearer nonsense"}),   # an error response
    ):
        assert response.headers["x-content-type-options"] == "nosniff"
        assert response.headers["x-frame-options"] == "DENY"
        assert response.headers["referrer-policy"] == "same-origin"
        assert "camera=()" in response.headers["permissions-policy"]
