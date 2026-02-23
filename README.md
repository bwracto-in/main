# Financial Record App

A simple Streamlit-based financial app to store and review:

- Income
- Expenses
- Loan In (money received as loan)
- Loan Out (money lent)

It also exports a **detailed PDF ledger report** for any selected date range.

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Open the local URL shown by Streamlit (typically `http://localhost:8501`).

## Features

- Add transactions with date, type, category, amount, and note.
- Persist records in local SQLite (`finance.db`).
- Filter ledger by date range and transaction type.
- Dashboard metrics for total inflow, outflow, and net balance.
- Export a detailed PDF with line-by-line records + totals.
