# SmartSpend

A personal finance tracker: record income and expenses, set budgets and savings goals, see where your money goes, and get a machine-learning forecast of your daily spending.

Built with **FastAPI**, **PostgreSQL**, **SQLAlchemy/Alembic**, **scikit-learn** and a plain **HTML/CSS/JavaScript** frontend.

## Features

- **Accounts** with secure login (bcrypt passwords, JWT tokens, login rate limiting)
- **Transactions**: add, edit, delete, plus search, filters (type, category, dates), sorting and paging
- **Categories**: a ready-made set for every new account, fully editable in *Settings*
- **CSV import** with row-by-row error reports, duplicate detection and automatic category creation
- **CSV export** of everything or of just the filtered view
- **Budgets** per category with warnings when you get close to, or go over, the limit
- **Savings goals** with progress tracking
- **Dashboard**: totals, this month vs last month, month-end spending projection, savings rate, charts
- **Analytics**: spending by category, per month, average daily spending, recurring expenses
- **Forecasts**: compares several models (linear regression, random forest, optionally XGBoost) using time-series cross-validation and saves the best prediction

## Quick start

You need **Python 3.10+** and a **PostgreSQL** database (or use Docker, below).

```bash
# 1. Get the code and install the dependencies
git clone https://github.com/Dhruv0624-IT/SmartSpend.git
cd SmartSpend
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt

# 2. Create an empty database (once)
createdb smartspend

# 3. Configure
cp .env.example .env              # then edit .env: DATABASE_URL and SECRET_KEY

# 4. Create the tables
alembic upgrade head

# 5. Run it
uvicorn backend.app.main:app --reload
```

Open **http://127.0.0.1:8000/app/** and create an account. The interactive API documentation is at **http://127.0.0.1:8000/docs**.

The website is served by the same server as the API, so there is nothing else to start. (If you prefer to open the HTML files separately, for example with VS Code Live Server, the pages automatically talk to `http://127.0.0.1:8000`.)

### With Docker

```bash
cp .env.example .env              # set SECRET_KEY and POSTGRES_PASSWORD
docker compose up --build
```

Then open http://localhost:8000/app/. The database and the migrations are handled for you.

## Importing your own data

Go to **Transactions → Import CSV**. The file needs a header row with these columns:

| Column | Required | Notes |
|---|---|---|
| `amount` | yes | A positive number. Symbols such as `₹` and commas are fine. |
| `transaction_type` | yes | `income` or `expense` |
| `transaction_date` | yes | For example `2026-09-21` |
| `category` | yes | Matched to your categories ignoring upper/lower case |
| `description`, `merchant`, `payment_method` | no | |

Other common names (`date`, `type`, `narration`, `notes`) are recognised too. See [`samples/sample_transactions.csv`](samples/sample_transactions.csv) for an example.

- If any row is invalid, **nothing is imported** and you get the row numbers and the reasons.
- Rows that are already saved (same date, amount, type, description and merchant) are **skipped**, so importing the same statement twice is safe.
- Dates like `03/04/2026` are read as month first by default; use the API option `day_first=true` for day first.
- Files up to 5 MB and 10,000 rows are accepted.

## Running the tests

```bash
pip install -r requirements-dev.txt
pytest
```

The tests use a temporary SQLite database, so they need no setup and never touch your data. To run them against PostgreSQL as well (this empties the database you point it at):

```bash
TEST_DATABASE_URL=postgresql+psycopg2://user:pass@localhost/smartspend_test pytest
```

## Project structure

```
backend/app/
    main.py            application setup, CORS, serves the frontend
    routes/            one file per feature (auth, transactions, budgets, ...)
    services/          shared logic: finance.py (all totals and budget maths),
                       transactions.py (filters), defaults.py (starter categories)
    schemas/           request and response validation (Pydantic)
    models/            database tables (SQLAlchemy)
    security.py        password hashing and tokens
    rate_limit.py      login attempt limiter
ml/forecast_model.py   spending forecast
database/migrations/   Alembic migrations
frontend/              the website (config.js and utils.js are shared by every page)
tests/                 automated tests
samples/               example CSV file
```

## Notes for deploying

- Use a long random `SECRET_KEY` and never commit your `.env`.
- Set `CORS_ORIGINS` to your real website address instead of `*`.
- Serve it over HTTPS (for example behind Nginx or Caddy). Login tokens are kept in the browser's `localStorage`.
- The login limiter keeps its counts in memory, so with several server workers each one counts separately. For a larger deployment replace it with a shared store such as Redis.
- A forecast needs at least 12 days of expense history.

## License

Add a license file if you want others to be able to reuse the code.
