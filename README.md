# Python Projects

A collection of practical, interactive Python scripts for everyday tasks — data generation, file management, automation, and more. Each script lives in its own folder with dedicated instructions and dependencies.

## Quick Start

```bash
# Clone the repository
git clone https://github.com/abdul712/Python-Projects.git
cd Python-Projects

# Pick a project and install its dependencies
cd data-generator
pip install -r requirements.txt

# Run the script
python3 data_generator.py
```

## Prerequisites

- **Python 3.10+** — [Download here](https://www.python.org/downloads/)
- **pip** — comes bundled with Python 3.4+
- **Git** — [Download here](https://git-scm.com/downloads)

## Projects

| # | Project | Description | Status |
|---|---------|-------------|--------|
| 1 | [Fake Data Generator](data-generator/) | Generate realistic fake data files (CSV, Excel, JSON, XML) with interactive menus | Completed |
| 2 | Password Manager | Secure local password manager with encryption and clipboard support | Planned |
| 3 | File Organizer | Automatically sort and organize files in a directory by type, date, or size | Planned |
| 4 | Web Scraper Toolkit | Configurable web scraper for extracting data from websites into structured formats | Planned |
| 5 | API Request Tester | Interactive tool to test REST APIs with saved request history and response formatting | Planned |
| 6 | PDF Toolkit | Merge, split, compress, and watermark PDF files from the command line | Planned |
| 7 | Image Batch Processor | Resize, convert, compress, and watermark images in bulk | Planned |
| 8 | Markdown to HTML Converter | Convert Markdown files to styled HTML with theme support | Planned |
| 9 | System Monitor Dashboard | Real-time terminal dashboard showing CPU, memory, disk, and network usage | Planned |
| 10 | Expense Tracker | Track personal expenses with categories, budgets, and CSV/chart reports | Planned |
| 11 | Email Sender | Send bulk or templated emails via SMTP with attachments and scheduling | Planned |
| 12 | Log File Analyzer | Parse and analyze log files to find patterns, errors, and generate summaries | Planned |
| 13 | Database Backup Tool | Automated backup and restore for SQLite, PostgreSQL, and MySQL databases | Planned |
| 14 | QR Code Generator | Generate QR codes from text, URLs, or contact cards with customizable styling | Planned |
| 15 | Text File Diff Tool | Compare two files side-by-side with highlighted differences and merge support | Planned |
| 16 | Cron Job Manager | Create, list, and manage scheduled tasks with a friendly terminal interface | Planned |
| 17 | JSON/YAML/TOML Converter | Convert between configuration file formats with validation and formatting | Planned |
| 18 | Git Repository Analyzer | Analyze git repos for commit stats, contributor activity, and code churn | Planned |
| 19 | Environment Variable Manager | Manage .env files across projects with encryption for sensitive values | Planned |
| 20 | Network Port Scanner | Scan local or remote hosts for open ports with service detection | Planned |

> **Status Legend:** `Completed` — ready to use | `In Progress` — actively being built | `Planned` — on the roadmap

## Repository Structure

```
Python-Projects/
├── README.md                  # This file
├── PROJECTS.md                # Detailed project ideas and descriptions
├── .gitignore                 # Git ignore rules
├── data-generator/            # Project 1: Fake Data Generator
│   ├── data_generator.py      # Main script
│   ├── requirements.txt       # Dependencies
│   └── generated_data/        # Output folder (auto-created, git-ignored)
├── docs/
│   └── plans/                 # Design docs and implementation plans
└── <future-projects>/         # More projects added over time
```

## How to Use a Project

Each project follows the same pattern:

1. **Navigate** into the project folder
2. **Install** dependencies with `pip install -r requirements.txt`
3. **Run** the main script with `python3 <script_name>.py`
4. **Follow** the interactive prompts

### Example: Fake Data Generator

```bash
cd data-generator
pip install -r requirements.txt
python3 data_generator.py
```

You'll see an interactive menu:
```
==================================================
  FAKE DATA GENERATOR
  Generate realistic test data with ease
==================================================

? Select a data category:
  Personal Info
  Address
  Financial
  Internet/IT
  Commerce
  Company/Business
  Date/Time
  Text/Lorem
  Mixed (All Categories)
```

Select options using arrow keys, configure rows/columns, pick a file format, and the script generates your data file.

## Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/new-script`)
3. Follow the existing folder structure — one folder per project with its own `requirements.txt`
4. Submit a pull request

## License

This project is open source and available under the [MIT License](LICENSE).
