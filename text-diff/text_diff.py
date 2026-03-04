#!/usr/bin/env python3
"""
Interactive Text File Comparison and Merge Tool

A comprehensive CLI tool for comparing text files with multiple diff modes,
interactive merging, directory comparison, and patch generation.

Features:
- Side-by-side diff display with color coding
- Inline/unified diff output
- Word-level and character-level diffs
- Interactive merge with conflict resolution
- Directory comparison and recursive diff
- Patch generation and application
- Three-way merge support
- Syntax-aware highlighting
- Configurable ignore options
"""

import os
import sys
import difflib
import re
from pathlib import Path
from typing import List, Tuple, Dict, Optional, Set
from dataclasses import dataclass
from enum import Enum

import questionary
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.columns import Columns
from rich.tree import Tree
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.syntax import Syntax
from rich.markdown import Markdown
from rich import box

# ============================================================================
# CONSTANTS AND CONFIGURATION
# ============================================================================

CONSOLE = Console()

# Color scheme for diff highlighting
COLORS = {
    'added': 'green',
    'removed': 'red',
    'modified': 'yellow',
    'unchanged': 'white',
    'context': 'dim white',
    'line_number': 'cyan',
    'header': 'bold blue',
    'conflict': 'bold magenta'
}

# Default configuration
CONTEXT_DEFAULT = 3
MAX_LINE_WIDTH = 80
ENCODING_OPTIONS = ['utf-8', 'latin-1', 'ascii', 'utf-16']

# Ignore patterns for directory diff
DEFAULT_IGNORE_PATTERNS = {
    '.git', '__pycache__', '*.pyc', '*.pyo', '*.pyd',
    '.DS_Store', 'node_modules', '.venv', 'venv',
    '*.egg-info', 'dist', 'build', '.pytest_cache'
}

# Comment markers for different file types
COMMENT_MARKERS = {
    '.py': '#',
    '.js': '//',
    '.java': '//',
    '.c': '//',
    '.cpp': '//',
    '.sh': '#',
    '.rb': '#',
    '.yaml': '#',
    '.yml': '#',
    '.xml': '<!--',
    '.html': '<!--'
}

# Syntax highlighting file extensions
SYNTAX_LANGUAGES = {
    '.py': 'python',
    '.js': 'javascript',
    '.java': 'java',
    '.c': 'c',
    '.cpp': 'cpp',
    '.json': 'json',
    '.yaml': 'yaml',
    '.yml': 'yaml',
    '.xml': 'xml',
    '.html': 'html',
    '.css': 'css',
    '.sh': 'bash',
    '.sql': 'sql'
}

# ============================================================================
# DATA STRUCTURES
# ============================================================================

class DiffMode(Enum):
    """Enumeration of available diff display modes"""
    SIDE_BY_SIDE = "side_by_side"
    INLINE = "inline"
    WORD_LEVEL = "word_level"
    CHAR_LEVEL = "char_level"
    UNIFIED = "unified"


class ChangeType(Enum):
    """Type of change in a diff"""
    ADDED = "added"
    REMOVED = "removed"
    MODIFIED = "modified"
    UNCHANGED = "unchanged"


@dataclass
class DiffLine:
    """Represents a single line in a diff"""
    line_num_left: Optional[int]
    line_num_right: Optional[int]
    content_left: str
    content_right: str
    change_type: ChangeType


@dataclass
class DiffConfig:
    """Configuration for diff operations"""
    ignore_whitespace: bool = False
    ignore_case: bool = False
    ignore_blank_lines: bool = False
    ignore_comments: bool = False
    context_lines: int = CONTEXT_DEFAULT
    show_line_numbers: bool = True
    syntax_highlight: bool = True
    comment_marker: str = '#'


@dataclass
class FileComparison:
    """Results of comparing two files"""
    file1: Path
    file2: Path
    lines_added: int
    lines_removed: int
    lines_modified: int
    lines_unchanged: int
    similarity_ratio: float
    diff_lines: List[DiffLine]


@dataclass
class DirectoryDiff:
    """Results of comparing two directories"""
    only_in_left: Set[Path]
    only_in_right: Set[Path]
    different_files: Set[Path]
    identical_files: Set[Path]
    common_dirs: Set[Path]


# ============================================================================
# FILE UTILITIES
# ============================================================================

def read_file_safe(filepath: Path, config: DiffConfig) -> Optional[List[str]]:
    """
    Safely read a file with multiple encoding attempts and error handling.

    Args:
        filepath: Path to the file
        config: Diff configuration settings

    Returns:
        List of lines or None if file cannot be read
    """
    if not filepath.exists():
        CONSOLE.print(f"[red]Error: File not found: {filepath}[/red]")
        return None

    # Check if binary file
    try:
        with open(filepath, 'rb') as f:
            chunk = f.read(8192)
            if b'\x00' in chunk:
                CONSOLE.print(f"[yellow]Warning: Skipping binary file: {filepath}[/yellow]")
                return None
    except Exception as e:
        CONSOLE.print(f"[red]Error reading {filepath}: {e}[/red]")
        return None

    # Try different encodings
    for encoding in ENCODING_OPTIONS:
        try:
            with open(filepath, 'r', encoding=encoding) as f:
                lines = f.readlines()

            # Apply preprocessing based on config
            processed_lines = []
            for line in lines:
                # Remove trailing whitespace/newlines for processing
                line = line.rstrip('\n\r')

                # Apply ignore options
                if config.ignore_blank_lines and not line.strip():
                    continue

                if config.ignore_comments and line.strip().startswith(config.comment_marker):
                    continue

                if config.ignore_whitespace:
                    line = ' '.join(line.split())

                if config.ignore_case:
                    line = line.lower()

                processed_lines.append(line)

            return processed_lines

        except (UnicodeDecodeError, LookupError):
            continue

    CONSOLE.print(f"[red]Error: Could not decode file with any supported encoding: {filepath}[/red]")
    return None


def is_ignored(path: Path, ignore_patterns: Set[str]) -> bool:
    """
    Check if a path matches any ignore pattern.

    Args:
        path: Path to check
        ignore_patterns: Set of glob-style patterns

    Returns:
        True if path should be ignored
    """
    for pattern in ignore_patterns:
        # Simple glob matching
        if pattern.startswith('*'):
            if str(path).endswith(pattern[1:]):
                return True
        elif path.name == pattern:
            return True
    return False


def get_syntax_language(filepath: Path) -> Optional[str]:
    """
    Determine syntax highlighting language from file extension.

    Args:
        filepath: Path to file

    Returns:
        Language name for rich.syntax or None
    """
    suffix = filepath.suffix.lower()
    return SYNTAX_LANGUAGES.get(suffix)


# ============================================================================
# DIFF ALGORITHMS
# ============================================================================

def compute_diff(lines1: List[str], lines2: List[str], config: DiffConfig) -> List[DiffLine]:
    """
    Compute line-by-line diff using Python's difflib.

    Args:
        lines1: Lines from first file
        lines2: Lines from second file
        config: Diff configuration

    Returns:
        List of DiffLine objects representing the comparison
    """
    diff_lines = []

    # Use SequenceMatcher for detailed diff
    matcher = difflib.SequenceMatcher(None, lines1, lines2)

    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == 'equal':
            # Unchanged lines - apply context filtering if needed
            for idx in range(i1, i2):
                diff_lines.append(DiffLine(
                    line_num_left=idx + 1,
                    line_num_right=j1 + (idx - i1) + 1,
                    content_left=lines1[idx],
                    content_right=lines2[j1 + (idx - i1)],
                    change_type=ChangeType.UNCHANGED
                ))

        elif tag == 'delete':
            # Lines only in file1
            for idx in range(i1, i2):
                diff_lines.append(DiffLine(
                    line_num_left=idx + 1,
                    line_num_right=None,
                    content_left=lines1[idx],
                    content_right='',
                    change_type=ChangeType.REMOVED
                ))

        elif tag == 'insert':
            # Lines only in file2
            for idx in range(j1, j2):
                diff_lines.append(DiffLine(
                    line_num_left=None,
                    line_num_right=idx + 1,
                    content_left='',
                    content_right=lines2[idx],
                    change_type=ChangeType.ADDED
                ))

        elif tag == 'replace':
            # Lines modified - mark as changed
            max_lines = max(i2 - i1, j2 - j1)
            for idx in range(max_lines):
                left_idx = i1 + idx if idx < (i2 - i1) else None
                right_idx = j1 + idx if idx < (j2 - j1) else None

                diff_lines.append(DiffLine(
                    line_num_left=left_idx + 1 if left_idx is not None else None,
                    line_num_right=right_idx + 1 if right_idx is not None else None,
                    content_left=lines1[left_idx] if left_idx is not None else '',
                    content_right=lines2[right_idx] if right_idx is not None else '',
                    change_type=ChangeType.MODIFIED
                ))

    return diff_lines


def compute_word_diff(line1: str, line2: str) -> Tuple[str, str]:
    """
    Compute word-level diff within two lines.

    Args:
        line1: First line
        line2: Second line

    Returns:
        Tuple of (formatted_line1, formatted_line2) with markup
    """
    words1 = line1.split()
    words2 = line2.split()

    matcher = difflib.SequenceMatcher(None, words1, words2)

    formatted1 = []
    formatted2 = []

    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == 'equal':
            formatted1.extend(words1[i1:i2])
            formatted2.extend(words2[j1:j2])
        elif tag == 'delete':
            formatted1.extend([f'[red]{w}[/red]' for w in words1[i1:i2]])
        elif tag == 'insert':
            formatted2.extend([f'[green]{w}[/green]' for w in words2[j1:j2]])
        elif tag == 'replace':
            formatted1.extend([f'[yellow]{w}[/yellow]' for w in words1[i1:i2]])
            formatted2.extend([f'[yellow]{w}[/yellow]' for w in words2[j1:j2]])

    return ' '.join(formatted1), ' '.join(formatted2)


def compute_char_diff(str1: str, str2: str) -> Tuple[str, str]:
    """
    Compute character-level diff within two strings.

    Args:
        str1: First string
        str2: Second string

    Returns:
        Tuple of (formatted_str1, formatted_str2) with character-level markup
    """
    matcher = difflib.SequenceMatcher(None, str1, str2)

    formatted1 = []
    formatted2 = []

    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == 'equal':
            formatted1.append(str1[i1:i2])
            formatted2.append(str2[j1:j2])
        elif tag == 'delete':
            formatted1.append(f'[red on red]{str1[i1:i2]}[/red on red]')
        elif tag == 'insert':
            formatted2.append(f'[green on green]{str2[j1:j2]}[/green on green]')
        elif tag == 'replace':
            formatted1.append(f'[yellow]{str1[i1:i2]}[/yellow]')
            formatted2.append(f'[yellow]{str2[j1:j2]}[/yellow]')

    return ''.join(formatted1), ''.join(formatted2)


def apply_context_filter(diff_lines: List[DiffLine], context: int) -> List[DiffLine]:
    """
    Filter diff to show only context lines around changes.

    Args:
        diff_lines: Full diff output
        context: Number of context lines to show

    Returns:
        Filtered diff with context
    """
    if context < 0:
        return diff_lines

    # Find all change indices
    change_indices = [
        i for i, line in enumerate(diff_lines)
        if line.change_type != ChangeType.UNCHANGED
    ]

    if not change_indices:
        return []

    # Build set of indices to include
    include_indices = set()
    for idx in change_indices:
        for offset in range(-context, context + 1):
            target = idx + offset
            if 0 <= target < len(diff_lines):
                include_indices.add(target)

    # Return filtered lines with separators
    filtered = []
    last_idx = -1
    for idx in sorted(include_indices):
        if last_idx >= 0 and idx > last_idx + 1:
            # Add separator marker
            filtered.append(DiffLine(
                line_num_left=None,
                line_num_right=None,
                content_left='...',
                content_right='...',
                change_type=ChangeType.UNCHANGED
            ))
        filtered.append(diff_lines[idx])
        last_idx = idx

    return filtered


# ============================================================================
# DIFF DISPLAY
# ============================================================================

def display_side_by_side(comparison: FileComparison, config: DiffConfig) -> None:
    """
    Display diff in side-by-side format with color coding.

    Args:
        comparison: FileComparison object with diff data
        config: Display configuration
    """
    table = Table(
        title=f"Side-by-Side Diff: {comparison.file1.name} vs {comparison.file2.name}",
        box=box.ROUNDED,
        show_header=True,
        header_style="bold cyan"
    )

    if config.show_line_numbers:
        table.add_column("L#", style="dim", width=5)
    table.add_column(str(comparison.file1.name), style="", width=60)

    if config.show_line_numbers:
        table.add_column("R#", style="dim", width=5)
    table.add_column(str(comparison.file2.name), style="", width=60)

    # Apply context filtering
    diff_lines = comparison.diff_lines
    if config.context_lines >= 0:
        diff_lines = apply_context_filter(diff_lines, config.context_lines)

    for line in diff_lines:
        # Determine styling based on change type
        if line.change_type == ChangeType.ADDED:
            left_style = ""
            right_style = "green"
            left_content = ""
            right_content = line.content_right
        elif line.change_type == ChangeType.REMOVED:
            left_style = "red"
            right_style = ""
            left_content = line.content_left
            right_content = ""
        elif line.change_type == ChangeType.MODIFIED:
            left_style = "yellow"
            right_style = "yellow"
            left_content = line.content_left
            right_content = line.content_right
        else:
            left_style = "dim"
            right_style = "dim"
            left_content = line.content_left
            right_content = line.content_right

        # Truncate long lines
        if len(left_content) > MAX_LINE_WIDTH:
            left_content = left_content[:MAX_LINE_WIDTH - 3] + "..."
        if len(right_content) > MAX_LINE_WIDTH:
            right_content = right_content[:MAX_LINE_WIDTH - 3] + "..."

        if config.show_line_numbers:
            table.add_row(
                str(line.line_num_left) if line.line_num_left else "",
                f"[{left_style}]{left_content}[/{left_style}]",
                str(line.line_num_right) if line.line_num_right else "",
                f"[{right_style}]{right_content}[/{right_style}]"
            )
        else:
            table.add_row(
                f"[{left_style}]{left_content}[/{left_style}]",
                f"[{right_style}]{right_content}[/{right_style}]"
            )

    CONSOLE.print(table)
    display_statistics(comparison)


def display_inline_diff(comparison: FileComparison, config: DiffConfig) -> None:
    """
    Display diff in inline unified format with +/- markers.

    Args:
        comparison: FileComparison object
        config: Display configuration
    """
    CONSOLE.print(f"\n[bold blue]--- {comparison.file1}[/bold blue]")
    CONSOLE.print(f"[bold blue]+++ {comparison.file2}[/bold blue]\n")

    diff_lines = comparison.diff_lines
    if config.context_lines >= 0:
        diff_lines = apply_context_filter(diff_lines, config.context_lines)

    for line in diff_lines:
        if line.change_type == ChangeType.REMOVED:
            CONSOLE.print(f"[red]- {line.content_left}[/red]")
        elif line.change_type == ChangeType.ADDED:
            CONSOLE.print(f"[green]+ {line.content_right}[/green]")
        elif line.change_type == ChangeType.MODIFIED:
            CONSOLE.print(f"[red]- {line.content_left}[/red]")
            CONSOLE.print(f"[green]+ {line.content_right}[/green]")
        else:
            CONSOLE.print(f"  {line.content_left}")

    display_statistics(comparison)


def display_word_diff(comparison: FileComparison, config: DiffConfig) -> None:
    """
    Display word-level diff highlighting.

    Args:
        comparison: FileComparison object
        config: Display configuration
    """
    CONSOLE.print(f"\n[bold blue]Word-Level Diff: {comparison.file1.name} vs {comparison.file2.name}[/bold blue]\n")

    diff_lines = comparison.diff_lines
    if config.context_lines >= 0:
        diff_lines = apply_context_filter(diff_lines, config.context_lines)

    for line in diff_lines:
        if line.change_type == ChangeType.MODIFIED and line.content_left and line.content_right:
            formatted_left, formatted_right = compute_word_diff(line.content_left, line.content_right)
            CONSOLE.print(f"[dim]L{line.line_num_left}:[/dim] {formatted_left}")
            CONSOLE.print(f"[dim]R{line.line_num_right}:[/dim] {formatted_right}")
            CONSOLE.print()
        elif line.change_type == ChangeType.REMOVED:
            CONSOLE.print(f"[red]- {line.content_left}[/red]")
        elif line.change_type == ChangeType.ADDED:
            CONSOLE.print(f"[green]+ {line.content_right}[/green]")
        else:
            CONSOLE.print(f"  {line.content_left}")

    display_statistics(comparison)


def display_char_diff(comparison: FileComparison, config: DiffConfig) -> None:
    """
    Display character-level diff highlighting.

    Args:
        comparison: FileComparison object
        config: Display configuration
    """
    CONSOLE.print(f"\n[bold blue]Character-Level Diff: {comparison.file1.name} vs {comparison.file2.name}[/bold blue]\n")

    diff_lines = comparison.diff_lines
    if config.context_lines >= 0:
        diff_lines = apply_context_filter(diff_lines, config.context_lines)

    for line in diff_lines:
        if line.change_type == ChangeType.MODIFIED and line.content_left and line.content_right:
            formatted_left, formatted_right = compute_char_diff(line.content_left, line.content_right)
            CONSOLE.print(f"[dim]L{line.line_num_left}:[/dim] {formatted_left}")
            CONSOLE.print(f"[dim]R{line.line_num_right}:[/dim] {formatted_right}")
            CONSOLE.print()
        elif line.change_type == ChangeType.REMOVED:
            CONSOLE.print(f"[red]- {line.content_left}[/red]")
        elif line.change_type == ChangeType.ADDED:
            CONSOLE.print(f"[green]+ {line.content_right}[/green]")

    display_statistics(comparison)


def display_statistics(comparison: FileComparison) -> None:
    """
    Display diff statistics panel.

    Args:
        comparison: FileComparison object
    """
    stats = Table(show_header=False, box=box.SIMPLE)
    stats.add_column("Metric", style="bold")
    stats.add_column("Value", style="cyan")

    total_changes = comparison.lines_added + comparison.lines_removed + comparison.lines_modified

    stats.add_row("Lines Added", f"[green]{comparison.lines_added}[/green]")
    stats.add_row("Lines Removed", f"[red]{comparison.lines_removed}[/red]")
    stats.add_row("Lines Modified", f"[yellow]{comparison.lines_modified}[/yellow]")
    stats.add_row("Lines Unchanged", str(comparison.lines_unchanged))
    stats.add_row("Total Changes", str(total_changes))
    stats.add_row("Similarity", f"{comparison.similarity_ratio:.1%}")

    CONSOLE.print(Panel(stats, title="[bold]Diff Statistics[/bold]", border_style="blue"))


# ============================================================================
# FILE COMPARISON
# ============================================================================

def compare_files(file1: Path, file2: Path, config: DiffConfig) -> Optional[FileComparison]:
    """
    Compare two files and generate comprehensive diff data.

    Args:
        file1: Path to first file
        file2: Path to second file
        config: Diff configuration

    Returns:
        FileComparison object or None on error
    """
    # Read files
    lines1 = read_file_safe(file1, config)
    lines2 = read_file_safe(file2, config)

    if lines1 is None or lines2 is None:
        return None

    # Compute diff
    diff_lines = compute_diff(lines1, lines2, config)

    # Calculate statistics
    lines_added = sum(1 for line in diff_lines if line.change_type == ChangeType.ADDED)
    lines_removed = sum(1 for line in diff_lines if line.change_type == ChangeType.REMOVED)
    lines_modified = sum(1 for line in diff_lines if line.change_type == ChangeType.MODIFIED)
    lines_unchanged = sum(1 for line in diff_lines if line.change_type == ChangeType.UNCHANGED)

    # Calculate similarity ratio
    matcher = difflib.SequenceMatcher(None, lines1, lines2)
    similarity_ratio = matcher.ratio()

    return FileComparison(
        file1=file1,
        file2=file2,
        lines_added=lines_added,
        lines_removed=lines_removed,
        lines_modified=lines_modified,
        lines_unchanged=lines_unchanged,
        similarity_ratio=similarity_ratio,
        diff_lines=diff_lines
    )


# ============================================================================
# DIRECTORY COMPARISON
# ============================================================================

def compare_directories(dir1: Path, dir2: Path, ignore_patterns: Set[str]) -> DirectoryDiff:
    """
    Recursively compare two directory trees.

    Args:
        dir1: First directory
        dir2: Second directory
        ignore_patterns: Patterns to ignore

    Returns:
        DirectoryDiff object with comparison results
    """
    only_in_left = set()
    only_in_right = set()
    different_files = set()
    identical_files = set()
    common_dirs = set()

    # Get all files in both directories recursively
    def get_all_files(directory: Path) -> Set[Path]:
        files = set()
        for item in directory.rglob('*'):
            if item.is_file() and not is_ignored(item, ignore_patterns):
                # Store relative path
                files.add(item.relative_to(directory))
        return files

    files1 = get_all_files(dir1)
    files2 = get_all_files(dir2)

    # Find unique files
    only_in_left = files1 - files2
    only_in_right = files2 - files1
    common_files = files1 & files2

    # Compare common files
    config = DiffConfig()  # Use default config for directory comparison

    for rel_path in common_files:
        file1 = dir1 / rel_path
        file2 = dir2 / rel_path

        # Quick binary comparison first
        try:
            with open(file1, 'rb') as f1, open(file2, 'rb') as f2:
                if f1.read() == f2.read():
                    identical_files.add(rel_path)
                else:
                    different_files.add(rel_path)
        except Exception:
            different_files.add(rel_path)

    return DirectoryDiff(
        only_in_left=only_in_left,
        only_in_right=only_in_right,
        different_files=different_files,
        identical_files=identical_files,
        common_dirs=common_dirs
    )


def display_directory_diff(dir1: Path, dir2: Path, diff: DirectoryDiff) -> None:
    """
    Display directory comparison results in a rich tree view.

    Args:
        dir1: First directory
        dir2: Second directory
        diff: DirectoryDiff results
    """
    CONSOLE.print(f"\n[bold blue]Directory Comparison[/bold blue]")
    CONSOLE.print(f"Left:  {dir1}")
    CONSOLE.print(f"Right: {dir2}\n")

    # Statistics
    stats = Table(show_header=False, box=box.SIMPLE)
    stats.add_column("Category", style="bold")
    stats.add_column("Count", style="cyan")

    stats.add_row("Only in Left", f"[red]{len(diff.only_in_left)}[/red]")
    stats.add_row("Only in Right", f"[green]{len(diff.only_in_right)}[/green]")
    stats.add_row("Different", f"[yellow]{len(diff.different_files)}[/yellow]")
    stats.add_row("Identical", f"[dim]{len(diff.identical_files)}[/dim]")

    CONSOLE.print(Panel(stats, title="Summary", border_style="blue"))

    # Detailed lists
    if diff.only_in_left:
        CONSOLE.print("\n[bold red]Only in Left:[/bold red]")
        for path in sorted(diff.only_in_left):
            CONSOLE.print(f"  [red]- {path}[/red]")

    if diff.only_in_right:
        CONSOLE.print("\n[bold green]Only in Right:[/bold green]")
        for path in sorted(diff.only_in_right):
            CONSOLE.print(f"  [green]+ {path}[/green]")

    if diff.different_files:
        CONSOLE.print("\n[bold yellow]Different Files:[/bold yellow]")
        for path in sorted(diff.different_files):
            CONSOLE.print(f"  [yellow]≠ {path}[/yellow]")


# ============================================================================
# PATCH GENERATION AND APPLICATION
# ============================================================================

def generate_unified_patch(comparison: FileComparison) -> str:
    """
    Generate a unified diff patch format.

    Args:
        comparison: FileComparison object

    Returns:
        Patch content as string
    """
    lines = []
    lines.append(f"--- {comparison.file1}")
    lines.append(f"+++ {comparison.file2}")

    # Group changes into hunks
    current_hunk = []
    hunk_start_left = None
    hunk_start_right = None

    for line in comparison.diff_lines:
        if line.change_type == ChangeType.REMOVED:
            if hunk_start_left is None:
                hunk_start_left = line.line_num_left
                hunk_start_right = line.line_num_right or 0
            current_hunk.append(f"-{line.content_left}")
        elif line.change_type == ChangeType.ADDED:
            if hunk_start_left is None:
                hunk_start_left = line.line_num_left or 0
                hunk_start_right = line.line_num_right
            current_hunk.append(f"+{line.content_right}")
        elif line.change_type == ChangeType.MODIFIED:
            if hunk_start_left is None:
                hunk_start_left = line.line_num_left
                hunk_start_right = line.line_num_right
            current_hunk.append(f"-{line.content_left}")
            current_hunk.append(f"+{line.content_right}")
        else:
            if current_hunk:
                # Write hunk header
                lines.append(f"@@ -{hunk_start_left} +{hunk_start_right} @@")
                lines.extend(current_hunk)
                current_hunk = []
                hunk_start_left = None
                hunk_start_right = None
            current_hunk.append(f" {line.content_left}")

    # Write final hunk
    if current_hunk and hunk_start_left is not None:
        lines.append(f"@@ -{hunk_start_left} +{hunk_start_right} @@")
        lines.extend(current_hunk)

    return '\n'.join(lines)


def save_patch(comparison: FileComparison, output_path: Path) -> None:
    """
    Save unified diff patch to file.

    Args:
        comparison: FileComparison object
        output_path: Where to save patch
    """
    patch_content = generate_unified_patch(comparison)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, 'w') as f:
        f.write(patch_content)

    CONSOLE.print(f"[green]Patch saved to: {output_path}[/green]")


# ============================================================================
# INTERACTIVE MERGE
# ============================================================================

def interactive_merge(comparison: FileComparison, config: DiffConfig) -> Optional[List[str]]:
    """
    Interactively resolve conflicts and merge files.

    Args:
        comparison: FileComparison object
        config: Diff configuration

    Returns:
        Merged content as list of lines or None if cancelled
    """
    merged_lines = []
    conflicts_resolved = 0

    CONSOLE.print("[bold blue]Interactive Merge Mode[/bold blue]")
    CONSOLE.print("Resolve each conflict by choosing left, right, both, or editing manually.\n")

    i = 0
    while i < len(comparison.diff_lines):
        line = comparison.diff_lines[i]

        if line.change_type == ChangeType.UNCHANGED:
            merged_lines.append(line.content_left)
            i += 1
            continue

        # Found a conflict - gather consecutive changes
        conflict_start = i
        while i < len(comparison.diff_lines) and comparison.diff_lines[i].change_type != ChangeType.UNCHANGED:
            i += 1

        conflict_lines = comparison.diff_lines[conflict_start:i]

        # Display conflict
        CONSOLE.print(f"\n[bold yellow]Conflict #{conflicts_resolved + 1}[/bold yellow]")
        CONSOLE.print(Panel.fit(
            f"[red]Left:[/red]\n" + '\n'.join(line.content_left for line in conflict_lines if line.content_left) +
            f"\n\n[green]Right:[/green]\n" + '\n'.join(line.content_right for line in conflict_lines if line.content_right),
            border_style="yellow"
        ))

        choice = questionary.select(
            "How to resolve?",
            choices=[
                "Take Left",
                "Take Right",
                "Take Both (Left then Right)",
                "Edit Manually",
                "Skip"
            ]
        ).ask()

        if choice == "Take Left":
            for line in conflict_lines:
                if line.content_left:
                    merged_lines.append(line.content_left)
        elif choice == "Take Right":
            for line in conflict_lines:
                if line.content_right:
                    merged_lines.append(line.content_right)
        elif choice == "Take Both (Left then Right)":
            for line in conflict_lines:
                if line.content_left:
                    merged_lines.append(line.content_left)
            for line in conflict_lines:
                if line.content_right:
                    merged_lines.append(line.content_right)
        elif choice == "Edit Manually":
            manual_text = questionary.text(
                "Enter merged text (one line):",
                multiline=False
            ).ask()
            if manual_text:
                merged_lines.append(manual_text)

        conflicts_resolved += 1

    CONSOLE.print(f"\n[green]Resolved {conflicts_resolved} conflicts[/green]")
    return merged_lines


# ============================================================================
# MAIN INTERACTIVE FLOW
# ============================================================================

def show_welcome() -> None:
    """Display welcome banner"""
    welcome = """
# Interactive Text Diff & Merge Tool

A comprehensive file comparison utility with:
- Multiple diff display modes
- Interactive conflict resolution
- Directory comparison
- Patch generation
    """
    CONSOLE.print(Panel(Markdown(welcome), border_style="blue", title="Welcome"))


def configure_options() -> DiffConfig:
    """Interactive configuration of diff options"""
    ignore_whitespace = questionary.confirm(
        "Ignore whitespace differences?",
        default=False
    ).ask()

    ignore_case = questionary.confirm(
        "Ignore case differences?",
        default=False
    ).ask()

    ignore_blank = questionary.confirm(
        "Ignore blank lines?",
        default=False
    ).ask()

    context = questionary.text(
        f"Context lines (default {CONTEXT_DEFAULT}, -1 for all):",
        default=str(CONTEXT_DEFAULT),
        validate=lambda x: x.lstrip('-').isdigit()
    ).ask()

    return DiffConfig(
        ignore_whitespace=ignore_whitespace,
        ignore_case=ignore_case,
        ignore_blank_lines=ignore_blank,
        context_lines=int(context)
    )


def file_diff_mode() -> None:
    """Main file diff workflow"""
    file1_str = questionary.path(
        "Path to first file:",
        validate=lambda x: Path(x).exists()
    ).ask()

    if not file1_str:
        return

    file2_str = questionary.path(
        "Path to second file:",
        validate=lambda x: Path(x).exists()
    ).ask()

    if not file2_str:
        return

    file1 = Path(file1_str)
    file2 = Path(file2_str)

    # Configure options
    config = configure_options()

    # Set comment marker based on file extension
    suffix = file1.suffix
    config.comment_marker = COMMENT_MARKERS.get(suffix, '#')

    # Compare files
    with CONSOLE.status("[bold blue]Comparing files...", spinner="dots"):
        comparison = compare_files(file1, file2, config)

    if not comparison:
        CONSOLE.print("[red]Failed to compare files[/red]")
        return

    # Choose display mode
    display_mode = questionary.select(
        "Display mode:",
        choices=[
            "Side-by-Side",
            "Inline/Unified",
            "Word-Level",
            "Character-Level"
        ]
    ).ask()

    if display_mode == "Side-by-Side":
        display_side_by_side(comparison, config)
    elif display_mode == "Inline/Unified":
        display_inline_diff(comparison, config)
    elif display_mode == "Word-Level":
        display_word_diff(comparison, config)
    elif display_mode == "Character-Level":
        display_char_diff(comparison, config)

    # Post-diff actions
    action = questionary.select(
        "Next action:",
        choices=[
            "Save Patch",
            "Start Merge",
            "Done"
        ]
    ).ask()

    if action == "Save Patch":
        output_dir = Path("diff_output")
        output_dir.mkdir(exist_ok=True)
        patch_file = output_dir / f"{file1.stem}_{file2.stem}.patch"
        save_patch(comparison, patch_file)
    elif action == "Start Merge":
        merged = interactive_merge(comparison, config)
        if merged:
            output_path = questionary.path(
                "Save merged file to:"
            ).ask()
            if output_path:
                Path(output_path).write_text('\n'.join(merged))
                CONSOLE.print(f"[green]Merged file saved to: {output_path}[/green]")


def directory_diff_mode() -> None:
    """Main directory diff workflow"""
    dir1_str = questionary.path(
        "Path to first directory:",
        validate=lambda x: Path(x).is_dir()
    ).ask()

    if not dir1_str:
        return

    dir2_str = questionary.path(
        "Path to second directory:",
        validate=lambda x: Path(x).is_dir()
    ).ask()

    if not dir2_str:
        return

    dir1 = Path(dir1_str)
    dir2 = Path(dir2_str)

    # Compare directories
    with CONSOLE.status("[bold blue]Comparing directories...", spinner="dots"):
        diff = compare_directories(dir1, dir2, DEFAULT_IGNORE_PATTERNS)

    display_directory_diff(dir1, dir2, diff)

    # Option to drill into specific file
    if diff.different_files:
        drill = questionary.confirm(
            "View specific file diff?",
            default=False
        ).ask()

        if drill:
            file_choice = questionary.select(
                "Select file:",
                choices=[str(f) for f in sorted(diff.different_files)]
            ).ask()

            if file_choice:
                config = DiffConfig()
                comparison = compare_files(dir1 / file_choice, dir2 / file_choice, config)
                if comparison:
                    display_side_by_side(comparison, config)


def main() -> None:
    """Main entry point for the interactive diff tool"""
    show_welcome()

    while True:
        mode = questionary.select(
            "Choose mode:",
            choices=[
                "File Diff",
                "Directory Diff",
                "Exit"
            ]
        ).ask()

        if mode == "File Diff":
            file_diff_mode()
        elif mode == "Directory Diff":
            directory_diff_mode()
        elif mode == "Exit":
            CONSOLE.print("[blue]Goodbye![/blue]")
            break

        CONSOLE.print()  # Spacing between operations


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        CONSOLE.print("\n[yellow]Interrupted by user[/yellow]")
        sys.exit(0)
    except Exception as e:
        CONSOLE.print(f"\n[red]Error: {e}[/red]")
        sys.exit(1)
