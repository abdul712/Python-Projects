#!/usr/bin/env python3
"""
Advanced Log File Analyzer
A comprehensive CLI tool for parsing, analyzing, and monitoring log files.

Supports multiple log formats:
- Apache/Nginx access logs
- Syslog
- JSON logs
- Python logging format
- Custom regex patterns

Features:
- Interactive menu-driven interface
- Real-time log tailing
- Statistical analysis and trending
- Anomaly detection
- Report generation
- Log comparison
"""

import re
import json
import sys
import time
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple, Any, Pattern
from collections import Counter, defaultdict
import os

import questionary
from questionary import Style
import pandas as pd
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn
from rich.live import Live
from rich.layout import Layout
from rich import box
from rich.text import Text

# ============================================================================
# CONSTANTS AND CONFIGURATION
# ============================================================================

# Custom questionary style
CUSTOM_STYLE = Style([
    ('qmark', 'fg:#673ab7 bold'),
    ('question', 'bold'),
    ('answer', 'fg:#2196f3 bold'),
    ('pointer', 'fg:#673ab7 bold'),
    ('highlighted', 'fg:#673ab7 bold'),
    ('selected', 'fg:#4caf50'),
    ('separator', 'fg:#cc5454'),
    ('instruction', 'fg:#858585'),
])

# Severity color mapping for different log levels
SEVERITY_COLORS = {
    'DEBUG': 'dim white',
    'INFO': 'blue',
    'WARNING': 'yellow',
    'WARN': 'yellow',
    'ERROR': 'red',
    'CRITICAL': 'bold red on white',
    'FATAL': 'bold red on white',
    # HTTP status codes
    '2xx': 'green',
    '3xx': 'cyan',
    '4xx': 'yellow',
    '5xx': 'red',
}

# Compiled regex patterns for different log formats
LOG_FORMATS: Dict[str, Dict[str, Any]] = {
    'apache_combined': {
        'name': 'Apache Combined Log Format',
        'pattern': re.compile(
            r'(?P<ip>[\d\.]+) '
            r'(?P<ident>\S+) '
            r'(?P<user>\S+) '
            r'\[(?P<timestamp>[^\]]+)\] '
            r'"(?P<method>\S+) (?P<path>\S+) (?P<protocol>[^"]+)" '
            r'(?P<status>\d{3}) '
            r'(?P<size>\S+) '
            r'"(?P<referer>[^"]*)" '
            r'"(?P<user_agent>[^"]*)"'
        ),
        'timestamp_format': '%d/%b/%Y:%H:%M:%S %z'
    },
    'nginx': {
        'name': 'Nginx Access Log',
        'pattern': re.compile(
            r'(?P<ip>[\d\.]+) - '
            r'(?P<user>\S+) '
            r'\[(?P<timestamp>[^\]]+)\] '
            r'"(?P<method>\S+) (?P<path>\S+) (?P<protocol>[^"]+)" '
            r'(?P<status>\d{3}) '
            r'(?P<size>\d+) '
            r'"(?P<referer>[^"]*)" '
            r'"(?P<user_agent>[^"]*)" '
            r'"(?P<forwarded>[^"]*)"'
        ),
        'timestamp_format': '%d/%b/%Y:%H:%M:%S %z'
    },
    'syslog': {
        'name': 'Syslog Format',
        'pattern': re.compile(
            r'(?P<timestamp>\w{3}\s+\d{1,2}\s+\d{2}:\d{2}:\d{2}) '
            r'(?P<hostname>\S+) '
            r'(?P<process>\S+?)(\[(?P<pid>\d+)\])?: '
            r'(?P<message>.+)'
        ),
        'timestamp_format': '%b %d %H:%M:%S'
    },
    'python_logging': {
        'name': 'Python Logging Format',
        'pattern': re.compile(
            r'(?P<timestamp>\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2},\d{3}) - '
            r'(?P<name>\S+) - '
            r'(?P<level>\w+) - '
            r'(?P<message>.+)'
        ),
        'timestamp_format': '%Y-%m-%d %H:%M:%S,%f'
    },
    'json': {
        'name': 'JSON Lines Format',
        'pattern': None,  # Special handling for JSON
        'timestamp_format': None
    }
}

# File encoding attempts order
ENCODINGS = ['utf-8', 'latin-1', 'ascii', 'cp1252']

# Chunk size for reading large files (lines per chunk)
CHUNK_SIZE = 10000

# Maximum lines to keep in memory for real-time tail
MAX_TAIL_LINES = 1000

# Console instance for rich output
console = Console()

# ============================================================================
# DATA STRUCTURES
# ============================================================================

class LogAnalyzer:
    """Main log analyzer class that handles parsing, analysis, and reporting."""

    def __init__(self):
        """Initialize the log analyzer with empty data structures."""
        self.df: Optional[pd.DataFrame] = None
        self.log_file: Optional[Path] = None
        self.log_format: Optional[str] = None
        self.total_lines: int = 0
        self.parsed_lines: int = 0
        self.failed_lines: int = 0
        self.custom_pattern: Optional[Pattern] = None

    def detect_format(self, file_path: Path, sample_lines: int = 100) -> Optional[str]:
        """
        Auto-detect log format by testing sample lines against known patterns.

        Args:
            file_path: Path to the log file
            sample_lines: Number of lines to sample for detection

        Returns:
            Detected format name or None if no format matches
        """
        try:
            # Try different encodings
            for encoding in ENCODINGS:
                try:
                    with open(file_path, 'r', encoding=encoding) as f:
                        lines = [f.readline() for _ in range(sample_lines) if f.readable()]
                    break
                except (UnicodeDecodeError, UnicodeError):
                    continue
            else:
                console.print("[red]Error: Could not decode file with any known encoding[/red]")
                return None

            # Test each format
            format_scores = {}

            for format_name, format_info in LOG_FORMATS.items():
                if format_name == 'json':
                    # Test JSON format
                    json_matches = 0
                    for line in lines:
                        try:
                            json.loads(line.strip())
                            json_matches += 1
                        except json.JSONDecodeError:
                            pass
                    format_scores['json'] = json_matches
                else:
                    # Test regex patterns
                    pattern = format_info['pattern']
                    matches = sum(1 for line in lines if pattern.match(line))
                    format_scores[format_name] = matches

            # Find best match (must match at least 70% of sample)
            best_format = max(format_scores.items(), key=lambda x: x[1])
            if best_format[1] >= len(lines) * 0.7:
                return best_format[0]

            return None

        except Exception as e:
            console.print(f"[red]Error detecting format: {e}[/red]")
            return None

    def parse_json_line(self, line: str) -> Optional[Dict[str, Any]]:
        """
        Parse a JSON log line into a dictionary.

        Args:
            line: JSON formatted log line

        Returns:
            Parsed dictionary or None if parsing fails
        """
        try:
            data = json.loads(line.strip())
            # Normalize common timestamp fields
            if 'timestamp' not in data:
                for ts_field in ['time', 'datetime', '@timestamp', 'date']:
                    if ts_field in data:
                        data['timestamp'] = data[ts_field]
                        break
            # Normalize level fields
            if 'level' not in data:
                for level_field in ['severity', 'loglevel', 'log_level']:
                    if level_field in data:
                        data['level'] = data[level_field]
                        break
            return data
        except json.JSONDecodeError:
            return None

    def parse_timestamp(self, timestamp_str: str, format_str: str) -> Optional[datetime]:
        """
        Parse timestamp string into datetime object.

        Args:
            timestamp_str: String representation of timestamp
            format_str: Format string for parsing

        Returns:
            Parsed datetime or None if parsing fails
        """
        try:
            # Handle Python logging milliseconds
            if ',%f' in format_str:
                format_str = format_str.replace(',%f', '')
                timestamp_str = timestamp_str.rsplit(',', 1)[0]
            return datetime.strptime(timestamp_str, format_str)
        except (ValueError, AttributeError):
            # Try ISO format as fallback
            try:
                return datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
            except (ValueError, AttributeError):
                return None

    def load_log_file(self, file_path: Path, format_name: str,
                     custom_pattern: Optional[str] = None) -> bool:
        """
        Load and parse a log file into a pandas DataFrame.

        Args:
            file_path: Path to the log file
            format_name: Name of the log format to use
            custom_pattern: Optional custom regex pattern string

        Returns:
            True if successful, False otherwise
        """
        self.log_file = file_path
        self.log_format = format_name

        # Handle custom pattern
        if format_name == 'custom' and custom_pattern:
            try:
                self.custom_pattern = re.compile(custom_pattern)
            except re.error as e:
                console.print(f"[red]Invalid regex pattern: {e}[/red]")
                return False

        # Determine encoding
        encoding = None
        for enc in ENCODINGS:
            try:
                with open(file_path, 'r', encoding=enc) as f:
                    f.read(1024)
                encoding = enc
                break
            except (UnicodeDecodeError, UnicodeError):
                continue

        if not encoding:
            console.print("[red]Error: Could not determine file encoding[/red]")
            return False

        # Parse file with progress bar
        parsed_data = []
        self.total_lines = 0
        self.parsed_lines = 0
        self.failed_lines = 0

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
            console=console
        ) as progress:
            # Count total lines first
            with open(file_path, 'r', encoding=encoding) as f:
                self.total_lines = sum(1 for _ in f)

            task = progress.add_task(
                f"[cyan]Parsing {file_path.name}...",
                total=self.total_lines
            )

            with open(file_path, 'r', encoding=encoding) as f:
                for line_num, line in enumerate(f, 1):
                    line = line.strip()
                    if not line:
                        progress.update(task, advance=1)
                        continue

                    try:
                        if format_name == 'json':
                            parsed = self.parse_json_line(line)
                            if parsed:
                                parsed['_raw'] = line
                                parsed_data.append(parsed)
                                self.parsed_lines += 1
                            else:
                                self.failed_lines += 1
                        elif format_name == 'custom' and self.custom_pattern:
                            match = self.custom_pattern.match(line)
                            if match:
                                data = match.groupdict()
                                data['_raw'] = line
                                parsed_data.append(data)
                                self.parsed_lines += 1
                            else:
                                self.failed_lines += 1
                        else:
                            format_info = LOG_FORMATS[format_name]
                            match = format_info['pattern'].match(line)
                            if match:
                                data = match.groupdict()
                                data['_raw'] = line
                                # Parse timestamp
                                if 'timestamp' in data and format_info['timestamp_format']:
                                    dt = self.parse_timestamp(
                                        data['timestamp'],
                                        format_info['timestamp_format']
                                    )
                                    if dt:
                                        data['datetime'] = dt
                                parsed_data.append(data)
                                self.parsed_lines += 1
                            else:
                                self.failed_lines += 1
                    except Exception as e:
                        self.failed_lines += 1
                        if self.failed_lines < 10:  # Only log first few errors
                            console.print(f"[dim]Line {line_num} parse error: {e}[/dim]")

                    progress.update(task, advance=1)

                    # Memory safety: process in chunks
                    if len(parsed_data) >= CHUNK_SIZE:
                        if self.df is None:
                            self.df = pd.DataFrame(parsed_data)
                        else:
                            self.df = pd.concat([self.df, pd.DataFrame(parsed_data)],
                                              ignore_index=True)
                        parsed_data = []

        # Add remaining data
        if parsed_data:
            if self.df is None:
                self.df = pd.DataFrame(parsed_data)
            else:
                self.df = pd.concat([self.df, pd.DataFrame(parsed_data)],
                                  ignore_index=True)

        # Post-processing
        if self.df is not None and not self.df.empty:
            # Convert datetime column if it exists
            if 'datetime' in self.df.columns:
                self.df['datetime'] = pd.to_datetime(self.df['datetime'], errors='coerce')
                self.df = self.df.sort_values('datetime').reset_index(drop=True)

            # Add severity categorization for HTTP status codes
            if 'status' in self.df.columns:
                self.df['status'] = pd.to_numeric(self.df['status'], errors='coerce')
                self.df['status_category'] = self.df['status'].apply(
                    lambda x: f"{int(x//100)}xx" if pd.notna(x) else 'unknown'
                )

            return True
        else:
            console.print("[red]No data could be parsed from the file[/red]")
            return False

    def show_stats(self):
        """Display statistics about the loaded log file."""
        if self.df is None or self.df.empty:
            console.print("[yellow]No data loaded[/yellow]")
            return

        table = Table(title="Log File Statistics", box=box.ROUNDED)
        table.add_column("Metric", style="cyan")
        table.add_column("Value", style="green")

        table.add_row("Total Lines", str(self.total_lines))
        table.add_row("Parsed Successfully", str(self.parsed_lines))
        table.add_row("Failed to Parse", str(self.failed_lines))
        table.add_row("Parse Rate", f"{(self.parsed_lines/self.total_lines*100):.1f}%")

        if 'datetime' in self.df.columns:
            valid_dates = self.df['datetime'].dropna()
            if not valid_dates.empty:
                table.add_row("Date Range",
                            f"{valid_dates.min()} to {valid_dates.max()}")
                duration = valid_dates.max() - valid_dates.min()
                table.add_row("Duration", str(duration))

        if 'status' in self.df.columns:
            error_count = len(self.df[self.df['status'] >= 400])
            table.add_row("HTTP Errors (4xx/5xx)", str(error_count))

        if 'level' in self.df.columns:
            error_count = len(self.df[self.df['level'].isin(['ERROR', 'CRITICAL', 'FATAL'])])
            table.add_row("Log Errors", str(error_count))

        if 'ip' in self.df.columns:
            unique_ips = self.df['ip'].nunique()
            table.add_row("Unique IP Addresses", str(unique_ips))

        console.print(table)

    def filter_logs(self) -> Optional[pd.DataFrame]:
        """
        Interactive filter builder for log data.

        Returns:
            Filtered DataFrame or None if cancelled
        """
        if self.df is None or self.df.empty:
            console.print("[yellow]No data loaded[/yellow]")
            return None

        filtered_df = self.df.copy()

        while True:
            choices = [
                'Date Range Filter',
                'Severity/Status Filter',
                'Keyword Search',
                'Regex Pattern Filter',
                'IP Address Filter',
                'HTTP Status Code Range',
                'Apply Filters & View',
                'Clear All Filters',
                'Back to Main Menu'
            ]

            choice = questionary.select(
                f"Current filters applied: {len(self.df) - len(filtered_df)} rows filtered out",
                choices=choices,
                style=CUSTOM_STYLE
            ).ask()

            if choice == 'Back to Main Menu':
                return filtered_df
            elif choice == 'Clear All Filters':
                filtered_df = self.df.copy()
                console.print("[green]All filters cleared[/green]")
            elif choice == 'Apply Filters & View':
                console.print(f"\n[cyan]Showing {len(filtered_df)} of {len(self.df)} log entries[/cyan]\n")
                self.display_logs(filtered_df.head(50))
                if len(filtered_df) > 50:
                    console.print(f"[dim]Showing first 50 entries. {len(filtered_df)-50} more available.[/dim]")
            elif choice == 'Date Range Filter' and 'datetime' in filtered_df.columns:
                start_date = questionary.text(
                    "Start date (YYYY-MM-DD HH:MM:SS or leave empty for earliest):",
                    style=CUSTOM_STYLE
                ).ask()
                end_date = questionary.text(
                    "End date (YYYY-MM-DD HH:MM:SS or leave empty for latest):",
                    style=CUSTOM_STYLE
                ).ask()

                try:
                    if start_date:
                        start_dt = pd.to_datetime(start_date)
                        filtered_df = filtered_df[filtered_df['datetime'] >= start_dt]
                    if end_date:
                        end_dt = pd.to_datetime(end_date)
                        filtered_df = filtered_df[filtered_df['datetime'] <= end_dt]
                    console.print(f"[green]Filtered to {len(filtered_df)} entries[/green]")
                except Exception as e:
                    console.print(f"[red]Invalid date format: {e}[/red]")
            elif choice == 'Severity/Status Filter':
                if 'level' in filtered_df.columns:
                    levels = filtered_df['level'].dropna().unique().tolist()
                    selected = questionary.checkbox(
                        "Select log levels to include:",
                        choices=levels,
                        style=CUSTOM_STYLE
                    ).ask()
                    if selected:
                        filtered_df = filtered_df[filtered_df['level'].isin(selected)]
                        console.print(f"[green]Filtered to {len(filtered_df)} entries[/green]")
                elif 'status' in filtered_df.columns:
                    categories = filtered_df['status_category'].unique().tolist()
                    selected = questionary.checkbox(
                        "Select status categories to include:",
                        choices=categories,
                        style=CUSTOM_STYLE
                    ).ask()
                    if selected:
                        filtered_df = filtered_df[filtered_df['status_category'].isin(selected)]
                        console.print(f"[green]Filtered to {len(filtered_df)} entries[/green]")
            elif choice == 'Keyword Search':
                keyword = questionary.text(
                    "Enter keyword to search (case-insensitive):",
                    style=CUSTOM_STYLE
                ).ask()
                if keyword:
                    mask = filtered_df['_raw'].str.contains(keyword, case=False, na=False)
                    filtered_df = filtered_df[mask]
                    console.print(f"[green]Found {len(filtered_df)} matching entries[/green]")
            elif choice == 'Regex Pattern Filter':
                pattern = questionary.text(
                    "Enter regex pattern:",
                    style=CUSTOM_STYLE
                ).ask()
                if pattern:
                    try:
                        mask = filtered_df['_raw'].str.contains(pattern, regex=True, na=False)
                        filtered_df = filtered_df[mask]
                        console.print(f"[green]Found {len(filtered_df)} matching entries[/green]")
                    except re.error as e:
                        console.print(f"[red]Invalid regex: {e}[/red]")
            elif choice == 'IP Address Filter' and 'ip' in filtered_df.columns:
                ip = questionary.text(
                    "Enter IP address (partial match supported):",
                    style=CUSTOM_STYLE
                ).ask()
                if ip:
                    filtered_df = filtered_df[filtered_df['ip'].str.contains(ip, na=False)]
                    console.print(f"[green]Found {len(filtered_df)} entries[/green]")
            elif choice == 'HTTP Status Code Range' and 'status' in filtered_df.columns:
                min_status = questionary.text(
                    "Minimum status code (e.g., 400):",
                    style=CUSTOM_STYLE
                ).ask()
                max_status = questionary.text(
                    "Maximum status code (e.g., 599):",
                    style=CUSTOM_STYLE
                ).ask()
                try:
                    if min_status:
                        filtered_df = filtered_df[filtered_df['status'] >= int(min_status)]
                    if max_status:
                        filtered_df = filtered_df[filtered_df['status'] <= int(max_status)]
                    console.print(f"[green]Filtered to {len(filtered_df)} entries[/green]")
                except ValueError:
                    console.print("[red]Invalid status code[/red]")

        return filtered_df

    def display_logs(self, df: pd.DataFrame, limit: int = 50):
        """
        Display log entries in a formatted table with color coding.

        Args:
            df: DataFrame containing log entries
            limit: Maximum number of entries to display
        """
        if df.empty:
            console.print("[yellow]No logs to display[/yellow]")
            return

        # Determine columns to display
        display_cols = []
        if 'datetime' in df.columns:
            display_cols.append('datetime')
        if 'level' in df.columns:
            display_cols.append('level')
        if 'status' in df.columns:
            display_cols.append('status')
        if 'ip' in df.columns:
            display_cols.append('ip')
        if 'message' in df.columns:
            display_cols.append('message')
        elif 'path' in df.columns:
            display_cols.append('path')

        # Create table
        table = Table(box=box.SIMPLE, show_lines=False)
        for col in display_cols:
            table.add_column(col.upper(), overflow="fold")

        # Add rows with color coding
        for _, row in df.head(limit).iterrows():
            row_data = []
            row_style = None

            for col in display_cols:
                value = str(row[col]) if pd.notna(row[col]) else '-'

                # Determine color based on severity/status
                if col == 'level' and value in SEVERITY_COLORS:
                    row_style = SEVERITY_COLORS[value]
                elif col == 'status' and 'status_category' in row:
                    cat = row['status_category']
                    if cat in SEVERITY_COLORS:
                        row_style = SEVERITY_COLORS[cat]

                row_data.append(value)

            table.add_row(*row_data, style=row_style)

        console.print(table)

    def error_frequency_analysis(self):
        """Analyze and display error frequency by type/code."""
        if self.df is None or self.df.empty:
            console.print("[yellow]No data loaded[/yellow]")
            return

        console.print("\n[bold cyan]Error Frequency Analysis[/bold cyan]\n")

        # HTTP status errors
        if 'status' in self.df.columns:
            errors = self.df[self.df['status'] >= 400]
            if not errors.empty:
                error_counts = errors['status'].value_counts().head(10)

                table = Table(title="Top HTTP Error Codes", box=box.ROUNDED)
                table.add_column("Status Code", style="cyan")
                table.add_column("Count", style="red")
                table.add_column("Percentage", style="yellow")
                table.add_column("Bar", style="red")

                total = len(errors)
                for status, count in error_counts.items():
                    pct = (count / total) * 100
                    bar = '█' * int(pct / 2)
                    table.add_row(str(int(status)), str(count), f"{pct:.1f}%", bar)

                console.print(table)

        # Log level errors
        if 'level' in self.df.columns:
            error_levels = self.df[self.df['level'].isin(['ERROR', 'CRITICAL', 'FATAL'])]
            if not error_levels.empty:
                level_counts = error_levels['level'].value_counts()

                table = Table(title="Error Levels Distribution", box=box.ROUNDED)
                table.add_column("Level", style="cyan")
                table.add_column("Count", style="red")
                table.add_column("Percentage", style="yellow")

                total = len(error_levels)
                for level, count in level_counts.items():
                    pct = (count / total) * 100
                    table.add_row(level, str(count), f"{pct:.1f}%")

                console.print(table)

        # Error messages analysis
        if 'message' in self.df.columns and 'level' in self.df.columns:
            errors = self.df[self.df['level'].isin(['ERROR', 'CRITICAL', 'FATAL'])]
            if not errors.empty:
                # Group similar error messages
                message_counts = errors['message'].value_counts().head(10)

                table = Table(title="Top Error Messages", box=box.ROUNDED)
                table.add_column("Error Message", style="cyan", overflow="fold")
                table.add_column("Count", style="red")

                for msg, count in message_counts.items():
                    # Truncate long messages
                    display_msg = msg[:100] + "..." if len(msg) > 100 else msg
                    table.add_row(display_msg, str(count))

                console.print(table)

    def time_based_trending(self):
        """Analyze and display time-based trends."""
        if self.df is None or self.df.empty or 'datetime' not in self.df.columns:
            console.print("[yellow]No datetime data available for trending[/yellow]")
            return

        df = self.df.dropna(subset=['datetime'])
        if df.empty:
            console.print("[yellow]No valid datetime entries[/yellow]")
            return

        console.print("\n[bold cyan]Time-Based Trending Analysis[/bold cyan]\n")

        # Hourly distribution
        df['hour'] = df['datetime'].dt.hour
        hourly_counts = df.groupby('hour').size()

        table = Table(title="Requests by Hour of Day", box=box.ROUNDED)
        table.add_column("Hour", style="cyan")
        table.add_column("Count", style="green")
        table.add_column("Distribution", style="blue")

        max_count = hourly_counts.max()
        for hour in range(24):
            count = hourly_counts.get(hour, 0)
            bar_length = int((count / max_count) * 50) if max_count > 0 else 0
            bar = '█' * bar_length
            table.add_row(f"{hour:02d}:00", str(count), bar)

        console.print(table)

        # Error rate over time (if applicable)
        if 'status' in df.columns:
            df['date'] = df['datetime'].dt.date
            daily_stats = df.groupby('date').agg({
                'status': ['count', lambda x: (x >= 400).sum()]
            })
            daily_stats.columns = ['total', 'errors']
            daily_stats['error_rate'] = (daily_stats['errors'] / daily_stats['total'] * 100)

            table = Table(title="Daily Error Rate", box=box.ROUNDED)
            table.add_column("Date", style="cyan")
            table.add_column("Total Requests", style="blue")
            table.add_column("Errors", style="red")
            table.add_column("Error Rate", style="yellow")

            for date, row in daily_stats.tail(10).iterrows():
                table.add_row(
                    str(date),
                    str(int(row['total'])),
                    str(int(row['errors'])),
                    f"{row['error_rate']:.2f}%"
                )

            console.print(table)

    def top_ips_analysis(self):
        """Analyze and display top IP addresses."""
        if self.df is None or self.df.empty or 'ip' not in self.df.columns:
            console.print("[yellow]No IP address data available[/yellow]")
            return

        console.print("\n[bold cyan]Top IP Addresses Analysis[/bold cyan]\n")

        ip_counts = self.df['ip'].value_counts().head(20)
        total = len(self.df)

        table = Table(title="Top 20 IP Addresses", box=box.ROUNDED)
        table.add_column("Rank", style="cyan")
        table.add_column("IP Address", style="blue")
        table.add_column("Requests", style="green")
        table.add_column("Percentage", style="yellow")
        table.add_column("Distribution", style="blue")

        for rank, (ip, count) in enumerate(ip_counts.items(), 1):
            pct = (count / total) * 100
            bar_length = int(pct * 2)
            bar = '█' * bar_length
            table.add_row(str(rank), ip, str(count), f"{pct:.2f}%", bar)

        console.print(table)

    def top_endpoints_analysis(self):
        """Analyze and display top endpoints/URLs."""
        if self.df is None or self.df.empty or 'path' not in self.df.columns:
            console.print("[yellow]No endpoint/path data available[/yellow]")
            return

        console.print("\n[bold cyan]Top Endpoints Analysis[/bold cyan]\n")

        path_counts = self.df['path'].value_counts().head(20)
        total = len(self.df)

        table = Table(title="Top 20 Most Accessed Endpoints", box=box.ROUNDED)
        table.add_column("Rank", style="cyan")
        table.add_column("Endpoint", style="blue", overflow="fold")
        table.add_column("Requests", style="green")
        table.add_column("Percentage", style="yellow")

        for rank, (path, count) in enumerate(path_counts.items(), 1):
            pct = (count / total) * 100
            table.add_row(str(rank), path, str(count), f"{pct:.2f}%")

        console.print(table)

    def user_agent_analysis(self):
        """Analyze and display top user agents."""
        if self.df is None or self.df.empty or 'user_agent' not in self.df.columns:
            console.print("[yellow]No user agent data available[/yellow]")
            return

        console.print("\n[bold cyan]Top User Agents Analysis[/bold cyan]\n")

        ua_counts = self.df['user_agent'].value_counts().head(15)
        total = len(self.df)

        table = Table(title="Top 15 User Agents", box=box.ROUNDED)
        table.add_column("Rank", style="cyan")
        table.add_column("User Agent", style="blue", overflow="fold")
        table.add_column("Requests", style="green")
        table.add_column("Percentage", style="yellow")

        for rank, (ua, count) in enumerate(ua_counts.items(), 1):
            pct = (count / total) * 100
            # Truncate long user agent strings
            display_ua = ua[:80] + "..." if len(ua) > 80 else ua
            table.add_row(str(rank), display_ua, str(count), f"{pct:.2f}%")

        console.print(table)

    def status_code_distribution(self):
        """Analyze and display HTTP status code distribution."""
        if self.df is None or self.df.empty or 'status' not in self.df.columns:
            console.print("[yellow]No status code data available[/yellow]")
            return

        console.print("\n[bold cyan]HTTP Status Code Distribution[/bold cyan]\n")

        # Category distribution
        category_counts = self.df['status_category'].value_counts()
        total = len(self.df)

        table = Table(title="Status Code Categories", box=box.ROUNDED)
        table.add_column("Category", style="cyan")
        table.add_column("Count", style="green")
        table.add_column("Percentage", style="yellow")
        table.add_column("Distribution", style="blue")

        for category in ['2xx', '3xx', '4xx', '5xx', 'unknown']:
            count = category_counts.get(category, 0)
            pct = (count / total) * 100 if total > 0 else 0
            bar_length = int(pct / 2)
            bar = '█' * bar_length

            # Color code the category
            color = SEVERITY_COLORS.get(category, 'white')
            table.add_row(
                f"[{color}]{category}[/{color}]",
                str(count),
                f"{pct:.1f}%",
                f"[{color}]{bar}[/{color}]"
            )

        console.print(table)

        # Specific status codes
        status_counts = self.df['status'].value_counts().head(15)

        table = Table(title="Top Status Codes", box=box.ROUNDED)
        table.add_column("Status Code", style="cyan")
        table.add_column("Count", style="green")
        table.add_column("Percentage", style="yellow")

        for status, count in status_counts.items():
            pct = (count / total) * 100
            table.add_row(str(int(status)), str(count), f"{pct:.2f}%")

        console.print(table)

    def search_logs(self):
        """Interactive search with context lines."""
        if self.df is None or self.df.empty:
            console.print("[yellow]No data loaded[/yellow]")
            return

        pattern = questionary.text(
            "Enter search pattern (supports regex):",
            style=CUSTOM_STYLE
        ).ask()

        if not pattern:
            return

        context_lines = questionary.text(
            "Number of context lines before/after (default 2):",
            default="2",
            style=CUSTOM_STYLE
        ).ask()

        try:
            context = int(context_lines)
        except ValueError:
            context = 2

        # Search
        try:
            matches = self.df[self.df['_raw'].str.contains(pattern, regex=True, na=False)]

            if matches.empty:
                console.print("[yellow]No matches found[/yellow]")
                return

            console.print(f"\n[green]Found {len(matches)} matches[/green]\n")

            # Display with context
            for idx in matches.index[:50]:  # Limit to first 50 matches
                start_idx = max(0, idx - context)
                end_idx = min(len(self.df), idx + context + 1)

                panel_lines = []
                for i in range(start_idx, end_idx):
                    line = self.df.iloc[i]['_raw']
                    if i == idx:
                        # Highlight the matching line
                        panel_lines.append(f"[bold yellow]>>> {line}[/bold yellow]")
                    else:
                        panel_lines.append(f"[dim]    {line}[/dim]")

                panel = Panel(
                    "\n".join(panel_lines),
                    title=f"Match {idx+1}",
                    border_style="cyan"
                )
                console.print(panel)

            if len(matches) > 50:
                console.print(f"[dim]Showing first 50 of {len(matches)} matches[/dim]")

        except re.error as e:
            console.print(f"[red]Invalid regex pattern: {e}[/red]")

    def tail_log_file(self):
        """Real-time log file tailing with filtering."""
        if self.log_file is None:
            console.print("[yellow]No log file loaded[/yellow]")
            return

        console.print("[cyan]Starting real-time tail mode (Ctrl+C to stop)...[/cyan]")

        # Ask for filter
        filter_pattern = questionary.text(
            "Optional filter pattern (leave empty for no filter):",
            style=CUSTOM_STYLE
        ).ask()

        # Determine encoding
        encoding = 'utf-8'
        for enc in ENCODINGS:
            try:
                with open(self.log_file, 'r', encoding=enc) as f:
                    f.read(1024)
                encoding = enc
                break
            except (UnicodeDecodeError, UnicodeError):
                continue

        # Seek to end of file
        try:
            with open(self.log_file, 'r', encoding=encoding) as f:
                f.seek(0, 2)  # Go to end

                console.print(f"[green]Watching {self.log_file.name}...[/green]\n")

                while True:
                    line = f.readline()
                    if line:
                        line = line.strip()

                        # Apply filter if specified
                        if filter_pattern and filter_pattern not in line:
                            continue

                        # Color code based on content
                        style = None
                        line_lower = line.lower()
                        if 'error' in line_lower or 'critical' in line_lower:
                            style = 'red'
                        elif 'warning' in line_lower or 'warn' in line_lower:
                            style = 'yellow'
                        elif 'info' in line_lower:
                            style = 'blue'
                        elif 'debug' in line_lower:
                            style = 'dim white'

                        if style:
                            console.print(f"[{style}]{line}[/{style}]")
                        else:
                            console.print(line)
                    else:
                        time.sleep(0.1)  # Brief sleep to avoid CPU spin

        except KeyboardInterrupt:
            console.print("\n[cyan]Tail mode stopped[/cyan]")
        except Exception as e:
            console.print(f"[red]Error tailing file: {e}[/red]")

    def generate_report(self):
        """Generate comprehensive analysis report."""
        if self.df is None or self.df.empty:
            console.print("[yellow]No data loaded[/yellow]")
            return

        format_choice = questionary.select(
            "Select report format:",
            choices=['Terminal (Rich)', 'JSON', 'CSV', 'Text File'],
            style=CUSTOM_STYLE
        ).ask()

        # Gather analysis data
        report_data = {
            'summary': {
                'total_lines': self.total_lines,
                'parsed_lines': self.parsed_lines,
                'failed_lines': self.failed_lines,
                'log_file': str(self.log_file),
                'log_format': self.log_format,
                'generated_at': datetime.now().isoformat()
            }
        }

        if 'datetime' in self.df.columns:
            valid_dates = self.df['datetime'].dropna()
            if not valid_dates.empty:
                report_data['summary']['date_range'] = {
                    'start': str(valid_dates.min()),
                    'end': str(valid_dates.max()),
                    'duration': str(valid_dates.max() - valid_dates.min())
                }

        if 'status' in self.df.columns:
            report_data['http_status'] = {
                'total_requests': len(self.df),
                'error_count': int((self.df['status'] >= 400).sum()),
                'error_rate': float((self.df['status'] >= 400).sum() / len(self.df) * 100),
                'status_distribution': self.df['status_category'].value_counts().to_dict()
            }

        if 'ip' in self.df.columns:
            report_data['traffic'] = {
                'unique_ips': int(self.df['ip'].nunique()),
                'top_ips': self.df['ip'].value_counts().head(10).to_dict()
            }

        if 'path' in self.df.columns:
            report_data['endpoints'] = {
                'unique_paths': int(self.df['path'].nunique()),
                'top_paths': self.df['path'].value_counts().head(10).to_dict()
            }

        # Output based on format
        if format_choice == 'Terminal (Rich)':
            console.print("\n[bold cyan]═══ LOG ANALYSIS REPORT ═══[/bold cyan]\n")

            # Summary section
            summary_table = Table(title="Summary", box=box.DOUBLE)
            summary_table.add_column("Metric", style="cyan")
            summary_table.add_column("Value", style="green")

            for key, value in report_data['summary'].items():
                if isinstance(value, dict):
                    for k, v in value.items():
                        summary_table.add_row(k, str(v))
                else:
                    summary_table.add_row(key.replace('_', ' ').title(), str(value))

            console.print(summary_table)

            # Additional sections
            for section, data in report_data.items():
                if section != 'summary' and isinstance(data, dict):
                    console.print(f"\n[bold]{section.replace('_', ' ').title()}[/bold]")
                    table = Table(box=box.SIMPLE)
                    table.add_column("Metric", style="cyan")
                    table.add_column("Value", style="yellow")

                    for key, value in data.items():
                        if isinstance(value, dict):
                            table.add_row(key.replace('_', ' ').title(),
                                        json.dumps(value, indent=2))
                        else:
                            table.add_row(key.replace('_', ' ').title(), str(value))

                    console.print(table)

        elif format_choice == 'JSON':
            # Save to file
            report_dir = Path('/Users/abdulrahim/GitHub Projects/Python-Projects/log-analyzer/log_reports')
            report_dir.mkdir(exist_ok=True)

            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            report_file = report_dir / f"report_{self.log_file.stem}_{timestamp}.json"

            with open(report_file, 'w') as f:
                json.dump(report_data, f, indent=2, default=str)

            console.print(f"[green]Report saved to: {report_file}[/green]")

        elif format_choice == 'CSV':
            report_dir = Path('/Users/abdulrahim/GitHub Projects/Python-Projects/log-analyzer/log_reports')
            report_dir.mkdir(exist_ok=True)

            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            report_file = report_dir / f"report_{self.log_file.stem}_{timestamp}.csv"

            # Export main dataframe
            export_df = self.df.copy()
            if 'datetime' in export_df.columns:
                export_df['datetime'] = export_df['datetime'].astype(str)
            export_df.to_csv(report_file, index=False)

            console.print(f"[green]Report saved to: {report_file}[/green]")

        elif format_choice == 'Text File':
            report_dir = Path('/Users/abdulrahim/GitHub Projects/Python-Projects/log-analyzer/log_reports')
            report_dir.mkdir(exist_ok=True)

            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            report_file = report_dir / f"report_{self.log_file.stem}_{timestamp}.txt"

            with open(report_file, 'w') as f:
                f.write("="*80 + "\n")
                f.write("LOG ANALYSIS REPORT\n")
                f.write("="*80 + "\n\n")
                f.write(json.dumps(report_data, indent=2, default=str))

            console.print(f"[green]Report saved to: {report_file}[/green]")

    def detect_anomalies(self):
        """Detect anomalies and unusual patterns in logs."""
        if self.df is None or self.df.empty:
            console.print("[yellow]No data loaded[/yellow]")
            return

        console.print("\n[bold cyan]Anomaly Detection Analysis[/bold cyan]\n")
        anomalies_found = False

        # Traffic spike detection
        if 'datetime' in self.df.columns:
            df = self.df.dropna(subset=['datetime'])
            if not df.empty:
                # Calculate requests per minute
                df['minute'] = df['datetime'].dt.floor('T')
                minute_counts = df.groupby('minute').size()

                mean_rpm = minute_counts.mean()
                std_rpm = minute_counts.std()
                threshold = mean_rpm + (3 * std_rpm)  # 3 sigma

                spikes = minute_counts[minute_counts > threshold]

                if not spikes.empty:
                    anomalies_found = True
                    table = Table(title="Traffic Spikes Detected", box=box.ROUNDED)
                    table.add_column("Time", style="cyan")
                    table.add_column("Requests", style="red")
                    table.add_column("vs Average", style="yellow")

                    for minute, count in spikes.head(10).items():
                        diff = ((count - mean_rpm) / mean_rpm * 100)
                        table.add_row(
                            str(minute),
                            str(count),
                            f"+{diff:.1f}%"
                        )

                    console.print(table)

        # Error spike detection
        if 'status' in self.df.columns and 'datetime' in self.df.columns:
            df = self.df.dropna(subset=['datetime'])
            if not df.empty:
                df['minute'] = df['datetime'].dt.floor('T')
                error_counts = df[df['status'] >= 400].groupby('minute').size()

                if not error_counts.empty:
                    mean_errors = error_counts.mean()
                    std_errors = error_counts.std()
                    threshold = mean_errors + (2 * std_errors)  # 2 sigma

                    error_spikes = error_counts[error_counts > threshold]

                    if not error_spikes.empty:
                        anomalies_found = True
                        table = Table(title="Error Spikes Detected", box=box.ROUNDED)
                        table.add_column("Time", style="cyan")
                        table.add_column("Errors", style="red")
                        table.add_column("vs Average", style="yellow")

                        for minute, count in error_spikes.head(10).items():
                            diff = ((count - mean_errors) / mean_errors * 100) if mean_errors > 0 else 0
                            table.add_row(
                                str(minute),
                                str(count),
                                f"+{diff:.1f}%"
                            )

                        console.print(table)

        # New/unusual error patterns
        if 'message' in self.df.columns and 'level' in self.df.columns:
            errors = self.df[self.df['level'].isin(['ERROR', 'CRITICAL', 'FATAL'])]
            if not errors.empty:
                # Look for rare error messages (appearing only once or twice)
                error_counts = errors['message'].value_counts()
                rare_errors = error_counts[error_counts <= 2]

                if not rare_errors.empty:
                    anomalies_found = True
                    table = Table(title="Rare/Unusual Errors", box=box.ROUNDED)
                    table.add_column("Error Message", style="red", overflow="fold")
                    table.add_column("Count", style="yellow")

                    for msg, count in rare_errors.head(10).items():
                        display_msg = msg[:100] + "..." if len(msg) > 100 else msg
                        table.add_row(display_msg, str(count))

                    console.print(table)

        # Unusual IP behavior
        if 'ip' in self.df.columns:
            ip_counts = self.df['ip'].value_counts()
            mean_requests = ip_counts.mean()
            std_requests = ip_counts.std()
            threshold = mean_requests + (3 * std_requests)

            suspicious_ips = ip_counts[ip_counts > threshold]

            if not suspicious_ips.empty:
                anomalies_found = True
                table = Table(title="Suspicious IP Activity", box=box.ROUNDED)
                table.add_column("IP Address", style="cyan")
                table.add_column("Requests", style="red")
                table.add_column("vs Average", style="yellow")

                for ip, count in suspicious_ips.head(10).items():
                    diff = ((count - mean_requests) / mean_requests * 100)
                    table.add_row(ip, str(count), f"+{diff:.1f}%")

                console.print(table)

        if not anomalies_found:
            console.print("[green]No significant anomalies detected[/green]")

    def analysis_menu(self):
        """Display analysis submenu."""
        while True:
            choices = [
                'Error Frequency Analysis',
                'Time-Based Trending',
                'Top IP Addresses',
                'Top Endpoints/URLs',
                'Top User Agents',
                'Status Code Distribution',
                'Anomaly Detection',
                'Back to Main Menu'
            ]

            choice = questionary.select(
                "Select Analysis Type:",
                choices=choices,
                style=CUSTOM_STYLE
            ).ask()

            if choice == 'Back to Main Menu':
                break
            elif choice == 'Error Frequency Analysis':
                self.error_frequency_analysis()
            elif choice == 'Time-Based Trending':
                self.time_based_trending()
            elif choice == 'Top IP Addresses':
                self.top_ips_analysis()
            elif choice == 'Top Endpoints/URLs':
                self.top_endpoints_analysis()
            elif choice == 'Top User Agents':
                self.user_agent_analysis()
            elif choice == 'Status Code Distribution':
                self.status_code_distribution()
            elif choice == 'Anomaly Detection':
                self.detect_anomalies()

            input("\nPress Enter to continue...")


# ============================================================================
# MAIN MENU AND APPLICATION ENTRY
# ============================================================================

def main():
    """Main application entry point with interactive menu."""
    analyzer = LogAnalyzer()

    console.print(Panel.fit(
        "[bold cyan]Advanced Log File Analyzer[/bold cyan]\n"
        "Parse, analyze, and monitor log files with ease",
        border_style="cyan"
    ))

    while True:
        # Determine menu options based on state
        if analyzer.df is None:
            choices = [
                'Load Log File',
                'Exit'
            ]
        else:
            choices = [
                'Load Log File',
                'View Log Statistics',
                'Filter Logs',
                'Analysis',
                'Search Logs',
                'Real-time Tail',
                'Generate Report',
                'Exit'
            ]

        choice = questionary.select(
            "Main Menu:",
            choices=choices,
            style=CUSTOM_STYLE
        ).ask()

        if choice == 'Exit':
            console.print("[cyan]Goodbye![/cyan]")
            break

        elif choice == 'Load Log File':
            # File selection
            file_path = questionary.path(
                "Enter log file path:",
                style=CUSTOM_STYLE
            ).ask()

            if not file_path:
                continue

            file_path = Path(file_path).expanduser().resolve()

            if not file_path.exists():
                console.print("[red]File not found[/red]")
                continue

            # Auto-detect or manual format selection
            console.print("[cyan]Detecting log format...[/cyan]")
            detected_format = analyzer.detect_format(file_path)

            if detected_format:
                use_detected = questionary.confirm(
                    f"Detected format: {LOG_FORMATS[detected_format]['name']}. Use this?",
                    default=True,
                    style=CUSTOM_STYLE
                ).ask()

                if use_detected:
                    format_name = detected_format
                else:
                    format_choices = [f['name'] for f in LOG_FORMATS.values()] + ['Custom Regex']
                    format_choice = questionary.select(
                        "Select log format:",
                        choices=format_choices,
                        style=CUSTOM_STYLE
                    ).ask()

                    # Map back to format key
                    if format_choice == 'Custom Regex':
                        format_name = 'custom'
                    else:
                        format_name = [k for k, v in LOG_FORMATS.items()
                                     if v['name'] == format_choice][0]
            else:
                console.print("[yellow]Could not auto-detect format[/yellow]")
                format_choices = [f['name'] for f in LOG_FORMATS.values()] + ['Custom Regex']
                format_choice = questionary.select(
                    "Select log format:",
                    choices=format_choices,
                    style=CUSTOM_STYLE
                ).ask()

                if format_choice == 'Custom Regex':
                    format_name = 'custom'
                else:
                    format_name = [k for k, v in LOG_FORMATS.items()
                                 if v['name'] == format_choice][0]

            # Custom regex handling
            custom_pattern = None
            if format_name == 'custom':
                custom_pattern = questionary.text(
                    "Enter regex pattern with named groups (e.g., (?P<timestamp>...) ):",
                    style=CUSTOM_STYLE
                ).ask()

                if not custom_pattern:
                    console.print("[yellow]No pattern provided, cancelling[/yellow]")
                    continue

            # Load the file
            if analyzer.load_log_file(file_path, format_name, custom_pattern):
                console.print("[green]Log file loaded successfully![/green]")
                analyzer.show_stats()
            else:
                console.print("[red]Failed to load log file[/red]")

        elif choice == 'View Log Statistics':
            analyzer.show_stats()

        elif choice == 'Filter Logs':
            filtered = analyzer.filter_logs()
            if filtered is not None and not filtered.empty:
                export = questionary.confirm(
                    "Export filtered data?",
                    default=False,
                    style=CUSTOM_STYLE
                ).ask()

                if export:
                    output_file = questionary.text(
                        "Output filename (CSV):",
                        default=f"filtered_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                        style=CUSTOM_STYLE
                    ).ask()

                    if output_file:
                        output_path = Path('/Users/abdulrahim/GitHub Projects/Python-Projects/log-analyzer') / output_file
                        filtered.to_csv(output_path, index=False)
                        console.print(f"[green]Filtered data exported to: {output_path}[/green]")

        elif choice == 'Analysis':
            analyzer.analysis_menu()

        elif choice == 'Search Logs':
            analyzer.search_logs()

        elif choice == 'Real-time Tail':
            analyzer.tail_log_file()

        elif choice == 'Generate Report':
            analyzer.generate_report()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        console.print("\n[cyan]Application terminated by user[/cyan]")
        sys.exit(0)
    except Exception as e:
        console.print(f"[red]Unexpected error: {e}[/red]")
        sys.exit(1)
