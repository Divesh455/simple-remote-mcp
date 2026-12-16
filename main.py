
from fastmcp import FastMCP
import os
import json
import tempfile
import aiosqlite

# Temporary database location
TEMP_DIR = tempfile.gettempdir()
DB_PATH = os.path.join(TEMP_DIR, "expenses.db")

CATEGORIES_PATH = os.path.join(
    os.path.dirname(__file__), "categories.json"
)

mcp = FastMCP(name="ExpenseTracker")


# Database initialization
async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS expenses(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL,
                amount REAL NOT NULL,
                category TEXT NOT NULL,
                subcategory TEXT DEFAULT '',
                note TEXT DEFAULT ''
            )
        """)
        await db.commit()

    print(f"Database initialized: {DB_PATH}")


# Initialize database during server startup
@mcp.tool
async def add_expense(
    date,
    amount,
    category,
    subcategory="",
    note=""
):
    """Add a new expense entry."""

    try:
        await init_db()

        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute("""
                INSERT INTO expenses
                (date, amount, category, subcategory, note)
                VALUES (?, ?, ?, ?, ?)
            """, (date, amount, category, subcategory, note)) as cur:

                expense_id = cur.lastrowid

            await db.commit()

        return {
            "status": "success",
            "id": expense_id,
            "message": "Expense added successfully"
        }

    except Exception as e:
        return {
            "status": "error",
            "message": str(e)
        }


@mcp.tool
async def list_expenses(start_date, end_date):
    """List expenses within an inclusive date range."""

    try:
        await init_db()

        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute("""
                SELECT id, date, amount, category,
                       subcategory, note
                FROM expenses
                WHERE date BETWEEN ? AND ?
                ORDER BY date DESC, id DESC
            """, (start_date, end_date)) as cur:

                rows = await cur.fetchall()
                columns = [d[0] for d in cur.description]

        return [dict(zip(columns, row)) for row in rows]

    except Exception as e:
        return {"status": "error", "message": str(e)}


@mcp.tool
async def summarize(start_date, end_date, category=None):
    """Summarize expenses by category."""

    try:
        await init_db()

        query = """
            SELECT category,
                   SUM(amount) AS total_amount,
                   COUNT(*) AS count
            FROM expenses
            WHERE date BETWEEN ? AND ?
        """

        params = [start_date, end_date]

        if category:
            query += " AND category = ?"
            params.append(category)

        query += " GROUP BY category ORDER BY total_amount DESC"

        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute(query, params) as cur:
                rows = await cur.fetchall()

                return [
                    {
                        "category": row[0],
                        "total_amount": row[1],
                        "count": row[2]
                    }
                    for row in rows
                ]

    except Exception as e:
        return {"status": "error", "message": str(e)}


@mcp.resource(
    "expense://categories",
    mime_type="application/json"
)
def categories():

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
        return json.dumps(default_categories)


if __name__ == "__main__":
    mcp.run(
        transport="http",
        host="0.0.0.0",
        port=8000
    )
