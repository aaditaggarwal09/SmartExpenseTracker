
import csv
import io
from flask import Response
from flask import Flask, request, jsonify
import sqlite3
from datetime import date, datetime

app = Flask(__name__)

DATABASE = "expenses.db"


# Database connection
def get_db_connection():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


# Initialize database
def initialize_database():
    conn = get_db_connection()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            amount REAL NOT NULL,
            category TEXT NOT NULL,
            date TEXT NOT NULL
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS budgets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            budget_type TEXT NOT NULL
                CHECK(budget_type IN ('monthly', 'recurring')),
            amount REAL NOT NULL CHECK(amount > 0),
            month TEXT,
            rollover INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL DEFAULT (date('now'))
        )
    """)

    conn.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS
        unique_monthly_budget
        ON budgets(month)
        WHERE budget_type = 'monthly'
    """)

    conn.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS
        unique_recurring_budget
        ON budgets(budget_type)
        WHERE budget_type = 'recurring'
    """)

    conn.commit()
    conn.close()


# 1. Home route
@app.route("/", methods=["GET"])
def home():
    return jsonify({
        "message": "Smart Expense Tracker API is running!"
    })


# 2. Add expense
@app.route("/expenses", methods=["POST"])
def add_expense():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Valid JSON is required"}), 400

    title = data.get("title")
    amount = data.get("amount")
    category = data.get("category")
    expense_date = data.get("date", str(date.today()))

    if not title or not category or amount is None:
        return jsonify({"error": "Missing required fields"}), 400

    try:
        amount = float(amount)
        if amount <= 0:
            raise ValueError
    except (ValueError, TypeError):
        return jsonify({"error": "Amount must be positive"}), 400

    conn = get_db_connection()

    cursor = conn.execute("""
        INSERT INTO expenses (title, amount, category, date)
        VALUES (?, ?, ?, ?)
    """, (title, amount, category, expense_date))

    conn.commit()
    expense_id = cursor.lastrowid
    conn.close()

    return jsonify({
        "message": "Expense added successfully",
        "id": expense_id
    }), 201


# 3. View all expenses
@app.route("/expenses", methods=["GET"])
def get_expenses():
    conn = get_db_connection()

    expenses = conn.execute(
        "SELECT * FROM expenses ORDER BY date DESC, id DESC"
    ).fetchall()

    conn.close()

    return jsonify([dict(expense) for expense in expenses])


# 4. Update expense
@app.route("/expenses/<int:expense_id>", methods=["PUT"])
def update_expense(expense_id):
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Valid JSON is required"}), 400

    title = data.get("title")
    amount = data.get("amount")
    category = data.get("category")
    expense_date = data.get("date")

    if not title or not category or amount is None or not expense_date:
        return jsonify({"error": "All fields are required"}), 400

    try:
        amount = float(amount)
        if amount <= 0:
            raise ValueError
    except (ValueError, TypeError):
        return jsonify({"error": "Amount must be positive"}), 400

    conn = get_db_connection()

    cursor = conn.execute("""
        UPDATE expenses
        SET title=?, amount=?, category=?, date=?
        WHERE id=?
    """, (title, amount, category, expense_date, expense_id))

    conn.commit()
    updated = cursor.rowcount
    conn.close()

    if updated == 0:
        return jsonify({"error": "Expense not found"}), 404

    return jsonify({"message": "Expense updated successfully"})


# 5. Delete expense
@app.route("/expenses/<int:expense_id>", methods=["DELETE"])
def delete_expense(expense_id):
    conn = get_db_connection()

    cursor = conn.execute(
        "DELETE FROM expenses WHERE id=?",
        (expense_id,)
    )

    conn.commit()
    deleted = cursor.rowcount
    conn.close()

    if deleted == 0:
        return jsonify({"error": "Expense not found"}), 404

    return jsonify({"message": "Expense deleted successfully"})


# 6. Expense analytics
@app.route("/analytics", methods=["GET"])
def analytics():
    conn = get_db_connection()

    total = conn.execute(
        "SELECT COALESCE(SUM(amount), 0) FROM expenses"
    ).fetchone()[0]

    categories = conn.execute("""
        SELECT category, SUM(amount) AS total
        FROM expenses
        GROUP BY category
    """).fetchall()

    conn.close()

    return jsonify({
        "total_expenses": total,
        "category_breakdown": [
            dict(row) for row in categories
        ]
    })


# 7. Monthly expense analytics
@app.route("/analytics/monthly", methods=["GET"])
def monthly_analytics():
    conn = get_db_connection()

    monthly_data = conn.execute("""
        SELECT
            strftime('%Y-%m', date) AS month,
            SUM(amount) AS total
        FROM expenses
        GROUP BY month
        ORDER BY month DESC
    """).fetchall()

    conn.close()

    return jsonify([
        dict(row) for row in monthly_data
    ])


# 8. Filter expenses
@app.route("/expenses/filter", methods=["GET"])
def filter_expenses():
    category = request.args.get("category")
    start_date = request.args.get("start_date")
    end_date = request.args.get("end_date")

    query = "SELECT * FROM expenses WHERE 1=1"
    params = []

    if category:
        query += " AND category = ? COLLATE NOCASE"
        params.append(category)

    if start_date:
        query += " AND date >= ?"
        params.append(start_date)

    if end_date:
        query += " AND date <= ?"
        params.append(end_date)

    query += " ORDER BY date DESC"

    conn = get_db_connection()
    expenses = conn.execute(query, params).fetchall()
    conn.close()

    return jsonify([dict(row) for row in expenses])


# 9. Create a budget
@app.route("/budgets", methods=["POST"])
def create_budget():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Valid JSON is required"}), 400

    budget_type = data.get("budget_type")
    amount = data.get("amount")
    month = data.get("month")
    rollover = data.get("rollover", False)

    if budget_type not in ["monthly", "recurring"]:
        return jsonify({
            "error": "Budget type must be monthly or recurring"
        }), 400

    if not isinstance(rollover, bool):
        return jsonify({"error": "Rollover must be true or false"}), 400

    try:
        amount = float(amount)

        if amount <= 0:
            raise ValueError

    except (ValueError, TypeError):
        return jsonify({"error": "Enter a valid positive amount"}), 400

    if budget_type == "monthly":
        if not isinstance(month, str):
            return jsonify({
                "error": "Month is required for monthly budgets"
            }), 400

        try:
            datetime.strptime(month, "%Y-%m")
        except ValueError:
            return jsonify({
                "error": "Month must use YYYY-MM format"
            }), 400

        rollover = False

    else:
        month = None

    conn = get_db_connection()

    try:
        cursor = conn.execute("""
            INSERT INTO budgets
            (budget_type, amount, month, rollover)
            VALUES (?, ?, ?, ?)
        """, (budget_type, amount, month, int(rollover)))

        conn.commit()
        budget_id = cursor.lastrowid

    except sqlite3.IntegrityError:
        conn.close()
        return jsonify({
            "error": "A budget of this type already exists for this period"
        }), 409

    conn.close()

    return jsonify({
        "message": "Budget created successfully",
        "budget_id": budget_id,
        "budget_type": budget_type,
        "amount": amount,
        "month": month,
        "rollover": rollover
    }), 201


# 10. Check budget status
@app.route("/budgets/status", methods=["GET"])
def budget_status():
    month = request.args.get("month")

    if not month:
        return jsonify({
            "error": "Month is required in YYYY-MM format"
        }), 400

    # Validate month format
    try:
        datetime.strptime(month, "%Y-%m")
    except ValueError:
        return jsonify({
            "error": "Invalid month format"
        }), 400

    conn = get_db_connection()

    # Find the monthly budget first
    budget = conn.execute("""
        SELECT * FROM budgets
        WHERE budget_type = 'monthly'
        AND month = ?
    """, (month,)).fetchone()

    # If no monthly budget exists, check recurring budget
    if budget is None:
        budget = conn.execute("""
            SELECT * FROM budgets
            WHERE budget_type = 'recurring'
        """).fetchone()

    if budget is None:
        conn.close()
        return jsonify({
            "error": "No budget found for this month"
        }), 404

    # Calculate total spending for the requested month
    spent = conn.execute("""
        SELECT COALESCE(SUM(amount), 0)
        FROM expenses
        WHERE substr(date, 1, 7) = ?
    """, (month,)).fetchone()[0]

    conn.close()

    # Calculate budget details
    budget_amount = budget["amount"]
    remaining = budget_amount - spent

    percentage_used = (spent / budget_amount) * 100

    # Budget warning
    if percentage_used >= 100:
        message = "You have exceeded your budget!"
    elif percentage_used >= 80:
        message = "Warning: You have used 80% or more of your budget."
    else:
        message = "You are within your budget."

    return jsonify({
        "month": month,
        "budget": budget_amount,
        "spent": spent,
        "remaining": remaining,
        "percentage_used": round(percentage_used, 2),
        "message": message
    })


# 11. Update an existing budget
@app.route("/budgets/<int:budget_id>", methods=["PUT"])
def update_budget(budget_id):

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Valid JSON is required"}), 400

    amount = data.get("amount")

    if amount is None:
        return jsonify({"error": "Budget amount is required"}), 400

    try:
        amount = float(amount)

        if amount <= 0:
            raise ValueError

    except (ValueError, TypeError):
        return jsonify({"error": "Budget amount must be positive"}), 400

    conn = get_db_connection()

    cursor = conn.execute("""
        UPDATE budgets
        SET amount = ?
        WHERE id = ?
    """, (amount, budget_id))

    conn.commit()

    if cursor.rowcount == 0:
        conn.close()
        return jsonify({"error": "Budget not found"}), 404

    conn.close()

    return jsonify({
        "message": "Budget updated successfully",
        "budget_id": budget_id,
        "new_budget": amount
    }), 200

# 12. Delete an existing budget
@app.route("/budgets/<int:budget_id>", methods=["DELETE"])
def delete_budget(budget_id):

    conn = get_db_connection()

    cursor = conn.execute("""
        DELETE FROM budgets
        WHERE id = ?
    """, (budget_id,))

    conn.commit()

    if cursor.rowcount == 0:
        conn.close()
        return jsonify({
            "error": "Budget not found"
        }), 404

    conn.close()

    return jsonify({
        "message": "Budget deleted successfully",
        "budget_id": budget_id
    }), 200

# 13. Category-wise expense report
@app.route("/expenses/category-summary", methods=["GET"])
def category_summary():

    conn = get_db_connection()

    cursor = conn.execute("""
        SELECT category, SUM(amount) AS total_amount
        FROM expenses
        GROUP BY category
        ORDER BY total_amount DESC
    """)

    results = cursor.fetchall()
    conn.close()

    category_data = []

    for row in results:
        category_data.append({
            "category": row["category"],
            "total_amount": round(row["total_amount"], 2)
        })

    return jsonify({
        "category_summary": category_data
    }), 200

# 14. Monthly spending comparison
@app.route("/expenses/monthly-comparison", methods=["GET"])
def monthly_comparison():

    conn = get_db_connection()

    cursor = conn.execute("""
        SELECT
            strftime('%Y-%m', date) AS month,
            SUM(amount) AS total_amount
        FROM expenses
        GROUP BY strftime('%Y-%m', date)
        ORDER BY month ASC
    """)

    results = cursor.fetchall()
    conn.close()

    monthly_data = []

    highest_month = None
    highest_amount = 0

    for row in results:

        total = round(row["total_amount"], 2)

        monthly_data.append({
            "month": row["month"],
            "total_amount": total
        })

        if total > highest_amount:
            highest_amount = total
            highest_month = row["month"]

    return jsonify({
        "monthly_comparison": monthly_data,
        "highest_spending_month": highest_month,
        "highest_spending_amount": highest_amount
    }), 200

# 15. Export expense reports to CSV
@app.route("/expenses/export", methods=["GET"])
def export_expenses():

    conn = get_db_connection()

    cursor = conn.execute("""
        SELECT id, title, category, amount, date
        FROM expenses
        ORDER BY date DESC
    """)

    expenses = cursor.fetchall()
    conn.close()

    output = io.StringIO()

    writer = csv.writer(output)

    writer.writerow([
        "ID",
        "Title",
        "Category",
        "Amount",
        "Date"
    ])

    for expense in expenses:
        writer.writerow([
            expense["id"],
            expense["title"],
            expense["category"],
            expense["amount"],
            expense["date"]
        ])

    csv_data = output.getvalue()
    output.close()

    return Response(
        csv_data,
        mimetype="text/csv",
        headers={
            "Content-Disposition":
            "attachment; filename=expense_report.csv"
        }
    )

# Run Flask application
if __name__ == "__main__":
    initialize_database()
    print(app.url_map)
    app.run(debug=True)
