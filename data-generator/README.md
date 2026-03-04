# Fake Data Generator

Generate realistic fake data files using the [Faker](https://github.com/joke2k/faker) library. Supports CSV, Excel, JSON, and XML output formats with an interactive arrow-key terminal menu.

## Features

- **8 Data Categories:** Personal Info, Address, Financial, Internet/IT, Commerce, Company/Business, Date/Time, Text/Lorem
- **Mixed Mode:** Pull columns from all categories into a single dataset
- **Flexible Output:** CSV, Excel (.xlsx), JSON, and XML formats
- **Configurable Scale:** Generate from 1 to 1,000,000 rows
- **Auto-naming:** Filenames include timestamps for easy identification
- **File Size Reporting:** See the generated file size after creation

## Installation

```bash
cd data-generator
pip install -r requirements.txt
```

## Dependencies

- `faker` — Realistic fake data generation
- `questionary` — Interactive terminal menus
- `pandas` — Data manipulation and export
- `openpyxl` — Excel file writing
- `lxml` — XML file writing

## Usage

```bash
python3 data_generator.py
```

Follow the interactive menu to:
1. Select a data category (or mixed mode)
2. Choose which columns to include
3. Set the number of rows
4. Pick an output format
5. The file is generated and saved to the current directory

## Example Output

```
Generated: fake_personal_info_20240115_143022.csv
Rows: 10,000 | Columns: 6 | Size: 842.3 KB
```
