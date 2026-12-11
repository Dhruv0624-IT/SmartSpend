import io
import json

from tests.conftest import category_id


def post_csv(client, headers, text, path="/import/csv", **params):
    return client.post(
        path,
        files={"file": ("statement.csv", io.BytesIO(text.encode("utf-8")), "text/csv")},
        params=params,
        headers=headers,
    )


def saved(client, headers):
    rows = client.get("/transactions/", headers=headers).json()

    return {r["description"]: r for r in rows}


# A typical bank statement: day/month/year dates, separate withdrawal and
# deposit columns, thousands separators, a column we do not need.
BANK_STATEMENT = (
    "Txn Date,Narration,Withdrawal Amt.,Deposit Amt.,Closing Balance\n"
    "25/03/2026,UPI-SWIGGY-ORDER,\"1,250.50\",,\"48,749.50\"\n"
    "26/03/2026,SALARY MARCH,,\"60,000.00\",\"108,749.50\"\n"
    "27/03/2026,ATM CASH,\"2,000.00\",0.00,\"106,749.50\"\n"
)


def test_bank_statement_with_debit_and_credit_columns(client, auth):
    response = post_csv(client, auth, BANK_STATEMENT, day_first="true")

    assert response.status_code == 200, response.text
    assert response.json()["imported_rows"] == 3

    rows = saved(client, auth)

    swiggy = rows["UPI-SWIGGY-ORDER"]
    assert (swiggy["amount"], swiggy["transaction_type"]) == (1250.5, "expense")
    assert swiggy["transaction_date"].startswith("2026-03-25")
    assert swiggy["category_id"] is None          # no category column: uncategorised

    salary = rows["SALARY MARCH"]
    assert (salary["amount"], salary["transaction_type"]) == (60000.0, "income")

    # "0.00" in the credit column counts as empty.
    assert rows["ATM CASH"]["transaction_type"] == "expense"


def test_bank_statement_dates_are_read_month_first_unless_told_otherwise(client, auth):
    text = "Date,Narration,Debit,Credit\n03/04/2026,Test,10,\n"

    post_csv(client, auth, text)
    assert saved(client, auth)["Test"]["transaction_date"].startswith("2026-03-04")


def test_row_with_both_debit_and_credit_is_rejected_with_its_row_number(client, auth):
    text = "Date,Narration,Debit,Credit\n2026-03-01,Fine,10,\n2026-03-02,Odd,10,5\n"

    response = post_csv(client, auth, text)
    errors = response.json()["detail"]["errors"]

    assert response.status_code == 400
    assert errors == [{"row": 3, "error": "both debit and credit have a value"}]
    assert saved(client, auth) == {}


def test_row_with_neither_debit_nor_credit_is_rejected(client, auth):
    text = "Date,Narration,Debit,Credit\n2026-03-02,Empty,,\n"

    response = post_csv(client, auth, text)

    assert response.status_code == 400
    assert response.json()["detail"]["errors"][0]["error"] == "no debit or credit amount"


def test_a_single_signed_amount_column_can_decide_the_type(client, auth):
    text = "Date,Details,Amount\n2026-03-01,Coffee,-250\n2026-03-02,Refund,1000\n"

    response = post_csv(
        client, auth, text,
        mapping=json.dumps({"transaction_type": "__sign__"}),
    )

    assert response.status_code == 200, response.text
    rows = saved(client, auth)
    assert (rows["Coffee"]["amount"], rows["Coffee"]["transaction_type"]) == (250.0, "expense")
    assert (rows["Refund"]["amount"], rows["Refund"]["transaction_type"]) == (1000.0, "income")


def test_without_a_type_the_sign_is_not_guessed(client, auth):
    text = "Date,Details,Amount\n2026-03-01,Coffee,-250\n"

    response = post_csv(client, auth, text)

    assert response.status_code == 400
    assert "transaction_type" in response.json()["detail"]["missing_columns"]


def test_explicit_mapping_for_unusual_column_names(client, auth):
    text = "When,Spent,Kind,What\n2026-03-01,99,expense,Mystery\n"

    response = post_csv(
        client, auth, text,
        mapping=json.dumps({
            "transaction_date": "When",
            "amount": "Spent",
            "transaction_type": "Kind",
            "description": "What",
        }),
    )

    assert response.status_code == 200, response.text
    assert saved(client, auth)["Mystery"]["amount"] == 99.0


def test_mapping_can_override_a_wrong_guess(client, auth):
    # "Date" is detected as the transaction date, but the user says it is "Posted".
    text = "Date,Posted,Amount,Type,Description\n2020-01-01,2026-03-05,10,expense,Thing\n"

    post_csv(client, auth, text, mapping=json.dumps({"transaction_date": "Posted"}))

    assert saved(client, auth)["Thing"]["transaction_date"].startswith("2026-03-05")


def test_bad_mappings_are_rejected(client, auth):
    text = "Date,Amount,Type\n2026-03-01,10,expense\n"

    def attempt(mapping):
        return post_csv(client, auth, text, mapping=mapping)

    assert attempt("not json").status_code == 400
    assert attempt('["a"]').status_code == 400
    assert attempt(json.dumps({"amount": "Nope"})).status_code == 400
    assert attempt(json.dumps({"colour": "Date"})).status_code == 400
    assert attempt(json.dumps({"amount": "Date", "transaction_date": "Date"})).status_code == 400


def test_categories_still_work_with_a_mapped_file(client, auth):
    text = "Date,Amt,Kind,Group\n2026-03-01,10,expense,food\n"

    response = post_csv(
        client, auth, text,
        mapping=json.dumps({"amount": "Amt", "transaction_type": "Kind", "category": "Group"}),
    )

    assert response.status_code == 200, response.text
    assert list(saved(client, auth).values())[0]["category_id"] == category_id(client, auth, "Food")


# ---------------------------------------------------------------------
# Preview
# ---------------------------------------------------------------------

def test_preview_describes_the_file_and_saves_nothing(client, auth):
    response = post_csv(client, auth, BANK_STATEMENT, path="/import/csv/preview")
    body = response.json()

    assert response.status_code == 200, response.text
    assert body["total_rows"] == 3
    assert body["columns"] == ["Txn Date", "Narration", "Withdrawal Amt.", "Deposit Amt.", "Closing Balance"]
    assert body["sample_rows"][0]["Narration"] == "UPI-SWIGGY-ORDER"
    assert body["suggested_mapping"]["transaction_date"] == "Txn Date"
    assert body["suggested_mapping"]["debit"] == "Withdrawal Amt."
    assert body["suggested_mapping"]["credit"] == "Deposit Amt."
    assert body["suggested_mapping"]["description"] == "Narration"
    assert body["suggested_mapping"]["amount"] is None
    assert body["day_first_suggested"] is True           # 25/03 can only be day first

    assert client.get("/transactions/", headers=auth).json() == []


def test_preview_does_not_claim_day_first_when_it_cannot_tell(client, auth):
    body = post_csv(
        client, auth, "Date,Amount,Type\n03/04/2026,10,expense\n", path="/import/csv/preview"
    ).json()

    assert body["day_first_suggested"] is False


def test_preview_applies_the_same_file_checks(client, auth):
    assert post_csv(client, auth, "", path="/import/csv/preview").status_code == 400

    not_csv = client.post(
        "/import/csv/preview",
        files={"file": ("x.txt", io.BytesIO(b"a,b\n1,2\n"), "text/plain")},
        headers=auth,
    )
    assert not_csv.status_code == 400

    anonymous = client.post(
        "/import/csv/preview",
        files={"file": ("x.csv", io.BytesIO(b"a\n1\n"), "text/csv")},
    )
    assert anonymous.status_code in (401, 403)


def test_a_field_set_to_null_is_not_guessed(client, auth):
    text = "Date,Amount,Type,Category,Description\n2026-03-01,10,expense,Food,Lunch\n"

    # Without a mapping the "Category" column is found automatically ...
    post_csv(client, auth, text)
    assert saved(client, auth)["Lunch"]["category_id"] == category_id(client, auth, "Food")

    # ... but the user can say "this file has no category" and it is left alone.
    client.delete(f"/transactions/{saved(client, auth)['Lunch']['id']}", headers=auth)
    post_csv(client, auth, text, mapping=json.dumps({"category": None}))
    assert saved(client, auth)["Lunch"]["category_id"] is None
