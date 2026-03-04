# Expense Tracker

A comprehensive personal expense tracking CLI with SQLite storage, budget management, recurring expenses, analytics, and export capabilities.

## Features

- **Add/Edit/Delete:** Manage expense and income entries
- **Categories:** Organize expenses by category (food, transport, entertainment, etc.)
- **Budgets:** Set monthly budget limits per category with alerts
- **Recurring Expenses:** Automate monthly/weekly recurring entries
- **Analytics:** Summary reports with breakdowns by category, month, and trends
- **Charts:** Matplotlib-powered pie charts, bar graphs, and trend lines
- **Search & Filter:** Full-text search and date/category filtering
- **Import/Export:** CSV and Excel import/export
- **SQLite Storage:** All data stored locally in a SQLite database

## Installation

```bash
cd expense-tracker
pip install -r requirements.txt
```

## Dependencies

- `questionary` — Interactive menus
- `rich` — Tables and formatted output
- `matplotlib` — Chart generation
- `pandas` — Data manipulation and export
- `openpyxl` — Excel file support

## Usage

```bash
python3 expense_tracker.py
```

Follow the interactive menu to:
1. Add new expenses or income
2. View summaries by category, month, or date range
3. Set and track budgets
4. Generate visual charts
5. Export data to CSV or Excel
