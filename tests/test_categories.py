from tests.conftest import category_id


def test_duplicate_names_are_rejected_ignoring_case(client, auth):
    response = client.post(
        "/categories/",
        json={"name": "food", "type": "expense"},
        headers=auth,
    )

    assert response.status_code == 400


def test_renaming_to_an_existing_name_is_rejected(client, auth):
    transport = category_id(client, auth, "Transport")

    response = client.put(
        f"/categories/{transport}",
        json={"name": "FOOD"},
        headers=auth,
    )

    assert response.status_code == 400


def test_renaming_to_its_own_name_with_different_case_is_allowed(client, auth):
    transport = category_id(client, auth, "Transport")

    response = client.put(
        f"/categories/{transport}",
        json={"name": "TRANSPORT"},
        headers=auth,
    )

    assert response.status_code == 200
    assert response.json()["name"] == "TRANSPORT"


def test_two_users_can_have_the_same_category_name(client, auth, other_auth):
    assert category_id(client, auth, "Food") != category_id(client, other_auth, "Food")


def test_adding_defaults_is_idempotent(client, auth):
    before = len(client.get("/categories/", headers=auth).json())

    # Remove one default, then ask for the defaults again.
    food = category_id(client, auth, "Food")
    client.delete(f"/categories/{food}", headers=auth)

    response = client.post("/categories/defaults", headers=auth)

    assert response.status_code == 201
    assert [c["name"] for c in response.json()] == ["Food"]
    assert len(client.get("/categories/", headers=auth).json()) == before

    # Nothing left to add the second time.
    assert client.post("/categories/defaults", headers=auth).json() == []
