from fastapi import Request
import sqlite3
from datetime import datetime
from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

app = FastAPI()
templates = Jinja2Templates(directory="templates")


def init_db():
    conn = sqlite3.connect("tracker.db")
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            amount REAL NOT NULL,
            category TEXT NOT NULL,
            date TEXT NOT NULL
        )
    """)
    cursor.execute(
        "CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value REAL NOT NULL)")
    cursor.execute(
        "INSERT OR IGNORE INTO settings (key, value) VALUES ('daily_budget', 1000.0)")
    conn.commit()
    conn.close()


init_db()


@app.get("/", response_class=HTMLResponse)
def dashboard(request: Request, msg: str | None = None):
    conn = sqlite3.connect("tracker.db")
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    cursor.execute("SELECT value FROM settings WHERE key = 'daily_budget'")
    row = cursor.fetchone()
    daily_budget = row["value"] if row else 1000.0

    today_str = datetime.now().strftime("%Y-%m-%d")
    cursor.execute(
        "SELECT SUM(amount) as total FROM expenses WHERE date = ?", (today_str,))
    row_today = cursor.fetchone()
    today_spent = row_today["total"] if row_today and row_today["total"] else 0.0

    cursor.execute(
        "SELECT SUM(amount) as total FROM expenses WHERE date = date('now', '-7 days')")
    row_lw = cursor.fetchone()
    last_week_same_day_spent = row_lw["total"] if row_lw and row_lw["total"] else 0.0

    budget_remaining = daily_budget - today_spent

    cursor.execute(
        "SELECT id, date, category, amount FROM expenses ORDER BY date ASC")
    all_expenses = [
        {
            "id": r["id"],
            "date": r["date"],
            "category": r["category"],
            "amount": r["amount"]
        }
        for r in cursor.fetchall()
    ]

    conn.close()

    return templates.TemplateResponse(
        request,
        "dashboard.html",
        {
            "daily_budget": daily_budget,
            "today_spent": today_spent,
            "budget_remaining": budget_remaining,
            "last_week_same_day_spent": last_week_same_day_spent,
            "all_expenses": all_expenses,
            "msg": msg
        }
    )


@app.post("/add-expense")
def add_expense(amount: float = Form(...), category: str = Form(...)):
    today_str = datetime.now().strftime("%Y-%m-%d")
    conn = sqlite3.connect("tracker.db")
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO expenses (amount, category, date) VALUES (?, ?, ?)",
        (amount, category, today_str)
    )
    conn.commit()
    conn.close()
    return RedirectResponse(url="/?msg=Expense+added", status_code=303)


@app.post("/update-budget")
def update_budget(new_budget: float = Form(...)):
    conn = sqlite3.connect("tracker.db")
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE settings SET value = ? WHERE key = 'daily_budget'", (new_budget,))
    conn.commit()
    conn.close()
    return RedirectResponse(url="/?msg=Budget+updated", status_code=303)


@app.post("/delete-expenses")
async def delete_expenses(request: Request):
    data = await request.json()
    ids = data.get("ids", [])
    conn = sqlite3.connect("tracker.db")
    cursor = conn.cursor()
    cursor.executemany("DELETE FROM expenses WHERE id = ?",
                       [(i,) for i in ids])
    conn.commit()
    conn.close()
    return {"status": "deleted", "count": len(ids)}
