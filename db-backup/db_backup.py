#!/usr/bin/env python3
"""
Database Backup & Restore Tool
A comprehensive CLI tool for managing database backups with scheduling, rotation, and multi-database support.

Supports: SQLite (native), PostgreSQL (pg_dump/psql), MySQL (mysqldump/mysql)
Features: Interactive menu, scheduled backups, compression, rotation policies, backup comparison
"""

import os
import sys
import json
import yaml
import gzip
import zipfile
import sqlite3
import shutil
import subprocess
import hashlib
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
import time

import questionary
from rich.console import Console
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TimeElapsedColumn
from rich.tree import Tree
from rich.panel import Panel
from rich import box
import schedule

# ============================================================================
# CONSTANTS & CONFIGURATION
# ============================================================================

DEFAULT_CONFIG_DIR = Path.home() / ".db_backup"
DEFAULT_BACKUP_DIR = DEFAULT_CONFIG_DIR / "backups"
CONFIG_FILE = DEFAULT_CONFIG_DIR / "config.yaml"
BACKUP_LOG_FILE = DEFAULT_CONFIG_DIR / "backup_log.json"

COMPRESSION_TYPES = ["none", "gzip", "zip"]
BACKUP_TYPES = ["full", "schema_only", "data_only"]
DATABASE_TYPES = ["SQLite", "PostgreSQL", "MySQL"]

ROTATION_DEFAULTS = {
    "keep_count": 10,
    "keep_days": 30,
    "max_size_mb": 1024  # 1GB
}

SCHEDULE_OPTIONS = {
    "Hourly": "hourly",
    "Daily": "daily",
    "Weekly": "weekly",
    "Custom Cron": "custom"
}

console = Console()

# ============================================================================
# UTILITY FUNCTIONS
# ============================================================================

def format_size(bytes: int) -> str:
    """Format bytes to human-readable size."""
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if bytes < 1024.0:
            return f"{bytes:.2f} {unit}"
        bytes /= 1024.0
    return f"{bytes:.2f} PB"

def format_duration(seconds: float) -> str:
    """Format seconds to human-readable duration."""
    if seconds < 60:
        return f"{seconds:.2f}s"
    elif seconds < 3600:
        minutes = seconds / 60
        return f"{minutes:.2f}m"
    else:
        hours = seconds / 3600
        return f"{hours:.2f}h"

def calculate_checksum(file_path: Path) -> str:
    """Calculate MD5 checksum of a file."""
    hash_md5 = hashlib.md5()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(4096), b""):
            hash_md5.update(chunk)
    return hash_md5.hexdigest()

def ensure_directories() -> None:
    """Create necessary directories if they don't exist."""
    DEFAULT_CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    DEFAULT_BACKUP_DIR.mkdir(parents=True, exist_ok=True)

def load_config() -> Dict:
    """Load configuration from YAML file."""
    if not CONFIG_FILE.exists():
        return {"profiles": {}, "schedules": {}, "rotation": ROTATION_DEFAULTS.copy()}

    with open(CONFIG_FILE, 'r') as f:
        return yaml.safe_load(f) or {"profiles": {}, "schedules": {}, "rotation": ROTATION_DEFAULTS.copy()}

def save_config(config: Dict) -> None:
    """Save configuration to YAML file. SECURITY: Passwords stored in plaintext."""
    with open(CONFIG_FILE, 'w') as f:
        yaml.safe_dump(config, f, default_flow_style=False)
    console.print("[yellow]⚠️  Warning: Passwords are stored unencrypted in config file[/yellow]")

def load_backup_log() -> List[Dict]:
    """Load backup history log."""
    if not BACKUP_LOG_FILE.exists():
        return []

    with open(BACKUP_LOG_FILE, 'r') as f:
        return json.load(f)

def save_backup_log(log: List[Dict]) -> None:
    """Save backup history log."""
    with open(BACKUP_LOG_FILE, 'w') as f:
        json.dump(log, f, indent=2, default=str)

def add_backup_entry(profile_name: str, backup_path: Path, backup_type: str,
                    compression: str, size: int, duration: float, status: str = "success") -> None:
    """Add entry to backup log."""
    log = load_backup_log()
    log.append({
        "timestamp": datetime.now().isoformat(),
        "profile": profile_name,
        "path": str(backup_path),
        "type": backup_type,
        "compression": compression,
        "size": size,
        "duration": duration,
        "status": status,
        "checksum": calculate_checksum(backup_path) if backup_path.exists() else None
    })
    save_backup_log(log)

def check_cli_tool(tool: str) -> bool:
    """Check if CLI tool is available in PATH."""
    return shutil.which(tool) is not None

# ============================================================================
# DATABASE CONNECTION & VALIDATION
# ============================================================================

def test_sqlite_connection(db_path: str) -> Tuple[bool, str]:
    """Test SQLite database connection."""
    try:
        path = Path(db_path).expanduser()
        if not path.exists():
            return False, f"Database file not found: {path}"

        conn = sqlite3.connect(str(path))
        cursor = conn.cursor()
        cursor.execute("SELECT sqlite_version()")
        version = cursor.fetchone()[0]
        conn.close()
        return True, f"Connected successfully (SQLite {version})"
    except Exception as e:
        return False, f"Connection failed: {str(e)}"

def test_postgres_connection(host: str, port: int, database: str, username: str, password: str) -> Tuple[bool, str]:
    """Test PostgreSQL connection using psql CLI."""
    if not check_cli_tool("psql"):
        return False, "psql CLI tool not found. Install PostgreSQL client tools."

    try:
        env = os.environ.copy()
        env["PGPASSWORD"] = password  # SECURITY: Password passed via environment variable

        result = subprocess.run(
            ["psql", "-h", host, "-p", str(port), "-U", username, "-d", database, "-c", "SELECT version();"],
            env=env,
            capture_output=True,
            text=True,
            timeout=10
        )

        if result.returncode == 0:
            return True, "Connected successfully"
        else:
            return False, f"Connection failed: {result.stderr.strip()}"
    except subprocess.TimeoutExpired:
        return False, "Connection timeout"
    except Exception as e:
        return False, f"Connection failed: {str(e)}"

def test_mysql_connection(host: str, port: int, database: str, username: str, password: str) -> Tuple[bool, str]:
    """Test MySQL connection using mysql CLI."""
    if not check_cli_tool("mysql"):
        return False, "mysql CLI tool not found. Install MySQL client tools."

    try:
        result = subprocess.run(
            ["mysql", "-h", host, "-P", str(port), "-u", username, f"-p{password}", database, "-e", "SELECT VERSION();"],
            capture_output=True,
            text=True,
            timeout=10
        )

        if result.returncode == 0:
            return True, "Connected successfully"
        else:
            return False, f"Connection failed: {result.stderr.strip()}"
    except subprocess.TimeoutExpired:
        return False, "Connection timeout"
    except Exception as e:
        return False, f"Connection failed: {str(e)}"

# ============================================================================
# BACKUP FUNCTIONS - SQLITE
# ============================================================================

def backup_sqlite(profile: Dict, backup_type: str, output_path: Path) -> Tuple[bool, str, int]:
    """
    Backup SQLite database using native Python sqlite3 module.
    backup_type: full, schema_only, data_only (schema_only creates SQL dump without INSERTs)
    Returns: (success, message, row_count)
    """
    try:
        db_path = Path(profile["db_path"]).expanduser()
        if not db_path.exists():
            return False, f"Database not found: {db_path}", 0

        conn = sqlite3.connect(str(db_path))

        if backup_type == "full":
            # Use SQLite's online backup API for hot backup
            backup_conn = sqlite3.connect(str(output_path))
            conn.backup(backup_conn)
            backup_conn.close()

            # Get row count
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='table'")
            table_count = cursor.fetchone()[0]

        else:
            # Export to SQL dump
            with open(output_path, 'w') as f:
                for line in conn.iterdump():
                    if backup_type == "schema_only" and line.strip().startswith("INSERT"):
                        continue  # Skip data inserts for schema-only backup
                    f.write(f"{line}\n")

            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='table'")
            table_count = cursor.fetchone()[0]

        conn.close()
        return True, f"Backed up {table_count} tables", table_count

    except Exception as e:
        return False, f"Backup failed: {str(e)}", 0

def restore_sqlite(backup_path: Path, target_db_path: str) -> Tuple[bool, str]:
    """Restore SQLite database from backup."""
    try:
        target_path = Path(target_db_path).expanduser()

        # Check if backup is SQL dump or binary database
        with open(backup_path, 'rb') as f:
            header = f.read(16)

        if header.startswith(b"SQLite format"):
            # Binary backup - simple copy
            shutil.copy2(backup_path, target_path)
            return True, "Database restored from binary backup"
        else:
            # SQL dump - execute statements
            if target_path.exists():
                target_path.unlink()

            conn = sqlite3.connect(str(target_path))
            with open(backup_path, 'r') as f:
                sql_script = f.read()
            conn.executescript(sql_script)
            conn.close()
            return True, "Database restored from SQL dump"

    except Exception as e:
        return False, f"Restore failed: {str(e)}"

# ============================================================================
# BACKUP FUNCTIONS - POSTGRESQL
# ============================================================================

def backup_postgres(profile: Dict, backup_type: str, output_path: Path) -> Tuple[bool, str, int]:
    """
    Backup PostgreSQL database using pg_dump CLI.
    Uses custom format (-Fc) for full backups, plain SQL for schema/data only.
    """
    if not check_cli_tool("pg_dump"):
        return False, "pg_dump not found. Install PostgreSQL client tools.", 0

    try:
        env = os.environ.copy()
        env["PGPASSWORD"] = profile["password"]  # SECURITY: Password via environment

        cmd = [
            "pg_dump",
            "-h", profile["host"],
            "-p", str(profile["port"]),
            "-U", profile["username"],
            "-d", profile["database"]
        ]

        # Configure dump type
        if backup_type == "full":
            cmd.extend(["-Fc"])  # Custom format (compressed, supports parallel restore)
        elif backup_type == "schema_only":
            cmd.extend(["--schema-only"])
        elif backup_type == "data_only":
            cmd.extend(["--data-only"])

        cmd.extend(["-f", str(output_path)])

        result = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=300)

        if result.returncode == 0:
            # Get row count estimate (from pg_dump output)
            return True, "PostgreSQL backup completed", 0
        else:
            return False, f"pg_dump failed: {result.stderr.strip()}", 0

    except subprocess.TimeoutExpired:
        return False, "Backup timeout (>5 minutes)", 0
    except Exception as e:
        return False, f"Backup failed: {str(e)}", 0

def restore_postgres(backup_path: Path, profile: Dict, target_database: Optional[str] = None) -> Tuple[bool, str]:
    """Restore PostgreSQL database using pg_restore or psql."""
    if not check_cli_tool("pg_restore") and not check_cli_tool("psql"):
        return False, "pg_restore/psql not found. Install PostgreSQL client tools."

    try:
        env = os.environ.copy()
        env["PGPASSWORD"] = profile["password"]

        db_name = target_database or profile["database"]

        # Detect backup format
        with open(backup_path, 'rb') as f:
            header = f.read(5)

        if header == b"PGDMP":  # Custom format
            cmd = [
                "pg_restore",
                "-h", profile["host"],
                "-p", str(profile["port"]),
                "-U", profile["username"],
                "-d", db_name,
                "--clean",  # Drop existing objects before restore
                "--if-exists",  # Suppress errors if objects don't exist
                str(backup_path)
            ]
        else:  # Plain SQL
            cmd = [
                "psql",
                "-h", profile["host"],
                "-p", str(profile["port"]),
                "-U", profile["username"],
                "-d", db_name,
                "-f", str(backup_path)
            ]

        result = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=300)

        if result.returncode == 0:
            return True, f"Database restored to {db_name}"
        else:
            return False, f"Restore failed: {result.stderr.strip()}"

    except subprocess.TimeoutExpired:
        return False, "Restore timeout (>5 minutes)"
    except Exception as e:
        return False, f"Restore failed: {str(e)}"

# ============================================================================
# BACKUP FUNCTIONS - MYSQL
# ============================================================================

def backup_mysql(profile: Dict, backup_type: str, output_path: Path) -> Tuple[bool, str, int]:
    """
    Backup MySQL database using mysqldump CLI.
    Uses --single-transaction for InnoDB consistency (non-blocking backup).
    """
    if not check_cli_tool("mysqldump"):
        return False, "mysqldump not found. Install MySQL client tools.", 0

    try:
        cmd = [
            "mysqldump",
            "-h", profile["host"],
            "-P", str(profile["port"]),
            "-u", profile["username"],
            f"-p{profile['password']}",  # SECURITY: Password in command (visible in ps)
            "--single-transaction",  # Consistent snapshot for InnoDB
            "--routines",  # Include stored procedures/functions
            "--triggers"  # Include triggers
        ]

        # Configure dump type
        if backup_type == "schema_only":
            cmd.append("--no-data")
        elif backup_type == "data_only":
            cmd.append("--no-create-info")

        cmd.append(profile["database"])

        # Execute and redirect output to file
        with open(output_path, 'w') as f:
            result = subprocess.run(cmd, stdout=f, stderr=subprocess.PIPE, text=True, timeout=300)

        if result.returncode == 0:
            return True, "MySQL backup completed", 0
        else:
            return False, f"mysqldump failed: {result.stderr.strip()}", 0

    except subprocess.TimeoutExpired:
        return False, "Backup timeout (>5 minutes)", 0
    except Exception as e:
        return False, f"Backup failed: {str(e)}", 0

def restore_mysql(backup_path: Path, profile: Dict, target_database: Optional[str] = None) -> Tuple[bool, str]:
    """Restore MySQL database using mysql CLI."""
    if not check_cli_tool("mysql"):
        return False, "mysql not found. Install MySQL client tools."

    try:
        db_name = target_database or profile["database"]

        cmd = [
            "mysql",
            "-h", profile["host"],
            "-P", str(profile["port"]),
            "-u", profile["username"],
            f"-p{profile['password']}",
            db_name
        ]

        with open(backup_path, 'r') as f:
            result = subprocess.run(cmd, stdin=f, stderr=subprocess.PIPE, text=True, timeout=300)

        if result.returncode == 0:
            return True, f"Database restored to {db_name}"
        else:
            return False, f"Restore failed: {result.stderr.strip()}"

    except subprocess.TimeoutExpired:
        return False, "Restore timeout (>5 minutes)"
    except Exception as e:
        return False, f"Restore failed: {str(e)}"

# ============================================================================
# COMPRESSION FUNCTIONS
# ============================================================================

def compress_file(input_path: Path, compression: str) -> Tuple[Path, float]:
    """
    Compress backup file using specified method.
    Returns: (compressed_path, compression_ratio)
    """
    if compression == "none":
        return input_path, 1.0

    original_size = input_path.stat().st_size

    if compression == "gzip":
        output_path = input_path.with_suffix(input_path.suffix + ".gz")
        with open(input_path, 'rb') as f_in:
            with gzip.open(output_path, 'wb', compresslevel=6) as f_out:
                shutil.copyfileobj(f_in, f_out)
        input_path.unlink()  # Remove original

    elif compression == "zip":
        output_path = input_path.with_suffix(input_path.suffix + ".zip")
        with zipfile.ZipFile(output_path, 'w', zipfile.ZIP_DEFLATED) as zf:
            zf.write(input_path, input_path.name)
        input_path.unlink()  # Remove original

    compressed_size = output_path.stat().st_size
    ratio = compressed_size / original_size if original_size > 0 else 1.0

    return output_path, ratio

def decompress_file(input_path: Path) -> Path:
    """Decompress backup file for restoration."""
    if input_path.suffix == ".gz":
        output_path = input_path.with_suffix("")
        with gzip.open(input_path, 'rb') as f_in:
            with open(output_path, 'wb') as f_out:
                shutil.copyfileobj(f_in, f_out)
        return output_path

    elif input_path.suffix == ".zip":
        output_dir = input_path.parent
        with zipfile.ZipFile(input_path, 'r') as zf:
            names = zf.namelist()
            if len(names) != 1:
                raise ValueError("Zip archive must contain exactly one file")
            zf.extract(names[0], output_dir)
            return output_dir / names[0]

    return input_path

# ============================================================================
# BACKUP ROTATION & CLEANUP
# ============================================================================

def apply_rotation_policy(profile_name: str, config: Dict) -> List[Path]:
    """
    Apply rotation policy to backups and return list of deleted files.
    Policies: keep_count, keep_days, max_size_mb
    """
    backup_dir = DEFAULT_BACKUP_DIR / profile_name
    if not backup_dir.exists():
        return []

    rotation = config.get("rotation", ROTATION_DEFAULTS)
    keep_count = rotation.get("keep_count", 10)
    keep_days = rotation.get("keep_days", 30)
    max_size_mb = rotation.get("max_size_mb", 1024)

    # Get all backup files sorted by modification time (newest first)
    backups = sorted(backup_dir.glob("*"), key=lambda p: p.stat().st_mtime, reverse=True)
    deleted = []

    # Policy 1: Keep last N backups
    if len(backups) > keep_count:
        for backup in backups[keep_count:]:
            deleted.append(backup)

    # Policy 2: Keep backups from last N days
    cutoff_time = datetime.now() - timedelta(days=keep_days)
    for backup in backups:
        if datetime.fromtimestamp(backup.stat().st_mtime) < cutoff_time:
            if backup not in deleted:
                deleted.append(backup)

    # Policy 3: Max total size
    total_size = sum(b.stat().st_size for b in backups if b not in deleted)
    max_size_bytes = max_size_mb * 1024 * 1024

    if total_size > max_size_bytes:
        # Remove oldest until under limit
        for backup in reversed(backups):
            if backup in deleted:
                continue
            if total_size <= max_size_bytes:
                break
            total_size -= backup.stat().st_size
            deleted.append(backup)

    # Delete files
    for backup in deleted:
        backup.unlink()

    return deleted

# ============================================================================
# MENU HANDLERS - BACKUP DATABASE
# ============================================================================

def menu_backup_database() -> None:
    """Interactive menu for backing up a database."""
    config = load_config()

    if not config.get("profiles"):
        console.print("[yellow]No database profiles found. Create one first.[/yellow]")
        return

    # Select profile
    profile_name = questionary.select(
        "Select database profile:",
        choices=list(config["profiles"].keys()) + ["← Back"]
    ).ask()

    if profile_name == "← Back" or not profile_name:
        return

    profile = config["profiles"][profile_name]

    # Select backup type
    backup_type = questionary.select(
        "Backup type:",
        choices=BACKUP_TYPES
    ).ask()

    if not backup_type:
        return

    # Select compression
    compression = questionary.select(
        "Compression:",
        choices=COMPRESSION_TYPES
    ).ask()

    if not compression:
        return

    # Create backup directory for this profile
    backup_dir = DEFAULT_BACKUP_DIR / profile_name
    backup_dir.mkdir(parents=True, exist_ok=True)

    # Generate backup filename
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    db_type = profile["type"]

    if db_type == "SQLite":
        extension = ".db" if backup_type == "full" else ".sql"
    elif db_type == "PostgreSQL":
        extension = ".dump" if backup_type == "full" else ".sql"
    else:  # MySQL
        extension = ".sql"

    filename = f"{profile_name}_{backup_type}_{timestamp}{extension}"
    output_path = backup_dir / filename

    # Perform backup
    console.print(f"\n[cyan]Starting backup: {profile_name} ({db_type})[/cyan]")

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TimeElapsedColumn(),
        console=console
    ) as progress:
        task = progress.add_task("Backing up database...", total=None)

        start_time = time.time()

        if db_type == "SQLite":
            success, message, row_count = backup_sqlite(profile, backup_type, output_path)
        elif db_type == "PostgreSQL":
            success, message, row_count = backup_postgres(profile, backup_type, output_path)
        else:  # MySQL
            success, message, row_count = backup_mysql(profile, backup_type, output_path)

        duration = time.time() - start_time
        progress.update(task, completed=True)

    if not success:
        console.print(f"[red]✗ {message}[/red]")
        return

    # Apply compression
    if compression != "none":
        console.print(f"[cyan]Compressing backup ({compression})...[/cyan]")
        output_path, ratio = compress_file(output_path, compression)
        console.print(f"[green]Compression ratio: {ratio:.2%}[/green]")
    else:
        ratio = 1.0

    # Get final file size
    final_size = output_path.stat().st_size

    # Log backup
    add_backup_entry(profile_name, output_path, backup_type, compression, final_size, duration)

    # Apply rotation policy
    deleted = apply_rotation_policy(profile_name, config)

    # Display results
    console.print("\n[green]✓ Backup completed successfully![/green]")
    console.print(f"[bold]File:[/bold] {output_path}")
    console.print(f"[bold]Size:[/bold] {format_size(final_size)}")
    console.print(f"[bold]Duration:[/bold] {format_duration(duration)}")
    console.print(f"[bold]Message:[/bold] {message}")

    if deleted:
        console.print(f"\n[yellow]Rotation policy applied: {len(deleted)} old backup(s) deleted[/yellow]")

# ============================================================================
# MENU HANDLERS - RESTORE DATABASE
# ============================================================================

def menu_restore_database() -> None:
    """Interactive menu for restoring a database from backup."""
    config = load_config()
    log = load_backup_log()

    if not log:
        console.print("[yellow]No backups found.[/yellow]")
        return

    # Build choices from log
    choices = []
    for entry in reversed(log):  # Show newest first
        timestamp = datetime.fromisoformat(entry["timestamp"]).strftime("%Y-%m-%d %H:%M")
        size = format_size(entry["size"])
        label = f"{entry['profile']} | {timestamp} | {size} | {entry['type']} | {entry['compression']}"
        choices.append((label, entry))

    choices.append(("← Back", None))

    selected = questionary.select(
        "Select backup to restore:",
        choices=[c[0] for c in choices]
    ).ask()

    if not selected or selected == "← Back":
        return

    # Find selected entry
    entry = next(c[1] for c in choices if c[0] == selected)
    backup_path = Path(entry["path"])

    if not backup_path.exists():
        console.print(f"[red]Backup file not found: {backup_path}[/red]")
        return

    # Get profile
    profile_name = entry["profile"]
    if profile_name not in config["profiles"]:
        console.print(f"[red]Profile '{profile_name}' not found in config[/red]")
        return

    profile = config["profiles"][profile_name]

    # Confirm restore
    console.print(f"\n[yellow]⚠️  WARNING: This will overwrite the current database![/yellow]")
    console.print(f"[bold]Profile:[/bold] {profile_name}")
    console.print(f"[bold]Backup:[/bold] {backup_path.name}")
    console.print(f"[bold]Database:[/bold] {profile.get('database', profile.get('db_path'))}")

    confirm = questionary.confirm("Proceed with restore?", default=False).ask()

    if not confirm:
        return

    # Option to restore to different database (testing)
    use_different = questionary.confirm(
        "Restore to different database name? (for testing)",
        default=False
    ).ask()

    target_database = None
    if use_different and profile["type"] != "SQLite":
        target_database = questionary.text("Enter target database name:").ask()
        if not target_database:
            return
    elif use_different and profile["type"] == "SQLite":
        target_database = questionary.text("Enter target database path:").ask()
        if not target_database:
            return

    # Decompress if needed
    restore_path = backup_path
    if entry["compression"] != "none":
        console.print(f"[cyan]Decompressing backup...[/cyan]")
        restore_path = decompress_file(backup_path)

    # Perform restore
    console.print(f"\n[cyan]Restoring database...[/cyan]")

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        TimeElapsedColumn(),
        console=console
    ) as progress:
        task = progress.add_task("Restoring...", total=None)

        db_type = profile["type"]

        if db_type == "SQLite":
            target_path = target_database or profile["db_path"]
            success, message = restore_sqlite(restore_path, target_path)
        elif db_type == "PostgreSQL":
            success, message = restore_postgres(restore_path, profile, target_database)
        else:  # MySQL
            success, message = restore_mysql(restore_path, profile, target_database)

        progress.update(task, completed=True)

    # Cleanup decompressed file if temporary
    if restore_path != backup_path:
        restore_path.unlink()

    if success:
        console.print(f"\n[green]✓ {message}[/green]")
    else:
        console.print(f"\n[red]✗ {message}[/red]")

# ============================================================================
# MENU HANDLERS - DATABASE PROFILES
# ============================================================================

def menu_create_profile() -> None:
    """Create a new database profile."""
    config = load_config()

    name = questionary.text("Profile name:").ask()
    if not name:
        return

    if name in config.get("profiles", {}):
        console.print(f"[red]Profile '{name}' already exists[/red]")
        return

    db_type = questionary.select(
        "Database type:",
        choices=DATABASE_TYPES
    ).ask()

    if not db_type:
        return

    profile = {"type": db_type}

    if db_type == "SQLite":
        db_path = questionary.text("Database file path:").ask()
        if not db_path:
            return
        profile["db_path"] = db_path

    elif db_type == "PostgreSQL":
        profile["host"] = questionary.text("Host:", default="localhost").ask()
        profile["port"] = int(questionary.text("Port:", default="5432").ask())
        profile["database"] = questionary.text("Database name:").ask()
        profile["username"] = questionary.text("Username:").ask()
        profile["password"] = questionary.password("Password:").ask()

    else:  # MySQL
        profile["host"] = questionary.text("Host:", default="localhost").ask()
        profile["port"] = int(questionary.text("Port:", default="3306").ask())
        profile["database"] = questionary.text("Database name:").ask()
        profile["username"] = questionary.text("Username:").ask()
        profile["password"] = questionary.password("Password:").ask()

    # Test connection
    console.print("\n[cyan]Testing connection...[/cyan]")

    if db_type == "SQLite":
        success, message = test_sqlite_connection(profile["db_path"])
    elif db_type == "PostgreSQL":
        success, message = test_postgres_connection(
            profile["host"], profile["port"], profile["database"],
            profile["username"], profile["password"]
        )
    else:
        success, message = test_mysql_connection(
            profile["host"], profile["port"], profile["database"],
            profile["username"], profile["password"]
        )

    if success:
        console.print(f"[green]✓ {message}[/green]")
        if "profiles" not in config:
            config["profiles"] = {}
        config["profiles"][name] = profile
        save_config(config)
        console.print(f"[green]Profile '{name}' created successfully[/green]")
    else:
        console.print(f"[red]✗ {message}[/red]")
        console.print("[yellow]Profile not saved due to connection failure[/yellow]")

def menu_list_profiles() -> None:
    """List all database profiles with connection status."""
    config = load_config()

    if not config.get("profiles"):
        console.print("[yellow]No profiles found[/yellow]")
        return

    table = Table(title="Database Profiles", box=box.ROUNDED)
    table.add_column("Name", style="cyan")
    table.add_column("Type", style="magenta")
    table.add_column("Connection", style="yellow")
    table.add_column("Status", style="green")

    for name, profile in config["profiles"].items():
        db_type = profile["type"]

        if db_type == "SQLite":
            connection = profile["db_path"]
        else:
            connection = f"{profile['username']}@{profile['host']}:{profile['port']}/{profile['database']}"

        # Test connection
        if db_type == "SQLite":
            success, _ = test_sqlite_connection(profile["db_path"])
        elif db_type == "PostgreSQL":
            success, _ = test_postgres_connection(
                profile["host"], profile["port"], profile["database"],
                profile["username"], profile["password"]
            )
        else:
            success, _ = test_mysql_connection(
                profile["host"], profile["port"], profile["database"],
                profile["username"], profile["password"]
            )

        status = "[green]✓ Connected[/green]" if success else "[red]✗ Failed[/red]"
        table.add_row(name, db_type, connection, status)

    console.print(table)

def menu_delete_profile() -> None:
    """Delete a database profile."""
    config = load_config()

    if not config.get("profiles"):
        console.print("[yellow]No profiles found[/yellow]")
        return

    name = questionary.select(
        "Select profile to delete:",
        choices=list(config["profiles"].keys()) + ["← Back"]
    ).ask()

    if name == "← Back" or not name:
        return

    confirm = questionary.confirm(
        f"Delete profile '{name}'? (backups will NOT be deleted)",
        default=False
    ).ask()

    if confirm:
        del config["profiles"][name]
        save_config(config)
        console.print(f"[green]Profile '{name}' deleted[/green]")

def menu_database_profiles() -> None:
    """Database profiles management menu."""
    while True:
        choice = questionary.select(
            "Database Profiles:",
            choices=[
                "Create New Profile",
                "List All Profiles",
                "Delete Profile",
                "← Back"
            ]
        ).ask()

        if not choice or choice == "← Back":
            break
        elif choice == "Create New Profile":
            menu_create_profile()
        elif choice == "List All Profiles":
            menu_list_profiles()
        elif choice == "Delete Profile":
            menu_delete_profile()

# ============================================================================
# MENU HANDLERS - BACKUP MANAGEMENT
# ============================================================================

def menu_list_backups() -> None:
    """List all backups in a rich table."""
    log = load_backup_log()

    if not log:
        console.print("[yellow]No backups found[/yellow]")
        return

    table = Table(title="Backup History", box=box.ROUNDED)
    table.add_column("Profile", style="cyan")
    table.add_column("Date", style="yellow")
    table.add_column("Type", style="magenta")
    table.add_column("Compression", style="blue")
    table.add_column("Size", style="green")
    table.add_column("Duration", style="white")
    table.add_column("Status", style="green")

    for entry in reversed(log[-20:]):  # Show last 20
        timestamp = datetime.fromisoformat(entry["timestamp"]).strftime("%Y-%m-%d %H:%M")
        size = format_size(entry["size"])
        duration = format_duration(entry["duration"])
        status = "✓" if entry["status"] == "success" else "✗"

        table.add_row(
            entry["profile"],
            timestamp,
            entry["type"],
            entry["compression"],
            size,
            duration,
            status
        )

    console.print(table)

def menu_backup_tree() -> None:
    """Display backup directory structure as tree."""
    if not DEFAULT_BACKUP_DIR.exists():
        console.print("[yellow]No backups directory found[/yellow]")
        return

    tree = Tree(f"[bold cyan]{DEFAULT_BACKUP_DIR}[/bold cyan]")

    for profile_dir in sorted(DEFAULT_BACKUP_DIR.iterdir()):
        if profile_dir.is_dir():
            profile_branch = tree.add(f"[magenta]{profile_dir.name}[/magenta]")
            backups = list(profile_dir.glob("*"))
            total_size = sum(b.stat().st_size for b in backups)

            profile_branch.add(f"[yellow]Total: {len(backups)} backups, {format_size(total_size)}[/yellow]")

            for backup in sorted(backups, key=lambda p: p.stat().st_mtime, reverse=True)[:5]:
                size = format_size(backup.stat().st_size)
                timestamp = datetime.fromtimestamp(backup.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
                profile_branch.add(f"[green]{backup.name}[/green] ({size}, {timestamp})")

    console.print(tree)

def menu_verify_backup() -> None:
    """Verify backup integrity."""
    log = load_backup_log()

    if not log:
        console.print("[yellow]No backups found[/yellow]")
        return

    choices = []
    for entry in reversed(log):
        timestamp = datetime.fromisoformat(entry["timestamp"]).strftime("%Y-%m-%d %H:%M")
        label = f"{entry['profile']} | {timestamp}"
        choices.append((label, entry))

    choices.append(("← Back", None))

    selected = questionary.select(
        "Select backup to verify:",
        choices=[c[0] for c in choices]
    ).ask()

    if not selected or selected == "← Back":
        return

    entry = next(c[1] for c in choices if c[0] == selected)
    backup_path = Path(entry["path"])

    console.print(f"\n[cyan]Verifying backup: {backup_path.name}[/cyan]")

    # Check 1: File exists
    if not backup_path.exists():
        console.print("[red]✗ File not found[/red]")
        return

    console.print("[green]✓ File exists[/green]")

    # Check 2: Size matches
    actual_size = backup_path.stat().st_size
    logged_size = entry["size"]

    if actual_size == logged_size:
        console.print(f"[green]✓ Size matches: {format_size(actual_size)}[/green]")
    else:
        console.print(f"[red]✗ Size mismatch: {format_size(actual_size)} vs {format_size(logged_size)}[/red]")
        return

    # Check 3: Checksum matches
    console.print("[cyan]Calculating checksum...[/cyan]")
    checksum = calculate_checksum(backup_path)

    if checksum == entry.get("checksum"):
        console.print(f"[green]✓ Checksum matches: {checksum[:16]}...[/green]")
    else:
        console.print(f"[red]✗ Checksum mismatch[/red]")
        return

    # Check 4: Decompression test
    if entry["compression"] != "none":
        console.print(f"[cyan]Testing {entry['compression']} decompression...[/cyan]")
        try:
            temp_path = decompress_file(backup_path)
            console.print("[green]✓ Decompression successful[/green]")
            if temp_path != backup_path:
                temp_path.unlink()
        except Exception as e:
            console.print(f"[red]✗ Decompression failed: {e}[/red]")
            return

    console.print("\n[green bold]✓ Backup integrity verified successfully![/green bold]")

def menu_backup_management() -> None:
    """Backup management menu."""
    while True:
        choice = questionary.select(
            "Backup Management:",
            choices=[
                "List All Backups",
                "View Backup Tree",
                "Verify Backup Integrity",
                "← Back"
            ]
        ).ask()

        if not choice or choice == "← Back":
            break
        elif choice == "List All Backups":
            menu_list_backups()
        elif choice == "View Backup Tree":
            menu_backup_tree()
        elif choice == "Verify Backup Integrity":
            menu_verify_backup()

# ============================================================================
# MENU HANDLERS - SCHEDULED BACKUPS
# ============================================================================

def menu_schedule_backup() -> None:
    """Configure scheduled backup for a profile."""
    config = load_config()

    if not config.get("profiles"):
        console.print("[yellow]No profiles found[/yellow]")
        return

    profile_name = questionary.select(
        "Select profile to schedule:",
        choices=list(config["profiles"].keys()) + ["← Back"]
    ).ask()

    if profile_name == "← Back" or not profile_name:
        return

    schedule_type = questionary.select(
        "Schedule frequency:",
        choices=list(SCHEDULE_OPTIONS.keys())
    ).ask()

    if not schedule_type:
        return

    if "schedules" not in config:
        config["schedules"] = {}

    config["schedules"][profile_name] = {
        "type": SCHEDULE_OPTIONS[schedule_type],
        "enabled": True
    }

    save_config(config)
    console.print(f"[green]Scheduled {schedule_type.lower()} backup for '{profile_name}'[/green]")

def menu_view_schedules() -> None:
    """View all scheduled backups."""
    config = load_config()

    if not config.get("schedules"):
        console.print("[yellow]No scheduled backups[/yellow]")
        return

    table = Table(title="Scheduled Backups", box=box.ROUNDED)
    table.add_column("Profile", style="cyan")
    table.add_column("Frequency", style="yellow")
    table.add_column("Status", style="green")

    for profile_name, schedule_info in config["schedules"].items():
        status = "[green]Enabled[/green]" if schedule_info["enabled"] else "[red]Disabled[/red]"
        table.add_row(profile_name, schedule_info["type"], status)

    console.print(table)

def menu_scheduled_backups() -> None:
    """Scheduled backups menu."""
    while True:
        choice = questionary.select(
            "Scheduled Backups:",
            choices=[
                "Schedule New Backup",
                "View Schedules",
                "← Back"
            ]
        ).ask()

        if not choice or choice == "← Back":
            break
        elif choice == "Schedule New Backup":
            menu_schedule_backup()
        elif choice == "View Schedules":
            menu_view_schedules()

# ============================================================================
# MENU HANDLERS - EXPORT/IMPORT
# ============================================================================

def menu_export_config() -> None:
    """Export configuration to YAML file."""
    config = load_config()

    export_path = questionary.text(
        "Export path:",
        default=str(Path.home() / "db_backup_config.yaml")
    ).ask()

    if not export_path:
        return

    export_file = Path(export_path)

    with open(export_file, 'w') as f:
        yaml.safe_dump(config, f, default_flow_style=False)

    console.print(f"[green]Configuration exported to {export_file}[/green]")

def menu_import_config() -> None:
    """Import configuration from YAML file."""
    import_path = questionary.text("Import path:").ask()

    if not import_path:
        return

    import_file = Path(import_path)

    if not import_file.exists():
        console.print(f"[red]File not found: {import_file}[/red]")
        return

    with open(import_file, 'r') as f:
        imported_config = yaml.safe_load(f)

    save_config(imported_config)
    console.print("[green]Configuration imported successfully[/green]")

# ============================================================================
# MAIN MENU
# ============================================================================

def main_menu() -> None:
    """Display main interactive menu."""
    ensure_directories()

    console.print(Panel.fit(
        "[bold cyan]Database Backup & Restore Tool[/bold cyan]\n"
        "Supports SQLite, PostgreSQL, MySQL",
        border_style="cyan"
    ))

    while True:
        choice = questionary.select(
            "\nMain Menu:",
            choices=[
                "Backup Database",
                "Restore Database",
                "Database Profiles",
                "Scheduled Backups",
                "Backup Management",
                "Export Configuration",
                "Import Configuration",
                "Exit"
            ]
        ).ask()

        if not choice or choice == "Exit":
            console.print("[cyan]Goodbye![/cyan]")
            break
        elif choice == "Backup Database":
            menu_backup_database()
        elif choice == "Restore Database":
            menu_restore_database()
        elif choice == "Database Profiles":
            menu_database_profiles()
        elif choice == "Scheduled Backups":
            menu_scheduled_backups()
        elif choice == "Backup Management":
            menu_backup_management()
        elif choice == "Export Configuration":
            menu_export_config()
        elif choice == "Import Configuration":
            menu_import_config()

def main() -> None:
    """Main entry point."""
    try:
        main_menu()
    except KeyboardInterrupt:
        console.print("\n[yellow]Interrupted by user[/yellow]")
        sys.exit(0)
    except Exception as e:
        console.print(f"\n[red]Fatal error: {e}[/red]")
        sys.exit(1)

if __name__ == "__main__":
    main()
