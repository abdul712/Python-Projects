# Python Projects

A collection of 23 practical Python scripts for everyday tasks — data generation, file management, security, networking, automation, ETL validation, and more. Every script features comprehensive error handling and detailed inline documentation.

**25,800+ lines of Python** | **23 production-ready tools** | **CLI-first with rich terminal output**

## Quick Start

```bash
# Clone the repository
git clone https://github.com/abdul712/Python-Projects.git
cd Python-Projects

# Pick any project and install its dependencies
cd password-manager
pip install -r requirements.txt

# Run the script
python3 password_manager.py
```

## Prerequisites

- **Python 3.10+** — [Download here](https://www.python.org/downloads/)
- **pip** — comes bundled with Python 3.4+
- **Git** — [Download here](https://git-scm.com/downloads)

## Projects

| # | Project | Description | Lines | Status |
|---|---------|-------------|-------|--------|
| 1 | [Fake Data Generator](data-generator/) | Generate realistic fake data files (CSV, Excel, JSON, XML) using Faker | 298 | Completed |
| 2 | [Password Manager](password-manager/) | AES-256 encrypted vault with password generation, strength checking, and breach detection | 1,737 | Completed |
| 3 | [File Organizer](file-organizer/) | Sort files by type/date/size with duplicate detection, undo support, and watch mode | 1,048 | Completed |
| 4 | [Web Scraper Toolkit](web-scraper/) | Extract data from websites with CSS selectors, table extraction, and pagination | 824 | Completed |
| 5 | [API Request Tester](api-tester/) | Test REST APIs with saved profiles, environment variables, and request chaining | 1,109 | Completed |
| 6 | [PDF Toolkit](pdf-toolkit/) | Merge, split, compress, watermark, encrypt, and extract from PDF files | 1,054 | Completed |
| 7 | [Image Batch Processor](image-processor/) | Resize, convert, compress, watermark, and apply filters to images in bulk | 1,223 | Completed |
| 8 | [Markdown to HTML Converter](markdown-converter/) | Convert Markdown to styled HTML with 5 themes, syntax highlighting, and live preview | 919 | Completed |
| 9 | [System Monitor Dashboard](system-monitor/) | Real-time terminal dashboard for CPU, memory, disk, network, and processes | 1,086 | Completed |
| 10 | [Expense Tracker](expense-tracker/) | Track expenses with SQLite, budgets, categories, charts, and CSV/Excel export | 1,514 | Completed |
| 11 | [Email Sender](email-sender/) | Send bulk/templated emails via SMTP with contacts, attachments, and scheduling | 1,416 | Completed |
| 12 | [Log File Analyzer](log-analyzer/) | Parse Apache/Nginx/syslog/JSON logs with filtering, analysis, and real-time tail | 1,463 | Completed |
| 13 | [Database Backup Tool](db-backup/) | Backup and restore SQLite, PostgreSQL, and MySQL with scheduling and rotation | 1,285 | Completed |
| 14 | [QR Code Generator](qr-code-generator/) | Generate QR codes for URLs, Wi-Fi, vCards, events with custom styling and batch mode | 1,207 | Completed |
| 15 | [Text File Diff Tool](text-diff/) | Compare files side-by-side with word-level diffs, merge mode, and directory comparison | 1,172 | Completed |
| 16 | [Cron Job Manager](cron-manager/) | Manage cron jobs with natural language scheduling and expression explainer | 1,443 | Completed |
| 17 | [JSON/YAML/TOML Converter](config-converter/) | Convert, validate, diff, merge, and query configuration files | 1,078 | Completed |
| 18 | [Git Repository Analyzer](git-analyzer/) | Analyze commits, contributors, code churn, and generate charts and reports | 1,527 | Completed |
| 19 | [Environment Variable Manager](env-manager/) | Manage .env files with encryption, comparison, template generation, and code scanning | 1,307 | Completed |
| 20 | [Network Port Scanner](port-scanner/) | Scan hosts for open ports with service detection, banner grabbing, and network sweeps | 1,213 | Completed |
| 21 | [File Format Converter](file-converter/) | Convert between image formats (JPEG, PNG, WEBP, etc.) and data formats (CSV, JSON, YAML, XML) | 236 | Completed |
| 22 | [File Compressor](file-compressor/) | Compress and decompress files using ZIP, GZIP, TAR.GZ, BZ2, and XZ/LZMA | 263 | Completed |
| 23 | [ETL Comparator](etl-comparator/) | High-performance source vs target data comparison for millions of records with Excel dashboard reports | 1,452 | Completed |

> **Status Legend:** `Completed` — ready to use | `In Progress` — actively being built | `Planned` — on the roadmap

## Repository Structure

```
Python-Projects/
├── README.md                    # This file
├── PROJECTS.md                  # Detailed descriptions of all 20 projects
├── .gitignore                   # Git ignore rules
├── api-tester/                  # REST API testing tool
├── config-converter/            # JSON/YAML/TOML converter
├── cron-manager/                # Cron job management
├── data-generator/              # Fake data generator
├── db-backup/                   # Database backup/restore
├── email-sender/                # Bulk email sender
├── env-manager/                 # .env file manager
├── expense-tracker/             # Personal expense tracker
├── file-organizer/              # File organization tool
├── git-analyzer/                # Git repository analyzer
├── image-processor/             # Image batch processing
├── log-analyzer/                # Log file analysis
├── markdown-converter/          # Markdown to HTML converter
├── password-manager/            # Encrypted password vault
├── pdf-toolkit/                 # PDF manipulation tools
├── port-scanner/                # Network port scanner
├── qr-code-generator/           # QR code generator
├── system-monitor/              # System resource monitor
├── text-diff/                   # File comparison and merge
├── web-scraper/                 # Web data extraction
├── file-converter/              # Image and data format converter
├── file-compressor/             # File compression/decompression
├── etl-comparator/              # ETL source vs target comparator
└── docs/plans/                  # Design docs and plans
```

## How to Use Any Project

Every project follows the same simple pattern:

```bash
# 1. Navigate to the project
cd <project-folder>

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run it
python3 <script_name>.py

# 4. Follow the interactive menus
```

All scripts use **arrow-key menus** (via [questionary](https://github.com/tmbo/questionary)) and **rich terminal output** (via [rich](https://github.com/Textualize/rich)) for a polished experience.

## Feature Highlights

### Security & Privacy
- **Password Manager** — AES-256-GCM encryption, PBKDF2 key derivation, auto-clipboard clear
- **Env Manager** — Encrypt sensitive values, auto-detect secrets in code
- **Port Scanner** — Authorization-first approach with ethical scanning disclaimer

### Data & Files
- **Data Generator** — 8 Faker categories, 4 output formats, up to 1M rows
- **File Organizer** — 50+ file type mappings, duplicate detection via SHA-256, undo support
- **PDF Toolkit** — 12 operations including merge, split, watermark, encrypt
- **Config Converter** — Bidirectional JSON/YAML/TOML with schema validation and deep diff
- **File Converter** — JPEG/PNG/WEBP/BMP/TIFF image conversion + CSV/JSON/YAML/XML data conversion
- **File Compressor** — ZIP, GZIP, TAR.GZ, BZ2, XZ compression with archive info viewer
- **ETL Comparator** — DuckDB-powered comparison of GB-scale files with 9-tab Excel dashboard reports

### Productivity
- **Expense Tracker** — SQLite storage, budgets, matplotlib charts, recurring expenses
- **Cron Manager** — Natural language like "every Monday at 9am" converted to cron expressions
- **Email Sender** — Jinja2 templates, CSV contacts, bulk send with rate limiting
- **API Tester** — Environment variables, request chaining, cURL export

### Development
- **Git Analyzer** — Commit frequency, contributor stats, code churn, commit message analysis
- **Log Analyzer** — Auto-detect Apache/Nginx/syslog/JSON, real-time tail, anomaly detection
- **System Monitor** — Live dashboard with per-core CPU, memory, disk, network, processes
- **Web Scraper** — CSS selectors, table extraction, pagination, multiple output formats

## Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/new-script`)
3. Follow the existing folder structure — one folder per project with its own `requirements.txt`
4. Add comprehensive comments and docstrings
5. Submit a pull request

## License

This project is open source and available under the [MIT License](LICENSE).
