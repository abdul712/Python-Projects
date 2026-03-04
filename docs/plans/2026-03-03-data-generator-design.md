# Data Generator Script — Design

**Date:** 2026-03-03
**Status:** Approved

## Overview

An interactive Python script that generates fake data files using the Faker library. Users select data categories, configure row/column counts, and choose output formats via arrow-key terminal menus.

## Structure

```
data-generator/
├── data_generator.py      # Main script
├── requirements.txt       # Dependencies
└── generated_data/        # Output folder (auto-created)
```

## Dependencies

- `faker` — fake data generation
- `questionary` — interactive terminal menus
- `pandas` — data manipulation & file export
- `openpyxl` — Excel file writing

## User Flow

1. Welcome banner
2. Select data category (arrow-key menu)
3. Enter number of rows (1–1,000,000)
4. Enter number of columns (subset or expand from category defaults)
5. Select file format (CSV, Excel, JSON, XML)
6. Enter filename (optional, auto-generated default)
7. Generation with progress feedback
8. Summary (file path, size, row/column count)

## Data Categories

| Category | Default Columns |
|----------|----------------|
| Personal Info | full_name, first_name, last_name, email, phone_number, date_of_birth |
| Address | street_address, city, state, zipcode, country, latitude, longitude |
| Financial | credit_card_number, credit_card_provider, iban, currency_code, price |
| Internet/IT | ipv4_address, mac_address, url, domain_name, user_agent, username |
| Commerce | product_name, price, color, company, catch_phrase, barcode |
| Company | company_name, job_title, industry, company_email, ein, bs |
| Date/Time | date, time, datetime, year, month, timezone |
| Text/Lorem | sentence, paragraph, word, text_block, slug, uuid |
| Mixed | random selection across all categories |

## Column Count Logic

- Fewer than category default → pick first N columns
- More than category default → add columns from other categories

## File Output

- Saved to `generated_data/` folder (auto-created)
- Filename: `{category}_{rows}rows_{timestamp}.{ext}`
- Formats: CSV, Excel (.xlsx), JSON, XML
