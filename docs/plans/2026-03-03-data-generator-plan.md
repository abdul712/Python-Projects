# Data Generator Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Build an interactive Python script that generates fake data files (CSV, Excel, JSON, XML) using Faker, with polished terminal menus via questionary.

**Architecture:** Single-script design with a category registry (dict mapping category names to Faker method configs), a data generation engine using pandas DataFrames, and file exporters per format. User interaction handled by questionary menus.

**Tech Stack:** Python 3, Faker, questionary, pandas, openpyxl, lxml

---

### Task 1: Project Setup

**Files:**
- Create: `data-generator/requirements.txt`
- Create: `data-generator/data_generator.py` (empty placeholder)

**Step 1: Create directory structure and requirements.txt**

Create `data-generator/requirements.txt` with:
```
faker
questionary
pandas
openpyxl
lxml
```

**Step 2: Install dependencies**

Run: `pip install -r data-generator/requirements.txt`

**Step 3: Create empty main script placeholder**

Create `data-generator/data_generator.py` with the shebang and docstring only.

**Step 4: Commit**

---

### Task 2: Define Data Category Registry

**Files:**
- Modify: `data-generator/data_generator.py`

Add the `CATEGORIES` dict mapping each category name to a list of `(column_name, faker_method_name)` tuples. Categories: Personal Info, Address, Financial, Internet/IT, Commerce, Company/Business, Date/Time, Text/Lorem.

**Verify:** Script runs without errors.

**Commit.**

---

### Task 3: Build Column Selection Logic

**Files:**
- Modify: `data-generator/data_generator.py`

Write `get_columns(category, num_columns)` that:
- For "Mixed", shuffles all columns across categories, deduplicates, returns first N
- For a specific category, returns first N if num_columns <= category size
- If num_columns > category size, fills from other categories

**Verify:** Quick smoke test with `get_columns('Personal Info', 3)`.

**Commit.**

---

### Task 4: Build Data Generation Engine

**Files:**
- Modify: `data-generator/data_generator.py`

Write `generate_data(columns, num_rows)` that uses `Faker()` to call each faker method for each column, building a pandas DataFrame.

**Verify:** Smoke test generating 5 rows with name + email.

**Commit.**

---

### Task 5: Build File Exporters

**Files:**
- Modify: `data-generator/data_generator.py`

Write `save_data(df, file_format, category, filename=None)` that:
- Creates `generated_data/` output dir
- Auto-generates filename as `{category}_{rows}rows_{timestamp}` if not provided
- Maps format names to extensions and pandas export methods
- Supports: CSV, Excel (.xlsx), JSON, XML

**Verify:** Smoke test CSV export.

**Commit.**

---

### Task 6: Build Interactive Menu (Main Flow)

**Files:**
- Modify: `data-generator/data_generator.py`

Write the `main()` function with questionary menus:
1. Welcome banner
2. `questionary.select()` for category (all categories + "Mixed")
3. Show available columns for selected category
4. `questionary.text()` for number of rows (validated 1-1,000,000, default 100)
5. `questionary.text()` for number of columns (validated, default = category column count)
6. `questionary.select()` for file format (CSV, Excel, JSON, XML)
7. `questionary.text()` for optional filename
8. Generate data, save file
9. Print summary (path, format, rows, columns, file size)
10. `if __name__ == "__main__": main()`

**Verify:** Full manual run through the interactive flow.

**Commit.**

---

### Task 7: Final Polish and Git Init

**Files:**
- Create: `.gitignore`

**Step 1:** Initialize git repo if needed

**Step 2:** Create `.gitignore` excluding `__pycache__/`, `*.pyc`, `generated_data/`, `.venv/`

**Step 3:** Full end-to-end test with each format:
- CSV with Personal Info, 50 rows, 4 columns
- JSON with Financial, 20 rows, 5 columns
- Excel with Mixed, 100 rows, 10 columns
- XML with Address, 30 rows, 7 columns

**Step 4:** Final commit with all files.
