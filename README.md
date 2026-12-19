# Expense Tracker

Track expenses, compare monthly spending, and set category budgets in a local Streamlit app. Select a bar or category in **Overview** to see the transactions behind the total.

**Single-user only.** Anyone who can reach the app can read and edit the ledger. Keep it on localhost in a private folder. See the [security audit](SECURITY_AUDIT.md) before sharing or deploying it.

## Quick start

Use PowerShell on 64-bit Windows with Python 3.11. Run these commands from the folder containing `app.py`.

```powershell
py -3.11 -m venv .venv
.venv\Scripts\python.exe -m pip install --only-binary=:all: "setuptools>=84.1.0,<85"
.venv\Scripts\python.exe -m pip install --require-hashes --only-binary=:all: -r requirements-win-py311.lock
.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1
```

Open [the local app](http://127.0.0.1:8501) or use the URL printed by Streamlit. For later launches, run only the last command. Other platforms need a separate lock file based on [requirements.txt](requirements.txt).

## Using the app

- **Overview** compares spending across months and shows recent expenses.
- **Transactions** lets you search, filter, edit, delete, and import expenses. Export results includes every matching page.
- **Budgets** tracks monthly category limits. Enter zero to remove a limit.
- **Insights** shows a spending forecast, unusual expenses, weekday totals, and a currency converter.

## Machine learning

[Three scikit-learn models](src/forecast.py) run locally on your expense history.

| Feature | Method | Minimum history |
| --- | --- | --- |
| Suggest a category from a description | TF-IDF and Multinomial Naive Bayes | 15 descriptions across at least 2 categories |
| Flag unusual expenses for review | Isolation Forest | 20 expenses |
| Estimate next month's spending | Linear regression | 3 past months with expenses |

The forecast excludes the current month and months without entries. You can review and change a suggested category before saving.

## CSV import

Use a UTF-8 CSV with required columns `date`, `amount`, and `category`. The last two columns in this example are optional.

```csv
date,amount,category,description,payment_method
2026-01-05,120.50,Food,Lunch,UPI
```

Each file can contain up to 5,000 expenses, 32 uniquely named columns, and 1 MiB of data. A validation error cancels the entire import. Importing the same file twice creates duplicates.

## Data and configuration

SQLAlchemy stores expenses and budgets in `data/expenses.db` by default. Optional `.env` settings are `DATABASE_URL`, `DEFAULT_CURRENCY`, `CURRENCY_SYMBOL`, and `EXCHANGE_API_URL`. Changing the display currency leaves stored amounts unchanged.

The converter sends the source currency code to an HTTPS rate service and caches rates for one hour. Expense records and amounts stay local with the default database.

<details>
<summary>Try sample data in a separate database</summary>

In a new PowerShell window, run these commands from the project folder. Close that window when finished to return to your normal configuration.

```powershell
$env:DATABASE_URL = 'sqlite:///data/demo.db'
.venv\Scripts\python.exe -m scripts.seed_data
.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1
```

</details>

## Tests

Run the unit and security tests with an in-memory database.

```powershell
.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The optional [browser tests](tests/browser_flows.py) use Playwright and a temporary database.

```powershell
.venv\Scripts\python.exe -m pip install playwright
.venv\Scripts\python.exe -m playwright install chromium
.venv\Scripts\python.exe tests/browser_flows.py
```

## Project structure

[app.py](app.py) loads the Streamlit component from [ui/](ui/). Browser commands pass through [request validation](src/boundary.py) to [actions](src/actions.py) and [database services](src/services.py). No JavaScript build step is required.

See the [product audit](AUDIT.md) for design decisions and limitations.
