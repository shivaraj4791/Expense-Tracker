# Expense Tracker

A local, single-user Streamlit app for recording expenses, comparing monthly spending and setting category limits. It uses the existing SQLite database at `data/expenses.db` by default. Keep it on localhost because anyone who can access the app can view and change the ledger.

## Run on Windows

Use a private Windows directory, including the source files, Python environment and data. Review [the security audit](SECURITY_AUDIT.md) before installing. These commands target 64-bit CPython 3.11 on Windows. For other platforms, resolve and audit a separate lock from `requirements.txt`. Run from the project directory so Streamlit loads its local-only configuration.

```powershell
py -3.11 -m venv .venv
.venv\Scripts\python.exe -m pip install --only-binary=:all: "setuptools>=84.1.0,<85"
.venv\Scripts\python.exe -m pip install --require-hashes --only-binary=:all: -r requirements-win-py311.lock
.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1
```

The optional `.env` settings are `DATABASE_URL`, `DEFAULT_CURRENCY`, `CURRENCY_SYMBOL` and `EXCHANGE_API_URL`. Only use operator-controlled HTTPS rate endpoints with no embedded credentials, query strings or redirects. Currency settings change the displayed unit without converting stored amounts. The converter sends the source currency code to the configured rate service and caches rates for an hour.

## Workflows

- Use **Add expense** from any page. To edit a transaction, select the row or its pencil button. Deletion requires confirmation.
- **Overview** compares the current month through today with the same dates in the previous month where available. Completed months use full totals. Months with future entries are marked and the comparison is suppressed.
- Select a spending bar, a category or the link beside recent transactions to open the corresponding records. Returning via the Transactions tab keeps your filters. **Reset** clears them.
- **Export month** downloads the selected month on Overview and Budgets. **Export results** includes all matching pages in Transactions. **Export all** downloads the full ledger from Insights. All three use CSV.
- Import a UTF-8 CSV with `date,amount,category` and optional `description,payment_method`. Use YYYY-MM-DD or DD/MM/YYYY dates and positive amounts with at most two decimal places. The limits are 1 MiB, 5,000 expenses and 32 uniquely named columns. A validation error cancels the entire import. A second intentional import adds duplicates.
- Reload after a stale edit warning. The app checks for changes made in another tab before updating expenses or budgets. Request limits are per session. If a save times out, check the ledger before resubmitting.
- Budgets recur every month. Enter zero to remove a limit.
- Forecasts use months with recorded expenses before this month. The chart shows up to six past months and an estimate for next month. Missing months are excluded from the fit.

## Development

`app.py` mounts a Streamlit v2 component. The files under `ui/` are combined in the order listed there and share one JavaScript module scope. There is no JavaScript build step. The controller keeps filters and navigation in the browser and sends commands to `src/actions.py`. All writes pass through `src/services.py`. Only use static local files as component code. Escape all dynamic text and attributes with `esc` before including them in HTML.

Run the regression suite with `.venv\Scripts\python.exe -m unittest discover -s tests -v`. It uses an in-memory database and mocked currency rates. To try sample data separately, set `$env:DATABASE_URL = 'sqlite:///data/demo.db'` in a new PowerShell session and run `.venv\Scripts\python.exe -m scripts.seed_data` before starting Streamlit in that session.

The [browser regression suite](tests/browser_flows.py) launches a temporary local server and SQLite database, then removes the test database on exit. It runs separately from the unit suite. Install the optional browser tooling once in the development environment.

```powershell
.venv\Scripts\python.exe -m pip install playwright
.venv\Scripts\python.exe -m playwright install chromium
.venv\Scripts\python.exe tests/browser_flows.py
```

See [the product audit](AUDIT.md) for the design decisions, test scope and remaining limitations.
