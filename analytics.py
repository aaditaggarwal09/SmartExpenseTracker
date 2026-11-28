
import sqlite3
import pandas as pd


def get_expenses():
    conn = sqlite3.connect("expenses.db")

    query = """
        SELECT id, title, amount, category, date
        FROM expenses
    """

    df = pd.read_sql_query(query, conn)
    conn.close()

    return df


def total_expenses():
    df = get_expenses()

    if df.empty:
        return 0

    return df["amount"].sum()


def category_wise_expenses():
    df = get_expenses()

    if df.empty:
        return pd.Series(dtype=float)

    return df.groupby("category")["amount"].sum()


def average_expense():
    df = get_expenses()

    if df.empty:
        return 0

    return df["amount"].mean()


def highest_spending_category():
    category_totals = category_wise_expenses()

    if category_totals.empty:
        return None

    return category_totals.idxmax()


if __name__ == "__main__":

    print("\n===== EXPENSE ANALYTICS =====")

    print("Total Expenses:", total_expenses())

    print("\nCategory-wise Spending:")
    print(category_wise_expenses())

    print("\nAverage Expense:", average_expense())

    print("\nHighest Spending Category:",
          highest_spending_category())
