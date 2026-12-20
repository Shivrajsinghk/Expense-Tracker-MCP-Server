
import os
from pathlib import Path

import libsql
from dotenv import load_dotenv
from fastmcp import FastMCP

# Load local .env (Horizon supplies its own environment variables)
BASE_DIR = Path(__file__).resolve().parent
load_dotenv()

CATEGORIES_PATH = BASE_DIR / "categories.json"

TURSO_DATABASE_URL = os.getenv("TURSO_DATABASE_URL")
TURSO_AUTH_TOKEN = os.getenv("TURSO_AUTH_TOKEN")

if not TURSO_DATABASE_URL or not TURSO_AUTH_TOKEN:
    raise RuntimeError(
        "Missing TURSO_DATABASE_URL or TURSO_AUTH_TOKEN environment variable"
    )

mcp = FastMCP(name="Expense Tracker")


# Database connection
def get_db_connection():
    return libsql.connect(
        database=TURSO_DATABASE_URL,
        auth_token=TURSO_AUTH_TOKEN
    )


# Database initialization
def init_db():
    conn = get_db_connection()
    try:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS expenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL,
                amount REAL NOT NULL,
                category TEXT NOT NULL,
                subcategory TEXT DEFAULT '',
                note TEXT DEFAULT ''
            )
        """)
        conn.commit()
        print("Turso database initialized successfully.")
    finally:
        conn.close()


init_db()


# Add expense
@mcp.tool()
def add_expense(date, amount, category, subcategory="", note=""):
    """Add a new expense entry to the Turso database."""

    conn = get_db_connection()
    try:
        cur = conn.execute("""
            INSERT INTO expenses
            (date, amount, category, subcategory, note)
            VALUES (?, ?, ?, ?, ?)
        """, (date, amount, category, subcategory, note))

        expense_id = cur.lastrowid
        conn.commit()

        return {
            "status": "success",
            "id": expense_id,
            "message": "Expense added successfully"
        }
    finally:
        conn.close()


# List expenses
@mcp.tool()
def list_expenses(start_date, end_date):
    """List expenses within an inclusive date range."""

    conn = get_db_connection()
    try:
        cur = conn.execute("""
            SELECT id, date, amount, category, subcategory, note
            FROM expenses
            WHERE date BETWEEN ? AND ?
            ORDER BY date DESC, id DESC
        """, (start_date, end_date))

        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, row)) for row in cur.fetchall()]
    finally:
        conn.close()


# Summarize expenses
@mcp.tool()
def summarize_expenses(start_date, end_date, category=None):
    """Summarize expenses by category."""

    conn = get_db_connection()
    try:
        query = """
            SELECT category,
                   SUM(amount) AS total_amount,
                   COUNT(*) AS count
            FROM expenses
            WHERE date BETWEEN ? AND ?
        """

        params = [start_date, end_date]

        if category:
            query += " AND LOWER(category) = LOWER(?)"
            params.append(category)

        query += """
            GROUP BY category
            ORDER BY total_amount DESC
        """

        cur = conn.execute(query, params)
        cols = [d[0] for d in cur.description]

        return [dict(zip(cols, row)) for row in cur.fetchall()]
    finally:
        conn.close()


# Categories resource
@mcp.resource("expense://categories", mime_type="application/json")
def categories():
    """Return available expense categories."""

    with open(CATEGORIES_PATH, "r", encoding="utf-8") as f:
        return f.read()


if __name__ == "__main__":
    mcp.run(
        transport="http",
        host="0.0.0.0",
        port=8000
    )
