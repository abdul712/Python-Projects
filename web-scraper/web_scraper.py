#!/usr/bin/env python3
"""
Professional Web Scraper Toolkit
=================================
A comprehensive, interactive web scraping tool with multiple extraction modes,
rate limiting, retry logic, and rich output formatting.

Features:
- Session-based scraping with persistent cookies
- User-Agent rotation and proxy support
- Multiple extraction modes (CSS, tables, links, images, meta, text)
- Pagination support
- Export to CSV, JSON, Excel
- Rich terminal UI with progress tracking
"""

import json
import os
import re
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urljoin, urlparse

import pandas as pd
import questionary
import requests
from bs4 import BeautifulSoup
from requests.adapters import HTTPAdapter
from requests.exceptions import RequestException
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table
from urllib3.util.retry import Retry

# ============================================================================
# CONSTANTS AND CONFIGURATION
# ============================================================================

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Edge/120.0.0.0",
    "Mozilla/5.0 (X11; Ubuntu; Linux x86_64; rv:121.0) Gecko/20100101 Firefox/121.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_1) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Safari/605.1.15",
]

DEFAULT_TIMEOUT = 30
DEFAULT_DELAY = 1.0  # Seconds between requests (respects website resources)
MAX_RETRIES = 3
BACKOFF_FACTOR = 0.5  # Exponential backoff: 0.5s, 1s, 2s, 4s...
OUTPUT_DIR = "scraped_data"

console = Console()

# ============================================================================
# DATA CLASSES
# ============================================================================

@dataclass
class ScraperConfig:
    """Configuration for the web scraper session."""
    url: str
    mode: str
    delay: float = DEFAULT_DELAY
    timeout: int = DEFAULT_TIMEOUT
    max_retries: int = MAX_RETRIES
    proxy: Optional[str] = None
    user_agent: str = field(default_factory=lambda: USER_AGENTS[0])
    respect_robots: bool = True
    follow_pagination: bool = False
    max_pages: int = 5
    pagination_selector: Optional[str] = None
    pagination_pattern: Optional[str] = None


@dataclass
class ExtractionResult:
    """Container for scraped data and metadata."""
    data: List[Dict[str, Any]]
    url: str
    mode: str
    timestamp: str
    pages_scraped: int = 1
    total_items: int = 0

    def __post_init__(self):
        self.total_items = len(self.data)


# ============================================================================
# WEB SCRAPER CLASS
# ============================================================================

class WebScraper:
    """
    Professional web scraper with session management, retry logic, and
    multiple extraction modes.
    """

    def __init__(self, config: ScraperConfig):
        """
        Initialize scraper with configuration.

        Args:
            config: ScraperConfig object with all settings
        """
        self.config = config
        self.session = self._create_session()
        self.current_ua_index = 0

    def _create_session(self) -> requests.Session:
        """
        Create a requests session with retry logic and custom adapters.
        Uses exponential backoff for failed requests.
        """
        session = requests.Session()

        # Configure retry strategy
        retry_strategy = Retry(
            total=self.config.max_retries,
            backoff_factor=BACKOFF_FACTOR,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["HEAD", "GET", "OPTIONS"]
        )

        adapter = HTTPAdapter(max_retries=retry_strategy)
        session.mount("http://", adapter)
        session.mount("https://", adapter)

        # Set proxy if provided
        if self.config.proxy:
            session.proxies = {
                "http": self.config.proxy,
                "https": self.config.proxy
            }

        return session

    def _rotate_user_agent(self) -> str:
        """Rotate through user agents to avoid detection."""
        self.current_ua_index = (self.current_ua_index + 1) % len(USER_AGENTS)
        return USER_AGENTS[self.current_ua_index]

    def fetch_page(self, url: str) -> Optional[BeautifulSoup]:
        """
        Fetch a page with error handling and parsing.

        Args:
            url: Target URL to fetch

        Returns:
            BeautifulSoup object or None if fetch failed
        """
        headers = {"User-Agent": self._rotate_user_agent()}

        try:
            console.print(f"[cyan]Fetching:[/cyan] {url}")
            response = self.session.get(
                url,
                headers=headers,
                timeout=self.config.timeout
            )
            response.raise_for_status()

            # Parse with lxml parser for better performance
            soup = BeautifulSoup(response.content, "lxml")
            console.print(f"[green]Success:[/green] Status {response.status_code}")

            return soup

        except RequestException as e:
            console.print(f"[red]Error fetching {url}:[/red] {str(e)}")
            return None

    def extract_css_selector(self, soup: BeautifulSoup, fields: Dict[str, str]) -> List[Dict[str, Any]]:
        """
        Extract data using CSS selectors for multiple fields.

        Args:
            soup: BeautifulSoup object of the page
            fields: Dict mapping field names to CSS selectors
                   Format: {"field_name": "selector"} or {"field_name": "selector@attribute"}

        Returns:
            List of dictionaries with extracted data
        """
        results = []

        # Find the maximum number of elements for any selector
        max_elements = 0
        extracted_data = {}

        for field_name, selector_str in fields.items():
            # Check if extracting attribute (e.g., "a@href")
            if "@" in selector_str:
                selector, attr = selector_str.split("@", 1)
            else:
                selector = selector_str
                attr = None

            elements = soup.select(selector)

            if attr:
                extracted_data[field_name] = [elem.get(attr, "") for elem in elements]
            else:
                extracted_data[field_name] = [elem.get_text(strip=True) for elem in elements]

            max_elements = max(max_elements, len(extracted_data[field_name]))

        # Combine into list of dicts, padding shorter lists with None
        for i in range(max_elements):
            row = {}
            for field_name in fields.keys():
                field_data = extracted_data[field_name]
                row[field_name] = field_data[i] if i < len(field_data) else None
            results.append(row)

        return results

    def extract_tables(self, soup: BeautifulSoup, table_index: int = 0) -> List[Dict[str, Any]]:
        """
        Extract HTML tables and convert to structured data.

        Args:
            soup: BeautifulSoup object
            table_index: Which table to extract (0-based)

        Returns:
            List of dictionaries representing table rows
        """
        tables = soup.find_all("table")

        if not tables:
            console.print("[yellow]No tables found on page[/yellow]")
            return []

        if table_index >= len(tables):
            console.print(f"[yellow]Table index {table_index} out of range[/yellow]")
            return []

        # Use pandas to parse the table (handles colspan/rowspan)
        df = pd.read_html(str(tables[table_index]))[0]

        # Clean column names and convert to dict
        df.columns = [str(col).strip() for col in df.columns]
        return df.to_dict("records")

    def extract_links(self, soup: BeautifulSoup, base_url: str,
                     filter_internal: Optional[bool] = None,
                     pattern: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Extract all links from the page with optional filtering.

        Args:
            soup: BeautifulSoup object
            base_url: Base URL for resolving relative links
            filter_internal: True for internal only, False for external only, None for all
            pattern: Regex pattern to match URLs against

        Returns:
            List of dicts with link data (url, text, title)
        """
        links = []
        base_domain = urlparse(base_url).netloc

        for anchor in soup.find_all("a", href=True):
            href = anchor.get("href", "")
            full_url = urljoin(base_url, href)
            link_domain = urlparse(full_url).netloc

            # Apply internal/external filter
            is_internal = link_domain == base_domain
            if filter_internal is not None:
                if filter_internal and not is_internal:
                    continue
                if not filter_internal and is_internal:
                    continue

            # Apply regex pattern filter
            if pattern and not re.search(pattern, full_url):
                continue

            links.append({
                "url": full_url,
                "text": anchor.get_text(strip=True),
                "title": anchor.get("title", ""),
                "is_internal": is_internal
            })

        # Deduplicate by URL
        seen = set()
        unique_links = []
        for link in links:
            if link["url"] not in seen:
                seen.add(link["url"])
                unique_links.append(link)

        return unique_links

    def extract_images(self, soup: BeautifulSoup, base_url: str) -> List[Dict[str, Any]]:
        """
        Extract all images from the page.

        Args:
            soup: BeautifulSoup object
            base_url: Base URL for resolving relative paths

        Returns:
            List of dicts with image data (src, alt, width, height)
        """
        images = []

        for img in soup.find_all("img"):
            src = img.get("src", "")
            if src:
                full_url = urljoin(base_url, src)
                images.append({
                    "src": full_url,
                    "alt": img.get("alt", ""),
                    "width": img.get("width", ""),
                    "height": img.get("height", ""),
                    "title": img.get("title", "")
                })

        return images

    def extract_text(self, soup: BeautifulSoup) -> List[Dict[str, Any]]:
        """
        Extract all visible text content from the page.
        Filters out script, style, and other non-visible elements.

        Args:
            soup: BeautifulSoup object

        Returns:
            List with single dict containing cleaned text
        """
        # Remove script, style, and other non-visible tags
        for element in soup(["script", "style", "meta", "noscript", "header", "footer"]):
            element.decompose()

        # Get text and clean it
        text = soup.get_text(separator="\n")
        lines = [line.strip() for line in text.splitlines()]
        lines = [line for line in lines if line]  # Remove empty lines

        return [{
            "text_content": "\n".join(lines),
            "word_count": len(" ".join(lines).split()),
            "line_count": len(lines)
        }]

    def extract_metadata(self, soup: BeautifulSoup, url: str) -> List[Dict[str, Any]]:
        """
        Extract page metadata including title, meta tags, and Open Graph data.

        Args:
            soup: BeautifulSoup object
            url: Page URL

        Returns:
            List with single dict containing all metadata
        """
        metadata = {"url": url}

        # Title
        title_tag = soup.find("title")
        metadata["title"] = title_tag.get_text(strip=True) if title_tag else ""

        # Meta tags
        for meta in soup.find_all("meta"):
            name = meta.get("name") or meta.get("property") or meta.get("http-equiv")
            content = meta.get("content")
            if name and content:
                metadata[f"meta_{name}"] = content

        # Canonical URL
        canonical = soup.find("link", {"rel": "canonical"})
        if canonical:
            metadata["canonical"] = canonical.get("href", "")

        return [metadata]

    def find_next_page(self, soup: BeautifulSoup, current_url: str) -> Optional[str]:
        """
        Find the next page URL using configured pagination settings.

        Args:
            soup: BeautifulSoup object of current page
            current_url: Current page URL

        Returns:
            URL of next page or None
        """
        # Try CSS selector if provided
        if self.config.pagination_selector:
            next_link = soup.select_one(self.config.pagination_selector)
            if next_link and next_link.get("href"):
                return urljoin(current_url, next_link["href"])

        # Try URL pattern if provided (e.g., "page={page}")
        if self.config.pagination_pattern:
            # Extract current page number and increment
            match = re.search(r"(\d+)", current_url)
            if match:
                current_page = int(match.group(1))
                next_page = current_page + 1
                return re.sub(r"\d+", str(next_page), current_url, count=1)

        # Try common pagination selectors as fallback
        common_selectors = [
            "a[rel='next']",
            "a.next",
            "a.pagination-next",
            "li.next a",
            "a:contains('Next')",
            "a:contains('»')"
        ]

        for selector in common_selectors:
            next_link = soup.select_one(selector)
            if next_link and next_link.get("href"):
                return urljoin(current_url, next_link["href"])

        return None

    def scrape(self, extraction_func, *args, **kwargs) -> ExtractionResult:
        """
        Main scraping method with pagination support.

        Args:
            extraction_func: Function to call for data extraction
            *args, **kwargs: Arguments to pass to extraction_func

        Returns:
            ExtractionResult with all scraped data
        """
        all_data = []
        current_url = self.config.url
        pages_scraped = 0

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console
        ) as progress:
            task = progress.add_task("Scraping pages...", total=None)

            while current_url and pages_scraped < self.config.max_pages:
                # Fetch page
                soup = self.fetch_page(current_url)
                if not soup:
                    break

                # Extract data
                page_data = extraction_func(soup, *args, **kwargs)
                all_data.extend(page_data)
                pages_scraped += 1

                progress.update(task, description=f"Scraped {pages_scraped} page(s), {len(all_data)} items")

                # Check for next page
                if not self.config.follow_pagination or pages_scraped >= self.config.max_pages:
                    break

                next_url = self.find_next_page(soup, current_url)
                if not next_url or next_url == current_url:
                    break

                current_url = next_url
                time.sleep(self.config.delay)  # Rate limiting

        return ExtractionResult(
            data=all_data,
            url=self.config.url,
            mode=self.config.mode,
            timestamp=datetime.now().isoformat(),
            pages_scraped=pages_scraped
        )


# ============================================================================
# OUTPUT HANDLERS
# ============================================================================

def display_preview(data: List[Dict[str, Any]], max_rows: int = 5):
    """Display a preview of scraped data in a rich table."""
    if not data:
        console.print("[yellow]No data to preview[/yellow]")
        return

    table = Table(title="Data Preview", show_lines=True)

    # Add columns
    keys = list(data[0].keys())
    for key in keys:
        table.add_column(key, style="cyan", overflow="fold")

    # Add rows (limited to max_rows)
    for row in data[:max_rows]:
        values = [str(row.get(key, ""))[:100] for key in keys]  # Limit cell width
        table.add_row(*values)

    console.print(table)
    console.print(f"\n[dim]Showing {min(len(data), max_rows)} of {len(data)} rows[/dim]")


def save_results(result: ExtractionResult, output_format: str, filename: Optional[str] = None):
    """
    Save extraction results to file.

    Args:
        result: ExtractionResult object
        output_format: 'csv', 'json', or 'excel'
        filename: Optional custom filename (without extension)
    """
    # Create output directory
    output_path = Path(OUTPUT_DIR)
    output_path.mkdir(exist_ok=True)

    # Generate filename if not provided
    if not filename:
        domain = urlparse(result.url).netloc or "scraped"
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{domain}_{result.mode}_{timestamp}"

    # Save based on format
    if output_format == "csv":
        filepath = output_path / f"{filename}.csv"
        df = pd.DataFrame(result.data)
        df.to_csv(filepath, index=False)

    elif output_format == "json":
        filepath = output_path / f"{filename}.json"
        output_data = {
            "metadata": {
                "url": result.url,
                "mode": result.mode,
                "timestamp": result.timestamp,
                "pages_scraped": result.pages_scraped,
                "total_items": result.total_items
            },
            "data": result.data
        }
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(output_data, f, indent=2, ensure_ascii=False)

    elif output_format == "excel":
        filepath = output_path / f"{filename}.xlsx"
        df = pd.DataFrame(result.data)
        df.to_excel(filepath, index=False, engine="openpyxl")

    # Display success message
    file_size = filepath.stat().st_size
    console.print(f"\n[green]✓ Saved to:[/green] {filepath}")
    console.print(f"[dim]File size: {file_size:,} bytes[/dim]")


# ============================================================================
# INTERACTIVE UI
# ============================================================================

def get_url_input() -> str:
    """Prompt user for target URL with validation."""
    while True:
        url = questionary.text(
            "Enter target URL:",
            validate=lambda x: len(x) > 0 and (x.startswith("http://") or x.startswith("https://"))
        ).ask()

        if url:
            return url


def select_scraping_mode() -> str:
    """Prompt user to select scraping mode."""
    modes = [
        "CSS Selector Mode - Define custom selectors for fields",
        "Table Extractor - Auto-detect and extract HTML tables",
        "Link Extractor - Extract all links with filtering",
        "Image Extractor - Find and list all images",
        "Text Extractor - Extract all visible text content",
        "Meta Data Extractor - Extract meta tags and page metadata",
    ]

    choice = questionary.select(
        "Select scraping mode:",
        choices=modes
    ).ask()

    # Return mode key
    mode_map = {
        modes[0]: "css_selector",
        modes[1]: "table",
        modes[2]: "links",
        modes[3]: "images",
        modes[4]: "text",
        modes[5]: "metadata"
    }

    return mode_map[choice]


def configure_css_mode() -> Dict[str, str]:
    """Configure CSS selector mode by defining fields."""
    console.print("\n[cyan]CSS Selector Mode Configuration[/cyan]")
    console.print("Define fields to extract. Format: selector or selector@attribute")
    console.print("Example: 'h1.title' or 'a.product-link@href'\n")

    fields = {}
    while True:
        field_name = questionary.text("Field name (or 'done' to finish):").ask()

        if field_name.lower() == "done":
            break

        if not field_name:
            continue

        selector = questionary.text(f"CSS selector for '{field_name}':").ask()
        if selector:
            fields[field_name] = selector

    return fields


def configure_table_mode(soup: BeautifulSoup) -> int:
    """Let user select which table to extract."""
    tables = soup.find_all("table")

    if not tables:
        console.print("[yellow]No tables found on this page[/yellow]")
        return 0

    console.print(f"\n[cyan]Found {len(tables)} table(s) on page[/cyan]")

    choices = [f"Table {i+1}" for i in range(len(tables))]
    selected = questionary.select(
        "Select table to extract:",
        choices=choices
    ).ask()

    return int(selected.split()[1]) - 1


def configure_link_mode() -> Tuple[Optional[bool], Optional[str]]:
    """Configure link extraction filters."""
    filter_choice = questionary.select(
        "Link filter:",
        choices=["All links", "Internal only", "External only"]
    ).ask()

    filter_internal = None
    if filter_choice == "Internal only":
        filter_internal = True
    elif filter_choice == "External only":
        filter_internal = False

    use_pattern = questionary.confirm("Filter by URL pattern (regex)?").ask()
    pattern = None
    if use_pattern:
        pattern = questionary.text("Enter regex pattern:").ask()

    return filter_internal, pattern


def configure_pagination() -> Tuple[bool, Optional[str], Optional[str], int]:
    """Configure pagination settings."""
    follow = questionary.confirm("Follow pagination?", default=False).ask()

    if not follow:
        return False, None, None, 1

    max_pages = questionary.text(
        "Maximum pages to scrape:",
        default="5",
        validate=lambda x: x.isdigit() and int(x) > 0
    ).ask()

    method = questionary.select(
        "Pagination method:",
        choices=["Auto-detect", "CSS selector", "URL pattern"]
    ).ask()

    selector = None
    pattern = None

    if method == "CSS selector":
        selector = questionary.text("Next page CSS selector (e.g., 'a.next'):").ask()
    elif method == "URL pattern":
        console.print("Example: if URLs are like /page/1, /page/2, enter '/page/'")
        pattern = questionary.text("URL pattern:").ask()

    return True, selector, pattern, int(max_pages)


def select_output_format() -> str:
    """Prompt user to select output format."""
    return questionary.select(
        "Select output format:",
        choices=["CSV", "JSON", "Excel", "Print to terminal only"]
    ).ask().lower().split()[0]


# ============================================================================
# MAIN APPLICATION
# ============================================================================

def main():
    """Main application entry point."""
    console.print("[bold cyan]Web Scraper Toolkit[/bold cyan]")
    console.print("[dim]Professional web scraping with multiple extraction modes[/dim]\n")

    # Warning about robots.txt
    console.print("[yellow]⚠ Warning: Always respect robots.txt and website terms of service[/yellow]\n")

    # Step 1: Get URL
    url = get_url_input()

    # Step 2: Select mode
    mode = select_scraping_mode()

    # Step 3: Configure scraper
    config = ScraperConfig(url=url, mode=mode)

    # Advanced options
    if questionary.confirm("Configure advanced options?", default=False).ask():
        config.delay = float(questionary.text(
            "Delay between requests (seconds):",
            default=str(DEFAULT_DELAY)
        ).ask())

        if questionary.confirm("Use proxy?", default=False).ask():
            config.proxy = questionary.text("Proxy URL (http://host:port):").ask()

    # Initialize scraper
    scraper = WebScraper(config)

    # Fetch initial page for configuration
    soup = scraper.fetch_page(url)
    if not soup:
        console.print("[red]Failed to fetch page. Exiting.[/red]")
        return

    # Mode-specific configuration
    extraction_func = None
    func_args = []
    func_kwargs = {}

    if mode == "css_selector":
        fields = configure_css_mode()
        if not fields:
            console.print("[red]No fields defined. Exiting.[/red]")
            return
        extraction_func = scraper.extract_css_selector
        func_args = [fields]

    elif mode == "table":
        table_index = configure_table_mode(soup)
        extraction_func = scraper.extract_tables
        func_args = [table_index]

    elif mode == "links":
        filter_internal, pattern = configure_link_mode()
        extraction_func = scraper.extract_links
        func_args = [url]
        func_kwargs = {"filter_internal": filter_internal, "pattern": pattern}

    elif mode == "images":
        extraction_func = scraper.extract_images
        func_args = [url]

    elif mode == "text":
        extraction_func = scraper.extract_text

    elif mode == "metadata":
        extraction_func = scraper.extract_metadata
        func_args = [url]

    # Configure pagination
    follow_pagination, selector, pattern, max_pages = configure_pagination()
    config.follow_pagination = follow_pagination
    config.pagination_selector = selector
    config.pagination_pattern = pattern
    config.max_pages = max_pages

    # Scrape data
    console.print("\n[cyan]Starting scrape...[/cyan]\n")
    start_time = time.time()

    result = scraper.scrape(extraction_func, *func_args, **func_kwargs)

    elapsed = time.time() - start_time

    # Display results
    console.print(f"\n[green]✓ Scraping complete![/green]")
    console.print(f"[dim]Time taken: {elapsed:.2f}s[/dim]")
    console.print(f"[dim]Pages scraped: {result.pages_scraped}[/dim]")
    console.print(f"[dim]Items extracted: {result.total_items}[/dim]\n")

    if result.data:
        display_preview(result.data)

        # Output
        output_format = select_output_format()

        if output_format != "print":
            save_results(result, output_format)

        console.print("\n[green]Done![/green]")
    else:
        console.print("[yellow]No data extracted[/yellow]")


if __name__ == "__main__":
    main()
