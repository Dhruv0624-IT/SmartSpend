"""Working out which column of an uploaded CSV means what.

Our own export uses the names "amount", "transaction_type", ... but bank
statements call things "Txn Date", "Narration", "Withdrawal Amt." and so on,
and many have separate Debit and Credit columns instead of one amount plus a
type. This module recognises the common names and lets the user override the
guess with an explicit mapping.
"""

import re

import pandas as pd

# The fields SmartSpend understands.
FIELDS = [
    "transaction_date",
    "amount",
    "debit",
    "credit",
    "transaction_type",
    "category",
    "description",
    "merchant",
    "payment_method",
]

# Special value for "transaction_type": there is no such column, the sign of
# the amount decides (negative = expense, positive = income).
SIGN_OF_AMOUNT = "__sign__"


# Normalised header (lower case, letters and digits only, single spaces) -> field.
_ALIASES = {
    # date
    "transaction date": "transaction_date",
    "date": "transaction_date",
    "txn date": "transaction_date",
    "tran date": "transaction_date",
    "posting date": "transaction_date",
    "booking date": "transaction_date",
    "value date": "transaction_date",
    # single amount
    "amount": "amount",
    "amount inr": "amount",
    "transaction amount": "amount",
    "txn amount": "amount",
    # split amounts (bank statements)
    "debit": "debit",
    "debit amount": "debit",
    "debit amt": "debit",
    "withdrawal": "debit",
    "withdrawals": "debit",
    "withdrawal amt": "debit",
    "withdrawal amount": "debit",
    "dr": "debit",
    "credit": "credit",
    "credit amount": "credit",
    "credit amt": "credit",
    "deposit": "credit",
    "deposits": "credit",
    "deposit amt": "credit",
    "deposit amount": "credit",
    "cr": "credit",
    # type
    "transaction type": "transaction_type",
    "type": "transaction_type",
    "txn type": "transaction_type",
    # other
    "category": "category",
    "description": "description",
    "narration": "description",
    "particulars": "description",
    "details": "description",
    "remarks": "description",
    "transaction remarks": "description",
    "note": "description",
    "notes": "description",
    "merchant": "merchant",
    "payee": "merchant",
    "payment method": "payment_method",
    "payment mode": "payment_method",
    "mode": "payment_method",
}


def normalize_header(name) -> str:
    """"Withdrawal Amt." -> "withdrawal amt"; "payment_method" -> "payment method"."""

    text = re.sub(r"[^a-z0-9]+", " ", str(name).lower())

    return text.strip()


def clean_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Drop index columns that spreadsheet programs add ("Unnamed: 0")."""

    keep = [
        column for column in df.columns
        if not str(column).lower().startswith("unnamed")
    ]

    return df.loc[:, keep]


def detect_mapping(columns: list[str]) -> dict[str, str | None]:
    """Guess field -> column name from the headers. Unknown fields map to None.

    If two columns look like the same field (for example "Date" and
    "Value Date") the first one in the file wins.
    """

    found: dict[str, str | None] = {field: None for field in FIELDS}

    for column in columns:
        field = _ALIASES.get(normalize_header(column))

        if field and found[field] is None:
            found[field] = column

    return found


def apply_mapping(
    df: pd.DataFrame,
    mapping: dict[str, str] | None,
) -> tuple[pd.DataFrame, dict[str, str | None], bool]:
    """Rename the file's columns to SmartSpend field names.

    ``mapping`` is what the user chose (field -> column name); anything they
    did not choose is detected automatically. Returns the renamed data, the
    mapping that was really used, and whether the type comes from the sign.

    Raises ValueError with a readable message for a bad mapping.
    """

    mapping = dict(mapping or {})
    columns = list(df.columns)

    for field in mapping:
        if field not in FIELDS:
            raise ValueError(f"Unknown field in mapping: {field}")

    # An empty value means "this file has no such column": do not guess one.
    ignored = {field for field, column in mapping.items() if not column}
    mapping = {field: column for field, column in mapping.items() if column}

    sign_of_amount = mapping.get("transaction_type") == SIGN_OF_AMOUNT

    if sign_of_amount:
        mapping.pop("transaction_type")

    for field, column in mapping.items():
        if column not in columns:
            raise ValueError(f"Column '{column}' (for {field}) is not in the file")

    if len(set(mapping.values())) != len(mapping):
        raise ValueError("The same column cannot be used for two different fields")

    used = {field: mapping[field] for field in mapping}

    # Fill the gaps with automatic detection, never reusing a column that
    # the user already assigned.
    taken = set(used.values())

    for field, column in detect_mapping(
        [c for c in columns if c not in taken]
    ).items():
        if field not in used and field not in ignored and column is not None:
            if field == "transaction_type" and sign_of_amount:
                continue

            used[field] = column

    renamed = df[list(used.values())].copy()
    renamed.columns = list(used.keys())

    full = {field: used.get(field) for field in FIELDS}

    return renamed, full, sign_of_amount


def guess_day_first(values) -> bool:
    """True when the dates are clearly day-first (e.g. 25/03/2026).

    Only a day above 12 in the first position is proof. When every date is
    ambiguous (03/04/2026) this returns False and the user can tick the box.
    """

    for value in values:
        match = re.match(r"^\s*(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{2,4})", str(value))

        if match and int(match.group(1)) > 12:
            return True

    return False
