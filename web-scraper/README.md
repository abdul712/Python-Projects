# Web Scraper Toolkit

A comprehensive, interactive web scraping tool with multiple extraction modes, rate limiting, retry logic, and rich output formatting.

## Features

- **Multiple Extraction Modes:** CSS selectors, table extraction, link harvesting, image scraping, metadata, full text
- **Session Management:** Persistent cookies and session-based scraping
- **User-Agent Rotation:** Built-in user-agent rotation and proxy support
- **Pagination Support:** Automatically follow paginated content
- **Rate Limiting:** Configurable delays for polite crawling
- **Export Formats:** CSV, JSON, and Excel output
- **Rich Terminal UI:** Progress tracking and formatted results

## Installation

```bash
cd web-scraper
pip install -r requirements.txt
```

## Dependencies

- `requests` — HTTP client
- `beautifulsoup4` — HTML parsing
- `lxml` — Fast XML/HTML parser
- `pandas` — Data export
- `questionary` — Interactive menus
- `rich` — Terminal formatting
- `openpyxl` — Excel export

## Usage

```bash
python3 web_scraper.py
```

Follow the interactive menu to:
1. Enter the target URL
2. Choose extraction mode (CSS selector, tables, links, etc.)
3. Configure pagination and rate limiting
4. Export results to your chosen format
