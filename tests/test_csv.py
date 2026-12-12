import io

from tests.conftest import add_transaction, category_id, make_user

HEADER = "amount,transaction_type,transaction_date,description,merchant,payment_method,category\n"


def upload(client, headers, text, filename="data.csv", **params):
    return client.post(
        "/import/csv",
        files={"file": (filename, io.BytesIO(text.encode("utf-8")), "text/csv")},
        params=params,
        headers=headers,
    )


def all_transactions(client, headers):
    return client.get("/transactions/", headers=headers).json()


def test_import_basic_file(client, auth):
    csv_text = HEADER + (
        "2500,expense,2026-09-21,Groceries,Supermarket,UPI,Food\n"
        "50000,income,2026-09-21,Monthly Salary,Company,Bank Transfer,Salary\n"
    )

    response = upload(client, auth, csv_text)

    assert response.status_code == 200, response.text
    assert response.json()["imported_rows"] == 2
    assert len(all_transactions(client, auth)) == 2


def test_importing_the_same_file_twice_does_not_duplicate(client, auth):
    csv_text = HEADER + "2500,expense,2026-09-21,Groceries,Supermarket,UPI,Food\n"

    upload(client, auth, csv_text)
    second = upload(client, auth, csv_text)

    assert second.json()["imported_rows"] == 0
    assert second.json()["skipped_duplicates"] == 1
    assert len(all_transactions(client, auth)) == 1


def test_duplicates_can_be_allowed(client, auth):
    csv_text = HEADER + "100,expense,2026-09-21,Tea,,Cash,Food\n"

    upload(client, auth, csv_text)
    response = upload(client, auth, csv_text, skip_duplicates="false")

    assert response.json()["imported_rows"] == 1
    assert len(all_transactions(client, auth)) == 2


def test_two_identical_purchases_in_one_file_are_both_kept(client, auth):
    csv_text = HEADER + (
        "100,expense,2026-09-21,Tea,,Cash,Food\n"
        "100,expense,2026-09-21,Tea,,Cash,Food\n"
    )

    response = upload(client, auth, csv_text)

    assert response.json()["imported_rows"] == 2


def test_invalid_rows_are_reported_with_row_numbers_and_nothing_is_saved(client, auth):
    csv_text = HEADER + (
        "100,expense,2026-09-21,Good row,,Cash,Food\n"
        "abc,expense,2026-09-21,Bad amount,,Cash,Food\n"
        "100,gift,2026-09-21,Bad type,,Cash,Food\n"
        "100,expense,not-a-date,Bad date,,Cash,Food\n"
        "-5,expense,2026-09-21,Negative,,Cash,Food\n"
    )

    response = upload(client, auth, csv_text)
    detail = response.json()["detail"]

    assert response.status_code == 400
    assert detail["total_errors"] == 4
    assert [e["row"] for e in detail["errors"]] == [3, 4, 5, 6]
    assert all_transactions(client, auth) == []


def test_missing_required_column(client, auth):
    response = upload(client, auth, "amount,description\n10,x\n")

    assert response.status_code == 400
    assert "transaction_type" in response.json()["detail"]["missing_columns"]


def test_unknown_category_is_rejected_by_default(client, auth):
    response = upload(client, auth, HEADER + "10,expense,2026-09-21,x,,Cash,Gadgets\n")

    assert response.status_code == 400
    assert response.json()["detail"]["missing_categories"] == ["Gadgets"]


def test_missing_categories_can_be_created(client, auth):
    response = upload(
        client, auth,
        HEADER + "10,expense,2026-09-21,x,,Cash,Gadgets\n",
        create_missing_categories="true",
    )

    assert response.status_code == 200
    assert response.json()["categories_created"] == ["Gadgets"]
    assert category_id(client, auth, "Gadgets")


def test_category_matching_ignores_case_and_blank_category_is_allowed(client, auth):
    response = upload(
        client, auth,
        HEADER + (
            "10,expense,2026-09-21,a,,Cash,food\n"
            "20,expense,2026-09-21,b,,Cash,\n"
        ),
    )

    assert response.status_code == 200
    by_description = {t["description"]: t for t in all_transactions(client, auth)}
    assert by_description["a"]["category_id"] == category_id(client, auth, "Food")
    assert by_description["b"]["category_id"] is None


def test_alternative_column_names_currency_symbols_and_day_first_dates(client, auth):
    csv_text = (
        "Date,Type,Amount,Category,Narration\n"
        "03/04/2026,Expense,\"₹1,250.50\",Food,Dinner\n"
    )

    response = upload(client, auth, csv_text, day_first="true")

    assert response.status_code == 200, response.text
    transaction = all_transactions(client, auth)[0]
    assert transaction["amount"] == 1250.5
    assert transaction["transaction_date"].startswith("2026-04-03")
    assert transaction["description"] == "Dinner"


def test_only_csv_files_and_size_limit(client, auth):
    assert upload(client, auth, "x", filename="data.txt").status_code == 400

    big = HEADER + "1,expense,2026-01-01,x,,Cash,Food\n" * 200_000
    assert upload(client, auth, big).status_code == 413


def test_export_contains_the_data_and_can_be_imported_again(client, auth):
    add_transaction(client, auth, amount=250, description="Lunch", merchant="Cafe",
                    payment_method="UPI", category_id=category_id(client, auth, "Food"),
                    transaction_date="2026-01-05")
    add_transaction(client, auth, amount=500, transaction_type="income",
                    description="Bonus", transaction_date="2026-01-06")

    response = client.get("/export/csv", headers=auth)

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert "attachment" in response.headers["content-disposition"]
    assert response.text.startswith("﻿amount,transaction_type")
    assert "250.00,expense,2026-01-05,Lunch,Cafe,UPI,Food,false" in response.text

    # Round trip into a different account.
    bob = make_user(client, email="bob@example.com", name="Bob")
    imported = upload(client, bob, response.text, create_missing_categories="true")

    assert imported.status_code == 200, imported.text
    assert imported.json()["imported_rows"] == 2


def test_export_respects_filters(client, auth):
    add_transaction(client, auth, description="Keep", transaction_date="2026-01-05")
    add_transaction(client, auth, description="Skip", transaction_date="2026-03-05")

    response = client.get("/export/csv", params={"end_date": "2026-02-01"}, headers=auth)

    assert "Keep" in response.text
    assert "Skip" not in response.text


def test_export_blocks_formula_injection(client, auth):
    add_transaction(client, auth, description="=HYPERLINK(\"http://evil\")")

    response = client.get("/export/csv", headers=auth)

    assert "'=HYPERLINK" in response.text
