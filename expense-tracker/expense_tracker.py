#!/usr/bin/env python3
"""
Personal Expense Tracker CLI Application

A comprehensive expense tracking system with SQLite storage, budget management,
recurring expenses, analytics, and export capabilities.

Features:
- Add/edit/delete expenses and income
- Category management with budgets
- Recurring expense automation
- Rich terminal UI with tables and charts
- Matplotlib visualizations
- CSV/Excel export and import
- Full-text search and filtering
- Budget alerts and tracking
"""

import sqlite3
import os
from pathlib import Path
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Tuple, Any
from decimal import Decimal
import questionary
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.progress import Progress, BarColumn, TextColumn
from rich import box
import matplotlib.pyplot as plt
import pandas as pd
from questionary import Style

# ============================================================================
# CONSTANTS AND CONFIGURATION
# ============================================================================

DB_DIR = Path.home() / ".expense_tracker"
DB_PATH = DB_DIR / "expenses.db"
REPORTS_DIR = Path.cwd() / "expense_reports"
CURRENCY_SYMBOL = "$"

# Default categories with colors and icons
DEFAULT_CATEGORIES = [
    ("Food", "#FF6B6B", "🍔", 500.00),
    ("Transport", "#4ECDC4", "🚗", 200.00),
    ("Housing", "#45B7D1", "🏠", 1000.00),
    ("Utilities", "#96CEB4", "💡", 150.00),
    ("Entertainment", "#FFEAA7", "🎬", 100.00),
    ("Shopping", "#DFE6E9", "🛍️", 300.00),
    ("Health", "#74B9FF", "⚕️", 200.00),
    ("Education", "#A29BFE", "📚", 150.00),
    ("Travel", "#FD79A8", "✈️", 500.00),
    ("Other", "#B2BEC3", "📌", 100.00),
    ("Income", "#00B894", "💰", 0.00),
]

PAYMENT_METHODS = ["Cash", "Credit Card", "Debit Card", "UPI", "Bank Transfer", "Other"]
RECURRING_INTERVALS = ["Daily", "Weekly", "Monthly", "Yearly"]

# Custom questionary style
CUSTOM_STYLE = Style([
    ('qmark', 'fg:#673ab7 bold'),
    ('question', 'bold'),
    ('answer', 'fg:#f44336 bold'),
    ('pointer', 'fg:#673ab7 bold'),
    ('highlighted', 'fg:#673ab7 bold'),
    ('selected', 'fg:#cc5454'),
    ('separator', 'fg:#cc5454'),
    ('instruction', ''),
    ('text', ''),
])

console = Console()

# ============================================================================
# DATABASE INITIALIZATION AND SCHEMA
# ============================================================================

def init_database() -> None:
    """
    Initialize SQLite database with required tables.
    Creates database directory and tables if they don't exist.
    Seeds default categories on first run.
    """
    # Create directory if it doesn't exist
    DB_DIR.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # Create categories table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            color TEXT DEFAULT '#B2BEC3',
            icon TEXT DEFAULT '📌',
            budget_limit REAL DEFAULT 0.0
        )
    """)

    # Create expenses table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            amount REAL NOT NULL,
            category_id INTEGER NOT NULL,
            description TEXT,
            date TEXT NOT NULL,
            payment_method TEXT DEFAULT 'Cash',
            is_recurring INTEGER DEFAULT 0,
            recurring_interval TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (category_id) REFERENCES categories(id)
        )
    """)

    # Create budgets table for monthly budget tracking
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS budgets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category_id INTEGER NOT NULL,
            month TEXT NOT NULL,
            limit_amount REAL NOT NULL,
            UNIQUE(category_id, month),
            FOREIGN KEY (category_id) REFERENCES categories(id)
        )
    """)

    # Seed default categories if table is empty
    cursor.execute("SELECT COUNT(*) FROM categories")
    if cursor.fetchone()[0] == 0:
        cursor.executemany(
            "INSERT INTO categories (name, color, icon, budget_limit) VALUES (?, ?, ?, ?)",
            DEFAULT_CATEGORIES
        )

    conn.commit()
    conn.close()


def get_db_connection() -> sqlite3.Connection:
    """
    Get database connection with row factory for dict-like access.

    Returns:
        sqlite3.Connection: Database connection object
    """
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


# ============================================================================
# CATEGORY MANAGEMENT
# ============================================================================

def get_categories() -> List[Dict[str, Any]]:
    """
    Fetch all categories from database.

    Returns:
        List of category dictionaries with id, name, color, icon, budget_limit
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM categories ORDER BY name")
    categories = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return categories


def add_category(name: str, color: str = "#B2BEC3", icon: str = "📌", budget_limit: float = 0.0) -> bool:
    """
    Add a new category to the database.

    Args:
        name: Category name
        color: Hex color code
        icon: Emoji icon
        budget_limit: Monthly budget limit

    Returns:
        True if successful, False otherwise
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO categories (name, color, icon, budget_limit) VALUES (?, ?, ?, ?)",
            (name, color, icon, budget_limit)
        )
        conn.commit()
        conn.close()
        return True
    except sqlite3.IntegrityError:
        console.print(f"[red]Category '{name}' already exists![/red]")
        return False
    except Exception as e:
        console.print(f"[red]Error adding category: {e}[/red]")
        return False


def update_category(category_id: int, name: str = None, color: str = None,
                   icon: str = None, budget_limit: float = None) -> bool:
    """
    Update category details.

    Args:
        category_id: Category ID to update
        name: New name (optional)
        color: New color (optional)
        icon: New icon (optional)
        budget_limit: New budget limit (optional)

    Returns:
        True if successful, False otherwise
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        updates = []
        params = []

        if name:
            updates.append("name = ?")
            params.append(name)
        if color:
            updates.append("color = ?")
            params.append(color)
        if icon:
            updates.append("icon = ?")
            params.append(icon)
        if budget_limit is not None:
            updates.append("budget_limit = ?")
            params.append(budget_limit)

        if updates:
            params.append(category_id)
            query = f"UPDATE categories SET {', '.join(updates)} WHERE id = ?"
            cursor.execute(query, params)
            conn.commit()

        conn.close()
        return True
    except Exception as e:
        console.print(f"[red]Error updating category: {e}[/red]")
        return False


def delete_category(category_id: int) -> bool:
    """
    Delete a category (only if no expenses are linked to it).

    Args:
        category_id: Category ID to delete

    Returns:
        True if successful, False otherwise
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        # Check if any expenses use this category
        cursor.execute("SELECT COUNT(*) FROM expenses WHERE category_id = ?", (category_id,))
        count = cursor.fetchone()[0]

        if count > 0:
            console.print(f"[red]Cannot delete category: {count} expenses are linked to it![/red]")
            conn.close()
            return False

        cursor.execute("DELETE FROM categories WHERE id = ?", (category_id,))
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        console.print(f"[red]Error deleting category: {e}[/red]")
        return False


# ============================================================================
# EXPENSE MANAGEMENT
# ============================================================================

def add_expense(amount: float, category_id: int, description: str = "",
               date: str = None, payment_method: str = "Cash",
               is_recurring: bool = False, recurring_interval: str = None) -> bool:
    """
    Add a new expense to the database.

    Args:
        amount: Expense amount (negative for expense, positive for income)
        category_id: Category ID
        description: Expense description
        date: Date in YYYY-MM-DD format (defaults to today)
        payment_method: Payment method
        is_recurring: Whether expense is recurring
        recurring_interval: Recurring interval if is_recurring is True

    Returns:
        True if successful, False otherwise
    """
    try:
        if date is None:
            date = datetime.now().strftime("%Y-%m-%d")

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO expenses (amount, category_id, description, date, payment_method,
                                is_recurring, recurring_interval)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (round(amount, 2), category_id, description, date, payment_method,
              1 if is_recurring else 0, recurring_interval))
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        console.print(f"[red]Error adding expense: {e}[/red]")
        return False


def get_expenses(category_id: int = None, start_date: str = None, end_date: str = None,
                payment_method: str = None, min_amount: float = None, max_amount: float = None,
                limit: int = None, offset: int = 0) -> List[Dict[str, Any]]:
    """
    Fetch expenses with optional filters.

    Args:
        category_id: Filter by category
        start_date: Filter by start date (YYYY-MM-DD)
        end_date: Filter by end date (YYYY-MM-DD)
        payment_method: Filter by payment method
        min_amount: Minimum amount filter
        max_amount: Maximum amount filter
        limit: Maximum number of results
        offset: Offset for pagination

    Returns:
        List of expense dictionaries
    """
    conn = get_db_connection()
    cursor = conn.cursor()

    query = """
        SELECT e.*, c.name as category_name, c.icon as category_icon, c.color as category_color
        FROM expenses e
        JOIN categories c ON e.category_id = c.id
        WHERE 1=1
    """
    params = []

    if category_id:
        query += " AND e.category_id = ?"
        params.append(category_id)
    if start_date:
        query += " AND e.date >= ?"
        params.append(start_date)
    if end_date:
        query += " AND e.date <= ?"
        params.append(end_date)
    if payment_method:
        query += " AND e.payment_method = ?"
        params.append(payment_method)
    if min_amount is not None:
        query += " AND ABS(e.amount) >= ?"
        params.append(min_amount)
    if max_amount is not None:
        query += " AND ABS(e.amount) <= ?"
        params.append(max_amount)

    query += " ORDER BY e.date DESC, e.created_at DESC"

    if limit:
        query += " LIMIT ? OFFSET ?"
        params.extend([limit, offset])

    cursor.execute(query, params)
    expenses = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return expenses


def update_expense(expense_id: int, amount: float = None, category_id: int = None,
                  description: str = None, date: str = None, payment_method: str = None) -> bool:
    """
    Update an existing expense.

    Args:
        expense_id: Expense ID to update
        amount: New amount (optional)
        category_id: New category (optional)
        description: New description (optional)
        date: New date (optional)
        payment_method: New payment method (optional)

    Returns:
        True if successful, False otherwise
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        updates = []
        params = []

        if amount is not None:
            updates.append("amount = ?")
            params.append(round(amount, 2))
        if category_id is not None:
            updates.append("category_id = ?")
            params.append(category_id)
        if description is not None:
            updates.append("description = ?")
            params.append(description)
        if date is not None:
            updates.append("date = ?")
            params.append(date)
        if payment_method is not None:
            updates.append("payment_method = ?")
            params.append(payment_method)

        if updates:
            params.append(expense_id)
            query = f"UPDATE expenses SET {', '.join(updates)} WHERE id = ?"
            cursor.execute(query, params)
            conn.commit()

        conn.close()
        return True
    except Exception as e:
        console.print(f"[red]Error updating expense: {e}[/red]")
        return False


def delete_expense(expense_id: int) -> bool:
    """
    Delete an expense by ID.

    Args:
        expense_id: Expense ID to delete

    Returns:
        True if successful, False otherwise
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM expenses WHERE id = ?", (expense_id,))
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        console.print(f"[red]Error deleting expense: {e}[/red]")
        return False


def search_expenses(query: str) -> List[Dict[str, Any]]:
    """
    Full-text search across expense descriptions.

    Args:
        query: Search query string

    Returns:
        List of matching expenses
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT e.*, c.name as category_name, c.icon as category_icon, c.color as category_color
        FROM expenses e
        JOIN categories c ON e.category_id = c.id
        WHERE e.description LIKE ?
        ORDER BY e.date DESC
    """, (f"%{query}%",))
    expenses = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return expenses


# ============================================================================
# RECURRING EXPENSES
# ============================================================================

def generate_recurring_expenses() -> int:
    """
    Generate recurring expense entries based on defined intervals.
    Checks for recurring expenses and creates new entries if needed.

    Returns:
        Number of recurring expenses generated
    """
    conn = get_db_connection()
    cursor = conn.cursor()

    # Get all recurring expenses
    cursor.execute("""
        SELECT * FROM expenses
        WHERE is_recurring = 1 AND recurring_interval IS NOT NULL
    """)
    recurring = cursor.fetchall()

    count = 0
    today = datetime.now().date()

    for expense in recurring:
        last_date = datetime.strptime(expense['date'], "%Y-%m-%d").date()
        interval = expense['recurring_interval']

        # Calculate next due date
        if interval == "Daily":
            next_date = last_date + timedelta(days=1)
        elif interval == "Weekly":
            next_date = last_date + timedelta(weeks=1)
        elif interval == "Monthly":
            next_date = last_date + timedelta(days=30)  # Approximate
        elif interval == "Yearly":
            next_date = last_date + timedelta(days=365)
        else:
            continue

        # If next date is today or past, create new entry
        if next_date <= today:
            cursor.execute("""
                INSERT INTO expenses (amount, category_id, description, date, payment_method,
                                    is_recurring, recurring_interval)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (expense['amount'], expense['category_id'], expense['description'],
                  today.strftime("%Y-%m-%d"), expense['payment_method'], 1, interval))
            count += 1

    conn.commit()
    conn.close()
    return count


# ============================================================================
# BUDGET MANAGEMENT
# ============================================================================

def get_budget_status(month: str = None) -> List[Dict[str, Any]]:
    """
    Get budget status for all categories for a given month.

    Args:
        month: Month in YYYY-MM format (defaults to current month)

    Returns:
        List of budget status dictionaries
    """
    if month is None:
        month = datetime.now().strftime("%Y-%m")

    conn = get_db_connection()
    cursor = conn.cursor()

    # Get all categories with their budget limits
    cursor.execute("SELECT * FROM categories")
    categories = cursor.fetchall()

    budget_status = []

    for cat in categories:
        # Calculate total spent in this category for the month
        cursor.execute("""
            SELECT SUM(ABS(amount)) as total
            FROM expenses
            WHERE category_id = ? AND strftime('%Y-%m', date) = ? AND amount < 0
        """, (cat['id'], month))

        result = cursor.fetchone()
        spent = result['total'] if result['total'] else 0.0
        limit = cat['budget_limit']

        percentage = (spent / limit * 100) if limit > 0 else 0

        budget_status.append({
            'category_id': cat['id'],
            'category_name': cat['name'],
            'icon': cat['icon'],
            'color': cat['color'],
            'limit': limit,
            'spent': spent,
            'remaining': limit - spent,
            'percentage': percentage
        })

    conn.close()
    return budget_status


# ============================================================================
# ANALYTICS AND STATISTICS
# ============================================================================

def get_monthly_summary(month: str = None) -> Dict[str, Any]:
    """
    Get comprehensive monthly summary with spending breakdown.

    Args:
        month: Month in YYYY-MM format (defaults to current month)

    Returns:
        Dictionary with monthly statistics
    """
    if month is None:
        month = datetime.now().strftime("%Y-%m")

    conn = get_db_connection()
    cursor = conn.cursor()

    # Total expenses (negative amounts)
    cursor.execute("""
        SELECT SUM(ABS(amount)) as total
        FROM expenses
        WHERE strftime('%Y-%m', date) = ? AND amount < 0
    """, (month,))
    total_expenses = cursor.fetchone()['total'] or 0.0

    # Total income (positive amounts)
    cursor.execute("""
        SELECT SUM(amount) as total
        FROM expenses
        WHERE strftime('%Y-%m', date) = ? AND amount > 0
    """, (month,))
    total_income = cursor.fetchone()['total'] or 0.0

    # By category
    cursor.execute("""
        SELECT c.name, c.icon, SUM(ABS(e.amount)) as total
        FROM expenses e
        JOIN categories c ON e.category_id = c.id
        WHERE strftime('%Y-%m', e.date) = ? AND e.amount < 0
        GROUP BY c.id
        ORDER BY total DESC
    """, (month,))
    by_category = [dict(row) for row in cursor.fetchall()]

    # By payment method
    cursor.execute("""
        SELECT payment_method, SUM(ABS(amount)) as total
        FROM expenses
        WHERE strftime('%Y-%m', date) = ? AND amount < 0
        GROUP BY payment_method
        ORDER BY total DESC
    """, (month,))
    by_payment = [dict(row) for row in cursor.fetchall()]

    # Number of transactions
    cursor.execute("""
        SELECT COUNT(*) as count
        FROM expenses
        WHERE strftime('%Y-%m', date) = ?
    """, (month,))
    transaction_count = cursor.fetchone()['count']

    conn.close()

    return {
        'month': month,
        'total_expenses': total_expenses,
        'total_income': total_income,
        'net': total_income - total_expenses,
        'by_category': by_category,
        'by_payment': by_payment,
        'transaction_count': transaction_count,
        'average_daily': total_expenses / 30  # Approximate
    }


def get_expense_statistics() -> Dict[str, Any]:
    """
    Get comprehensive expense statistics.

    Returns:
        Dictionary with min, max, average, and other stats
    """
    conn = get_db_connection()
    cursor = conn.cursor()

    # Overall stats for expenses only (negative amounts)
    cursor.execute("""
        SELECT
            MIN(ABS(amount)) as min_expense,
            MAX(ABS(amount)) as max_expense,
            AVG(ABS(amount)) as avg_expense,
            COUNT(*) as total_count
        FROM expenses
        WHERE amount < 0
    """)
    stats = dict(cursor.fetchone())

    # Most expensive day
    cursor.execute("""
        SELECT date, SUM(ABS(amount)) as total
        FROM expenses
        WHERE amount < 0
        GROUP BY date
        ORDER BY total DESC
        LIMIT 1
    """)
    result = cursor.fetchone()
    if result:
        stats['most_expensive_day'] = dict(result)

    # Top category
    cursor.execute("""
        SELECT c.name, c.icon, SUM(ABS(e.amount)) as total
        FROM expenses e
        JOIN categories c ON e.category_id = c.id
        WHERE e.amount < 0
        GROUP BY c.id
        ORDER BY total DESC
        LIMIT 1
    """)
    result = cursor.fetchone()
    if result:
        stats['top_category'] = dict(result)

    conn.close()
    return stats


# ============================================================================
# EXPORT AND IMPORT
# ============================================================================

def export_to_csv(filepath: str, start_date: str = None, end_date: str = None,
                 category_id: int = None) -> bool:
    """
    Export expenses to CSV file.

    Args:
        filepath: Output CSV file path
        start_date: Optional start date filter
        end_date: Optional end date filter
        category_id: Optional category filter

    Returns:
        True if successful, False otherwise
    """
    try:
        expenses = get_expenses(category_id=category_id, start_date=start_date, end_date=end_date)

        df = pd.DataFrame(expenses)
        df = df[['id', 'date', 'category_name', 'description', 'amount', 'payment_method']]
        df.columns = ['ID', 'Date', 'Category', 'Description', 'Amount', 'Payment Method']

        df.to_csv(filepath, index=False)
        return True
    except Exception as e:
        console.print(f"[red]Error exporting to CSV: {e}[/red]")
        return False


def export_to_excel(filepath: str, start_date: str = None, end_date: str = None,
                   category_id: int = None) -> bool:
    """
    Export expenses to Excel file.

    Args:
        filepath: Output Excel file path
        start_date: Optional start date filter
        end_date: Optional end date filter
        category_id: Optional category filter

    Returns:
        True if successful, False otherwise
    """
    try:
        expenses = get_expenses(category_id=category_id, start_date=start_date, end_date=end_date)

        df = pd.DataFrame(expenses)
        df = df[['id', 'date', 'category_name', 'description', 'amount', 'payment_method']]
        df.columns = ['ID', 'Date', 'Category', 'Description', 'Amount', 'Payment Method']

        df.to_excel(filepath, index=False, engine='openpyxl')
        return True
    except Exception as e:
        console.print(f"[red]Error exporting to Excel: {e}[/red]")
        return False


def import_from_csv(filepath: str) -> int:
    """
    Import expenses from CSV file.

    Args:
        filepath: Input CSV file path

    Returns:
        Number of expenses imported
    """
    try:
        df = pd.read_csv(filepath)
        categories = {cat['name']: cat['id'] for cat in get_categories()}

        count = 0
        for _, row in df.iterrows():
            category_name = row.get('Category', 'Other')
            category_id = categories.get(category_name, categories.get('Other'))

            if add_expense(
                amount=float(row.get('Amount', 0)),
                category_id=category_id,
                description=str(row.get('Description', '')),
                date=str(row.get('Date', datetime.now().strftime("%Y-%m-%d"))),
                payment_method=str(row.get('Payment Method', 'Cash'))
            ):
                count += 1

        return count
    except Exception as e:
        console.print(f"[red]Error importing from CSV: {e}[/red]")
        return 0


# ============================================================================
# CHARTS AND VISUALIZATIONS
# ============================================================================

def create_category_pie_chart(month: str = None) -> str:
    """
    Create pie chart of expenses by category.

    Args:
        month: Month in YYYY-MM format (defaults to current month)

    Returns:
        Filepath of saved chart
    """
    if month is None:
        month = datetime.now().strftime("%Y-%m")

    summary = get_monthly_summary(month)
    by_category = summary['by_category']

    if not by_category:
        console.print("[yellow]No data to chart[/yellow]")
        return None

    labels = [f"{cat['icon']} {cat['name']}" for cat in by_category]
    sizes = [cat['total'] for cat in by_category]

    plt.figure(figsize=(10, 7))
    plt.pie(sizes, labels=labels, autopct='%1.1f%%', startangle=90)
    plt.title(f'Expenses by Category - {month}')
    plt.axis('equal')

    REPORTS_DIR.mkdir(exist_ok=True)
    filepath = REPORTS_DIR / f"category_pie_{month}.png"
    plt.savefig(filepath, dpi=300, bbox_inches='tight')
    plt.close()

    return str(filepath)


def create_monthly_trend_chart(months: int = 6) -> str:
    """
    Create bar chart showing monthly spending trend.

    Args:
        months: Number of months to include

    Returns:
        Filepath of saved chart
    """
    conn = get_db_connection()
    cursor = conn.cursor()

    # Get last N months of data
    cursor.execute("""
        SELECT strftime('%Y-%m', date) as month, SUM(ABS(amount)) as total
        FROM expenses
        WHERE amount < 0
        GROUP BY month
        ORDER BY month DESC
        LIMIT ?
    """, (months,))

    data = cursor.fetchall()
    conn.close()

    if not data:
        console.print("[yellow]No data to chart[/yellow]")
        return None

    months_list = [row['month'] for row in reversed(data)]
    totals = [row['total'] for row in reversed(data)]

    plt.figure(figsize=(12, 6))
    plt.bar(months_list, totals, color='#FF6B6B')
    plt.xlabel('Month')
    plt.ylabel(f'Total Expenses ({CURRENCY_SYMBOL})')
    plt.title('Monthly Spending Trend')
    plt.xticks(rotation=45)
    plt.grid(axis='y', alpha=0.3)

    REPORTS_DIR.mkdir(exist_ok=True)
    filepath = REPORTS_DIR / f"monthly_trend_{datetime.now().strftime('%Y%m%d')}.png"
    plt.savefig(filepath, dpi=300, bbox_inches='tight')
    plt.close()

    return str(filepath)


def create_daily_spending_chart(days: int = 30) -> str:
    """
    Create line chart showing daily spending for last N days.

    Args:
        days: Number of days to include

    Returns:
        Filepath of saved chart
    """
    end_date = datetime.now()
    start_date = end_date - timedelta(days=days)

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT date, SUM(ABS(amount)) as total
        FROM expenses
        WHERE amount < 0 AND date >= ? AND date <= ?
        GROUP BY date
        ORDER BY date
    """, (start_date.strftime("%Y-%m-%d"), end_date.strftime("%Y-%m-%d")))

    data = cursor.fetchall()
    conn.close()

    if not data:
        console.print("[yellow]No data to chart[/yellow]")
        return None

    dates = [datetime.strptime(row['date'], "%Y-%m-%d") for row in data]
    totals = [row['total'] for row in data]

    plt.figure(figsize=(14, 6))
    plt.plot(dates, totals, marker='o', linewidth=2, color='#4ECDC4')
    plt.xlabel('Date')
    plt.ylabel(f'Daily Spending ({CURRENCY_SYMBOL})')
    plt.title(f'Daily Spending - Last {days} Days')
    plt.xticks(rotation=45)
    plt.grid(True, alpha=0.3)

    REPORTS_DIR.mkdir(exist_ok=True)
    filepath = REPORTS_DIR / f"daily_spending_{datetime.now().strftime('%Y%m%d')}.png"
    plt.savefig(filepath, dpi=300, bbox_inches='tight')
    plt.close()

    return str(filepath)


# ============================================================================
# DISPLAY FUNCTIONS
# ============================================================================

def display_expenses_table(expenses: List[Dict[str, Any]], title: str = "Expenses") -> None:
    """
    Display expenses in a Rich table.

    Args:
        expenses: List of expense dictionaries
        title: Table title
    """
    if not expenses:
        console.print("[yellow]No expenses found[/yellow]")
        return

    table = Table(title=title, box=box.ROUNDED, show_header=True, header_style="bold magenta")
    table.add_column("ID", style="dim", width=6)
    table.add_column("Date", style="cyan", width=12)
    table.add_column("Category", width=15)
    table.add_column("Description", width=30)
    table.add_column("Amount", justify="right", width=12)
    table.add_column("Payment", width=15)

    for expense in expenses:
        amount = expense['amount']
        amount_str = f"{CURRENCY_SYMBOL}{abs(amount):.2f}"
        amount_color = "green" if amount > 0 else "red"

        table.add_row(
            str(expense['id']),
            expense['date'],
            f"{expense['category_icon']} {expense['category_name']}",
            expense['description'] or "-",
            f"[{amount_color}]{amount_str}[/{amount_color}]",
            expense['payment_method']
        )

    console.print(table)


def display_budget_status(month: str = None) -> None:
    """
    Display budget status with progress bars.

    Args:
        month: Month in YYYY-MM format (defaults to current month)
    """
    budget_status = get_budget_status(month)

    if month is None:
        month = datetime.now().strftime("%Y-%m")

    table = Table(title=f"Budget Status - {month}", box=box.ROUNDED, show_header=True,
                 header_style="bold magenta")
    table.add_column("Category", width=20)
    table.add_column("Spent", justify="right", width=12)
    table.add_column("Limit", justify="right", width=12)
    table.add_column("Remaining", justify="right", width=12)
    table.add_column("Progress", width=30)

    for status in budget_status:
        if status['limit'] == 0:
            continue

        percentage = status['percentage']

        # Color coding based on percentage
        if percentage < 50:
            color = "green"
        elif percentage < 80:
            color = "yellow"
        elif percentage < 100:
            color = "orange"
        else:
            color = "red"

        progress_bar = "█" * int(percentage / 5) + "░" * (20 - int(percentage / 5))

        table.add_row(
            f"{status['icon']} {status['category_name']}",
            f"{CURRENCY_SYMBOL}{status['spent']:.2f}",
            f"{CURRENCY_SYMBOL}{status['limit']:.2f}",
            f"[{color}]{CURRENCY_SYMBOL}{status['remaining']:.2f}[/{color}]",
            f"[{color}]{progress_bar} {percentage:.1f}%[/{color}]"
        )

    console.print(table)


def display_monthly_summary(month: str = None) -> None:
    """
    Display comprehensive monthly summary.

    Args:
        month: Month in YYYY-MM format (defaults to current month)
    """
    summary = get_monthly_summary(month)

    # Summary panel
    summary_text = f"""
[bold]Month:[/bold] {summary['month']}
[bold red]Total Expenses:[/bold red] {CURRENCY_SYMBOL}{summary['total_expenses']:.2f}
[bold green]Total Income:[/bold green] {CURRENCY_SYMBOL}{summary['total_income']:.2f}
[bold]Net:[/bold] {CURRENCY_SYMBOL}{summary['net']:.2f}
[bold]Transactions:[/bold] {summary['transaction_count']}
[bold]Average Daily Spend:[/bold] {CURRENCY_SYMBOL}{summary['average_daily']:.2f}
    """

    console.print(Panel(summary_text, title="Monthly Summary", border_style="blue"))

    # Category breakdown
    if summary['by_category']:
        table = Table(title="By Category", box=box.SIMPLE, show_header=True)
        table.add_column("Category", width=20)
        table.add_column("Amount", justify="right", width=15)
        table.add_column("Percentage", justify="right", width=12)

        total = summary['total_expenses']
        for cat in summary['by_category']:
            percentage = (cat['total'] / total * 100) if total > 0 else 0
            table.add_row(
                f"{cat['icon']} {cat['name']}",
                f"{CURRENCY_SYMBOL}{cat['total']:.2f}",
                f"{percentage:.1f}%"
            )

        console.print(table)


# ============================================================================
# INTERACTIVE MENU FUNCTIONS
# ============================================================================

def menu_add_expense() -> None:
    """Interactive menu for adding an expense."""
    console.print("\n[bold cyan]Add New Expense[/bold cyan]")

    try:
        # Get amount
        amount = questionary.text(
            "Amount:",
            validate=lambda text: text.replace('.', '').isdigit(),
            style=CUSTOM_STYLE
        ).ask()

        if not amount:
            return

        amount = -abs(float(amount))  # Make negative for expense

        # Get category
        categories = get_categories()
        category_choices = [f"{cat['icon']} {cat['name']}" for cat in categories if cat['name'] != 'Income']
        category_choices.append("➕ Add New Category")

        category_choice = questionary.select(
            "Category:",
            choices=category_choices,
            style=CUSTOM_STYLE
        ).ask()

        if not category_choice:
            return

        if category_choice == "➕ Add New Category":
            new_cat_name = questionary.text("New category name:", style=CUSTOM_STYLE).ask()
            if new_cat_name:
                add_category(new_cat_name)
                categories = get_categories()
                category_id = next(cat['id'] for cat in categories if cat['name'] == new_cat_name)
            else:
                return
        else:
            category_name = category_choice.split(" ", 1)[1]
            category_id = next(cat['id'] for cat in categories if cat['name'] == category_name)

        # Get description
        description = questionary.text("Description (optional):", style=CUSTOM_STYLE).ask() or ""

        # Get date
        use_today = questionary.confirm("Use today's date?", default=True, style=CUSTOM_STYLE).ask()
        if use_today:
            date = datetime.now().strftime("%Y-%m-%d")
        else:
            date_str = questionary.text(
                "Date (YYYY-MM-DD):",
                default=datetime.now().strftime("%Y-%m-%d"),
                style=CUSTOM_STYLE
            ).ask()
            date = date_str

        # Get payment method
        payment_method = questionary.select(
            "Payment method:",
            choices=PAYMENT_METHODS,
            style=CUSTOM_STYLE
        ).ask()

        # Recurring?
        is_recurring = questionary.confirm("Is this a recurring expense?", default=False, style=CUSTOM_STYLE).ask()
        recurring_interval = None

        if is_recurring:
            recurring_interval = questionary.select(
                "Recurring interval:",
                choices=RECURRING_INTERVALS,
                style=CUSTOM_STYLE
            ).ask()

        # Add expense
        if add_expense(amount, category_id, description, date, payment_method, is_recurring, recurring_interval):
            console.print("[green]✓ Expense added successfully![/green]")

    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")


def menu_add_income() -> None:
    """Interactive menu for adding income."""
    console.print("\n[bold cyan]Add Income[/bold cyan]")

    try:
        amount = questionary.text(
            "Amount:",
            validate=lambda text: text.replace('.', '').isdigit(),
            style=CUSTOM_STYLE
        ).ask()

        if not amount:
            return

        amount = abs(float(amount))  # Make positive for income

        categories = get_categories()
        income_cat = next((cat for cat in categories if cat['name'] == 'Income'), None)

        if not income_cat:
            add_category("Income", "#00B894", "💰", 0.0)
            categories = get_categories()
            income_cat = next(cat for cat in categories if cat['name'] == 'Income')

        description = questionary.text("Description (optional):", style=CUSTOM_STYLE).ask() or ""

        use_today = questionary.confirm("Use today's date?", default=True, style=CUSTOM_STYLE).ask()
        if use_today:
            date = datetime.now().strftime("%Y-%m-%d")
        else:
            date = questionary.text(
                "Date (YYYY-MM-DD):",
                default=datetime.now().strftime("%Y-%m-%d"),
                style=CUSTOM_STYLE
            ).ask()

        payment_method = questionary.select("Payment method:", choices=PAYMENT_METHODS, style=CUSTOM_STYLE).ask()

        if add_expense(amount, income_cat['id'], description, date, payment_method):
            console.print("[green]✓ Income added successfully![/green]")

    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")


def menu_view_expenses() -> None:
    """Interactive menu for viewing expenses with filters."""
    console.print("\n[bold cyan]View Expenses[/bold cyan]")

    # Filter options
    filter_choice = questionary.select(
        "Filter by:",
        choices=["All", "Date Range", "Category", "Payment Method", "Amount Range"],
        style=CUSTOM_STYLE
    ).ask()

    start_date = None
    end_date = None
    category_id = None
    payment_method = None
    min_amount = None
    max_amount = None

    if filter_choice == "Date Range":
        start_date = questionary.text("Start date (YYYY-MM-DD):", style=CUSTOM_STYLE).ask()
        end_date = questionary.text("End date (YYYY-MM-DD):", style=CUSTOM_STYLE).ask()

    elif filter_choice == "Category":
        categories = get_categories()
        category_choices = [f"{cat['icon']} {cat['name']}" for cat in categories]
        category_choice = questionary.select("Select category:", choices=category_choices, style=CUSTOM_STYLE).ask()
        category_name = category_choice.split(" ", 1)[1]
        category_id = next(cat['id'] for cat in categories if cat['name'] == category_name)

    elif filter_choice == "Payment Method":
        payment_method = questionary.select("Select payment method:", choices=PAYMENT_METHODS, style=CUSTOM_STYLE).ask()

    elif filter_choice == "Amount Range":
        min_amount = float(questionary.text("Minimum amount:", style=CUSTOM_STYLE).ask() or 0)
        max_amount = float(questionary.text("Maximum amount:", style=CUSTOM_STYLE).ask() or 999999)

    # Fetch and display
    expenses = get_expenses(category_id=category_id, start_date=start_date, end_date=end_date,
                          payment_method=payment_method, min_amount=min_amount, max_amount=max_amount,
                          limit=20)

    display_expenses_table(expenses, "Expenses")


def menu_categories() -> None:
    """Interactive menu for category management."""
    console.print("\n[bold cyan]Category Management[/bold cyan]")

    action = questionary.select(
        "What would you like to do?",
        choices=["View Categories", "Add Category", "Edit Category", "Delete Category", "Back"],
        style=CUSTOM_STYLE
    ).ask()

    if action == "View Categories":
        categories = get_categories()
        table = Table(title="Categories", box=box.ROUNDED)
        table.add_column("ID", style="dim", width=6)
        table.add_column("Icon", width=6)
        table.add_column("Name", width=20)
        table.add_column("Budget Limit", justify="right", width=15)

        for cat in categories:
            table.add_row(
                str(cat['id']),
                cat['icon'],
                cat['name'],
                f"{CURRENCY_SYMBOL}{cat['budget_limit']:.2f}"
            )

        console.print(table)

    elif action == "Add Category":
        name = questionary.text("Category name:", style=CUSTOM_STYLE).ask()
        if name:
            icon = questionary.text("Icon (emoji):", default="📌", style=CUSTOM_STYLE).ask()
            budget = float(questionary.text("Monthly budget limit:", default="0", style=CUSTOM_STYLE).ask() or 0)
            if add_category(name, icon=icon, budget_limit=budget):
                console.print("[green]✓ Category added![/green]")

    elif action == "Edit Category":
        categories = get_categories()
        category_choices = [f"{cat['id']}: {cat['icon']} {cat['name']}" for cat in categories]
        choice = questionary.select("Select category:", choices=category_choices, style=CUSTOM_STYLE).ask()
        if choice:
            cat_id = int(choice.split(":")[0])
            budget = float(questionary.text("New budget limit:", style=CUSTOM_STYLE).ask() or 0)
            if update_category(cat_id, budget_limit=budget):
                console.print("[green]✓ Category updated![/green]")

    elif action == "Delete Category":
        categories = get_categories()
        category_choices = [f"{cat['id']}: {cat['icon']} {cat['name']}" for cat in categories]
        choice = questionary.select("Select category to delete:", choices=category_choices, style=CUSTOM_STYLE).ask()
        if choice:
            cat_id = int(choice.split(":")[0])
            confirm = questionary.confirm("Are you sure?", default=False, style=CUSTOM_STYLE).ask()
            if confirm and delete_category(cat_id):
                console.print("[green]✓ Category deleted![/green]")


def menu_reports() -> None:
    """Interactive menu for reports and analytics."""
    console.print("\n[bold cyan]Reports & Analytics[/bold cyan]")

    action = questionary.select(
        "Select report:",
        choices=[
            "Monthly Summary",
            "Budget Status",
            "Statistics",
            "Category Pie Chart",
            "Monthly Trend Chart",
            "Daily Spending Chart",
            "Back"
        ],
        style=CUSTOM_STYLE
    ).ask()

    if action == "Monthly Summary":
        month = questionary.text(
            "Month (YYYY-MM, or leave blank for current month):",
            style=CUSTOM_STYLE
        ).ask()
        display_monthly_summary(month if month else None)

    elif action == "Budget Status":
        month = questionary.text(
            "Month (YYYY-MM, or leave blank for current month):",
            style=CUSTOM_STYLE
        ).ask()
        display_budget_status(month if month else None)

    elif action == "Statistics":
        stats = get_expense_statistics()

        stats_text = f"""
[bold]Overall Statistics[/bold]

[bold]Minimum Expense:[/bold] {CURRENCY_SYMBOL}{stats.get('min_expense', 0):.2f}
[bold]Maximum Expense:[/bold] {CURRENCY_SYMBOL}{stats.get('max_expense', 0):.2f}
[bold]Average Expense:[/bold] {CURRENCY_SYMBOL}{stats.get('avg_expense', 0):.2f}
[bold]Total Transactions:[/bold] {stats.get('total_count', 0)}
        """

        if 'most_expensive_day' in stats:
            stats_text += f"\n[bold]Most Expensive Day:[/bold] {stats['most_expensive_day']['date']} ({CURRENCY_SYMBOL}{stats['most_expensive_day']['total']:.2f})"

        if 'top_category' in stats:
            stats_text += f"\n[bold]Top Category:[/bold] {stats['top_category']['icon']} {stats['top_category']['name']} ({CURRENCY_SYMBOL}{stats['top_category']['total']:.2f})"

        console.print(Panel(stats_text, title="Statistics", border_style="blue"))

    elif action == "Category Pie Chart":
        month = questionary.text("Month (YYYY-MM, or leave blank for current month):", style=CUSTOM_STYLE).ask()
        filepath = create_category_pie_chart(month if month else None)
        if filepath:
            console.print(f"[green]✓ Chart saved to {filepath}[/green]")

    elif action == "Monthly Trend Chart":
        months = int(questionary.text("Number of months:", default="6", style=CUSTOM_STYLE).ask() or 6)
        filepath = create_monthly_trend_chart(months)
        if filepath:
            console.print(f"[green]✓ Chart saved to {filepath}[/green]")

    elif action == "Daily Spending Chart":
        days = int(questionary.text("Number of days:", default="30", style=CUSTOM_STYLE).ask() or 30)
        filepath = create_daily_spending_chart(days)
        if filepath:
            console.print(f"[green]✓ Chart saved to {filepath}[/green]")


def menu_export() -> None:
    """Interactive menu for export."""
    console.print("\n[bold cyan]Export Data[/bold cyan]")

    format_choice = questionary.select(
        "Export format:",
        choices=["CSV", "Excel", "Back"],
        style=CUSTOM_STYLE
    ).ask()

    if format_choice in ["CSV", "Excel"]:
        filename = questionary.text(
            "Filename:",
            default=f"expenses_{datetime.now().strftime('%Y%m%d')}",
            style=CUSTOM_STYLE
        ).ask()

        REPORTS_DIR.mkdir(exist_ok=True)

        if format_choice == "CSV":
            filepath = REPORTS_DIR / f"{filename}.csv"
            if export_to_csv(str(filepath)):
                console.print(f"[green]✓ Exported to {filepath}[/green]")
        else:
            filepath = REPORTS_DIR / f"{filename}.xlsx"
            if export_to_excel(str(filepath)):
                console.print(f"[green]✓ Exported to {filepath}[/green]")


def menu_search() -> None:
    """Interactive menu for searching expenses."""
    console.print("\n[bold cyan]Search Expenses[/bold cyan]")

    query = questionary.text("Search query:", style=CUSTOM_STYLE).ask()

    if query:
        expenses = search_expenses(query)
        display_expenses_table(expenses, f"Search Results: '{query}'")


# ============================================================================
# MAIN MENU
# ============================================================================

def main_menu() -> None:
    """Main interactive menu loop."""
    console.print("\n[bold green]Personal Expense Tracker[/bold green]")
    console.print("[dim]Manage your finances with ease[/dim]\n")

    # Generate recurring expenses on startup
    count = generate_recurring_expenses()
    if count > 0:
        console.print(f"[green]✓ Generated {count} recurring expense(s)[/green]\n")

    while True:
        choice = questionary.select(
            "What would you like to do?",
            choices=[
                "➕ Add Expense",
                "💰 Add Income",
                "👁️  View Expenses",
                "🔍 Search Expenses",
                "🏷️  Manage Categories",
                "📊 Reports & Analytics",
                "💾 Export Data",
                "📥 Import from CSV",
                "❌ Exit"
            ],
            style=CUSTOM_STYLE
        ).ask()

        if choice == "➕ Add Expense":
            menu_add_expense()
        elif choice == "💰 Add Income":
            menu_add_income()
        elif choice == "👁️  View Expenses":
            menu_view_expenses()
        elif choice == "🔍 Search Expenses":
            menu_search()
        elif choice == "🏷️  Manage Categories":
            menu_categories()
        elif choice == "📊 Reports & Analytics":
            menu_reports()
        elif choice == "💾 Export Data":
            menu_export()
        elif choice == "📥 Import from CSV":
            filepath = questionary.text("CSV file path:", style=CUSTOM_STYLE).ask()
            if filepath and os.path.exists(filepath):
                count = import_from_csv(filepath)
                console.print(f"[green]✓ Imported {count} expense(s)[/green]")
            else:
                console.print("[red]File not found[/red]")
        elif choice == "❌ Exit":
            console.print("\n[bold cyan]Thank you for using Expense Tracker! 👋[/bold cyan]\n")
            break


def main() -> None:
    """
    Main entry point for the expense tracker application.
    Initializes database and starts the interactive menu.
    """
    try:
        # Initialize database
        init_database()

        # Start main menu
        main_menu()

    except KeyboardInterrupt:
        console.print("\n\n[yellow]Operation cancelled by user[/yellow]")
    except Exception as e:
        console.print(f"\n[red]Fatal error: {e}[/red]")


if __name__ == "__main__":
    main()
