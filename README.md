# SmartSpend

A personal finance tracker: record income and expenses, set budgets and savings goals, see where your money goes, and get a machine-learning forecast of your daily spending.

Built with **FastAPI**, **PostgreSQL**, **SQLAlchemy/Alembic**, **scikit-learn** and a plain **HTML/CSS/JavaScript** frontend.

## Features

- **Accounts** with secure login (bcrypt passwords, JWT tokens, login rate limiting)
- **Transactions**: add, edit, delete, plus search, filters (type, category, dates), sorting, paging and totals for the filtered view
- **Categories**: a ready-made set for every new account, fully editable in *Settings*
- **Recurring transactions**: mark rent, salary or subscriptions as weekly / monthly / yearly and they are added automatically
- **CSV and bank statement import**: pick which column is which, with Debit/Credit columns, row-by-row error reports, duplicate detection and automatic category creation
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

Go to **Transactions → Import CSV** and choose a file. SmartSpend shows the first rows and guesses which column is which (it knows common bank headers such as *Txn Date*, *Narration*, *Withdrawal Amt.*, *Deposit Amt.*). Correct anything that is wrong, then press **Import**.

You can describe your file in any of these ways:

- **Amount + Type columns**: `amount` plus a column saying `income` / `expense`.
- **Debit and Credit columns**: typical bank statements. A row with a debit is an expense, a row with a credit is income.
- **Signed amount**: one amount column where negative means expense; choose *Sign of amount* for the type.

The date is required. Category, description, merchant and payment method are optional (rows without a category are saved as uncategorised). See [`samples/sample_transactions.csv`](samples/sample_transactions.csv) for an example.

- If any row is invalid, **nothing is imported** and you get the row numbers and the reasons.
- Rows that are already saved (same date, amount, type, description and merchant) are **skipped**, so importing the same statement twice is safe.
- Tick *Dates are day first* for dates such as `31/01/2026`; SmartSpend pre-ticks it when the file makes that obvious.
- Files up to 5 MB and 10,000 rows are accepted.

For scripts: `POST /import/csv/preview` shows the guess without saving anything, and `POST /import/csv?mapping={"transaction_date":"Txn Date",...}` imports with an explicit mapping.

## Recurring transactions

When you add or edit a transaction, set **Repeats** to weekly, monthly or yearly. SmartSpend then creates the future copies by itself when you log in or open the dashboard (and `POST /transactions/recurring/run`). Things worth knowing:

- Choosing a start date in the past does **not** back-fill old copies; only dates from today on are generated.
- Copies are normal transactions, so you can edit or delete one without affecting the others. A deleted copy is not recreated.
- Monthly repeats on the 31st land on the last day of shorter months and return to the 31st afterwards.
- To stop, edit the original and set **Repeats** back to *Does not repeat*.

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
- Serve it over HTTPS (for example behind Nginx or Caddy). The login token is kept in the browser's `sessionStorage`, so closing the browser logs you out.
- The login limiter keeps its counts in memory, so with several server workers each one counts separately. For a larger deployment replace it with a shared store such as Redis.
- Every response carries basic security headers (no MIME sniffing, no framing, strict referrer policy). Add `Strict-Transport-Security` and a Content-Security-Policy at your HTTPS proxy once you know which CDNs you use.
- After pulling an update run `alembic upgrade head` (the recurring feature adds three optional columns; existing data is untouched).
- A forecast needs at least 12 days of expense history.

## License

Released under the [MIT License](LICENSE).
