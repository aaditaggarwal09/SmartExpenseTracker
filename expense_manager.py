
import sqlite3
from datetime import date


def add_expense(title, amount, category):
    conn = sqlite3.connect("expenses.db")
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO expenses (title, amount, category, date)
        VALUES (?, ?, ?, ?)
    """, (title, amount, category, str(date.today())))

    conn.commit()
    conn.close()

    print("Expense added successfully!")


def view_expenses():
    conn = sqlite3.connect("expenses.db")
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM expenses")
    records = cursor.fetchall()

    conn.close()

    print("\n----- EXPENSE RECORDS -----")

    if not records:
        print("No expenses found.")
    else:
        for record in records:
            print(record)


def delete_expense(expense_id):
    conn = sqlite3.connect("expenses.db")
    cursor = conn.cursor()

    cursor.execute(
        "DELETE FROM expenses WHERE id = ?", (expense_id,)
    )

    conn.commit()

    if cursor.rowcount > 0:
        print("Expense deleted successfully!")
    else:
        print("Expense ID not found.")

    conn.close()


def total_expenses():
    conn = sqlite3.connect("expenses.db")
    cursor = conn.cursor()

    cursor.execute("SELECT SUM(amount) FROM expenses")
    total = cursor.fetchone()[0]

    conn.close()

    print("Total expenses: ₹", total or 0)



if __name__ == "__main__":

    while True:
        print("\n===== SMART EXPENSE TRACKER =====")
        print("1. Add Expense")
        print("2. View Expenses")
        print("3. Delete Expense")
        print("4. Show Total Expenses")
        print("5. Exit")

        choice = input("Enter your choice: ")

        if choice == "1":
            title = input("Enter expense name: ")
            amount = float(input("Enter amount: "))
            category = input("Enter category: ")

            add_expense(title, amount, category)

        elif choice == "2":
            view_expenses()

        elif choice == "3":
            expense_id = int(input("Enter expense ID: "))
            delete_expense(expense_id)

        elif choice == "4":
            total_expenses()

        elif choice == "5":
            print("Thank you for using Smart Expense Tracker!")
            break

        else:
            print("Invalid choice! Please try again.")

