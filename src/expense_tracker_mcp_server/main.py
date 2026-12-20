import sqlite3
import os
from pathlib import Path
from fastmcp import FastMCP

# Database configuration
BASE_DIR = Path(__file__).resolve().parent

DB_PATH = Path(
    os.getenv("EXPENSES_DB_PATH", str(BASE_DIR / "expenses.db"))
)

CATEGORIES_PATH = BASE_DIR / "categories.json"

# Ensure the database directory exists
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

mcp = FastMCP(name="Expense Tracker")


def get_db_connection():
    return sqlite3.connect(str(DB_PATH), timeout=30)


def init_db():
    with get_db_connection() as c:
        c.execute('''
            CREATE TABLE IF NOT EXISTS expenses(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL,
                amount REAL NOT NULL,
                category TEXT NOT NULL,
                subcategory TEXT DEFAULT "",
                note TEXT DEFAULT ""
            )
        ''')


init_db()


@mcp.tool()
def add_expense(date, amount, category, subcategory='', note=''):
    """Add a new expense entry to the Database."""

    with get_db_connection() as c:
        cur = c.execute('''
            INSERT INTO expenses(date, amount, category, subcategory, note)
            VALUES (?, ?, ?, ?, ?)
        ''', (date, amount, category, subcategory, note))

        return {
            'status': 'ok',
            'id': cur.lastrowid,
            'message': 'Expense added successfully'
        }


@mcp.tool()
def list_expenses(start_date, end_date):
    """List all the expense entries from the Database."""

    with get_db_connection() as c:
        cur = c.execute('''
            SELECT id, date, amount, category, subcategory, note
            FROM expenses
            WHERE date BETWEEN ? AND ?
            ORDER BY id
        ''', (start_date, end_date))

        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]


@mcp.tool()
def summarize_expenses(start_date, end_date, category=None):
    """Summarizes the expenses according to the category."""

    with get_db_connection() as c:
        query = '''
            SELECT category, SUM(amount) AS total_amount
            FROM expenses
            WHERE date BETWEEN ? AND ?
        '''

        params = [start_date, end_date]

        if category:
            query += ' AND LOWER(category) = LOWER(?)'
            params.append(category)

        query += '''
            GROUP BY category
            ORDER BY category
        '''

        cur = c.execute(query, params)
        cols = [d[0] for d in cur.description]

        return [dict(zip(cols, r)) for r in cur.fetchall()]


@mcp.resource('expense://categories', mime_type='application/json')
def categories():
    with open(CATEGORIES_PATH, 'r', encoding='utf-8') as f:
        return f.read()


if __name__ == '__main__':
    mcp.run(transport='http', host='0.0.0.0', port=8000)
