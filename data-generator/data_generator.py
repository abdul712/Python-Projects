#!/usr/bin/env python3
"""Interactive fake data generator using Faker.

Generates CSV, Excel, JSON, or XML files filled with realistic fake data.
Uses arrow-key menus for a polished terminal experience.
"""

import os
import random
from datetime import datetime

import pandas as pd
import questionary
from faker import Faker

fake = Faker()

# ---------------------------------------------------------------------------
# Category Registry
# Each category maps to a list of (column_name, faker_method_name) tuples.
# ---------------------------------------------------------------------------

CATEGORIES = {
    "Personal Info": [
        ("full_name", "name"),
        ("first_name", "first_name"),
        ("last_name", "last_name"),
        ("email", "email"),
        ("phone_number", "phone_number"),
        ("date_of_birth", "date_of_birth"),
    ],
    "Address": [
        ("street_address", "street_address"),
        ("city", "city"),
        ("state", "state"),
        ("zipcode", "zipcode"),
        ("country", "country"),
        ("latitude", "latitude"),
        ("longitude", "longitude"),
    ],
    "Financial": [
        ("credit_card_number", "credit_card_number"),
        ("credit_card_provider", "credit_card_provider"),
        ("iban", "iban"),
        ("currency_code", "currency_code"),
        ("price", "pricetag"),
    ],
    "Internet/IT": [
        ("ipv4_address", "ipv4"),
        ("mac_address", "mac_address"),
        ("url", "url"),
        ("domain_name", "domain_name"),
        ("user_agent", "user_agent"),
        ("username", "user_name"),
    ],
    "Commerce": [
        ("product_name", "catch_phrase"),
        ("price", "pricetag"),
        ("color", "color_name"),
        ("company", "company"),
        ("catch_phrase", "bs"),
        ("barcode", "ean13"),
    ],
    "Company/Business": [
        ("company_name", "company"),
        ("job_title", "job"),
        ("industry", "catch_phrase"),
        ("company_email", "company_email"),
        ("ein", "ein"),
        ("bs", "bs"),
    ],
    "Date/Time": [
        ("date", "date"),
        ("time", "time"),
        ("datetime", "date_time"),
        ("year", "year"),
        ("month", "month_name"),
        ("timezone", "timezone"),
    ],
    "Text/Lorem": [
        ("sentence", "sentence"),
        ("paragraph", "paragraph"),
        ("word", "word"),
        ("text_block", "text"),
        ("slug", "slug"),
        ("uuid", "uuid4"),
    ],
}

# ---------------------------------------------------------------------------
# Column Selection
# ---------------------------------------------------------------------------


def get_columns(category: str, num_columns: int) -> list[tuple[str, str]]:
    """Get column definitions for the given category and count.

    If num_columns <= category size, return first N columns.
    If num_columns > category size, fill remaining from other categories.
    For 'Mixed', shuffle all columns across categories and return first N.
    """
    if category == "Mixed (All Categories)":
        all_cols = []
        for cols in CATEGORIES.values():
            all_cols.extend(cols)
        random.shuffle(all_cols)
        seen = set()
        unique = []
        for col in all_cols:
            if col[0] not in seen:
                seen.add(col[0])
                unique.append(col)
        return unique[:num_columns]

    primary = CATEGORIES[category]
    if num_columns <= len(primary):
        return primary[:num_columns]

    result = list(primary)
    used_names = {col[0] for col in result}
    other_cats = [c for c in CATEGORIES if c != category]
    random.shuffle(other_cats)

    for cat in other_cats:
        for col in CATEGORIES[cat]:
            if col[0] not in used_names:
                result.append(col)
                used_names.add(col[0])
                if len(result) >= num_columns:
                    return result[:num_columns]

    return result[:num_columns]


# ---------------------------------------------------------------------------
# Data Generation
# ---------------------------------------------------------------------------


def generate_data(columns: list[tuple[str, str]], num_rows: int) -> pd.DataFrame:
    """Generate a DataFrame of fake data."""
    data = {}
    for col_name, faker_method in columns:
        generator = getattr(fake, faker_method)
        data[col_name] = [str(generator()) for _ in range(num_rows)]
    return pd.DataFrame(data)


# ---------------------------------------------------------------------------
# File Export
# ---------------------------------------------------------------------------


def save_data(
    df: pd.DataFrame,
    file_format: str,
    category: str,
    filename: str | None = None,
) -> str:
    """Save DataFrame to the specified format. Returns the output file path."""
    output_dir = os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "generated_data"
    )
    os.makedirs(output_dir, exist_ok=True)

    if not filename:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_category = (
            category.lower()
            .replace("/", "_")
            .replace(" ", "_")
            .replace("(", "")
            .replace(")", "")
        )
        filename = f"{safe_category}_{len(df)}rows_{timestamp}"

    format_map = {
        "CSV (.csv)": ("csv", lambda p: df.to_csv(p, index=False)),
        "Excel (.xlsx)": ("xlsx", lambda p: df.to_excel(p, index=False, engine="openpyxl")),
        "JSON (.json)": ("json", lambda p: df.to_json(p, orient="records", indent=2)),
        "XML (.xml)": ("xml", lambda p: df.to_xml(p, index=False)),
    }

    ext, writer = format_map[file_format]
    filepath = os.path.join(output_dir, f"{filename}.{ext}")
    writer(filepath)
    return filepath


# ---------------------------------------------------------------------------
# Interactive Menu
# ---------------------------------------------------------------------------


def main():
    print("\n" + "=" * 50)
    print("  FAKE DATA GENERATOR")
    print("  Generate realistic test data with ease")
    print("=" * 50 + "\n")

    # 1. Select category
    category_choices = list(CATEGORIES.keys()) + ["Mixed (All Categories)"]
    category = questionary.select(
        "Select a data category:",
        choices=category_choices,
    ).ask()
    if category is None:
        print("Cancelled.")
        return

    # Show available columns
    if category != "Mixed (All Categories)":
        cols = CATEGORIES[category]
        print(f"\n  Available columns for '{category}':")
        for i, (name, _) in enumerate(cols, 1):
            print(f"    {i}. {name}")
        print()

    # 2. Number of rows
    num_rows = questionary.text(
        "Enter number of rows (1 - 1,000,000):",
        validate=lambda val: (
            True if val.isdigit() and 1 <= int(val) <= 1_000_000
            else "Please enter a number between 1 and 1,000,000"
        ),
        default="100",
    ).ask()
    if num_rows is None:
        print("Cancelled.")
        return
    num_rows = int(num_rows)

    # 3. Number of columns
    max_available = len({col[0] for cats in CATEGORIES.values() for col in cats})
    if category != "Mixed (All Categories)":
        default_cols = len(CATEGORIES[category])
    else:
        default_cols = 10

    num_columns = questionary.text(
        f"Enter number of columns (1 - {max_available}):",
        validate=lambda val: (
            True if val.isdigit() and 1 <= int(val) <= max_available
            else f"Please enter a number between 1 and {max_available}"
        ),
        default=str(default_cols),
    ).ask()
    if num_columns is None:
        print("Cancelled.")
        return
    num_columns = int(num_columns)

    # 4. File format
    file_format = questionary.select(
        "Select output file format:",
        choices=["CSV (.csv)", "Excel (.xlsx)", "JSON (.json)", "XML (.xml)"],
    ).ask()
    if file_format is None:
        print("Cancelled.")
        return

    # 5. Filename (optional)
    filename = questionary.text(
        "Enter filename (leave blank for auto-generated):",
        default="",
    ).ask()
    if filename is None:
        print("Cancelled.")
        return
    filename = filename.strip() or None

    # 6. Generate
    print(f"\nGenerating {num_rows:,} rows x {num_columns} columns...")
    columns = get_columns(category, num_columns)
    df = generate_data(columns, num_rows)
    filepath = save_data(df, file_format, category, filename)

    # 7. Summary
    file_size = os.path.getsize(filepath)
    if file_size < 1024:
        size_str = f"{file_size} B"
    elif file_size < 1024 * 1024:
        size_str = f"{file_size / 1024:.1f} KB"
    else:
        size_str = f"{file_size / (1024 * 1024):.1f} MB"

    print(f"\n{'=' * 50}")
    print("  File generated successfully!")
    print(f"  Path:    {filepath}")
    print(f"  Format:  {file_format}")
    print(f"  Rows:    {num_rows:,}")
    print(f"  Columns: {num_columns}")
    print(f"  Size:    {size_str}")
    print(f"{'=' * 50}\n")


if __name__ == "__main__":
    main()
