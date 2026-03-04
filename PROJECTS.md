# Python Project Ideas

A detailed list of all planned and completed Python scripts in this repository. Each project is a self-contained, interactive command-line tool designed to be practical and educational.

---

## Status Overview

| Status | Count |
|--------|-------|
| Completed | 23 |
| In Progress | 0 |
| Planned | 0 |
| **Total** | **23** |

---

## 1. Fake Data Generator — Completed

**Folder:** [`data-generator/`](data-generator/)
**Script:** [`data_generator.py`](data-generator/data_generator.py)

Generate realistic fake data files using the [Faker](https://github.com/joke2k/faker) library. Supports CSV, Excel, JSON, and XML output formats with an interactive arrow-key terminal menu.

**Features:**
- 8 data categories: Personal Info, Address, Financial, Internet/IT, Commerce, Company/Business, Date/Time, Text/Lorem
- Mixed mode that pulls columns from all categories
- Configurable row count (1 to 1,000,000) and column count
- Auto-generated filenames with timestamps
- File size reporting after generation

**Tech:** Python, Faker, questionary, pandas, openpyxl, lxml

---

## 2. Password Manager — Completed

**Folder:** [`password-manager/`](password-manager/)
**Script:** [`password_manager.py`](password-manager/password_manager.py)

Secure local password manager with AES encryption. Store, retrieve, search, and generate strong passwords from the terminal. Master password unlocks an encrypted vault stored locally.

**Planned Features:**
- AES-256 encrypted vault file
- Password generation with configurable length and complexity
- Clipboard auto-copy with auto-clear timeout
- Search and filter stored entries
- Import/export functionality
- Breach check against known password databases

**Tech:** Python, cryptography, pyperclip, questionary

---

## 3. File Organizer — Completed

**Folder:** [`file-organizer/`](file-organizer/)
**Script:** [`file_organizer.py`](file-organizer/file_organizer.py)

Automatically sort and organize files in a directory by file type, date, size, or custom rules. Supports dry-run mode to preview changes before applying.

**Planned Features:**
- Organize by extension, date created/modified, or file size
- Custom rule definitions (e.g., move all `.pdf` files older than 30 days)
- Dry-run mode with a preview table
- Undo support with a log of all moves
- Recursive or flat directory scanning
- Duplicate file detection

**Tech:** Python, pathlib, shutil, questionary

---

## 4. Web Scraper Toolkit — Completed

**Folder:** [`web-scraper/`](web-scraper/)
**Script:** [`web_scraper.py`](web-scraper/web_scraper.py)

Configurable web scraper that extracts data from websites and saves it in structured formats. Supports CSS selectors and XPath for targeting elements.

**Planned Features:**
- Interactive setup: enter URL, define selectors, choose output format
- Supports CSS selectors and XPath
- Output to CSV, JSON, or Excel
- Rate limiting and polite crawling (configurable delays)
- Pagination support
- Session/cookie handling

**Tech:** Python, requests, BeautifulSoup, lxml, pandas

---

## 5. API Request Tester — Completed

**Folder:** [`api-tester/`](api-tester/)
**Script:** [`api_tester.py`](api-tester/api_tester.py)

Interactive tool for testing REST APIs. Save request profiles, view formatted responses, and track request history.

**Planned Features:**
- Support GET, POST, PUT, PATCH, DELETE methods
- Custom headers, query params, and JSON body editor
- Response formatting with syntax highlighting
- Save and reload request profiles
- Request history with timestamps
- Environment variables for base URLs and tokens

**Tech:** Python, requests, rich, questionary

---

## 6. PDF Toolkit — Completed

**Folder:** [`pdf-toolkit/`](pdf-toolkit/)
**Script:** [`pdf_toolkit.py`](pdf-toolkit/pdf_toolkit.py)

All-in-one PDF manipulation tool. Merge multiple PDFs, split pages, compress file size, add watermarks, and extract text.

**Planned Features:**
- Merge multiple PDF files into one
- Split a PDF by page ranges
- Compress PDF file size
- Add text or image watermarks
- Extract text from PDF pages
- Rotate and reorder pages

**Tech:** Python, PyPDF2, reportlab, Pillow

---

## 7. Image Batch Processor — Completed

**Folder:** [`image-processor/`](image-processor/)
**Script:** [`image_processor.py`](image-processor/image_processor.py)

Process multiple images at once — resize, convert formats, compress, add watermarks, and apply basic filters.

**Planned Features:**
- Batch resize with aspect ratio preservation
- Format conversion (PNG, JPG, WebP, BMP, TIFF)
- Quality-based compression
- Text and image watermarks
- Basic filters (grayscale, blur, sharpen, brightness)
- EXIF data viewer and stripper

**Tech:** Python, Pillow, questionary

---

## 8. Markdown to HTML Converter — Completed

**Folder:** [`markdown-converter/`](markdown-converter/)
**Script:** [`markdown_converter.py`](markdown-converter/markdown_converter.py)

Convert Markdown files to styled HTML pages. Supports multiple themes, syntax highlighting for code blocks, and table of contents generation.

**Planned Features:**
- Full CommonMark and GitHub-flavored Markdown support
- Multiple built-in CSS themes
- Syntax highlighting for code blocks
- Auto-generated table of contents
- Batch conversion of multiple files
- Live preview mode

**Tech:** Python, markdown, pygments, jinja2

---

## 9. System Monitor Dashboard — Completed

**Folder:** [`system-monitor/`](system-monitor/)
**Script:** [`system_monitor.py`](system-monitor/system_monitor.py)

Real-time terminal dashboard displaying system resource usage — CPU, memory, disk, network, and running processes.

**Planned Features:**
- Live CPU usage per core with graphs
- Memory and swap usage
- Disk usage per partition
- Network throughput (upload/download speeds)
- Top processes by CPU and memory
- Configurable refresh rate

**Tech:** Python, psutil, rich, textual

---

## 10. Expense Tracker — Completed

**Folder:** [`expense-tracker/`](expense-tracker/)
**Script:** [`expense_tracker.py`](expense-tracker/expense_tracker.py)

Track personal expenses with categories, monthly budgets, and visual reports. Data stored locally in SQLite.

**Planned Features:**
- Add, edit, delete expense entries
- Categorize expenses (food, transport, entertainment, etc.)
- Monthly budget limits with alerts
- CSV and Excel export
- Charts and summary reports
- Recurring expense support

**Tech:** Python, SQLite, pandas, matplotlib, questionary

---

## 11. Email Sender — Completed

**Folder:** [`email-sender/`](email-sender/)
**Script:** [`email_sender.py`](email-sender/email_sender.py)

Send emails programmatically via SMTP — supports bulk sending, templates, attachments, and scheduling.

**Planned Features:**
- Send single or bulk emails
- HTML and plain text templates with variable substitution
- File attachments
- Multiple SMTP provider support (Gmail, Outlook, custom)
- Contact list management from CSV
- Scheduled sending with delay

**Tech:** Python, smtplib, email, jinja2, schedule

---

## 12. Log File Analyzer — Completed

**Folder:** [`log-analyzer/`](log-analyzer/)
**Script:** [`log_analyzer.py`](log-analyzer/log_analyzer.py)

Parse and analyze log files to find patterns, count errors, and generate human-readable summaries.

**Planned Features:**
- Auto-detect common log formats (Apache, Nginx, syslog, JSON)
- Filter by date range, severity level, or keyword
- Error frequency analysis and trending
- Top IP addresses, endpoints, and user agents
- Summary reports in terminal or exported to file
- Real-time tail mode with filtering

**Tech:** Python, re, pandas, rich

---

## 13. Database Backup Tool — Completed

**Folder:** [`db-backup/`](db-backup/)
**Script:** [`db_backup.py`](db-backup/db_backup.py)

Automated backup and restore for databases. Supports SQLite, PostgreSQL, and MySQL with compression and scheduling.

**Planned Features:**
- Backup to compressed archive (.gz, .zip)
- Restore from backup files
- Support SQLite, PostgreSQL, MySQL
- Scheduled automated backups
- Backup rotation (keep last N backups)
- Email notification on backup completion or failure

**Tech:** Python, subprocess, sqlite3, gzip, schedule

---

## 14. QR Code Generator — Completed

**Folder:** [`qr-code-generator/`](qr-code-generator/)
**Script:** [`qr_generator.py`](qr-code-generator/qr_generator.py)

Generate QR codes from text, URLs, Wi-Fi credentials, or vCard contact information with customizable styling.

**Planned Features:**
- Generate QR codes from arbitrary text or URLs
- Wi-Fi network QR codes
- vCard contact QR codes
- Custom colors, sizes, and logos
- Batch generation from CSV
- Output as PNG, SVG, or PDF

**Tech:** Python, qrcode, Pillow

---

## 15. Text File Diff Tool — Completed

**Folder:** [`text-diff/`](text-diff/)
**Script:** [`text_diff.py`](text-diff/text_diff.py)

Compare two text files side-by-side with highlighted differences. Supports merge mode for resolving conflicts.

**Planned Features:**
- Side-by-side diff view in the terminal
- Inline diff highlighting (added, removed, changed)
- Unified diff output
- Interactive merge mode
- Ignore whitespace/case options
- Directory diff (compare all files in two directories)

**Tech:** Python, difflib, rich

---

## 16. Cron Job Manager — Completed

**Folder:** [`cron-manager/`](cron-manager/)
**Script:** [`cron_manager.py`](cron-manager/cron_manager.py)

Create, list, edit, and manage scheduled tasks with a user-friendly terminal interface instead of raw crontab syntax.

**Planned Features:**
- List all current cron jobs with human-readable descriptions
- Add new jobs with natural language scheduling ("every Monday at 9am")
- Edit and delete existing jobs
- Enable/disable jobs without removing them
- Job execution history and logging
- Export/import cron configurations

**Tech:** Python, python-crontab, questionary

---

## 17. JSON/YAML/TOML Converter — Completed

**Folder:** [`config-converter/`](config-converter/)
**Script:** [`config_converter.py`](config-converter/config_converter.py)

Convert between JSON, YAML, and TOML configuration file formats with validation, formatting, and schema checking.

**Planned Features:**
- Convert between JSON, YAML, and TOML
- Pretty-print and minify output
- Schema validation
- Batch conversion of multiple files
- Diff mode to compare two config files
- Syntax highlighting in terminal output

**Tech:** Python, json, pyyaml, tomllib, toml, rich

---

## 18. Git Repository Analyzer — Completed

**Folder:** [`git-analyzer/`](git-analyzer/)
**Script:** [`git_analyzer.py`](git-analyzer/git_analyzer.py)

Analyze a git repository to generate stats on commits, contributors, code churn, file activity, and more.

**Planned Features:**
- Commit frequency over time (daily, weekly, monthly)
- Top contributors by commits, lines added/removed
- Most changed files (code churn)
- Commit message word cloud
- Branch comparison stats
- Export reports as HTML or Markdown

**Tech:** Python, gitpython, matplotlib, pandas

---

## 19. Environment Variable Manager — Completed

**Folder:** [`env-manager/`](env-manager/)
**Script:** [`env_manager.py`](env-manager/env_manager.py)

Manage `.env` files across multiple projects. Support encryption for sensitive values, validation, and comparison between environments.

**Planned Features:**
- Create, edit, and validate .env files
- Encrypt sensitive values (API keys, passwords)
- Compare .env files across environments (dev, staging, prod)
- Template generation from existing .env
- Auto-detect missing variables from source code
- Merge .env files

**Tech:** Python, cryptography, python-dotenv, questionary

---

## 20. Network Port Scanner — Completed

**Folder:** [`port-scanner/`](port-scanner/)
**Script:** [`port_scanner.py`](port-scanner/port_scanner.py)

Scan local or remote hosts for open ports with service detection and formatted reports.

**Planned Features:**
- Scan single hosts or IP ranges
- Common ports or custom port ranges
- Service and version detection
- Scan speed profiles (fast, normal, thorough)
- Output as terminal table, JSON, or CSV
- Concurrent scanning for speed

**Tech:** Python, socket, concurrent.futures, rich

---

## 21. File Format Converter — Completed

**Folder:** [`file-converter/`](file-converter/)
**Script:** [`file_converter.py`](file-converter/file_converter.py)

Convert between image formats and data formats from the command line. Supports batch conversion of entire directories.

**Features:**
- Image conversion: JPEG, PNG, WEBP, BMP, TIFF, GIF, ICO with quality control
- Data conversion: CSV to JSON, JSON to CSV, JSON to YAML, YAML to JSON, XML to JSON
- Batch mode for converting all images in a directory
- RGBA to RGB handling for JPEG compatibility
- Automatic format detection from file extensions

**Tech:** Python, Pillow, PyYAML

---

## 22. File Compressor — Completed

**Folder:** [`file-compressor/`](file-compressor/)
**Script:** [`file_compressor.py`](file-compressor/file_compressor.py)

Compress and decompress files and directories using multiple compression algorithms. Zero external dependencies — uses only Python standard library.

**Features:**
- Formats: ZIP, GZIP, TAR.GZ/TGZ, BZ2, LZMA/XZ
- Configurable compression level (1-9)
- Archive info viewer with file listing and compression ratio
- Auto-detect format on decompression
- Human-readable size reporting and timing

**Tech:** Python (stdlib only: zipfile, gzip, tarfile, bz2, lzma)

---

## 23. ETL Comparator — Completed

**Folder:** [`etl-comparator/`](etl-comparator/)
**Script:** [`etl_comparator.py`](etl-comparator/etl_comparator.py)

High-performance source vs target data comparison tool for ETL pipeline validation. Designed to handle millions of records (GB-scale CSV/TSV/Parquet files) using DuckDB as the analytics engine instead of Pandas for speed and memory efficiency.

**Features:**
- DuckDB engine: handles billions of rows, streams data without loading everything into RAM
- 9-tab Excel dashboard report with conditional formatting and KPI cards
- Schema comparison: column names, data types, column order, missing columns
- Row count and key matching: matched, source-only, target-only records with samples
- Value-level mismatch detection: per-column mismatch counts with sample values
- Null/missing value analysis across both datasets
- Duplicate key detection with sample groups
- Numeric statistics: min, max, mean, stddev, median, P25, P75, sum
- Value distribution comparison for low-cardinality columns
- Data quality metrics: completeness, uniqueness, empty strings
- Composite key support, custom delimiters, Parquet file support
- Configurable memory limits and thread count for performance tuning

**Tech:** Python, DuckDB, XlsxWriter

---

## Adding a New Project

When starting a new project:

1. Create a folder: `<project-name>/`
2. Add a `requirements.txt` with dependencies
3. Build the main script with interactive menus
4. Update this file's status from `Planned` to `In Progress`, then `Completed`
5. Update the table in `README.md` to match
