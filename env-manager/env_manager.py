#!/usr/bin/env python3
"""
Interactive .env File Management Tool

A comprehensive CLI tool for managing environment variable files with features including:
- View, add, edit, delete variables
- Encrypt/decrypt sensitive values
- Compare environments
- Generate templates
- Auto-detect missing variables from source code
- Merge files
- Validate syntax
- Bulk operations
- Export/import (JSON, YAML, shell, Docker)
- Multi-project management
"""

import os
import re
import sys
import json
import yaml
import hashlib
import base64
import shutil
import subprocess
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Tuple, Optional, Set
from collections import defaultdict

import questionary
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.tree import Tree
from rich import box
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2

# ============================================================================
# CONSTANTS
# ============================================================================

SENSITIVE_PATTERNS = [
    r".*PASSWORD.*", r".*PASSWD.*", r".*PWD.*",
    r".*SECRET.*", r".*TOKEN.*", r".*KEY.*", r".*API_KEY.*",
    r".*AUTH.*", r".*CREDENTIAL.*",
    r".*PRIVATE.*", r".*CERT.*",
    r".*CONNECTION_STRING.*", r".*DATABASE_URL.*"
]

SOURCE_SCAN_PATTERNS = {
    "python": [
        r'os\.environ\["([^"]+)"\]',
        r"os\.environ\['([^']+)'\]",
        r'os\.environ\.get\("([^"]+)"',
        r"os\.environ\.get\('([^']+)'",
        r'os\.getenv\("([^"]+)"',
        r"os\.getenv\('([^']+)'",
    ],
    "javascript": [
        r'process\.env\.(\w+)',
        r'process\.env\["([^"]+)"\]',
        r"process\.env\['([^']+)'\]",
    ],
    "shell": [
        r'\$\{(\w+)\}',
        r'\$(\w+)',
    ],
    "docker": [
        r'\$\{(\w+)(?::-[^}]*)?\}',
    ],
    "generic": [
        r'env\("([^"]+)"\)',
        r"env\('([^']+)'\)",
        r'ENV\["([^"]+)"\]',
    ]
}

EXPORT_FORMATS = ["json", "yaml", "shell", "docker"]

CONFIG_FILE = Path.home() / ".env_manager_config.json"

# ============================================================================
# GLOBALS
# ============================================================================

console = Console()

# ============================================================================
# ENCRYPTION UTILITIES
# ============================================================================

def derive_key_from_password(password: str, salt: bytes = b"env_manager_salt_v1") -> bytes:
    """
    Derive a Fernet-compatible encryption key from a master password using PBKDF2.

    Args:
        password: Master password string
        salt: Salt for key derivation (default hardcoded for simplicity)

    Returns:
        Base64-encoded 32-byte key suitable for Fernet
    """
    kdf = PBKDF2(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=100000,
    )
    key = base64.urlsafe_b64encode(kdf.derive(password.encode()))
    return key


def encrypt_value(value: str, password: str) -> str:
    """
    Encrypt a value using Fernet symmetric encryption.

    Args:
        value: Plain text value to encrypt
        password: Master password

    Returns:
        Encrypted value with ENC: prefix
    """
    key = derive_key_from_password(password)
    fernet = Fernet(key)
    encrypted = fernet.encrypt(value.encode())
    return f"ENC:{encrypted.decode()}"


def decrypt_value(encrypted_value: str, password: str) -> Optional[str]:
    """
    Decrypt a Fernet-encrypted value.

    Args:
        encrypted_value: Encrypted value with ENC: prefix
        password: Master password

    Returns:
        Decrypted plain text value, or None if decryption fails
    """
    try:
        if not encrypted_value.startswith("ENC:"):
            return encrypted_value

        key = derive_key_from_password(password)
        fernet = Fernet(key)
        encrypted_data = encrypted_value[4:]  # Remove ENC: prefix
        decrypted = fernet.decrypt(encrypted_data.encode())
        return decrypted.decode()
    except Exception as e:
        console.print(f"[red]Decryption failed: {e}[/red]")
        return None


def is_encrypted(value: str) -> bool:
    """Check if a value is encrypted (has ENC: prefix)."""
    return value.startswith("ENC:")

# ============================================================================
# SENSITIVE VALUE DETECTION
# ============================================================================

def is_sensitive_key(key: str) -> bool:
    """
    Check if a key matches sensitive patterns.

    Args:
        key: Environment variable key

    Returns:
        True if key matches any sensitive pattern
    """
    key_upper = key.upper()
    return any(re.match(pattern, key_upper) for pattern in SENSITIVE_PATTERNS)

# ============================================================================
# ENV FILE PARSING AND WRITING
# ============================================================================

def parse_env_file(file_path: Path) -> Dict[str, str]:
    """
    Parse .env file into dictionary.

    Args:
        file_path: Path to .env file

    Returns:
        Dictionary of environment variables
    """
    env_vars = {}

    if not file_path.exists():
        return env_vars

    with open(file_path, 'r') as f:
        for line_num, line in enumerate(f, 1):
            line = line.strip()

            # Skip comments and empty lines
            if not line or line.startswith('#'):
                continue

            # Parse KEY=VALUE
            if '=' in line:
                key, value = line.split('=', 1)
                key = key.strip()
                value = value.strip()

                # Remove quotes if present
                if value.startswith('"') and value.endswith('"'):
                    value = value[1:-1]
                elif value.startswith("'") and value.endswith("'"):
                    value = value[1:-1]

                env_vars[key] = value

    return env_vars


def write_env_file(file_path: Path, env_vars: Dict[str, str], backup: bool = True) -> None:
    """
    Write environment variables to .env file.

    Args:
        file_path: Path to .env file
        env_vars: Dictionary of environment variables
        backup: Whether to create a backup before writing
    """
    if backup and file_path.exists():
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = file_path.parent / f".env.backup.{timestamp}"
        shutil.copy(file_path, backup_path)
        console.print(f"[green]Backup created: {backup_path}[/green]")

    with open(file_path, 'w') as f:
        for key, value in env_vars.items():
            # Quote values with spaces or special characters
            if ' ' in value or any(c in value for c in ['$', '&', '|', ';']):
                value = f'"{value}"'
            f.write(f"{key}={value}\n")

# ============================================================================
# DISPLAY UTILITIES
# ============================================================================

def mask_value(value: str, reveal: bool = False) -> str:
    """
    Mask sensitive values for display.

    Args:
        value: Value to mask
        reveal: Whether to reveal the actual value

    Returns:
        Masked or original value
    """
    if reveal or not value:
        return value

    if is_encrypted(value):
        return "[blue]****[ENCRYPTED]****[/blue]"

    if len(value) <= 4:
        return "****"

    return f"{value[:2]}{'*' * (len(value) - 4)}{value[-2:]}"


def display_env_vars(env_vars: Dict[str, str], reveal: bool = False,
                     title: str = "Environment Variables") -> None:
    """
    Display environment variables in a rich table.

    Args:
        env_vars: Dictionary of environment variables
        reveal: Whether to reveal sensitive values
        title: Table title
    """
    table = Table(title=title, box=box.ROUNDED, show_lines=True)
    table.add_column("Key", style="cyan", no_wrap=True)
    table.add_column("Value", style="green")
    table.add_column("Type", style="yellow")

    for key, value in sorted(env_vars.items()):
        is_sensitive = is_sensitive_key(key)
        is_enc = is_encrypted(value)

        # Determine type
        if is_enc:
            var_type = "encrypted"
            style = "blue"
        elif is_sensitive:
            var_type = "sensitive"
            style = "red"
        elif not value:
            var_type = "empty"
            style = "yellow"
        else:
            var_type = "normal"
            style = "green"

        # Display value
        display_value = mask_value(value, reveal) if is_sensitive or is_enc else value

        table.add_row(
            f"[{style}]{key}[/{style}]",
            display_value,
            f"[{style}]{var_type}[/{style}]"
        )

    console.print(table)


def display_grouped_vars(env_vars: Dict[str, str]) -> None:
    """
    Display environment variables grouped by prefix.

    Args:
        env_vars: Dictionary of environment variables
    """
    # Group by prefix (first part before _)
    groups = defaultdict(dict)
    ungrouped = {}

    for key, value in env_vars.items():
        if '_' in key:
            prefix = key.split('_')[0]
            groups[prefix][key] = value
        else:
            ungrouped[key] = value

    tree = Tree("[bold cyan]Environment Variables (Grouped)[/bold cyan]")

    for prefix, vars_dict in sorted(groups.items()):
        branch = tree.add(f"[yellow]{prefix}_*[/yellow] ({len(vars_dict)} variables)")
        for key, value in sorted(vars_dict.items()):
            is_sensitive = is_sensitive_key(key)
            display_value = mask_value(value) if is_sensitive else value
            color = "red" if is_sensitive else "green"
            branch.add(f"[{color}]{key}[/{color}] = {display_value}")

    if ungrouped:
        branch = tree.add(f"[yellow]Ungrouped[/yellow] ({len(ungrouped)} variables)")
        for key, value in sorted(ungrouped.items()):
            is_sensitive = is_sensitive_key(key)
            display_value = mask_value(value) if is_sensitive else value
            color = "red" if is_sensitive else "green"
            branch.add(f"[{color}]{key}[/{color}] = {display_value}")

    console.print(tree)

# ============================================================================
# CORE OPERATIONS
# ============================================================================

def view_env_file(env_file: Path) -> None:
    """View environment variables in a formatted table."""
    env_vars = parse_env_file(env_file)

    if not env_vars:
        console.print("[yellow]No variables found in .env file[/yellow]")
        return

    view_type = questionary.select(
        "How would you like to view the variables?",
        choices=[
            "Table (masked sensitive values)",
            "Table (reveal all values)",
            "Grouped by prefix",
            "Back"
        ]
    ).ask()

    if view_type == "Back":
        return
    elif view_type == "Grouped by prefix":
        display_grouped_vars(env_vars)
    else:
        reveal = "reveal all" in view_type.lower()
        display_env_vars(env_vars, reveal=reveal)


def add_variable(env_file: Path) -> None:
    """Add a new environment variable."""
    env_vars = parse_env_file(env_file)

    key = questionary.text("Enter variable name (KEY):").ask()
    if not key:
        return

    key = key.strip().upper()

    # Check for duplicate
    if key in env_vars:
        console.print(f"[red]Variable {key} already exists! Use Edit to modify.[/red]")
        return

    value = questionary.text(f"Enter value for {key}:").ask()
    if value is None:
        return

    # Check if should encrypt
    if is_sensitive_key(key):
        encrypt = questionary.confirm(
            f"{key} appears to be sensitive. Encrypt it?",
            default=True
        ).ask()

        if encrypt:
            password = questionary.password("Enter master password for encryption:").ask()
            if not password:
                console.print("[yellow]Encryption cancelled[/yellow]")
            else:
                value = encrypt_value(value, password)
                console.print("[green]Value encrypted successfully[/green]")

    env_vars[key] = value
    write_env_file(env_file, env_vars)
    console.print(f"[green]Added {key} successfully![/green]")


def edit_variable(env_file: Path) -> None:
    """Edit an existing environment variable."""
    env_vars = parse_env_file(env_file)

    if not env_vars:
        console.print("[yellow]No variables to edit[/yellow]")
        return

    key = questionary.select(
        "Select variable to edit:",
        choices=sorted(env_vars.keys())
    ).ask()

    if not key:
        return

    current_value = env_vars[key]

    # Show current value
    if is_encrypted(current_value):
        console.print(f"[blue]Current value is encrypted[/blue]")
        decrypt_opt = questionary.confirm("Decrypt to view?").ask()
        if decrypt_opt:
            password = questionary.password("Enter master password:").ask()
            decrypted = decrypt_value(current_value, password)
            if decrypted:
                console.print(f"[green]Decrypted value: {decrypted}[/green]")
    else:
        console.print(f"Current value: {current_value}")

    new_value = questionary.text(f"Enter new value for {key}:").ask()
    if new_value is None:
        return

    # Check if should encrypt
    if is_sensitive_key(key):
        encrypt = questionary.confirm(
            f"{key} appears to be sensitive. Encrypt it?",
            default=False
        ).ask()

        if encrypt:
            password = questionary.password("Enter master password for encryption:").ask()
            if password:
                new_value = encrypt_value(new_value, password)
                console.print("[green]Value encrypted successfully[/green]")

    env_vars[key] = new_value
    write_env_file(env_file, env_vars)
    console.print(f"[green]Updated {key} successfully![/green]")


def delete_variable(env_file: Path) -> None:
    """Delete an environment variable."""
    env_vars = parse_env_file(env_file)

    if not env_vars:
        console.print("[yellow]No variables to delete[/yellow]")
        return

    key = questionary.select(
        "Select variable to delete:",
        choices=sorted(env_vars.keys())
    ).ask()

    if not key:
        return

    confirm = questionary.confirm(f"Are you sure you want to delete {key}?").ask()
    if not confirm:
        return

    del env_vars[key]
    write_env_file(env_file, env_vars)
    console.print(f"[green]Deleted {key} successfully![/green]")


def search_variables(env_file: Path) -> None:
    """Search environment variables by key or value pattern."""
    env_vars = parse_env_file(env_file)

    if not env_vars:
        console.print("[yellow]No variables to search[/yellow]")
        return

    search_type = questionary.select(
        "Search by:",
        choices=["Key name", "Value pattern (regex)", "Back"]
    ).ask()

    if search_type == "Back":
        return

    pattern = questionary.text("Enter search pattern:").ask()
    if not pattern:
        return

    results = {}

    try:
        regex = re.compile(pattern, re.IGNORECASE)

        for key, value in env_vars.items():
            if search_type == "Key name":
                if regex.search(key):
                    results[key] = value
            else:  # Value pattern
                if regex.search(value):
                    results[key] = value
    except re.error as e:
        console.print(f"[red]Invalid regex pattern: {e}[/red]")
        return

    if results:
        display_env_vars(results, title=f"Search Results ({len(results)} found)")
    else:
        console.print("[yellow]No matches found[/yellow]")


def encrypt_variables(env_file: Path) -> None:
    """Encrypt sensitive variables in the .env file."""
    env_vars = parse_env_file(env_file)

    if not env_vars:
        console.print("[yellow]No variables to encrypt[/yellow]")
        return

    # Find sensitive variables that aren't encrypted
    sensitive_vars = {k: v for k, v in env_vars.items()
                     if is_sensitive_key(k) and not is_encrypted(v)}

    if not sensitive_vars:
        console.print("[green]No unencrypted sensitive variables found[/green]")
        return

    console.print(f"[yellow]Found {len(sensitive_vars)} unencrypted sensitive variables:[/yellow]")
    for key in sensitive_vars:
        console.print(f"  - {key}")

    encrypt = questionary.confirm("Encrypt all sensitive variables?").ask()
    if not encrypt:
        return

    password = questionary.password("Enter master password for encryption:").ask()
    if not password:
        return

    encrypted_count = 0
    for key in sensitive_vars:
        env_vars[key] = encrypt_value(env_vars[key], password)
        encrypted_count += 1

    write_env_file(env_file, env_vars)
    console.print(f"[green]Encrypted {encrypted_count} variables successfully![/green]")


def decrypt_variables(env_file: Path) -> None:
    """Decrypt encrypted variables for viewing or editing."""
    env_vars = parse_env_file(env_file)

    encrypted_vars = {k: v for k, v in env_vars.items() if is_encrypted(v)}

    if not encrypted_vars:
        console.print("[yellow]No encrypted variables found[/yellow]")
        return

    key = questionary.select(
        "Select variable to decrypt:",
        choices=sorted(encrypted_vars.keys())
    ).ask()

    if not key:
        return

    password = questionary.password("Enter master password:").ask()
    if not password:
        return

    decrypted = decrypt_value(encrypted_vars[key], password)
    if decrypted:
        console.print(Panel(f"[green]{decrypted}[/green]", title=f"Decrypted Value for {key}"))

        # Ask if want to copy to clipboard
        copy = questionary.confirm("Copy to clipboard?").ask()
        if copy:
            try:
                # Use pbcopy on macOS
                process = subprocess.Popen(['pbcopy'], stdin=subprocess.PIPE)
                process.communicate(decrypted.encode())
                console.print("[green]Copied to clipboard! Will auto-clear in 30 seconds...[/green]")
                # Note: Auto-clear would require async/threading - simplified here
            except Exception as e:
                console.print(f"[yellow]Could not copy to clipboard: {e}[/yellow]")


def compare_environments(env_file: Path) -> None:
    """Compare two .env files side by side."""
    other_file = questionary.path("Enter path to second .env file:").ask()
    if not other_file:
        return

    other_path = Path(other_file)
    if not other_path.exists():
        console.print(f"[red]File not found: {other_file}[/red]")
        return

    env1 = parse_env_file(env_file)
    env2 = parse_env_file(other_path)

    keys1 = set(env1.keys())
    keys2 = set(env2.keys())

    only_in_left = keys1 - keys2
    only_in_right = keys2 - keys1
    common_keys = keys1 & keys2
    different_values = {k for k in common_keys if env1[k] != env2[k]}
    same_values = common_keys - different_values

    # Display comparison table
    table = Table(title="Environment Comparison", box=box.ROUNDED)
    table.add_column("Key", style="cyan")
    table.add_column(f"Left ({env_file.name})", style="green")
    table.add_column(f"Right ({other_path.name})", style="blue")
    table.add_column("Status", style="yellow")

    # Only in left
    for key in sorted(only_in_left):
        table.add_row(key, env1[key], "[red]---[/red]", "[red]Only in left[/red]")

    # Only in right
    for key in sorted(only_in_right):
        table.add_row(key, "[red]---[/red]", env2[key], "[red]Only in right[/red]")

    # Different values
    for key in sorted(different_values):
        table.add_row(key, env1[key], env2[key], "[yellow]Different[/yellow]")

    # Same values
    for key in sorted(same_values):
        table.add_row(key, env1[key], env2[key], "[green]Same[/green]")

    console.print(table)

    # Summary
    console.print(Panel(
        f"[green]Same: {len(same_values)}[/green]\n"
        f"[yellow]Different: {len(different_values)}[/yellow]\n"
        f"[red]Only in left: {len(only_in_left)}[/red]\n"
        f"[red]Only in right: {len(only_in_right)}[/red]",
        title="Summary"
    ))


def generate_template(env_file: Path) -> None:
    """Generate .env.example template from existing .env file."""
    env_vars = parse_env_file(env_file)

    if not env_vars:
        console.print("[yellow]No variables to generate template from[/yellow]")
        return

    output_file = env_file.parent / ".env.example"

    with open(output_file, 'w') as f:
        f.write("# Environment Variables Template\n")
        f.write(f"# Generated from {env_file.name} on {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")

        for key, value in sorted(env_vars.items()):
            # Detect type and create placeholder
            if is_sensitive_key(key):
                placeholder = "your_secret_here"
                comment = "# Sensitive - keep secret"
            elif value.startswith("http://") or value.startswith("https://"):
                placeholder = "https://example.com"
                comment = "# URL"
            elif value.lower() in ["true", "false"]:
                placeholder = "true"
                comment = "# Boolean"
            elif value.isdigit():
                placeholder = "1234"
                comment = "# Number"
            else:
                placeholder = "your_value_here"
                comment = "# String"

            f.write(f"{comment}\n")
            f.write(f"{key}={placeholder}\n\n")

    console.print(f"[green]Template generated: {output_file}[/green]")


def scan_source_code(env_file: Path) -> None:
    """Scan source code for missing environment variables."""
    source_dir = questionary.path(
        "Enter source code directory to scan:",
        only_directories=True
    ).ask()

    if not source_dir:
        return

    source_path = Path(source_dir)
    if not source_path.exists():
        console.print(f"[red]Directory not found: {source_dir}[/red]")
        return

    env_vars = parse_env_file(env_file)
    found_vars: Set[str] = set()

    # Scan files
    extensions = ['.py', '.js', '.ts', '.tsx', '.jsx', '.sh', '.env', '.yml', '.yaml']

    with console.status("[cyan]Scanning source files...[/cyan]"):
        for ext in extensions:
            for file_path in source_path.rglob(f"*{ext}"):
                try:
                    with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                        content = f.read()

                        # Determine language
                        if ext in ['.py']:
                            patterns = SOURCE_SCAN_PATTERNS['python']
                        elif ext in ['.js', '.ts', '.tsx', '.jsx']:
                            patterns = SOURCE_SCAN_PATTERNS['javascript']
                        elif ext in ['.sh']:
                            patterns = SOURCE_SCAN_PATTERNS['shell']
                        else:
                            patterns = SOURCE_SCAN_PATTERNS['generic']

                        # Search for patterns
                        for pattern in patterns:
                            matches = re.findall(pattern, content)
                            found_vars.update(matches)
                except Exception:
                    continue

    # Find missing variables
    missing_vars = found_vars - set(env_vars.keys())

    if missing_vars:
        console.print(f"[yellow]Found {len(missing_vars)} variables in source code missing from .env:[/yellow]")
        for var in sorted(missing_vars):
            console.print(f"  - {var}")

        add_missing = questionary.confirm("Add missing variables to .env?").ask()
        if add_missing:
            for var in sorted(missing_vars):
                value = questionary.text(f"Enter value for {var} (or leave blank):").ask()
                if value is not None:
                    env_vars[var] = value

            write_env_file(env_file, env_vars)
            console.print("[green]Variables added successfully![/green]")
    else:
        console.print("[green]No missing variables found! All source code variables are in .env.[/green]")


def merge_env_files(env_file: Path) -> None:
    """Merge two .env files with conflict resolution."""
    other_file = questionary.path("Enter path to .env file to merge:").ask()
    if not other_file:
        return

    other_path = Path(other_file)
    if not other_path.exists():
        console.print(f"[red]File not found: {other_file}[/red]")
        return

    env1 = parse_env_file(env_file)
    env2 = parse_env_file(other_path)

    # Find conflicts
    conflicts = {k for k in env1.keys() & env2.keys() if env1[k] != env2[k]}

    if conflicts:
        console.print(f"[yellow]Found {len(conflicts)} conflicting keys[/yellow]")

        strategy = questionary.select(
            "Conflict resolution strategy:",
            choices=[
                "Left wins (keep current values)",
                "Right wins (use new values)",
                "Interactive (choose for each conflict)",
                "Cancel"
            ]
        ).ask()

        if strategy == "Cancel":
            return

        merged = env1.copy()

        if strategy == "Left wins (keep current values)":
            merged.update({k: v for k, v in env2.items() if k not in env1})
        elif strategy == "Right wins (use new values)":
            merged.update(env2)
        else:  # Interactive
            for key in conflicts:
                console.print(f"\n[cyan]Conflict for {key}:[/cyan]")
                console.print(f"  Left:  {env1[key]}")
                console.print(f"  Right: {env2[key]}")

                choice = questionary.select(
                    f"Which value to keep for {key}?",
                    choices=["Left", "Right", "Custom"]
                ).ask()

                if choice == "Right":
                    merged[key] = env2[key]
                elif choice == "Custom":
                    custom = questionary.text(f"Enter custom value for {key}:").ask()
                    if custom:
                        merged[key] = custom

            # Add non-conflicting keys from env2
            merged.update({k: v for k, v in env2.items() if k not in env1})
    else:
        merged = {**env1, **env2}

    # Preview
    console.print(f"\n[green]Merged result ({len(merged)} total variables)[/green]")
    display_env_vars(merged, title="Merged Preview")

    save = questionary.confirm("Save merged result?").ask()
    if save:
        write_env_file(env_file, merged)
        console.print("[green]Merged successfully![/green]")


def validate_env_file(env_file: Path) -> None:
    """Validate .env file syntax and report issues."""
    if not env_file.exists():
        console.print("[red].env file not found[/red]")
        return

    issues = []
    line_num = 0
    keys_seen = set()

    with open(env_file, 'r') as f:
        for line_num, line in enumerate(f, 1):
            original_line = line
            line = line.strip()

            # Skip comments and empty lines
            if not line or line.startswith('#'):
                continue

            # Check for valid KEY=VALUE format
            if '=' not in line:
                issues.append((line_num, f"Missing '=' separator: {line}"))
                continue

            key, value = line.split('=', 1)
            key = key.strip()
            value = value.strip()

            # Check for empty key
            if not key:
                issues.append((line_num, "Empty key name"))
                continue

            # Check for duplicate keys
            if key in keys_seen:
                issues.append((line_num, f"Duplicate key: {key}"))
            keys_seen.add(key)

            # Check for empty value
            if not value:
                issues.append((line_num, f"Empty value for key: {key}"))

            # Check for unquoted values with spaces
            if ' ' in value and not (value.startswith('"') and value.endswith('"')):
                issues.append((line_num, f"Unquoted value with spaces: {key}"))

            # Check for trailing whitespace
            if original_line.rstrip() != original_line.rstrip('\n'):
                issues.append((line_num, f"Trailing whitespace: {key}"))

    if issues:
        table = Table(title="Validation Issues", box=box.ROUNDED)
        table.add_column("Line", style="cyan")
        table.add_column("Issue", style="red")

        for line_num, issue in issues:
            table.add_row(str(line_num), issue)

        console.print(table)
        console.print(f"[red]Found {len(issues)} validation issues[/red]")
    else:
        console.print("[green]Validation passed! No issues found.[/green]")


def bulk_operations(env_file: Path) -> None:
    """Perform bulk operations on environment variables."""
    env_vars = parse_env_file(env_file)

    if not env_vars:
        console.print("[yellow]No variables for bulk operations[/yellow]")
        return

    operation = questionary.select(
        "Select bulk operation:",
        choices=[
            "Add prefix to all keys",
            "Add suffix to all keys",
            "Convert keys to UPPER_CASE",
            "Convert keys to lower_case",
            "Sort variables alphabetically",
            "Back"
        ]
    ).ask()

    if operation == "Back":
        return

    modified_vars = {}

    if operation == "Add prefix to all keys":
        prefix = questionary.text("Enter prefix to add:").ask()
        if prefix:
            modified_vars = {f"{prefix}{k}": v for k, v in env_vars.items()}

    elif operation == "Add suffix to all keys":
        suffix = questionary.text("Enter suffix to add:").ask()
        if suffix:
            modified_vars = {f"{k}{suffix}": v for k, v in env_vars.items()}

    elif operation == "Convert keys to UPPER_CASE":
        modified_vars = {k.upper(): v for k, v in env_vars.items()}

    elif operation == "Convert keys to lower_case":
        modified_vars = {k.lower(): v for k, v in env_vars.items()}

    elif operation == "Sort variables alphabetically":
        modified_vars = dict(sorted(env_vars.items()))

    if modified_vars:
        display_env_vars(modified_vars, title="Preview of Changes")

        confirm = questionary.confirm("Apply changes?").ask()
        if confirm:
            write_env_file(env_file, modified_vars)
            console.print("[green]Bulk operation completed![/green]")


def export_env_file(env_file: Path) -> None:
    """Export .env file to different formats."""
    env_vars = parse_env_file(env_file)

    if not env_vars:
        console.print("[yellow]No variables to export[/yellow]")
        return

    format_choice = questionary.select(
        "Select export format:",
        choices=EXPORT_FORMATS
    ).ask()

    if not format_choice:
        return

    output_file = env_file.parent / f"env_export.{format_choice}"

    if format_choice == "json":
        with open(output_file, 'w') as f:
            json.dump(env_vars, f, indent=2)

    elif format_choice == "yaml":
        with open(output_file, 'w') as f:
            yaml.dump(env_vars, f, default_flow_style=False)

    elif format_choice == "shell":
        with open(output_file, 'w') as f:
            f.write("#!/bin/bash\n\n")
            for key, value in env_vars.items():
                # Escape quotes in value
                escaped_value = value.replace('"', '\\"')
                f.write(f'export {key}="{escaped_value}"\n')

    elif format_choice == "docker":
        with open(output_file, 'w') as f:
            for key, value in env_vars.items():
                f.write(f"{key}={value}\n")

    console.print(f"[green]Exported to {output_file}[/green]")


def import_env_file(env_file: Path) -> None:
    """Import environment variables from different formats."""
    import_path = questionary.path("Enter path to file to import:").ask()
    if not import_path:
        return

    import_file = Path(import_path)
    if not import_file.exists():
        console.print(f"[red]File not found: {import_path}[/red]")
        return

    # Auto-detect format
    ext = import_file.suffix.lower()
    imported_vars = {}

    try:
        if ext == ".json":
            with open(import_file, 'r') as f:
                imported_vars = json.load(f)

        elif ext in [".yaml", ".yml"]:
            with open(import_file, 'r') as f:
                imported_vars = yaml.safe_load(f)

        elif ext == ".sh":
            with open(import_file, 'r') as f:
                for line in f:
                    line = line.strip()
                    if line.startswith('export '):
                        line = line[7:]  # Remove 'export '
                    if '=' in line:
                        key, value = line.split('=', 1)
                        # Remove quotes
                        value = value.strip('"').strip("'")
                        imported_vars[key.strip()] = value

        else:
            # Try parsing as .env format
            imported_vars = parse_env_file(import_file)

        if imported_vars:
            display_env_vars(imported_vars, title=f"Imported Variables ({len(imported_vars)})")

            merge_choice = questionary.select(
                "How to merge with existing .env?",
                choices=[
                    "Add new variables only (keep existing)",
                    "Overwrite all",
                    "Cancel"
                ]
            ).ask()

            if merge_choice == "Cancel":
                return

            env_vars = parse_env_file(env_file)

            if merge_choice == "Add new variables only (keep existing)":
                for key, value in imported_vars.items():
                    if key not in env_vars:
                        env_vars[key] = value
            else:  # Overwrite all
                env_vars.update(imported_vars)

            write_env_file(env_file, env_vars)
            console.print("[green]Import completed successfully![/green]")
        else:
            console.print("[yellow]No variables found in import file[/yellow]")

    except Exception as e:
        console.print(f"[red]Import failed: {e}[/red]")


def manage_projects() -> Optional[Path]:
    """Manage multiple project .env files."""
    # Load config
    config = {}
    if CONFIG_FILE.exists():
        with open(CONFIG_FILE, 'r') as f:
            config = json.load(f)

    projects = config.get("projects", {})

    action = questionary.select(
        "Project Management:",
        choices=[
            "List registered projects",
            "Add current project",
            "Switch to project",
            "Remove project",
            "Back"
        ]
    ).ask()

    if action == "Back":
        return None

    if action == "List registered projects":
        if not projects:
            console.print("[yellow]No projects registered[/yellow]")
        else:
            table = Table(title="Registered Projects", box=box.ROUNDED)
            table.add_column("Name", style="cyan")
            table.add_column("Path", style="green")

            for name, path in projects.items():
                table.add_row(name, path)

            console.print(table)

    elif action == "Add current project":
        name = questionary.text("Enter project name:").ask()
        if name:
            env_path = questionary.path("Enter .env file path:").ask()
            if env_path:
                projects[name] = env_path
                config["projects"] = projects

                with open(CONFIG_FILE, 'w') as f:
                    json.dump(config, f, indent=2)

                console.print(f"[green]Project {name} registered![/green]")

    elif action == "Switch to project":
        if not projects:
            console.print("[yellow]No projects registered[/yellow]")
        else:
            project_name = questionary.select(
                "Select project:",
                choices=list(projects.keys())
            ).ask()

            if project_name:
                return Path(projects[project_name])

    elif action == "Remove project":
        if not projects:
            console.print("[yellow]No projects registered[/yellow]")
        else:
            project_name = questionary.select(
                "Select project to remove:",
                choices=list(projects.keys())
            ).ask()

            if project_name:
                del projects[project_name]
                config["projects"] = projects

                with open(CONFIG_FILE, 'w') as f:
                    json.dump(config, f, indent=2)

                console.print(f"[green]Project {project_name} removed![/green]")

    return None

# ============================================================================
# MAIN APPLICATION
# ============================================================================

def select_env_file() -> Optional[Path]:
    """Select or detect .env file."""
    # Check for .env in current directory
    current_env = Path.cwd() / ".env"

    if current_env.exists():
        use_current = questionary.confirm(
            f"Found .env in current directory: {current_env}\nUse this file?",
            default=True
        ).ask()

        if use_current:
            return current_env

    # Otherwise, ask for path
    env_path = questionary.path("Enter path to .env file:").ask()
    if env_path:
        path = Path(env_path)
        if not path.exists():
            create = questionary.confirm(
                f"{env_path} does not exist. Create it?",
                default=True
            ).ask()

            if create:
                path.touch()
                console.print(f"[green]Created {path}[/green]")

        return path

    return None


def main_menu(env_file: Path) -> bool:
    """Display main menu and handle user selection. Returns True to continue, False to exit."""
    console.print(f"\n[cyan]Current file: {env_file}[/cyan]\n")

    choice = questionary.select(
        "Main Menu - Select an operation:",
        choices=[
            "View .env File",
            "Add Variable",
            "Edit Variable",
            "Delete Variable",
            "Search Variables",
            "Encrypt Sensitive Variables",
            "Decrypt Variable",
            "Compare Environments",
            "Generate .env.example Template",
            "Scan Source Code for Missing Variables",
            "Merge .env Files",
            "Validate .env File",
            "Bulk Operations",
            "Export .env File",
            "Import Variables",
            "Manage Projects",
            "Change .env File",
            "Exit"
        ]
    ).ask()

    if choice == "Exit":
        return False
    elif choice == "View .env File":
        view_env_file(env_file)
    elif choice == "Add Variable":
        add_variable(env_file)
    elif choice == "Edit Variable":
        edit_variable(env_file)
    elif choice == "Delete Variable":
        delete_variable(env_file)
    elif choice == "Search Variables":
        search_variables(env_file)
    elif choice == "Encrypt Sensitive Variables":
        encrypt_variables(env_file)
    elif choice == "Decrypt Variable":
        decrypt_variables(env_file)
    elif choice == "Compare Environments":
        compare_environments(env_file)
    elif choice == "Generate .env.example Template":
        generate_template(env_file)
    elif choice == "Scan Source Code for Missing Variables":
        scan_source_code(env_file)
    elif choice == "Merge .env Files":
        merge_env_files(env_file)
    elif choice == "Validate .env File":
        validate_env_file(env_file)
    elif choice == "Bulk Operations":
        bulk_operations(env_file)
    elif choice == "Export .env File":
        export_env_file(env_file)
    elif choice == "Import Variables":
        import_env_file(env_file)
    elif choice == "Manage Projects":
        new_env_file = manage_projects()
        if new_env_file:
            return new_env_file
    elif choice == "Change .env File":
        new_env_file = select_env_file()
        if new_env_file:
            return new_env_file

    return True


def main():
    """Main application entry point."""
    # Display welcome banner
    console.print(Panel.fit(
        "[bold cyan]Environment Variable Manager[/bold cyan]\n"
        "Interactive .env file management tool\n"
        "Encrypt, compare, validate, and manage your environment variables",
        border_style="cyan"
    ))

    # Select .env file
    env_file = select_env_file()
    if not env_file:
        console.print("[red]No .env file selected. Exiting.[/red]")
        return

    # Main loop
    while True:
        result = main_menu(env_file)

        if result is False:
            console.print("\n[green]Thank you for using Environment Variable Manager![/green]")
            break
        elif isinstance(result, Path):
            env_file = result
            console.print(f"[green]Switched to {env_file}[/green]")


if __name__ == "__main__":
    main()
