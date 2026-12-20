
import sqlite3
import os
import tempfile
import json
import aiosqlite
from fastmcp import FastMCP

# Database Configuration 

TEMP_DIR = tempfile.gettempdir()
DB_PATH = os.path.join(TEMP_DIR, "expenses.db")

print("Database path:", DB_PATH)
print("Database exists:", os.path.exists(DB_PATH))
print("Directory writable:", os.access(os.path.dirname(DB_PATH), os.W_OK))

if os.path.exists(DB_PATH):
    print("Database writable:", os.access(DB_PATH, os.W_OK))

CATEGORIES_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "categories.json"
)

print(f"Database path: {DB_PATH}")

mcp = FastMCP("ExpenseTracker")


# Database Initialization 

def init_db():
    try:
        with sqlite3.connect(DB_PATH, timeout=30) as c:

            c.execute("PRAGMA journal_mode=WAL")

            c.execute("""
                CREATE TABLE IF NOT EXISTS expenses(
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    date TEXT NOT NULL,
                    amount REAL NOT NULL,
                    category TEXT NOT NULL,
                    subcategory TEXT DEFAULT '',
                    note TEXT DEFAULT ''
                )
            """)

            # Test database write access
            c.execute("""
                INSERT INTO expenses(date, amount, category)
                VALUES ('2000-01-01', 0, 'test')
            """)

            c.execute("""
                DELETE FROM expenses
                WHERE date = '2000-01-01'
                AND amount = 0
                AND category = 'test'
            """)

            print("Database initialized successfully with write access")

    except Exception as e:
        print(f"Database initialization error: {e}")
        raise


# Initialize database when server starts
init_db()


# Add Expense Tool 

@mcp.tool()
async def add_expense(
    date,
    amount,
    category,
    subcategory="",
    note=""
):
    """Add a new expense entry to the database."""

    try:
        async with aiosqlite.connect(DB_PATH, timeout=30) as c:

            cur = await c.execute(
                """
                INSERT INTO expenses(
                    date, amount, category, subcategory, note
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (date, amount, category, subcategory, note)
            )

            expense_id = cur.lastrowid

            await c.commit()

            return {
                "status": "success",
                "id": expense_id,
                "message": "Expense added successfully"
            }

    except Exception as e:
        return {
            "status": "error",
            "message": f"Database error: {str(e)}"
        }


# List Expenses Tool 

@mcp.tool()
async def list_expenses(start_date, end_date):
    """List all expenses within an inclusive date range."""

    try:
        async with aiosqlite.connect(DB_PATH, timeout=30) as c:

            cur = await c.execute(
                """
                SELECT id, date, amount, category, subcategory, note
                FROM expenses
                WHERE date BETWEEN ? AND ?
                ORDER BY date DESC, id DESC
                """,
                (start_date, end_date)
            )

            cols = [d[0] for d in cur.description]
            rows = await cur.fetchall()

            return [
                dict(zip(cols, row))
                for row in rows
            ]

    except Exception as e:
        return {
            "status": "error",
            "message": f"Error listing expenses: {str(e)}"
        }


# Summarize Expenses Tool 

@mcp.tool()
async def summarize_expenses(
    start_date,
    end_date,
    category=None
):
    """Summarize expenses by category within an inclusive date range."""

    try:
        async with aiosqlite.connect(DB_PATH, timeout=30) as c:

            query = """
                SELECT
                    category,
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

            cur = await c.execute(query, params)

            cols = [d[0] for d in cur.description]
            rows = await cur.fetchall()

            return [
                dict(zip(cols, row))
                for row in rows
            ]

    except Exception as e:
        return {
            "status": "error",
            "message": f"Error summarizing expenses: {str(e)}"
        }


# Resource 

@mcp.resource(
    "expense://categories",
    mime_type="application/json"
)
def categories():
    """Return available expense categories."""

    default_categories = {
        "categories": [
            "Food & Dining",
            "Transportation",
            "Shopping",
            "Entertainment",
            "Bills & Utilities",
            "Healthcare",
            "Travel",
            "Education",
            "Business",
            "Other"
        ]
    }

    try:
        with open(CATEGORIES_PATH, "r", encoding="utf-8") as f:
            return f.read()

    except FileNotFoundError:
        return json.dumps(default_categories, indent=2)

    except Exception as e:
        return json.dumps({
            "error": f"Could not load categories: {str(e)}"
        })

if __name__ == "__main__":
    mcp.run(
        transport="http",
        host="0.0.0.0",
        port=8000
    )
