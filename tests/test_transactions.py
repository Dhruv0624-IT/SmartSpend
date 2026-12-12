from tests.conftest import add_transaction, category_id


def test_transaction_type_must_be_income_or_expense(client, auth):
    response = client.post(
        "/transactions/",
        json={
            "amount": 50,
            "transaction_type": "refund",
            "transaction_date": "2026-01-01",
        },
        headers=auth,
    )

    assert response.status_code == 422


def test_transaction_type_is_normalised(client, auth):
    created = add_transaction(client, auth, transaction_type="  Expense ")

    assert created["transaction_type"] == "expense"


def test_update_cannot_set_an_invalid_type(client, auth):
    created = add_transaction(client, auth)

    response = client.put(
        f"/transactions/{created['id']}",
        json={"transaction_type": "gift"},
        headers=auth,
    )

    assert response.status_code == 422


def test_cannot_use_another_users_category(client, auth, other_auth):
    foreign = category_id(client, other_auth, "Food")

    response = client.post(
        "/transactions/",
        json={
            "amount": 10,
            "transaction_type": "expense",
            "transaction_date": "2026-01-01",
            "category_id": foreign,
        },
        headers=auth,
    )

    assert response.status_code == 404


def test_users_only_see_their_own_transactions(client, auth, other_auth):
    mine = add_transaction(client, auth)

    assert client.get("/transactions/", headers=other_auth).json() == []
    assert client.get(f"/transactions/{mine['id']}", headers=other_auth).status_code == 404
    assert client.delete(f"/transactions/{mine['id']}", headers=other_auth).status_code == 404


def seed(client, auth):
    food = category_id(client, auth, "Food")
    rent = category_id(client, auth, "Rent")

    add_transaction(client, auth, amount=250, description="Lunch at Cafe", merchant="Blue Cafe",
                    transaction_date="2026-01-05", category_id=food, payment_method="UPI")
    add_transaction(client, auth, amount=12000, description="January rent",
                    transaction_date="2026-01-10", category_id=rent, payment_method="Bank Transfer")
    add_transaction(client, auth, amount=50000, transaction_type="income",
                    description="Salary", transaction_date="2026-01-31")
    add_transaction(client, auth, amount=90, description="Tea", merchant="Chai Point",
                    transaction_date="2026-02-02", category_id=food, payment_method="Cash")

    return food, rent


def test_default_listing_returns_everything_newest_first(client, auth):
    seed(client, auth)

    response = client.get("/transactions/", headers=auth)
    dates = [t["transaction_date"][:10] for t in response.json()]

    assert dates == sorted(dates, reverse=True)
    assert len(dates) == 4
    assert response.headers["X-Total-Count"] == "4"


def test_filter_by_type_category_dates_and_amount(client, auth):
    food, _ = seed(client, auth)

    def ids(**params):
        response = client.get("/transactions/", params=params, headers=auth)
        assert response.status_code == 200, response.text
        return [t["description"] for t in response.json()]

    assert ids(transaction_type="income") == ["Salary"]
    assert sorted(ids(category_id=food)) == ["Lunch at Cafe", "Tea"]
    assert sorted(ids(start_date="2026-01-06", end_date="2026-01-31")) == ["January rent", "Salary"]
    assert ids(min_amount=1000, max_amount=20000) == ["January rent"]
    assert ids(payment_method="Cash") == ["Tea"]


def test_end_date_includes_the_whole_day(client, auth):
    add_transaction(client, auth, description="Late dinner",
                    transaction_date="2026-03-01T22:30:00")

    response = client.get("/transactions/", params={"end_date": "2026-03-01"}, headers=auth)

    assert len(response.json()) == 1


def test_search_matches_description_and_merchant_ignoring_case(client, auth):
    seed(client, auth)

    def found(text):
        response = client.get("/transactions/", params={"search": text}, headers=auth)
        return sorted(t["description"] for t in response.json())

    assert found("cafe") == ["Lunch at Cafe"]
    assert found("CHAI") == ["Tea"]
    assert found("%") == []          # wildcard characters are treated literally


def test_sorting_and_paging(client, auth):
    seed(client, auth)

    response = client.get(
        "/transactions/",
        params={"sort_by": "amount", "order": "desc", "limit": 2, "offset": 1},
        headers=auth,
    )

    assert [t["amount"] for t in response.json()] == [12000, 250]
    assert response.headers["X-Total-Count"] == "4"   # total ignores limit/offset


def test_invalid_sort_option_is_rejected(client, auth):
    response = client.get("/transactions/", params={"sort_by": "password"}, headers=auth)

    assert response.status_code == 422


def test_summary_covers_every_matching_row_not_just_one_page(client, auth):
    seed(client, auth)

    everything = client.get("/transactions/summary", headers=auth).json()
    assert everything == {
        "total_income": 50000.0,
        "total_expenses": 12340.0,
        "current_balance": 37660.0,
        "transaction_count": 4,
    }

    # The page of rows is smaller, the totals are not.
    page = client.get("/transactions/", params={"limit": 1}, headers=auth)
    assert len(page.json()) == 1
    assert page.headers["X-Total-Count"] == "4"


def test_summary_respects_the_same_filters_as_the_list(client, auth):
    food, _ = seed(client, auth)

    january = client.get(
        "/transactions/summary",
        params={"start_date": "2026-01-01", "end_date": "2026-01-31"},
        headers=auth,
    ).json()
    assert (january["total_expenses"], january["total_income"], january["transaction_count"]) == (12250.0, 50000.0, 3)

    only_food = client.get("/transactions/summary", params={"category_id": food}, headers=auth).json()
    assert (only_food["total_expenses"], only_food["total_income"]) == (340.0, 0.0)

    searched = client.get("/transactions/summary", params={"search": "tea"}, headers=auth).json()
    assert searched["transaction_count"] == 1


def test_summary_is_per_user_and_works_when_empty(client, auth, other_auth):
    seed(client, auth)

    assert client.get("/transactions/summary", headers=other_auth).json() == {
        "total_income": 0.0,
        "total_expenses": 0.0,
        "current_balance": 0.0,
        "transaction_count": 0,
    }


def test_paging_walks_through_every_row_exactly_once(client, auth):
    for day in range(1, 8):
        add_transaction(client, auth, description=f"Row {day}", transaction_date=f"2026-01-{day:02d}")

    seen = []

    for offset in range(0, 7, 3):
        page = client.get("/transactions/", params={"limit": 3, "offset": offset}, headers=auth).json()
        seen += [t["description"] for t in page]

    assert seen == [f"Row {day}" for day in range(7, 0, -1)]


def test_summary_route_is_not_mistaken_for_a_transaction_id(client, auth):
    assert client.get("/transactions/summary", headers=auth).status_code == 200
    assert client.get("/transactions/999999", headers=auth).status_code == 404
