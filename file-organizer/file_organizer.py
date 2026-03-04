#!/usr/bin/env python3
"""
Advanced File Organizer CLI
A production-grade tool for organizing, deduplicating, and managing files with undo support.

Features:
- Multiple organization modes (type, date, size, custom rules)
- Dry-run preview with rich tables
- Duplicate detection via file hashing
- Watch mode for real-time organization
- Complete undo/redo system
- Recursive scanning with rich progress feedback
"""

import os
import sys
import json
import shutil
import hashlib
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Tuple, Optional, Set
from dataclasses import dataclass, asdict
from collections import defaultdict
import time

import questionary
from rich.console import Console
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn
from rich.tree import Tree
from rich.panel import Panel
from rich import print as rprint
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

# ============================================================================
# CONSTANTS & CONFIGURATION
# ============================================================================

# Comprehensive file type mappings (50+ extensions)
FILE_TYPE_MAPPINGS = {
    "Documents": [
        ".pdf", ".doc", ".docx", ".txt", ".rtf", ".odt", ".tex", ".wpd",
        ".pages", ".md", ".markdown", ".rst", ".log", ".msg", ".eml"
    ],
    "Images": [
        ".jpg", ".jpeg", ".png", ".gif", ".bmp", ".svg", ".webp", ".ico",
        ".tiff", ".tif", ".psd", ".ai", ".eps", ".raw", ".cr2", ".nef",
        ".heic", ".heif", ".avif"
    ],
    "Videos": [
        ".mp4", ".avi", ".mkv", ".mov", ".wmv", ".flv", ".webm", ".m4v",
        ".mpg", ".mpeg", ".3gp", ".ogv", ".vob", ".ts", ".mts"
    ],
    "Audio": [
        ".mp3", ".wav", ".flac", ".aac", ".ogg", ".wma", ".m4a", ".opus",
        ".aiff", ".ape", ".alac", ".mid", ".midi"
    ],
    "Archives": [
        ".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz", ".tgz",
        ".iso", ".dmg", ".pkg", ".deb", ".rpm"
    ],
    "Code": [
        ".py", ".js", ".ts", ".jsx", ".tsx", ".java", ".c", ".cpp", ".h",
        ".hpp", ".cs", ".go", ".rs", ".rb", ".php", ".swift", ".kt",
        ".r", ".m", ".sh", ".bash", ".zsh", ".sql", ".html", ".css",
        ".scss", ".sass", ".less", ".json", ".xml", ".yaml", ".yml", ".toml"
    ],
    "Data": [
        ".csv", ".xlsx", ".xls", ".db", ".sqlite", ".sqlite3", ".mdb",
        ".accdb", ".plist", ".dat", ".parquet", ".feather", ".hdf5", ".h5"
    ],
    "Fonts": [
        ".ttf", ".otf", ".woff", ".woff2", ".eot", ".fon"
    ],
    "Executables": [
        ".exe", ".app", ".msi", ".apk", ".jar", ".bat", ".cmd", ".com"
    ],
    "Other": []  # Fallback category
}

SIZE_CATEGORIES = {
    "Tiny": (0, 100 * 1024),  # < 100KB
    "Small": (100 * 1024, 1024 * 1024),  # 100KB - 1MB
    "Medium": (1024 * 1024, 100 * 1024 * 1024),  # 1MB - 100MB
    "Large": (100 * 1024 * 1024, 1024 * 1024 * 1024),  # 100MB - 1GB
    "Huge": (1024 * 1024 * 1024, float('inf'))  # > 1GB
}

UNDO_LOG_DIR = Path.home() / ".file_organizer"
UNDO_LOG_FILE = UNDO_LOG_DIR / "undo_log.json"

console = Console()

# ============================================================================
# DATA STRUCTURES
# ============================================================================

@dataclass
class FileOperation:
    """Represents a single file move operation"""
    source: str
    destination: str
    timestamp: str
    file_size: int
    action: str = "move"

    def to_dict(self) -> dict:
        return asdict(self)

@dataclass
class OrganizeStats:
    """Statistics for an organization operation"""
    files_moved: int = 0
    folders_created: int = 0
    duplicates_found: int = 0
    errors: int = 0
    total_size: int = 0

# ============================================================================
# UTILITY FUNCTIONS
# ============================================================================

def get_file_hash(filepath: Path, algorithm: str = "sha256") -> str:
    """
    Calculate hash of a file using specified algorithm.

    Args:
        filepath: Path to the file
        algorithm: Hash algorithm (md5, sha256)

    Returns:
        Hexadecimal hash string
    """
    hash_func = hashlib.new(algorithm)
    try:
        with open(filepath, 'rb') as f:
            for chunk in iter(lambda: f.read(8192), b''):
                hash_func.update(chunk)
        return hash_func.hexdigest()
    except (IOError, PermissionError) as e:
        console.print(f"[red]Error hashing {filepath}: {e}[/red]")
        return ""

def format_size(size_bytes: int) -> str:
    """Convert bytes to human-readable format"""
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if size_bytes < 1024.0:
            return f"{size_bytes:.2f} {unit}"
        size_bytes /= 1024.0
    return f"{size_bytes:.2f} PB"

def get_file_category(filepath: Path) -> str:
    """Determine file category based on extension"""
    ext = filepath.suffix.lower()
    for category, extensions in FILE_TYPE_MAPPINGS.items():
        if ext in extensions:
            return category
    return "Other"

def get_size_category(size_bytes: int) -> str:
    """Determine size category for a file"""
    for category, (min_size, max_size) in SIZE_CATEGORIES.items():
        if min_size <= size_bytes < max_size:
            return category
    return "Other"

def ensure_undo_log_exists() -> None:
    """Create undo log directory and file if they don't exist"""
    UNDO_LOG_DIR.mkdir(parents=True, exist_ok=True)
    if not UNDO_LOG_FILE.exists():
        UNDO_LOG_FILE.write_text("[]")

def load_undo_log() -> List[dict]:
    """Load undo log from disk"""
    ensure_undo_log_exists()
    try:
        return json.loads(UNDO_LOG_FILE.read_text())
    except json.JSONDecodeError:
        return []

def save_undo_log(operations: List[dict]) -> None:
    """Save undo log to disk"""
    ensure_undo_log_exists()
    UNDO_LOG_FILE.write_text(json.dumps(operations, indent=2))

def add_to_undo_log(operations: List[FileOperation]) -> None:
    """Add operations to undo log"""
    log = load_undo_log()
    log.append({
        "timestamp": datetime.now().isoformat(),
        "operations": [op.to_dict() for op in operations]
    })
    save_undo_log(log)

# ============================================================================
# FILE SCANNING & DISCOVERY
# ============================================================================

def scan_directory(
    directory: Path,
    recursive: bool = True,
    show_progress: bool = True
) -> List[Path]:
    """
    Scan directory for files.

    Args:
        directory: Directory to scan
        recursive: Whether to scan subdirectories
        show_progress: Show progress spinner

    Returns:
        List of file paths
    """
    files = []

    if show_progress:
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console
        ) as progress:
            task = progress.add_task("[cyan]Scanning files...", total=None)

            if recursive:
                for root, _, filenames in os.walk(directory):
                    for filename in filenames:
                        files.append(Path(root) / filename)
                        progress.update(task, description=f"[cyan]Scanning files... ({len(files)} found)")
            else:
                for item in directory.iterdir():
                    if item.is_file():
                        files.append(item)
                        progress.update(task, description=f"[cyan]Scanning files... ({len(files)} found)")
    else:
        if recursive:
            for root, _, filenames in os.walk(directory):
                for filename in filenames:
                    files.append(Path(root) / filename)
        else:
            files = [item for item in directory.iterdir() if item.is_file()]

    return files

def find_duplicates(files: List[Path]) -> Dict[str, List[Path]]:
    """
    Find duplicate files by comparing file hashes.

    Args:
        files: List of file paths to check

    Returns:
        Dictionary mapping hash to list of duplicate file paths
    """
    hash_map: Dict[str, List[Path]] = defaultdict(list)

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        console=console
    ) as progress:
        task = progress.add_task("[cyan]Hashing files...", total=len(files))

        for filepath in files:
            try:
                file_hash = get_file_hash(filepath)
                if file_hash:
                    hash_map[file_hash].append(filepath)
                progress.advance(task)
            except Exception as e:
                console.print(f"[red]Error processing {filepath}: {e}[/red]")
                progress.advance(task)

    # Filter to only duplicates (hash appears more than once)
    duplicates = {k: v for k, v in hash_map.items() if len(v) > 1}
    return duplicates

# ============================================================================
# ORGANIZATION LOGIC
# ============================================================================

def organize_by_type(files: List[Path], base_dir: Path) -> List[Tuple[Path, Path]]:
    """
    Generate file operations for organizing by type.

    Args:
        files: List of files to organize
        base_dir: Base directory for organized files

    Returns:
        List of (source, destination) tuples
    """
    operations = []
    for filepath in files:
        category = get_file_category(filepath)
        dest_dir = base_dir / category
        dest_path = dest_dir / filepath.name

        # Handle name conflicts
        counter = 1
        while dest_path.exists() and dest_path != filepath:
            stem = filepath.stem
            suffix = filepath.suffix
            dest_path = dest_dir / f"{stem}_{counter}{suffix}"
            counter += 1

        if dest_path != filepath:  # Don't move if already in place
            operations.append((filepath, dest_path))

    return operations

def organize_by_date(
    files: List[Path],
    base_dir: Path,
    date_type: str = "modified",
    format_type: str = "YYYY-MM"
) -> List[Tuple[Path, Path]]:
    """
    Generate file operations for organizing by date.

    Args:
        files: List of files to organize
        base_dir: Base directory for organized files
        date_type: 'created' or 'modified'
        format_type: 'YYYY-MM' or 'YYYY-MM-DD'

    Returns:
        List of (source, destination) tuples
    """
    operations = []
    for filepath in files:
        try:
            if date_type == "created":
                timestamp = filepath.stat().st_ctime
            else:
                timestamp = filepath.stat().st_mtime

            date_obj = datetime.fromtimestamp(timestamp)

            if format_type == "YYYY-MM":
                date_folder = date_obj.strftime("%Y/%m")
            else:
                date_folder = date_obj.strftime("%Y-%m-%d")

            dest_dir = base_dir / date_folder
            dest_path = dest_dir / filepath.name

            # Handle name conflicts
            counter = 1
            while dest_path.exists() and dest_path != filepath:
                stem = filepath.stem
                suffix = filepath.suffix
                dest_path = dest_dir / f"{stem}_{counter}{suffix}"
                counter += 1

            if dest_path != filepath:
                operations.append((filepath, dest_path))
        except Exception as e:
            console.print(f"[red]Error processing {filepath}: {e}[/red]")

    return operations

def organize_by_size(files: List[Path], base_dir: Path) -> List[Tuple[Path, Path]]:
    """
    Generate file operations for organizing by size.

    Args:
        files: List of files to organize
        base_dir: Base directory for organized files

    Returns:
        List of (source, destination) tuples
    """
    operations = []
    for filepath in files:
        try:
            size = filepath.stat().st_size
            category = get_size_category(size)
            dest_dir = base_dir / category
            dest_path = dest_dir / filepath.name

            # Handle name conflicts
            counter = 1
            while dest_path.exists() and dest_path != filepath:
                stem = filepath.stem
                suffix = filepath.suffix
                dest_path = dest_dir / f"{stem}_{counter}{suffix}"
                counter += 1

            if dest_path != filepath:
                operations.append((filepath, dest_path))
        except Exception as e:
            console.print(f"[red]Error processing {filepath}: {e}[/red]")

    return operations

def organize_by_custom_rules(
    files: List[Path],
    base_dir: Path,
    config_file: Path
) -> List[Tuple[Path, Path]]:
    """
    Organize files based on custom JSON rules.

    Config format:
    [
        {"pattern": "*.txt", "destination": "Text Files", "priority": 1},
        {"pattern": "report_*", "destination": "Reports", "priority": 2}
    ]

    Args:
        files: List of files to organize
        base_dir: Base directory for organized files
        config_file: Path to JSON config file

    Returns:
        List of (source, destination) tuples
    """
    try:
        rules = json.loads(config_file.read_text())
        # Sort by priority (higher priority first)
        rules.sort(key=lambda x: x.get("priority", 0), reverse=True)
    except Exception as e:
        console.print(f"[red]Error loading config: {e}[/red]")
        return []

    operations = []
    for filepath in files:
        matched = False
        for rule in rules:
            pattern = rule.get("pattern", "")
            destination = rule.get("destination", "Other")

            if filepath.match(pattern):
                dest_dir = base_dir / destination
                dest_path = dest_dir / filepath.name

                # Handle name conflicts
                counter = 1
                while dest_path.exists() and dest_path != filepath:
                    stem = filepath.stem
                    suffix = filepath.suffix
                    dest_path = dest_dir / f"{stem}_{counter}{suffix}"
                    counter += 1

                if dest_path != filepath:
                    operations.append((filepath, dest_path))
                matched = True
                break

        # If no rule matched, put in "Other"
        if not matched:
            dest_dir = base_dir / "Other"
            dest_path = dest_dir / filepath.name
            counter = 1
            while dest_path.exists() and dest_path != filepath:
                stem = filepath.stem
                suffix = filepath.suffix
                dest_path = dest_dir / f"{stem}_{counter}{suffix}"
                counter += 1
            if dest_path != filepath:
                operations.append((filepath, dest_path))

    return operations

def flatten_directory(files: List[Path], base_dir: Path) -> List[Tuple[Path, Path]]:
    """
    Move all files to a single flat directory.

    Args:
        files: List of files to flatten
        base_dir: Destination directory

    Returns:
        List of (source, destination) tuples
    """
    operations = []
    for filepath in files:
        dest_path = base_dir / filepath.name

        # Handle name conflicts
        counter = 1
        while dest_path.exists() and dest_path != filepath:
            stem = filepath.stem
            suffix = filepath.suffix
            dest_path = base_dir / f"{stem}_{counter}{suffix}"
            counter += 1

        if dest_path != filepath:
            operations.append((filepath, dest_path))

    return operations

# ============================================================================
# EXECUTION & PREVIEW
# ============================================================================

def preview_operations(operations: List[Tuple[Path, Path]]) -> None:
    """Display operations in a rich table"""
    if not operations:
        console.print("[yellow]No operations to preview.[/yellow]")
        return

    table = Table(title="📋 Dry Run Preview", show_header=True, header_style="bold cyan")
    table.add_column("Source", style="dim", width=40)
    table.add_column("Destination", style="green", width=40)
    table.add_column("Size", justify="right", style="yellow")
    table.add_column("Action", justify="center", style="magenta")

    for source, dest in operations[:100]:  # Limit to 100 for readability
        try:
            size = format_size(source.stat().st_size)
            table.add_row(
                str(source),
                str(dest),
                size,
                "MOVE"
            )
        except Exception:
            table.add_row(str(source), str(dest), "N/A", "MOVE")

    if len(operations) > 100:
        console.print(f"\n[dim]... and {len(operations) - 100} more operations[/dim]")

    console.print(table)
    console.print(f"\n[bold]Total operations: {len(operations)}[/bold]")

def execute_operations(
    operations: List[Tuple[Path, Path]],
    dry_run: bool = False
) -> Tuple[OrganizeStats, List[FileOperation]]:
    """
    Execute file move operations.

    Args:
        operations: List of (source, destination) tuples
        dry_run: If True, only simulate the operations

    Returns:
        Tuple of (statistics, file operations for undo log)
    """
    stats = OrganizeStats()
    file_ops = []
    created_dirs: Set[Path] = set()

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        console=console
    ) as progress:
        task = progress.add_task("[cyan]Processing files...", total=len(operations))

        for source, dest in operations:
            try:
                if not dry_run:
                    # Create destination directory if needed
                    dest_dir = dest.parent
                    if dest_dir not in created_dirs:
                        dest_dir.mkdir(parents=True, exist_ok=True)
                        created_dirs.add(dest_dir)
                        stats.folders_created += 1

                    # Move the file
                    shutil.move(str(source), str(dest))

                    # Record operation for undo
                    file_ops.append(FileOperation(
                        source=str(source),
                        destination=str(dest),
                        timestamp=datetime.now().isoformat(),
                        file_size=dest.stat().st_size,
                        action="move"
                    ))

                stats.files_moved += 1
                stats.total_size += source.stat().st_size if source.exists() else 0

            except Exception as e:
                console.print(f"[red]Error moving {source} to {dest}: {e}[/red]")
                stats.errors += 1

            progress.advance(task)

    return stats, file_ops

def show_directory_tree(base_dir: Path, max_depth: int = 3) -> None:
    """Display directory tree structure"""
    tree = Tree(f"📁 {base_dir}", guide_style="bold bright_blue")

    def add_to_tree(directory: Path, parent_tree: Tree, depth: int = 0):
        if depth >= max_depth:
            return

        try:
            items = sorted(directory.iterdir(), key=lambda x: (not x.is_dir(), x.name))
            for item in items[:50]:  # Limit items per level
                if item.is_dir():
                    branch = parent_tree.add(f"📁 {item.name}", guide_style="dim")
                    add_to_tree(item, branch, depth + 1)
                else:
                    parent_tree.add(f"📄 {item.name}", guide_style="dim")
        except PermissionError:
            parent_tree.add("[red]Permission Denied[/red]")

    add_to_tree(base_dir, tree)
    console.print(tree)

# ============================================================================
# DUPLICATE HANDLING
# ============================================================================

def handle_duplicates(duplicates: Dict[str, List[Path]], base_dir: Path) -> OrganizeStats:
    """
    Interactive duplicate file handling.

    Args:
        duplicates: Dictionary of hash -> list of duplicate files
        base_dir: Base directory for moving duplicates

    Returns:
        Statistics about duplicate handling
    """
    stats = OrganizeStats()
    duplicates_dir = base_dir / "_duplicates"
    duplicates_dir.mkdir(parents=True, exist_ok=True)

    console.print(f"\n[bold yellow]Found {len(duplicates)} groups of duplicate files[/bold yellow]\n")

    for hash_val, files in duplicates.items():
        # Show duplicates in table
        table = Table(title=f"Duplicate Group (Hash: {hash_val[:16]}...)", show_header=True)
        table.add_column("#", justify="right", style="cyan")
        table.add_column("Path", style="yellow")
        table.add_column("Size", justify="right")
        table.add_column("Modified", style="dim")

        for idx, filepath in enumerate(files, 1):
            stat = filepath.stat()
            table.add_row(
                str(idx),
                str(filepath),
                format_size(stat.st_size),
                datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S")
            )

        console.print(table)

        # Ask user what to do
        action = questionary.select(
            "What would you like to do with these duplicates?",
            choices=[
                "Keep newest, move others to _duplicates",
                "Keep oldest, move others to _duplicates",
                "Keep largest, move others to _duplicates",
                "Skip this group",
                "Interactive (choose per file)"
            ]
        ).ask()

        if action == "Skip this group":
            continue

        files_to_keep = []

        if action == "Keep newest, move others to _duplicates":
            newest = max(files, key=lambda f: f.stat().st_mtime)
            files_to_keep = [newest]
        elif action == "Keep oldest, move others to _duplicates":
            oldest = min(files, key=lambda f: f.stat().st_mtime)
            files_to_keep = [oldest]
        elif action == "Keep largest, move others to _duplicates":
            largest = max(files, key=lambda f: f.stat().st_size)
            files_to_keep = [largest]
        elif action == "Interactive (choose per file)":
            selected = questionary.checkbox(
                "Select files to KEEP (others will be moved to _duplicates):",
                choices=[str(f) for f in files]
            ).ask()
            files_to_keep = [Path(p) for p in selected]

        # Move duplicates
        for filepath in files:
            if filepath not in files_to_keep:
                try:
                    dest = duplicates_dir / filepath.name
                    counter = 1
                    while dest.exists():
                        stem = filepath.stem
                        suffix = filepath.suffix
                        dest = duplicates_dir / f"{stem}_{counter}{suffix}"
                        counter += 1

                    shutil.move(str(filepath), str(dest))
                    console.print(f"[dim]Moved {filepath.name} to _duplicates[/dim]")
                    stats.duplicates_found += 1
                except Exception as e:
                    console.print(f"[red]Error moving {filepath}: {e}[/red]")
                    stats.errors += 1

    return stats

# ============================================================================
# UNDO SYSTEM
# ============================================================================

def undo_last_operation() -> None:
    """Undo the last file organization operation"""
    log = load_undo_log()

    if not log:
        console.print("[yellow]No operations to undo.[/yellow]")
        return

    last_operation = log[-1]
    timestamp = last_operation["timestamp"]
    operations = last_operation["operations"]

    console.print(f"\n[bold]Undoing operation from {timestamp}[/bold]")
    console.print(f"[dim]Operations to reverse: {len(operations)}[/dim]\n")

    confirm = questionary.confirm(
        f"Are you sure you want to undo {len(operations)} file moves?"
    ).ask()

    if not confirm:
        console.print("[yellow]Undo cancelled.[/yellow]")
        return

    success_count = 0
    error_count = 0

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        console=console
    ) as progress:
        task = progress.add_task("[cyan]Undoing operations...", total=len(operations))

        for op in reversed(operations):
            try:
                source = Path(op["source"])
                destination = Path(op["destination"])

                # Verify destination still exists
                if not destination.exists():
                    console.print(f"[red]Cannot undo: {destination} no longer exists[/red]")
                    error_count += 1
                    progress.advance(task)
                    continue

                # Move back to original location
                source.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(destination), str(source))
                success_count += 1

            except Exception as e:
                console.print(f"[red]Error undoing operation: {e}[/red]")
                error_count += 1

            progress.advance(task)

    # Remove from log
    log.pop()
    save_undo_log(log)

    console.print(f"\n[green]✓ Successfully undone: {success_count} operations[/green]")
    if error_count > 0:
        console.print(f"[red]✗ Errors: {error_count}[/red]")

def show_undo_history() -> None:
    """Display undo history"""
    log = load_undo_log()

    if not log:
        console.print("[yellow]No undo history available.[/yellow]")
        return

    table = Table(title="Undo History", show_header=True, header_style="bold cyan")
    table.add_column("#", justify="right", style="cyan")
    table.add_column("Timestamp", style="yellow")
    table.add_column("Operations", justify="right", style="green")

    for idx, entry in enumerate(reversed(log), 1):
        table.add_row(
            str(idx),
            entry["timestamp"],
            str(len(entry["operations"]))
        )

    console.print(table)

# ============================================================================
# WATCH MODE
# ============================================================================

class FileOrganizerHandler(FileSystemEventHandler):
    """Handler for watchdog file system events"""

    def __init__(self, base_dir: Path, organization_mode: str):
        self.base_dir = base_dir
        self.organization_mode = organization_mode
        super().__init__()

    def on_created(self, event):
        if event.is_directory:
            return

        filepath = Path(event.src_path)
        console.print(f"[cyan]New file detected: {filepath.name}[/cyan]")

        # Organize based on mode
        if self.organization_mode == "type":
            operations = organize_by_type([filepath], self.base_dir)
        elif self.organization_mode == "size":
            operations = organize_by_size([filepath], self.base_dir)
        else:
            return

        if operations:
            try:
                stats, _ = execute_operations(operations, dry_run=False)
                console.print(f"[green]✓ Organized {filepath.name}[/green]")
            except Exception as e:
                console.print(f"[red]Error organizing {filepath.name}: {e}[/red]")

def watch_directory(directory: Path, organization_mode: str) -> None:
    """
    Watch directory for new files and auto-organize them.

    Args:
        directory: Directory to watch
        organization_mode: Mode for organizing files ('type' or 'size')
    """
    console.print(f"\n[bold green]👀 Watching {directory} for new files...[/bold green]")
    console.print("[dim]Press Ctrl+C to stop[/dim]\n")

    event_handler = FileOrganizerHandler(directory, organization_mode)
    observer = Observer()
    observer.schedule(event_handler, str(directory), recursive=False)
    observer.start()

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
        console.print("\n[yellow]Stopping watch mode...[/yellow]")

    observer.join()

# ============================================================================
# MAIN INTERACTIVE FLOW
# ============================================================================

def main():
    """Main entry point for the file organizer CLI"""
    console.print(Panel.fit(
        "[bold cyan]Advanced File Organizer[/bold cyan]\n"
        "[dim]Organize, deduplicate, and manage files with ease[/dim]",
        border_style="cyan"
    ))

    # Main menu
    action = questionary.select(
        "What would you like to do?",
        choices=[
            "Organize files",
            "Find duplicates",
            "Watch directory (auto-organize)",
            "Undo last operation",
            "View undo history",
            "Exit"
        ]
    ).ask()

    if action == "Exit":
        console.print("[cyan]Goodbye![/cyan]")
        return

    if action == "Undo last operation":
        undo_last_operation()
        return

    if action == "View undo history":
        show_undo_history()
        return

    # Get source directory
    source_dir_str = questionary.path(
        "Select source directory:",
        only_directories=True,
        default=str(Path.cwd())
    ).ask()

    source_dir = Path(source_dir_str).resolve()

    if not source_dir.exists() or not source_dir.is_dir():
        console.print("[red]Invalid directory path.[/red]")
        return

    # Scan directory
    recursive = questionary.confirm(
        "Scan subdirectories recursively?",
        default=True
    ).ask()

    files = scan_directory(source_dir, recursive=recursive)
    console.print(f"\n[green]Found {len(files)} files[/green]\n")

    if not files:
        console.print("[yellow]No files found.[/yellow]")
        return

    # Handle different actions
    if action == "Find duplicates":
        duplicates = find_duplicates(files)

        if not duplicates:
            console.print("[green]No duplicates found![/green]")
            return

        stats = handle_duplicates(duplicates, source_dir)
        console.print(f"\n[bold green]✓ Processed {stats.duplicates_found} duplicate files[/bold green]")

    elif action == "Watch directory (auto-organize)":
        mode = questionary.select(
            "Organization mode for new files:",
            choices=["By Type", "By Size"]
        ).ask()

        mode_key = "type" if mode == "By Type" else "size"
        watch_directory(source_dir, mode_key)

    elif action == "Organize files":
        # Select organization mode
        mode = questionary.select(
            "How would you like to organize files?",
            choices=[
                "By Type (Documents, Images, Videos, etc.)",
                "By Date (created/modified)",
                "By Size (Tiny, Small, Medium, Large, Huge)",
                "By Custom Rules (JSON config)",
                "Flatten (move all to one directory)"
            ]
        ).ask()

        operations = []

        if mode == "By Type (Documents, Images, Videos, etc.)":
            operations = organize_by_type(files, source_dir)

        elif mode == "By Date (created/modified)":
            date_type = questionary.select(
                "Use which date?",
                choices=["Modified date", "Created date"]
            ).ask()

            format_type = questionary.select(
                "Date folder format?",
                choices=["YYYY/MM", "YYYY-MM-DD"]
            ).ask()

            operations = organize_by_date(
                files,
                source_dir,
                date_type="created" if "Created" in date_type else "modified",
                format_type=format_type
            )

        elif mode == "By Size (Tiny, Small, Medium, Large, Huge)":
            operations = organize_by_size(files, source_dir)

        elif mode == "By Custom Rules (JSON config)":
            config_path_str = questionary.path(
                "Path to JSON config file:",
                validate=lambda x: Path(x).exists() or "File does not exist"
            ).ask()

            config_path = Path(config_path_str)
            operations = organize_by_custom_rules(files, source_dir, config_path)

        elif mode == "Flatten (move all to one directory)":
            operations = flatten_directory(files, source_dir)

        if not operations:
            console.print("[yellow]No operations to perform.[/yellow]")
            return

        # Dry run preview
        console.print("\n")
        preview_operations(operations)

        # Confirm execution
        console.print("\n")
        execute = questionary.confirm(
            "Execute these operations?",
            default=False
        ).ask()

        if not execute:
            console.print("[yellow]Operation cancelled.[/yellow]")
            return

        # Execute
        stats, file_ops = execute_operations(operations, dry_run=False)

        # Save to undo log
        if file_ops:
            add_to_undo_log(file_ops)

        # Show summary
        console.print("\n")
        summary_table = Table(title="📊 Operation Summary", show_header=True, header_style="bold green")
        summary_table.add_column("Metric", style="cyan")
        summary_table.add_column("Value", justify="right", style="yellow")

        summary_table.add_row("Files Moved", str(stats.files_moved))
        summary_table.add_row("Folders Created", str(stats.folders_created))
        summary_table.add_row("Total Size", format_size(stats.total_size))
        summary_table.add_row("Errors", str(stats.errors))

        console.print(summary_table)

        # Show directory tree
        console.print("\n")
        show_tree = questionary.confirm(
            "Show directory tree?",
            default=True
        ).ask()

        if show_tree:
            console.print("\n")
            show_directory_tree(source_dir)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        console.print("\n[yellow]Operation cancelled by user.[/yellow]")
        sys.exit(0)
    except Exception as e:
        console.print(f"\n[red]Unexpected error: {e}[/red]")
        sys.exit(1)
