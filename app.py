import sqlite3
from contextlib import closing
from dataclasses import dataclass
from datetime import date, datetime
from io import BytesIO
from pathlib import Path

import streamlit as st
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

DB_PATH = Path("finance.db")


@dataclass
class Entry:
    entry_date: str
    category: str
    kind: str
    amount: float
    note: str


def init_db() -> None:
    with closing(sqlite3.connect(DB_PATH)) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS entries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                entry_date TEXT NOT NULL,
                category TEXT NOT NULL,
                kind TEXT NOT NULL CHECK (kind IN ('Income', 'Expense', 'Loan In', 'Loan Out')),
                amount REAL NOT NULL CHECK (amount >= 0),
                note TEXT DEFAULT '',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.commit()


def add_entry(entry: Entry) -> None:
    with closing(sqlite3.connect(DB_PATH)) as conn:
        conn.execute(
            """
            INSERT INTO entries(entry_date, category, kind, amount, note)
            VALUES (?, ?, ?, ?, ?)
            """,
            (entry.entry_date, entry.category, entry.kind, entry.amount, entry.note),
        )
        conn.commit()


def fetch_entries(start_date: date, end_date: date, kind_filter: str):
    sql = """
        SELECT id, entry_date, category, kind, amount, note
        FROM entries
        WHERE entry_date BETWEEN ? AND ?
    """
    params = [start_date.isoformat(), end_date.isoformat()]
    if kind_filter != "All":
        sql += " AND kind = ?"
        params.append(kind_filter)
    sql += " ORDER BY entry_date ASC, id ASC"

    with closing(sqlite3.connect(DB_PATH)) as conn:
        rows = conn.execute(sql, params).fetchall()
    return rows


def summarize(rows):
    income = sum(r[4] for r in rows if r[3] in {"Income", "Loan In"})
    outflow = sum(r[4] for r in rows if r[3] in {"Expense", "Loan Out"})
    balance = income - outflow
    return income, outflow, balance


def generate_ledger_pdf(rows, start_date: date, end_date: date) -> bytes:
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
    )

    styles = getSampleStyleSheet()
    story = []

    title = Paragraph("<b>Detailed Financial Ledger Report</b>", styles["Title"])
    subtitle = Paragraph(
        f"Period: {start_date.isoformat()} to {end_date.isoformat()} | Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        styles["Normal"],
    )
    story.extend([title, Spacer(1, 8), subtitle, Spacer(1, 12)])

    table_data = [["#", "Date", "Category", "Type", "Amount", "Note"]]
    for idx, row in enumerate(rows, start=1):
        _, entry_date, category, kind, amount, note = row
        table_data.append([
            str(idx),
            entry_date,
            category,
            kind,
            f"{amount:,.2f}",
            note or "-",
        ])

    income, outflow, balance = summarize(rows)
    table_data.extend(
        [
            ["", "", "", "Total Inflow", f"{income:,.2f}", ""],
            ["", "", "", "Total Outflow", f"{outflow:,.2f}", ""],
            ["", "", "", "Net Balance", f"{balance:,.2f}", ""],
        ]
    )

    table = Table(table_data, colWidths=[12 * mm, 25 * mm, 34 * mm, 26 * mm, 28 * mm, 50 * mm])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2f4f4f")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("ALIGN", (0, 0), (0, -1), "CENTER"),
                ("ALIGN", (4, 1), (4, -1), "RIGHT"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -4), [colors.whitesmoke, colors.lightgrey]),
                ("BACKGROUND", (0, -3), (-1, -1), colors.HexColor("#eef6ff")),
                ("FONTNAME", (0, -3), (-1, -1), "Helvetica-Bold"),
            ]
        )
    )

    story.append(table)
    doc.build(story)

    pdf_bytes = buffer.getvalue()
    buffer.close()
    return pdf_bytes


def main() -> None:
    st.set_page_config(page_title="Finance Ledger App", layout="wide")
    st.title("📒 Financial Record App")
    st.caption("Track income, expenses, and loans. Export a detailed PDF ledger any time.")

    init_db()

    with st.sidebar:
        st.header("Add Transaction")
        entry_date = st.date_input("Date", value=date.today())
        kind = st.selectbox("Type", ["Income", "Expense", "Loan In", "Loan Out"])
        category = st.text_input("Category", placeholder="e.g. Sales, Rent, Salary")
        amount = st.number_input("Amount", min_value=0.0, step=0.01, format="%.2f")
        note = st.text_area("Note", placeholder="Optional details")

        if st.button("Save Entry", type="primary", use_container_width=True):
            if not category.strip() or amount <= 0:
                st.error("Please add a category and an amount greater than 0.")
            else:
                add_entry(
                    Entry(
                        entry_date=entry_date.isoformat(),
                        category=category.strip(),
                        kind=kind,
                        amount=float(amount),
                        note=note.strip(),
                    )
                )
                st.success("Entry saved.")

    st.subheader("Ledger")

    c1, c2, c3 = st.columns([1, 1, 1])
    with c1:
        start_date = st.date_input("Start Date", value=date(date.today().year, 1, 1), key="start")
    with c2:
        end_date = st.date_input("End Date", value=date.today(), key="end")
    with c3:
        kind_filter = st.selectbox("Filter by type", ["All", "Income", "Expense", "Loan In", "Loan Out"])

    if start_date > end_date:
        st.error("Start date cannot be after end date.")
        return

    rows = fetch_entries(start_date, end_date, kind_filter)

    income, outflow, balance = summarize(rows)
    m1, m2, m3 = st.columns(3)
    m1.metric("Total Inflow", f"{income:,.2f}")
    m2.metric("Total Outflow", f"{outflow:,.2f}")
    m3.metric("Net Balance", f"{balance:,.2f}")

    if rows:
        table_rows = [
            {
                "ID": r[0],
                "Date": r[1],
                "Category": r[2],
                "Type": r[3],
                "Amount": f"{r[4]:,.2f}",
                "Note": r[5],
            }
            for r in rows
        ]
        st.dataframe(table_rows, use_container_width=True, hide_index=True)
    else:
        st.info("No entries found for this filter.")

    pdf_data = generate_ledger_pdf(rows, start_date, end_date)
    st.download_button(
        "📄 Export Detailed Ledger PDF",
        data=pdf_data,
        file_name=f"ledger_{start_date.isoformat()}_{end_date.isoformat()}.pdf",
        mime="application/pdf",
        use_container_width=True,
    )


if __name__ == "__main__":
    main()
