# ETL Comparator

High-performance source vs target data comparison tool for ETL pipeline validation. Designed to handle millions of records (GB-scale CSV/TSV/Parquet files) and generate comprehensive Excel dashboard reports for stakeholders.

## Why DuckDB Instead of Pandas?

| Aspect | Pandas | DuckDB (this tool) |
|--------|--------|--------------------|
| 10M row CSV load | ~60s, ~8GB RAM | ~5s, ~1GB RAM |
| Memory model | Loads everything into RAM | Streams data, disk spilling |
| Aggregations | Single-threaded | Multi-threaded, vectorized |
| SQL support | No | Full SQL engine |

DuckDB processes data like a database — it doesn't need to load everything into memory at once.

## Features

### 9-Tab Excel Dashboard Report

| Tab | Contents |
|-----|----------|
| **Executive Summary** | KPI cards, health checks (PASS/WARN/FAIL), column mismatch overview, performance timings |
| **Schema** | Column names, data types, column order, missing columns, type mismatches |
| **Row & Key Analysis** | Row counts, matched/unmatched keys, sample orphan records from both sides |
| **Value Mismatches** | Per-column mismatch counts with match %, sample mismatched values side-by-side |
| **Null Analysis** | Null counts and percentages per column, source vs target comparison |
| **Duplicates** | Duplicate key detection with sample groups for both source and target |
| **Numeric Stats** | Min, max, mean, stddev, median, P25, P75, sum — compared side by side with differences |
| **Distributions** | Value frequency distributions for low-cardinality columns |
| **Data Quality** | Completeness %, uniqueness %, empty string counts, distinct value counts |

### Comparison Capabilities

- **Schema Comparison:** Column names, data types, column order, missing columns
- **Row Count Validation:** Source vs target totals with difference and % change
- **Key Matching:** Identify matched, source-only, and target-only records
- **Value-Level Comparison:** Every common column compared using `IS DISTINCT FROM` (handles NULLs correctly)
- **Duplicate Detection:** Find duplicate keys in both datasets
- **Null Analysis:** Null counts and percentages across all columns
- **Statistical Comparison:** Full descriptive statistics for numeric columns
- **Distribution Comparison:** Value frequencies for categorical columns
- **Data Quality Scoring:** Completeness and uniqueness metrics

## Installation

```bash
cd etl-comparator
pip install -r requirements.txt
```

## Dependencies

- `duckdb` — In-process OLAP database engine
- `XlsxWriter` — Excel report generation with formatting

## Usage

### Basic

```bash
# Compare two CSV files using 'id' as the key
python3 etl_comparator.py source.csv target.csv -k id -o report.xlsx
```

### Composite Keys

```bash
# Multiple key columns
python3 etl_comparator.py source.csv target.csv -k "id,date" -o report.xlsx
```

### Custom Delimiter

```bash
# Pipe-delimited files
python3 etl_comparator.py source.csv target.csv -k id -d "|"
```

### Parquet Files

```bash
# Parquet is faster than CSV for large datasets
python3 etl_comparator.py source.parquet target.parquet -k record_id
```

### Custom Labels & Performance Tuning

```bash
# Label datasets and increase resources
python3 etl_comparator.py raw.csv transformed.csv -k customer_id \
    --source-label "Raw Extract" \
    --target-label "Transformed" \
    --memory-limit 8GB \
    --threads 8
```

## CLI Options

| Option | Description | Default |
|--------|-------------|---------|
| `-k, --key` | Key column(s) for matching (comma-separated) | Required |
| `-o, --output` | Output Excel report path | `etl_comparison_report.xlsx` |
| `-d, --delimiter` | CSV delimiter character | `,` |
| `-s, --sample-limit` | Max sample rows in detail tabs | 100 |
| `--source-label` | Label for source dataset | Source |
| `--target-label` | Label for target dataset | Target |
| `--memory-limit` | DuckDB memory limit | 4GB |
| `--threads` | Number of DuckDB threads | 4 |

## Supported File Formats

- **CSV** (`.csv`) — comma, pipe, tab, or any custom delimiter
- **TSV** (`.tsv`) — tab-delimited (auto-detected)
- **Parquet** (`.parquet`, `.pq`) — columnar format, fastest for large data
- **Text** (`.txt`, `.dat`) — uses specified delimiter

## Performance Tips

- Use **Parquet** files instead of CSV when possible (2-10x faster load times)
- Increase `--memory-limit` for very large datasets (e.g., `8GB`, `16GB`)
- Increase `--threads` to match your CPU cores
- Reduce `--sample-limit` if the report file gets too large
