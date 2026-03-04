#!/usr/bin/env python3
"""
Cron Job Manager - Interactive CLI Tool
A comprehensive cron job management system with natural language scheduling,
job templates, logging, and rich terminal UI.

Features:
- Natural language scheduling (e.g., "every Monday at 9am")
- Rich interactive menus with questionary
- Job templates for common tasks
- Import/Export cron jobs
- Job history and logging
- Next run calculator
- Duplicate detection
- Backup before modifications

Author: Cron Manager
License: MIT
"""

import os
import re
import sys
import json
import shutil
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Dict, Optional, Tuple

try:
    from crontab import CronTab
    import questionary
    from rich.console import Console
    from rich.table import Table
    from rich.panel import Panel
    from rich.tree import Tree
    from rich import box
    from rich.syntax import Syntax
except ImportError as e:
    print(f"Error: Missing required package. Please run: pip install -r requirements.txt")
    print(f"Details: {e}")
    sys.exit(1)


# ============================================================================
# CONSTANTS AND CONFIGURATION
# ============================================================================

# Directory for logs and backups
LOG_DIR = Path.home() / ".cron_manager" / "logs"
BACKUP_DIR = Path.home() / ".cron_manager" / "backups"

# Weekday mappings (cron uses 0=Sunday or 7=Sunday, 1=Monday, etc.)
WEEKDAY_MAP = {
    "sunday": "0", "sun": "0",
    "monday": "1", "mon": "1",
    "tuesday": "2", "tue": "2", "tues": "2",
    "wednesday": "3", "wed": "3",
    "thursday": "4", "thu": "4", "thur": "4", "thurs": "4",
    "friday": "5", "fri": "5",
    "saturday": "6", "sat": "6",
}

# Month mappings
MONTH_MAP = {
    "january": "1", "jan": "1",
    "february": "2", "feb": "2",
    "march": "3", "mar": "3",
    "april": "4", "apr": "4",
    "may": "5",
    "june": "6", "jun": "6",
    "july": "7", "jul": "7",
    "august": "8", "aug": "8",
    "september": "9", "sep": "9", "sept": "9",
    "october": "10", "oct": "10",
    "november": "11", "nov": "11",
    "december": "12", "dec": "12",
}

# Common schedule presets
PRESET_SCHEDULES = {
    "Every minute": "* * * * *",
    "Every 5 minutes": "*/5 * * * *",
    "Every 15 minutes": "*/15 * * * *",
    "Every 30 minutes": "*/30 * * * *",
    "Every hour": "0 * * * *",
    "Every 2 hours": "0 */2 * * *",
    "Every 6 hours": "0 */6 * * *",
    "Daily at midnight": "0 0 * * *",
    "Daily at noon": "0 12 * * *",
    "Daily at 3am": "0 3 * * *",
    "Every weekday at 8am": "0 8 * * 1-5",
    "Every Monday at 9am": "0 9 * * 1",
    "Every Sunday at 10am": "0 10 * * 0",
    "First day of month at noon": "0 12 1 * *",
    "Weekly (Sunday midnight)": "0 0 * * 0",
    "Monthly (1st at midnight)": "0 0 1 * *",
    "Yearly (Jan 1st midnight)": "0 0 1 1 *",
}

# Job templates
JOB_TEMPLATES = {
    "System Cleanup": {
        "command": "find /tmp -type f -atime +7 -delete",
        "description": "Clean temporary files older than 7 days",
        "schedule": "0 3 * * 0",  # Sunday at 3am
    },
    "Database Backup": {
        "command": "pg_dump mydatabase > ~/backups/db_$(date +%Y%m%d).sql",
        "description": "PostgreSQL database backup",
        "schedule": "0 2 * * *",  # Daily at 2am
    },
    "Log Rotation": {
        "command": "find ~/logs -name '*.log' -mtime +30 -delete",
        "description": "Delete log files older than 30 days",
        "schedule": "0 0 1 * *",  # Monthly
    },
    "Health Check": {
        "command": "curl -fsS -m 10 --retry 5 https://example.com/health",
        "description": "HTTP health check endpoint",
        "schedule": "*/5 * * * *",  # Every 5 minutes
    },
    "Disk Space Alert": {
        "command": "df -h | grep -E '^/dev/' | awk '$5 > 80 {print}'",
        "description": "Check disk usage above 80%",
        "schedule": "0 */4 * * *",  # Every 4 hours
    },
}

# Rich console instance
console = Console()


# ============================================================================
# UTILITY FUNCTIONS
# ============================================================================

def ensure_directories() -> None:
    """Create necessary directories for logs and backups if they don't exist."""
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)


def backup_crontab(cron: CronTab) -> str:
    """
    Create a backup of the current crontab.

    Args:
        cron: CronTab instance

    Returns:
        Path to backup file
    """
    ensure_directories()
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = BACKUP_DIR / f"crontab_backup_{timestamp}.txt"

    with open(backup_path, 'w') as f:
        for job in cron:
            f.write(str(job) + "\n")

    return str(backup_path)


def validate_cron_expression(expression: str) -> bool:
    """
    Validate a cron expression format.

    Cron format: minute hour day month weekday
    - minute: 0-59
    - hour: 0-23
    - day: 1-31
    - month: 1-12
    - weekday: 0-7 (0 and 7 are Sunday)

    Args:
        expression: Cron expression string

    Returns:
        True if valid, False otherwise
    """
    parts = expression.split()
    if len(parts) != 5:
        return False

    # Basic pattern check for each field
    patterns = [
        r'^(\*|([0-9]|[1-5][0-9])(,([0-9]|[1-5][0-9]))*|([0-9]|[1-5][0-9])-([0-9]|[1-5][0-9])|\*/[0-9]+)$',  # minute
        r'^(\*|([0-9]|1[0-9]|2[0-3])(,([0-9]|1[0-9]|2[0-3]))*|([0-9]|1[0-9]|2[0-3])-([0-9]|1[0-9]|2[0-3])|\*/[0-9]+)$',  # hour
        r'^(\*|([1-9]|[12][0-9]|3[01])(,([1-9]|[12][0-9]|3[01]))*|([1-9]|[12][0-9]|3[01])-([1-9]|[12][0-9]|3[01])|\*/[0-9]+)$',  # day
        r'^(\*|([1-9]|1[0-2])(,([1-9]|1[0-2]))*|([1-9]|1[0-2])-([1-9]|1[0-2])|\*/[0-9]+)$',  # month
        r'^(\*|[0-7](,[0-7])*|[0-7]-[0-7]|\*/[0-9]+)$',  # weekday
    ]

    for part, pattern in zip(parts, patterns):
        if not re.match(pattern, part):
            return False

    return True


def explain_cron_expression(expression: str) -> str:
    """
    Convert a cron expression to human-readable text.

    Args:
        expression: Cron expression (e.g., "0 9 * * 1")

    Returns:
        Human-readable description
    """
    parts = expression.split()
    if len(parts) != 5:
        return "Invalid cron expression"

    minute, hour, day, month, weekday = parts

    # Build description
    desc_parts = []

    # Minute
    if minute == "*":
        desc_parts.append("every minute")
    elif minute.startswith("*/"):
        interval = minute.split("/")[1]
        desc_parts.append(f"every {interval} minutes")
    elif "," in minute:
        desc_parts.append(f"at minutes {minute}")
    elif "-" in minute:
        desc_parts.append(f"at minutes {minute}")
    else:
        desc_parts.append(f"at minute {minute}")

    # Hour
    if hour == "*":
        if minute == "*":
            desc_parts = ["every minute"]
        else:
            desc_parts.append("of every hour")
    elif hour.startswith("*/"):
        interval = hour.split("/")[1]
        desc_parts.append(f"of every {interval} hours")
    elif "," in hour:
        desc_parts.append(f"at hours {hour}")
    elif "-" in hour:
        desc_parts.append(f"between hours {hour}")
    else:
        hour_12 = int(hour) % 12 or 12
        am_pm = "AM" if int(hour) < 12 else "PM"
        desc_parts.append(f"at {hour_12}:00 {am_pm}")

    # Day
    if day != "*":
        if day.startswith("*/"):
            interval = day.split("/")[1]
            desc_parts.append(f"every {interval} days")
        elif "," in day:
            desc_parts.append(f"on days {day}")
        elif "-" in day:
            desc_parts.append(f"on days {day}")
        else:
            desc_parts.append(f"on day {day}")

    # Month
    if month != "*":
        if "," in month:
            desc_parts.append(f"in months {month}")
        elif "-" in month:
            desc_parts.append(f"from month {month}")
        else:
            desc_parts.append(f"in month {month}")

    # Weekday
    if weekday != "*":
        weekday_names = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
        if "," in weekday:
            days = [weekday_names[int(d) % 7] for d in weekday.split(",")]
            desc_parts.append(f"on {', '.join(days)}")
        elif "-" in weekday:
            start, end = weekday.split("-")
            desc_parts.append(f"from {weekday_names[int(start)]} to {weekday_names[int(end)]}")
        else:
            desc_parts.append(f"on {weekday_names[int(weekday) % 7]}")

    return " ".join(desc_parts).capitalize()


# ============================================================================
# NATURAL LANGUAGE PARSING
# ============================================================================

def parse_natural_language(text: str) -> Optional[Tuple[str, str]]:
    """
    Parse natural language time expressions into cron expressions.

    Supports patterns like:
    - "every 5 minutes"
    - "every hour"
    - "daily at 3am"
    - "every Monday at 9:30am"
    - "every weekday at 8am"
    - "first day of month at noon"

    Args:
        text: Natural language time expression

    Returns:
        Tuple of (cron_expression, human_readable) or None if unparseable
    """
    text = text.lower().strip()

    # Pattern: every N minutes
    match = re.search(r'every\s+(\d+)\s+minutes?', text)
    if match:
        interval = match.group(1)
        cron = f"*/{interval} * * * *"
        return (cron, f"Every {interval} minutes")

    # Pattern: every minute
    if "every minute" in text:
        return ("* * * * *", "Every minute")

    # Pattern: every N hours
    match = re.search(r'every\s+(\d+)\s+hours?', text)
    if match:
        interval = match.group(1)
        cron = f"0 */{interval} * * *"
        return (cron, f"Every {interval} hours")

    # Pattern: every hour
    if "every hour" in text or "hourly" in text:
        return ("0 * * * *", "Every hour")

    # Pattern: daily/every day at TIME
    match = re.search(r'(?:daily|every\s+day)\s+at\s+(.+)', text)
    if match:
        time_str = match.group(1)
        hour, minute = parse_time(time_str)
        if hour is not None:
            cron = f"{minute} {hour} * * *"
            return (cron, f"Daily at {format_time(hour, minute)}")

    # Pattern: every WEEKDAY at TIME
    for day_name, day_num in WEEKDAY_MAP.items():
        pattern = rf'every\s+{day_name}\s+at\s+(.+)'
        match = re.search(pattern, text)
        if match:
            time_str = match.group(1)
            hour, minute = parse_time(time_str)
            if hour is not None:
                cron = f"{minute} {hour} * * {day_num}"
                return (cron, f"Every {day_name.capitalize()} at {format_time(hour, minute)}")

    # Pattern: every weekday at TIME
    match = re.search(r'every\s+weekday\s+at\s+(.+)', text)
    if match:
        time_str = match.group(1)
        hour, minute = parse_time(time_str)
        if hour is not None:
            cron = f"{minute} {hour} * * 1-5"
            return (cron, f"Every weekday at {format_time(hour, minute)}")

    # Pattern: every weekend at TIME
    match = re.search(r'every\s+weekend\s+at\s+(.+)', text)
    if match:
        time_str = match.group(1)
        hour, minute = parse_time(time_str)
        if hour is not None:
            cron = f"{minute} {hour} * * 0,6"
            return (cron, f"Every weekend at {format_time(hour, minute)}")

    # Pattern: every DAY1 and DAY2 at TIME
    match = re.search(r'every\s+(\w+)\s+and\s+(\w+)\s+at\s+(.+)', text)
    if match:
        day1, day2, time_str = match.groups()
        if day1.lower() in WEEKDAY_MAP and day2.lower() in WEEKDAY_MAP:
            day1_num = WEEKDAY_MAP[day1.lower()]
            day2_num = WEEKDAY_MAP[day2.lower()]
            hour, minute = parse_time(time_str)
            if hour is not None:
                cron = f"{minute} {hour} * * {day1_num},{day2_num}"
                return (cron, f"Every {day1.capitalize()} and {day2.capitalize()} at {format_time(hour, minute)}")

    # Pattern: first/last day of month at TIME
    match = re.search(r'(first|last)\s+day\s+of\s+(?:the\s+)?month\s+at\s+(.+)', text)
    if match:
        position, time_str = match.groups()
        hour, minute = parse_time(time_str)
        if hour is not None:
            day = "1" if position == "first" else "L"  # Note: 'L' not standard, use 28-31 workaround
            if position == "last":
                # Cron doesn't support 'L', so we approximate with day 28
                day = "28"
                console.print("[yellow]Note: 'last day' approximated as day 28 (cron limitation)[/yellow]")
            cron = f"{minute} {hour} {day} * *"
            return (cron, f"{position.capitalize()} day of month at {format_time(hour, minute)}")

    # Pattern: every Nth at TIME (e.g., "every 15th at 6pm")
    match = re.search(r'every\s+(\d+)(?:st|nd|rd|th)\s+at\s+(.+)', text)
    if match:
        day, time_str = match.groups()
        hour, minute = parse_time(time_str)
        if hour is not None:
            cron = f"{minute} {hour} {day} * *"
            return (cron, f"Every {day}th of month at {format_time(hour, minute)}")

    # Pattern: weekly
    if "weekly" in text:
        match = re.search(r'at\s+(.+)', text)
        if match:
            time_str = match.group(1)
            hour, minute = parse_time(time_str)
            if hour is not None:
                cron = f"{minute} {hour} * * 0"
                return (cron, f"Weekly (Sunday) at {format_time(hour, minute)}")
        return ("0 0 * * 0", "Weekly (Sunday at midnight)")

    # Pattern: monthly
    if "monthly" in text:
        match = re.search(r'at\s+(.+)', text)
        if match:
            time_str = match.group(1)
            hour, minute = parse_time(time_str)
            if hour is not None:
                cron = f"{minute} {hour} 1 * *"
                return (cron, f"Monthly (1st) at {format_time(hour, minute)}")
        return ("0 0 1 * *", "Monthly (1st at midnight)")

    # Pattern: yearly/annually
    if "yearly" in text or "annually" in text:
        return ("0 0 1 1 *", "Yearly (January 1st at midnight)")

    return None


def parse_time(time_str: str) -> Tuple[Optional[int], int]:
    """
    Parse time string into hour and minute.

    Supports formats:
    - "9am", "9:30am", "21:00"
    - "midnight" (00:00)
    - "noon" (12:00)

    Args:
        time_str: Time string

    Returns:
        Tuple of (hour, minute) or (None, 0) if unparseable
    """
    time_str = time_str.strip().lower()

    # Special cases
    if time_str == "midnight":
        return (0, 0)
    if time_str == "noon":
        return (12, 0)

    # Pattern: HH:MM am/pm or HH am/pm
    match = re.search(r'(\d{1,2})(?::(\d{2}))?\s*(am|pm)?', time_str)
    if match:
        hour_str, minute_str, am_pm = match.groups()
        hour = int(hour_str)
        minute = int(minute_str) if minute_str else 0

        # Convert to 24-hour format
        if am_pm:
            if am_pm == "pm" and hour != 12:
                hour += 12
            elif am_pm == "am" and hour == 12:
                hour = 0

        if 0 <= hour <= 23 and 0 <= minute <= 59:
            return (hour, minute)

    return (None, 0)


def format_time(hour: int, minute: int) -> str:
    """
    Format hour and minute into readable time string.

    Args:
        hour: Hour (0-23)
        minute: Minute (0-59)

    Returns:
        Formatted time string (e.g., "9:30 AM")
    """
    am_pm = "AM" if hour < 12 else "PM"
    display_hour = hour % 12 or 12
    return f"{display_hour}:{minute:02d} {am_pm}"


# ============================================================================
# NEXT RUN CALCULATOR
# ============================================================================

def calculate_next_runs(cron_expression: str, count: int = 10) -> List[datetime]:
    """
    Calculate the next N execution times for a cron expression.

    This is a simplified calculator that handles common cases.
    For complex expressions, it provides best-effort results.

    Args:
        cron_expression: Cron expression string
        count: Number of next runs to calculate

    Returns:
        List of datetime objects
    """
    parts = cron_expression.split()
    if len(parts) != 5:
        return []

    minute_spec, hour_spec, day_spec, month_spec, weekday_spec = parts

    next_runs = []
    current = datetime.now().replace(second=0, microsecond=0)

    # Simple iteration approach (not perfect for all edge cases, but works for most)
    max_iterations = count * 1000  # Prevent infinite loops
    iterations = 0

    while len(next_runs) < count and iterations < max_iterations:
        current += timedelta(minutes=1)
        iterations += 1

        # Check if current time matches the cron expression
        if matches_cron_spec(current.minute, minute_spec) and \
           matches_cron_spec(current.hour, hour_spec) and \
           matches_cron_spec(current.day, day_spec) and \
           matches_cron_spec(current.month, month_spec) and \
           matches_cron_spec(current.weekday(), weekday_spec, is_weekday=True):
            next_runs.append(current)

    return next_runs


def matches_cron_spec(value: int, spec: str, is_weekday: bool = False) -> bool:
    """
    Check if a value matches a cron field specification.

    Args:
        value: The value to check (e.g., minute=30, hour=14)
        spec: The cron spec (e.g., "*", "*/5", "1-5", "1,3,5")
        is_weekday: Special handling for weekday field (0-6, Sunday=0)

    Returns:
        True if value matches spec
    """
    # Adjust weekday: Python uses 0=Monday, cron uses 0=Sunday
    if is_weekday:
        value = (value + 1) % 7  # Convert Python weekday to cron weekday

    # Wildcard
    if spec == "*":
        return True

    # Step values (e.g., "*/5")
    if spec.startswith("*/"):
        interval = int(spec.split("/")[1])
        return value % interval == 0

    # Ranges (e.g., "1-5")
    if "-" in spec and "," not in spec:
        start, end = map(int, spec.split("-"))
        return start <= value <= end

    # Lists (e.g., "1,3,5")
    if "," in spec:
        values = [int(v) for v in spec.split(",")]
        return value in values

    # Specific value
    try:
        return value == int(spec)
    except ValueError:
        return False


# ============================================================================
# CRON JOB OPERATIONS
# ============================================================================

def list_jobs(cron: CronTab) -> None:
    """
    Display all cron jobs in a rich table.

    Args:
        cron: CronTab instance
    """
    jobs = list(cron)

    if not jobs:
        console.print("[yellow]No cron jobs found.[/yellow]")
        return

    table = Table(title="Cron Jobs", box=box.ROUNDED, show_header=True, header_style="bold magenta")
    table.add_column("#", style="dim", width=4)
    table.add_column("Status", width=8)
    table.add_column("Schedule", width=20)
    table.add_column("Command", width=40)
    table.add_column("Description", width=30)

    for idx, job in enumerate(jobs, 1):
        # Status
        status = "[green]Enabled[/green]" if job.is_enabled() else "[dim]Disabled[/dim]"

        # Schedule (cron expression + human readable)
        cron_expr = str(job.slices)
        human = explain_cron_expression(cron_expr)
        schedule = f"{cron_expr}\n[dim]{human}[/dim]"

        # Command (truncate if too long)
        command = str(job.command)
        if len(command) > 40:
            command = command[:37] + "..."

        # Description from comment
        description = job.comment or "[dim]No description[/dim]"

        table.add_row(str(idx), status, schedule, command, description)

    console.print(table)


def add_job(cron: CronTab) -> None:
    """
    Interactive job creation wizard.

    Args:
        cron: CronTab instance
    """
    console.print(Panel.fit("Add New Cron Job", style="bold blue"))

    # Schedule selection
    schedule_method = questionary.select(
        "How would you like to specify the schedule?",
        choices=[
            "Natural language (e.g., 'every Monday at 9am')",
            "Select from preset schedules",
            "Enter cron expression manually",
        ]
    ).ask()

    if schedule_method is None:
        return

    cron_expr = None

    if "Natural language" in schedule_method:
        while True:
            nl_text = questionary.text(
                "Enter schedule in natural language:",
                instruction="Examples: 'every 5 minutes', 'daily at 3am', 'every Monday at 9:30am'"
            ).ask()

            if nl_text is None:
                return

            parsed = parse_natural_language(nl_text)
            if parsed:
                cron_expr, human_readable = parsed
                confirm = questionary.confirm(
                    f"Parsed as: {human_readable}\nCron expression: {cron_expr}\nIs this correct?"
                ).ask()
                if confirm:
                    break
                else:
                    console.print("[yellow]Let's try again...[/yellow]")
            else:
                console.print("[red]Could not parse that expression. Please try again.[/red]")
                retry = questionary.confirm("Try again?").ask()
                if not retry:
                    return

    elif "preset" in schedule_method:
        preset = questionary.select(
            "Select a preset schedule:",
            choices=list(PRESET_SCHEDULES.keys())
        ).ask()

        if preset is None:
            return

        cron_expr = PRESET_SCHEDULES[preset]
        console.print(f"[green]Selected: {preset} → {cron_expr}[/green]")

    else:  # Manual entry
        while True:
            cron_expr = questionary.text(
                "Enter cron expression:",
                instruction="Format: minute hour day month weekday (e.g., '0 9 * * 1')"
            ).ask()

            if cron_expr is None:
                return

            if validate_cron_expression(cron_expr):
                human = explain_cron_expression(cron_expr)
                console.print(f"[green]Valid expression: {human}[/green]")
                break
            else:
                console.print("[red]Invalid cron expression. Please try again.[/red]")

    # Command entry
    command = questionary.text(
        "Enter command to execute:",
        instruction="Full path recommended (e.g., /usr/bin/python3 /path/to/script.py)"
    ).ask()

    if command is None:
        return

    # Check if command path exists (optional validation)
    cmd_parts = command.split()
    if cmd_parts and os.path.isabs(cmd_parts[0]):
        if not os.path.exists(cmd_parts[0]):
            console.print(f"[yellow]Warning: {cmd_parts[0]} does not exist[/yellow]")
            proceed = questionary.confirm("Continue anyway?").ask()
            if not proceed:
                return

    # Description
    description = questionary.text(
        "Enter job description (optional):",
        instruction="Helps identify the job later"
    ).ask()

    if description is None:
        description = ""

    # Enable/disable
    enabled = questionary.confirm(
        "Enable job immediately?",
        default=True
    ).ask()

    # Test command (optional)
    test = questionary.confirm(
        "Test command before adding?",
        default=False
    ).ask()

    if test:
        console.print(f"[yellow]Testing command: {command}[/yellow]")
        import subprocess
        try:
            result = subprocess.run(command, shell=True, capture_output=True, timeout=10)
            console.print(f"[green]Exit code: {result.returncode}[/green]")
            if result.stdout:
                console.print(f"STDOUT: {result.stdout.decode()[:200]}")
            if result.stderr:
                console.print(f"[red]STDERR: {result.stderr.decode()[:200]}[/red]")
        except Exception as e:
            console.print(f"[red]Test failed: {e}[/red]")
            proceed = questionary.confirm("Add job anyway?").ask()
            if not proceed:
                return

    # Add logging wrapper (redirect output to log file)
    log_output = questionary.confirm(
        "Log command output to file?",
        default=True
    ).ask()

    if log_output:
        ensure_directories()
        log_file = LOG_DIR / f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{description.replace(' ', '_')}.log"
        command = f"{command} >> {log_file} 2>&1"

    # Create the job
    backup_crontab(cron)
    job = cron.new(command=command, comment=description)
    job.setall(cron_expr)

    if not enabled:
        job.enable(False)

    cron.write()

    status = "enabled" if enabled else "disabled"
    console.print(f"\n[bold green]Job added successfully ({status})![/bold green]")
    console.print(f"Schedule: {explain_cron_expression(cron_expr)}")
    console.print(f"Command: {command}")

    # Show next runs
    show_next = questionary.confirm("Show next scheduled runs?", default=True).ask()
    if show_next:
        next_runs = calculate_next_runs(cron_expr, 5)
        if next_runs:
            console.print("\n[bold]Next 5 runs:[/bold]")
            for run in next_runs:
                console.print(f"  • {run.strftime('%Y-%m-%d %H:%M:%S %A')}")


def edit_job(cron: CronTab) -> None:
    """
    Edit an existing cron job.

    Args:
        cron: CronTab instance
    """
    jobs = list(cron)
    if not jobs:
        console.print("[yellow]No cron jobs to edit.[/yellow]")
        return

    # Select job
    choices = []
    for idx, job in enumerate(jobs, 1):
        desc = job.comment or "No description"
        choices.append(f"{idx}. [{str(job.slices)}] {job.command[:30]}... - {desc}")

    selection = questionary.select("Select job to edit:", choices=choices).ask()
    if selection is None:
        return

    job_idx = int(selection.split(".")[0]) - 1
    job = jobs[job_idx]

    # What to edit
    edit_choice = questionary.select(
        "What would you like to edit?",
        choices=[
            "Schedule",
            "Command",
            "Description",
            "Enable/Disable",
            "All fields",
        ]
    ).ask()

    if edit_choice is None:
        return

    backup_crontab(cron)

    # Edit schedule
    if "Schedule" in edit_choice or "All" in edit_choice:
        current_schedule = str(job.slices)
        console.print(f"Current schedule: {current_schedule} ({explain_cron_expression(current_schedule)})")

        new_schedule = questionary.text(
            "Enter new cron expression (or press Enter to keep current):",
            default=current_schedule
        ).ask()

        if new_schedule and new_schedule != current_schedule:
            if validate_cron_expression(new_schedule):
                job.setall(new_schedule)
                console.print("[green]Schedule updated[/green]")
            else:
                console.print("[red]Invalid expression, keeping original[/red]")

    # Edit command
    if "Command" in edit_choice or "All" in edit_choice:
        current_command = str(job.command)
        console.print(f"Current command: {current_command}")

        new_command = questionary.text(
            "Enter new command (or press Enter to keep current):",
            default=current_command
        ).ask()

        if new_command and new_command != current_command:
            job.command = new_command
            console.print("[green]Command updated[/green]")

    # Edit description
    if "Description" in edit_choice or "All" in edit_choice:
        current_desc = job.comment or ""
        console.print(f"Current description: {current_desc}")

        new_desc = questionary.text(
            "Enter new description (or press Enter to keep current):",
            default=current_desc
        ).ask()

        if new_desc is not None:
            job.set_comment(new_desc)
            console.print("[green]Description updated[/green]")

    # Enable/disable
    if "Enable" in edit_choice or "All" in edit_choice:
        current_status = "Enabled" if job.is_enabled() else "Disabled"
        toggle = questionary.confirm(
            f"Current status: {current_status}. Toggle?",
            default=False
        ).ask()

        if toggle:
            job.enable(not job.is_enabled())
            new_status = "Enabled" if job.is_enabled() else "Disabled"
            console.print(f"[green]Status changed to: {new_status}[/green]")

    cron.write()
    console.print("\n[bold green]Job updated successfully![/bold green]")


def delete_job(cron: CronTab) -> None:
    """
    Delete a cron job with confirmation.

    Args:
        cron: CronTab instance
    """
    jobs = list(cron)
    if not jobs:
        console.print("[yellow]No cron jobs to delete.[/yellow]")
        return

    # Select job
    choices = []
    for idx, job in enumerate(jobs, 1):
        desc = job.comment or "No description"
        choices.append(f"{idx}. [{str(job.slices)}] {job.command[:30]}... - {desc}")

    selection = questionary.select("Select job to delete:", choices=choices).ask()
    if selection is None:
        return

    job_idx = int(selection.split(".")[0]) - 1
    job = jobs[job_idx]

    # Show full details
    console.print("\n[bold red]Job to be deleted:[/bold red]")
    console.print(f"Schedule: {job.slices} ({explain_cron_expression(str(job.slices))})")
    console.print(f"Command: {job.command}")
    console.print(f"Description: {job.comment or 'None'}")

    # Confirm
    confirm = questionary.confirm(
        "Are you sure you want to delete this job?",
        default=False
    ).ask()

    if confirm:
        backup_crontab(cron)
        cron.remove(job)
        cron.write()
        console.print("[bold green]Job deleted successfully![/bold green]")
    else:
        console.print("[yellow]Deletion cancelled.[/yellow]")


def toggle_job(cron: CronTab) -> None:
    """
    Enable or disable a job without deleting it.

    Args:
        cron: CronTab instance
    """
    jobs = list(cron)
    if not jobs:
        console.print("[yellow]No cron jobs found.[/yellow]")
        return

    # Select job
    choices = []
    for idx, job in enumerate(jobs, 1):
        status = "✓" if job.is_enabled() else "✗"
        desc = job.comment or "No description"
        choices.append(f"{idx}. [{status}] [{str(job.slices)}] {job.command[:30]}... - {desc}")

    selection = questionary.select("Select job to toggle:", choices=choices).ask()
    if selection is None:
        return

    job_idx = int(selection.split(".")[0]) - 1
    job = jobs[job_idx]

    backup_crontab(cron)
    job.enable(not job.is_enabled())
    cron.write()

    new_status = "enabled" if job.is_enabled() else "disabled"
    console.print(f"[bold green]Job {new_status}![/bold green]")


def show_next_runs(cron: CronTab) -> None:
    """
    Show next execution times for a selected job.

    Args:
        cron: CronTab instance
    """
    jobs = list(cron)
    if not jobs:
        console.print("[yellow]No cron jobs found.[/yellow]")
        return

    # Select job
    choices = []
    for idx, job in enumerate(jobs, 1):
        desc = job.comment or "No description"
        choices.append(f"{idx}. [{str(job.slices)}] {job.command[:30]}... - {desc}")

    selection = questionary.select("Select job to view schedule:", choices=choices).ask()
    if selection is None:
        return

    job_idx = int(selection.split(".")[0]) - 1
    job = jobs[job_idx]

    cron_expr = str(job.slices)
    console.print(f"\n[bold]Schedule:[/bold] {cron_expr}")
    console.print(f"[bold]Description:[/bold] {explain_cron_expression(cron_expr)}")

    # Calculate next runs
    count = questionary.text("How many next runs to show?", default="10").ask()
    try:
        count = int(count)
    except:
        count = 10

    next_runs = calculate_next_runs(cron_expr, count)

    if next_runs:
        console.print(f"\n[bold]Next {len(next_runs)} scheduled runs:[/bold]")
        for i, run in enumerate(next_runs, 1):
            console.print(f"  {i:2d}. {run.strftime('%Y-%m-%d %H:%M:%S %A')}")
    else:
        console.print("[yellow]Could not calculate next runs for this expression.[/yellow]")


def explain_expression(cron: CronTab) -> None:
    """
    Explain what a cron expression means.

    Args:
        cron: CronTab instance (unused but kept for consistency)
    """
    expression = questionary.text(
        "Enter cron expression to explain:",
        instruction="Format: minute hour day month weekday"
    ).ask()

    if expression is None:
        return

    if validate_cron_expression(expression):
        explanation = explain_cron_expression(expression)
        console.print(f"\n[bold]Expression:[/bold] {expression}")
        console.print(f"[bold]Meaning:[/bold] {explanation}")

        # Show next runs
        show_runs = questionary.confirm("Show next scheduled times?", default=True).ask()
        if show_runs:
            next_runs = calculate_next_runs(expression, 5)
            if next_runs:
                console.print("\n[bold]Next 5 occurrences:[/bold]")
                for run in next_runs:
                    console.print(f"  • {run.strftime('%Y-%m-%d %H:%M:%S %A')}")
    else:
        console.print("[red]Invalid cron expression![/red]")


def use_template(cron: CronTab) -> None:
    """
    Create a job from a predefined template.

    Args:
        cron: CronTab instance
    """
    console.print(Panel.fit("Job Templates", style="bold blue"))

    # Show templates in a tree
    tree = Tree("[bold]Available Templates[/bold]")
    for name, template in JOB_TEMPLATES.items():
        branch = tree.add(f"[cyan]{name}[/cyan]")
        branch.add(f"Description: {template['description']}")
        branch.add(f"Default schedule: {template['schedule']} ({explain_cron_expression(template['schedule'])})")
        branch.add(f"Command: {template['command']}")

    console.print(tree)

    # Select template
    template_choice = questionary.select(
        "Select a template:",
        choices=list(JOB_TEMPLATES.keys())
    ).ask()

    if template_choice is None:
        return

    template = JOB_TEMPLATES[template_choice]

    # Customize template
    console.print(f"\n[bold]Template: {template_choice}[/bold]")

    command = questionary.text(
        "Command:",
        default=template["command"],
        instruction="Modify if needed"
    ).ask()

    if command is None:
        return

    schedule = questionary.text(
        "Schedule (cron expression):",
        default=template["schedule"],
        instruction="Modify if needed"
    ).ask()

    if schedule is None:
        return

    if not validate_cron_expression(schedule):
        console.print("[red]Invalid cron expression![/red]")
        return

    description = questionary.text(
        "Description:",
        default=template["description"],
        instruction="Modify if needed"
    ).ask()

    if description is None:
        description = template["description"]

    enabled = questionary.confirm("Enable immediately?", default=True).ask()

    # Create job
    backup_crontab(cron)
    job = cron.new(command=command, comment=description)
    job.setall(schedule)

    if not enabled:
        job.enable(False)

    cron.write()

    console.print(f"\n[bold green]Job created from template![/bold green]")
    console.print(f"Schedule: {explain_cron_expression(schedule)}")


def import_jobs(cron: CronTab) -> None:
    """
    Import cron jobs from a file.

    Args:
        cron: CronTab instance
    """
    file_path = questionary.text(
        "Enter path to import file:",
        instruction="Can be crontab format or JSON"
    ).ask()

    if file_path is None:
        return

    if not os.path.exists(file_path):
        console.print("[red]File not found![/red]")
        return

    # Detect format
    with open(file_path, 'r') as f:
        content = f.read()

    jobs_to_import = []

    # Try JSON first
    try:
        data = json.loads(content)
        for item in data:
            jobs_to_import.append({
                "schedule": item.get("schedule", ""),
                "command": item.get("command", ""),
                "description": item.get("description", ""),
                "enabled": item.get("enabled", True),
            })
        console.print(f"[green]Detected JSON format: {len(jobs_to_import)} jobs[/green]")
    except:
        # Try crontab format
        lines = content.split("\n")
        for line in lines:
            line = line.strip()
            if not line or line.startswith("#"):
                continue

            parts = line.split(None, 5)
            if len(parts) >= 6:
                schedule = " ".join(parts[:5])
                command = parts[5]
                jobs_to_import.append({
                    "schedule": schedule,
                    "command": command,
                    "description": "",
                    "enabled": True,
                })
        console.print(f"[green]Detected crontab format: {len(jobs_to_import)} jobs[/green]")

    if not jobs_to_import:
        console.print("[yellow]No valid jobs found in file.[/yellow]")
        return

    # Preview
    table = Table(title="Jobs to Import", box=box.ROUNDED)
    table.add_column("Schedule")
    table.add_column("Command")
    table.add_column("Description")

    for job_data in jobs_to_import:
        table.add_row(
            job_data["schedule"],
            job_data["command"][:40],
            job_data["description"] or "[dim]None[/dim]"
        )

    console.print(table)

    # Confirm
    mode = questionary.select(
        "Import mode:",
        choices=[
            "Append to existing jobs",
            "Replace all existing jobs (CAUTION!)",
            "Cancel"
        ]
    ).ask()

    if mode is None or "Cancel" in mode:
        return

    backup_crontab(cron)

    if "Replace" in mode:
        cron.remove_all()
        console.print("[yellow]All existing jobs removed[/yellow]")

    # Import jobs
    imported_count = 0
    for job_data in jobs_to_import:
        if validate_cron_expression(job_data["schedule"]):
            job = cron.new(command=job_data["command"], comment=job_data["description"])
            job.setall(job_data["schedule"])

            if not job_data["enabled"]:
                job.enable(False)

            imported_count += 1
        else:
            console.print(f"[red]Skipped invalid job: {job_data['schedule']} {job_data['command']}[/red]")

    cron.write()
    console.print(f"\n[bold green]Successfully imported {imported_count} jobs![/bold green]")


def export_jobs(cron: CronTab) -> None:
    """
    Export cron jobs to a file.

    Args:
        cron: CronTab instance
    """
    jobs = list(cron)
    if not jobs:
        console.print("[yellow]No cron jobs to export.[/yellow]")
        return

    format_choice = questionary.select(
        "Export format:",
        choices=["JSON (structured)", "Crontab format"]
    ).ask()

    if format_choice is None:
        return

    file_path = questionary.text(
        "Enter export file path:",
        default=str(Path.home() / "cron_export.json" if "JSON" in format_choice else Path.home() / "cron_export.txt")
    ).ask()

    if file_path is None:
        return

    try:
        if "JSON" in format_choice:
            # Export as JSON
            data = []
            for job in jobs:
                data.append({
                    "schedule": str(job.slices),
                    "command": str(job.command),
                    "description": job.comment or "",
                    "enabled": job.is_enabled(),
                    "user": str(job.user) if hasattr(job, 'user') else "",
                })

            with open(file_path, 'w') as f:
                json.dump(data, f, indent=2)
        else:
            # Export as crontab format
            with open(file_path, 'w') as f:
                for job in jobs:
                    if job.comment:
                        f.write(f"# {job.comment}\n")
                    f.write(str(job) + "\n")

        console.print(f"[bold green]Successfully exported {len(jobs)} jobs to {file_path}[/bold green]")
    except Exception as e:
        console.print(f"[red]Export failed: {e}[/red]")


def check_duplicates(cron: CronTab) -> None:
    """
    Check for duplicate or similar jobs.

    Args:
        cron: CronTab instance
    """
    jobs = list(cron)
    if len(jobs) < 2:
        console.print("[yellow]Not enough jobs to check for duplicates.[/yellow]")
        return

    # Check for exact command duplicates
    command_map = {}
    for job in jobs:
        cmd = str(job.command)
        if cmd in command_map:
            command_map[cmd].append(job)
        else:
            command_map[cmd] = [job]

    duplicates = {cmd: jobs_list for cmd, jobs_list in command_map.items() if len(jobs_list) > 1}

    if duplicates:
        console.print("[bold red]Duplicate commands found:[/bold red]\n")
        for cmd, jobs_list in duplicates.items():
            console.print(f"[yellow]Command:[/yellow] {cmd}")
            for job in jobs_list:
                console.print(f"  • Schedule: {job.slices} - {job.comment or 'No description'}")
            console.print()
    else:
        console.print("[green]No duplicate commands found.[/green]")

    # Check for similar schedules
    schedule_map = {}
    for job in jobs:
        schedule = str(job.slices)
        if schedule in schedule_map:
            schedule_map[schedule].append(job)
        else:
            schedule_map[schedule] = [job]

    schedule_dups = {sched: jobs_list for sched, jobs_list in schedule_map.items() if len(jobs_list) > 1}

    if schedule_dups:
        console.print("[bold yellow]Same schedule found:[/bold yellow]\n")
        for sched, jobs_list in schedule_dups.items():
            console.print(f"[cyan]Schedule:[/cyan] {sched} ({explain_cron_expression(sched)})")
            for job in jobs_list:
                console.print(f"  • {job.command[:50]}... - {job.comment or 'No description'}")
            console.print()


# ============================================================================
# MAIN MENU
# ============================================================================

def main_menu() -> None:
    """Main interactive menu loop."""
    ensure_directories()

    # Initialize crontab
    try:
        cron = CronTab(user=True)
    except Exception as e:
        console.print(f"[red]Error accessing crontab: {e}[/red]")
        console.print("[yellow]Make sure you have permission to access crontab.[/yellow]")
        sys.exit(1)

    console.print(Panel.fit(
        "[bold cyan]Cron Job Manager[/bold cyan]\n"
        "Interactive tool for managing cron jobs",
        border_style="cyan"
    ))

    while True:
        choice = questionary.select(
            "What would you like to do?",
            choices=[
                "List all cron jobs",
                "Add new job",
                "Edit existing job",
                "Delete job",
                "Enable/Disable job",
                "Show next scheduled runs",
                "Use job template",
                "Explain cron expression",
                "Import jobs from file",
                "Export jobs to file",
                "Check for duplicates",
                "Exit",
            ]
        ).ask()

        if choice is None or choice == "Exit":
            console.print("[bold cyan]Goodbye![/bold cyan]")
            break

        try:
            if "List" in choice:
                list_jobs(cron)
            elif "Add" in choice:
                add_job(cron)
            elif "Edit" in choice:
                edit_job(cron)
            elif "Delete" in choice:
                delete_job(cron)
            elif "Enable" in choice:
                toggle_job(cron)
            elif "next" in choice:
                show_next_runs(cron)
            elif "template" in choice:
                use_template(cron)
            elif "Explain" in choice:
                explain_expression(cron)
            elif "Import" in choice:
                import_jobs(cron)
            elif "Export" in choice:
                export_jobs(cron)
            elif "duplicate" in choice:
                check_duplicates(cron)
        except KeyboardInterrupt:
            console.print("\n[yellow]Operation cancelled.[/yellow]")
        except Exception as e:
            console.print(f"[red]Error: {e}[/red]")

        console.print()  # Empty line for spacing


if __name__ == "__main__":
    try:
        main_menu()
    except KeyboardInterrupt:
        console.print("\n[bold cyan]Goodbye![/bold cyan]")
        sys.exit(0)
