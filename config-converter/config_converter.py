#!/usr/bin/env python3
"""
Configuration File Converter & Validator
A comprehensive CLI tool for converting, validating, and manipulating configuration files.
Supports JSON, YAML, and TOML formats with deep operations and interactive workflows.
"""

import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Tuple, Optional, Union
import copy

import yaml
import toml
import questionary
from rich.console import Console
from rich.syntax import Syntax
from rich.table import Table
from rich.tree import Tree
from rich.panel import Panel
from jsonschema import validate, ValidationError, Draft7Validator

# ============================================================================
# CONSTANTS & CONFIGURATION
# ============================================================================

FORMAT_EXTENSIONS = {
    'json': ['.json'],
    'yaml': ['.yaml', '.yml'],
    'toml': ['.toml']
}

INDENT_OPTIONS = ['2 spaces', '4 spaces', 'tab']
INDENT_MAP = {'2 spaces': 2, '4 spaces': 4, 'tab': '\t'}

OUTPUT_DIR = 'config_output'

console = Console()

# ============================================================================
# FILE FORMAT DETECTION & PARSING
# ============================================================================

def detect_format_from_extension(filepath: str) -> Optional[str]:
    """
    Detect config format from file extension.

    Args:
        filepath: Path to the config file

    Returns:
        Format name ('json', 'yaml', 'toml') or None if unknown
    """
    ext = Path(filepath).suffix.lower()
    for fmt, extensions in FORMAT_EXTENSIONS.items():
        if ext in extensions:
            return fmt
    return None


def detect_format_from_content(content: str) -> str:
    """
    Detect format by attempting to parse content with each parser.

    Args:
        content: Raw file content as string

    Returns:
        Detected format name or 'unknown'
    """
    # Try JSON first (most strict)
    try:
        json.loads(content)
        return 'json'
    except (json.JSONDecodeError, ValueError):
        pass

    # Try YAML (very permissive, so check carefully)
    try:
        data = yaml.safe_load(content)
        if data is not None:  # YAML can parse empty files as None
            return 'yaml'
    except yaml.YAMLError:
        pass

    # Try TOML
    try:
        toml.loads(content)
        return 'toml'
    except toml.TomlDecodeError:
        pass

    return 'unknown'


def load_config_file(filepath: str) -> Tuple[Any, str]:
    """
    Load config file with auto-format detection.

    Args:
        filepath: Path to config file

    Returns:
        Tuple of (parsed_data, format_name)

    Raises:
        ValueError: If format cannot be detected or parsing fails
    """
    if not os.path.exists(filepath):
        raise ValueError(f"File not found: {filepath}")

    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()

    # Try extension-based detection first
    fmt = detect_format_from_extension(filepath)
    if fmt is None:
        fmt = detect_format_from_content(content)

    console.print(f"[cyan]Detected format:[/cyan] {fmt.upper()}")

    # Parse with detected format
    try:
        if fmt == 'json':
            data = json.loads(content)
        elif fmt == 'yaml':
            data = yaml.safe_load(content)
        elif fmt == 'toml':
            data = toml.loads(content)
        else:
            raise ValueError(f"Unknown or unsupported format: {fmt}")

        return data, fmt
    except Exception as e:
        raise ValueError(f"Failed to parse {fmt.upper()}: {str(e)}")


def save_config_file(data: Any, filepath: str, fmt: str, indent: Union[int, str] = 2) -> None:
    """
    Save data to config file in specified format.

    Args:
        data: Python data structure to save
        filepath: Output file path
        fmt: Target format ('json', 'yaml', 'toml')
        indent: Indentation (2, 4, or '\t' for tabs)
    """
    os.makedirs(os.path.dirname(filepath) if os.path.dirname(filepath) else '.', exist_ok=True)

    with open(filepath, 'w', encoding='utf-8') as f:
        if fmt == 'json':
            if isinstance(indent, str):  # tab
                json.dump(data, f, indent='\t', ensure_ascii=False)
            else:
                json.dump(data, f, indent=indent, ensure_ascii=False)
        elif fmt == 'yaml':
            yaml.safe_dump(data, f, default_flow_style=False, allow_unicode=True, indent=indent if isinstance(indent, int) else 2)
        elif fmt == 'toml':
            toml.dump(data, f)
        else:
            raise ValueError(f"Unsupported format: {fmt}")


# ============================================================================
# CONVERSION OPERATIONS
# ============================================================================

def convert_format(input_file: str, output_format: str, indent: Union[int, str] = 2) -> str:
    """
    Convert config file to different format.

    Args:
        input_file: Source file path
        output_format: Target format ('json', 'yaml', 'toml')
        indent: Indentation for output

    Returns:
        Output file path
    """
    data, source_fmt = load_config_file(input_file)

    # Generate output filename
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    base_name = Path(input_file).stem
    output_file = os.path.join(OUTPUT_DIR, f"{base_name}_converted_{timestamp}.{output_format}")

    save_config_file(data, output_file, output_format, indent)

    console.print(f"[green]✓[/green] Converted {source_fmt.upper()} → {output_format.upper()}")
    return output_file


def pretty_print_config(input_file: str, indent: Union[int, str] = 2) -> str:
    """
    Format/beautify config file with specified indentation.

    Args:
        input_file: Source file path
        indent: Indentation style

    Returns:
        Output file path
    """
    data, fmt = load_config_file(input_file)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    base_name = Path(input_file).stem
    output_file = os.path.join(OUTPUT_DIR, f"{base_name}_pretty_{timestamp}.{fmt}")

    save_config_file(data, output_file, fmt, indent)

    console.print(f"[green]✓[/green] Formatted with {indent} indent")
    return output_file


def minify_json(input_file: str) -> str:
    """
    Minify JSON file (compact, single line).

    Args:
        input_file: Source JSON file path

    Returns:
        Output file path with size comparison
    """
    data, fmt = load_config_file(input_file)

    if fmt != 'json':
        console.print("[yellow]⚠[/yellow] Warning: Minification is most effective for JSON")

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    base_name = Path(input_file).stem
    output_file = os.path.join(OUTPUT_DIR, f"{base_name}_minified_{timestamp}.json")

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(data, f, separators=(',', ':'), ensure_ascii=False)

    original_size = os.path.getsize(input_file)
    minified_size = os.path.getsize(output_file)
    reduction = ((original_size - minified_size) / original_size) * 100

    console.print(f"[green]✓[/green] Minified: {original_size} → {minified_size} bytes ({reduction:.1f}% reduction)")
    return output_file


# ============================================================================
# VALIDATION OPERATIONS
# ============================================================================

def validate_syntax(input_file: str) -> bool:
    """
    Validate config file syntax.

    Args:
        input_file: File path to validate

    Returns:
        True if valid, False otherwise
    """
    try:
        data, fmt = load_config_file(input_file)
        console.print(f"[green]✓[/green] Valid {fmt.upper()} syntax")
        return True
    except ValueError as e:
        console.print(f"[red]✗[/red] Invalid syntax: {str(e)}")
        return False


def validate_json_schema(input_file: str, schema_file: str) -> bool:
    """
    Validate JSON against a JSON Schema.

    Args:
        input_file: JSON file to validate
        schema_file: JSON Schema file

    Returns:
        True if valid, False otherwise
    """
    try:
        data, _ = load_config_file(input_file)
        schema, _ = load_config_file(schema_file)

        validator = Draft7Validator(schema)
        errors = list(validator.iter_errors(data))

        if not errors:
            console.print("[green]✓[/green] Schema validation passed")
            return True
        else:
            console.print(f"[red]✗[/red] Schema validation failed with {len(errors)} error(s):")
            for idx, error in enumerate(errors, 1):
                path = " → ".join(str(p) for p in error.path) if error.path else "root"
                console.print(f"  {idx}. [yellow]{path}:[/yellow] {error.message}")
            return False
    except Exception as e:
        console.print(f"[red]✗[/red] Validation error: {str(e)}")
        return False


# ============================================================================
# COMPARISON & DIFF OPERATIONS
# ============================================================================

def deep_diff(obj1: Any, obj2: Any, path: str = "") -> Dict[str, List[str]]:
    """
    Recursively compare two objects and track differences.

    Args:
        obj1: First object
        obj2: Second object
        path: Current path in nested structure

    Returns:
        Dict with 'added', 'removed', 'changed', 'unchanged' keys
    """
    diff = {'added': [], 'removed': [], 'changed': [], 'unchanged': []}

    # Handle different types
    if type(obj1) != type(obj2):
        diff['changed'].append(f"{path}: type mismatch ({type(obj1).__name__} vs {type(obj2).__name__})")
        return diff

    # Handle dictionaries
    if isinstance(obj1, dict):
        all_keys = set(obj1.keys()) | set(obj2.keys())
        for key in all_keys:
            current_path = f"{path}.{key}" if path else key

            if key not in obj2:
                diff['removed'].append(current_path)
            elif key not in obj1:
                diff['added'].append(current_path)
            else:
                # Recursive comparison
                sub_diff = deep_diff(obj1[key], obj2[key], current_path)
                for category in diff:
                    diff[category].extend(sub_diff[category])

    # Handle lists
    elif isinstance(obj1, list):
        if len(obj1) != len(obj2):
            diff['changed'].append(f"{path}: length mismatch ({len(obj1)} vs {len(obj2)})")
        else:
            for idx, (item1, item2) in enumerate(zip(obj1, obj2)):
                current_path = f"{path}[{idx}]"
                sub_diff = deep_diff(item1, item2, current_path)
                for category in diff:
                    diff[category].extend(sub_diff[category])

    # Handle primitives
    else:
        if obj1 == obj2:
            diff['unchanged'].append(path)
        else:
            diff['changed'].append(f"{path}: {repr(obj1)} → {repr(obj2)}")

    return diff


def diff_configs(file1: str, file2: str) -> None:
    """
    Compare two config files and display differences.

    Args:
        file1: First config file
        file2: Second config file
    """
    data1, fmt1 = load_config_file(file1)
    data2, fmt2 = load_config_file(file2)

    console.print(f"\n[cyan]Comparing:[/cyan] {Path(file1).name} ({fmt1.upper()}) vs {Path(file2).name} ({fmt2.upper()})\n")

    diff = deep_diff(data1, data2)

    # Create tree view
    tree = Tree("📊 Differences")

    if diff['added']:
        added_branch = tree.add("[green]➕ Added[/green]")
        for item in diff['added']:
            added_branch.add(item)

    if diff['removed']:
        removed_branch = tree.add("[red]➖ Removed[/red]")
        for item in diff['removed']:
            removed_branch.add(item)

    if diff['changed']:
        changed_branch = tree.add("[yellow]🔄 Changed[/yellow]")
        for item in diff['changed']:
            changed_branch.add(item)

    console.print(tree)

    # Summary
    total = len(diff['added']) + len(diff['removed']) + len(diff['changed']) + len(diff['unchanged'])
    table = Table(title="Summary")
    table.add_column("Category", style="cyan")
    table.add_column("Count", style="magenta", justify="right")

    table.add_row("Added", str(len(diff['added'])))
    table.add_row("Removed", str(len(diff['removed'])))
    table.add_row("Changed", str(len(diff['changed'])))
    table.add_row("Unchanged", str(len(diff['unchanged'])))
    table.add_row("Total Keys", str(total), style="bold")

    console.print("\n", table)


# ============================================================================
# MERGE OPERATIONS
# ============================================================================

def deep_merge(obj1: Any, obj2: Any, strategy: str = 'right') -> Any:
    """
    Deep merge two objects with conflict resolution.

    Args:
        obj1: First object (base)
        obj2: Second object (overlay)
        strategy: 'left', 'right', or 'interactive'

    Returns:
        Merged object
    """
    if not isinstance(obj1, dict) or not isinstance(obj2, dict):
        # For non-dict types, use strategy
        if strategy == 'left':
            return obj1
        elif strategy == 'right':
            return obj2
        else:  # interactive
            choice = questionary.select(
                f"Conflict: {repr(obj1)} vs {repr(obj2)}",
                choices=['Use left', 'Use right']
            ).ask()
            return obj1 if choice == 'Use left' else obj2

    result = copy.deepcopy(obj1)

    for key, value in obj2.items():
        if key in result:
            # Recursive merge for nested dicts
            if isinstance(result[key], dict) and isinstance(value, dict):
                result[key] = deep_merge(result[key], value, strategy)
            elif isinstance(result[key], list) and isinstance(value, list):
                # For arrays, concatenate (can be extended with other strategies)
                result[key] = result[key] + value
            else:
                # Conflict resolution
                if strategy == 'right':
                    result[key] = value
                elif strategy == 'interactive':
                    choice = questionary.select(
                        f"Conflict at '{key}': {repr(result[key])} vs {repr(value)}",
                        choices=['Use left', 'Use right']
                    ).ask()
                    if choice == 'Use right':
                        result[key] = value
        else:
            result[key] = value

    return result


def merge_configs(file1: str, file2: str, strategy: str = 'right') -> str:
    """
    Merge two config files with conflict resolution.

    Args:
        file1: First config file (base)
        file2: Second config file (overlay)
        strategy: Merge strategy

    Returns:
        Output file path
    """
    data1, fmt1 = load_config_file(file1)
    data2, fmt2 = load_config_file(file2)

    merged = deep_merge(data1, data2, strategy)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = os.path.join(OUTPUT_DIR, f"merged_{timestamp}.{fmt1}")

    save_config_file(merged, output_file, fmt1)

    console.print(f"[green]✓[/green] Merged with '{strategy}' strategy")
    return output_file


# ============================================================================
# QUERY & EXTRACTION OPERATIONS
# ============================================================================

def get_nested_value(data: Any, path: str) -> Any:
    """
    Extract value from nested structure using dot notation.

    Args:
        data: Data structure to query
        path: Dot notation path (e.g., 'server.host' or 'items[0].name')

    Returns:
        Extracted value

    Raises:
        KeyError: If path doesn't exist
    """
    # Parse path with array indexing support
    parts = re.split(r'\.|\[|\]', path)
    parts = [p for p in parts if p]  # Remove empty strings

    current = data
    for part in parts:
        if part.isdigit():  # Array index
            current = current[int(part)]
        else:  # Dict key
            current = current[part]

    return current


def query_config(input_file: str, path: str) -> None:
    """
    Query and extract values from config using dot notation.

    Args:
        input_file: Config file to query
        path: Query path with optional wildcards
    """
    data, fmt = load_config_file(input_file)

    try:
        # Handle wildcard queries (basic implementation)
        if '*' in path:
            console.print("[yellow]Wildcard queries not fully implemented yet[/yellow]")
            return

        value = get_nested_value(data, path)

        console.print(f"\n[cyan]Path:[/cyan] {path}")
        console.print(f"[cyan]Value:[/cyan]")

        # Pretty print the value
        if isinstance(value, (dict, list)):
            syntax = Syntax(json.dumps(value, indent=2), "json", theme="monokai")
            console.print(syntax)
        else:
            console.print(f"  {repr(value)}")

    except (KeyError, IndexError, TypeError) as e:
        console.print(f"[red]✗[/red] Path not found: {path}")


# ============================================================================
# FLATTEN & SORT OPERATIONS
# ============================================================================

def flatten_dict(data: Dict, parent_key: str = '', sep: str = '.') -> Dict:
    """
    Flatten nested dictionary to dot-notation keys.

    Args:
        data: Nested dictionary
        parent_key: Parent key prefix
        sep: Separator character

    Returns:
        Flattened dictionary
    """
    items = []
    for k, v in data.items():
        new_key = f"{parent_key}{sep}{k}" if parent_key else k
        if isinstance(v, dict):
            items.extend(flatten_dict(v, new_key, sep=sep).items())
        elif isinstance(v, list):
            for i, item in enumerate(v):
                if isinstance(item, dict):
                    items.extend(flatten_dict(item, f"{new_key}[{i}]", sep=sep).items())
                else:
                    items.append((f"{new_key}[{i}]", item))
        else:
            items.append((new_key, v))
    return dict(items)


def unflatten_dict(data: Dict, sep: str = '.') -> Dict:
    """
    Unflatten dot-notation dictionary to nested structure.

    Args:
        data: Flattened dictionary
        sep: Separator character

    Returns:
        Nested dictionary
    """
    result = {}
    for key, value in data.items():
        parts = key.split(sep)
        current = result
        for part in parts[:-1]:
            if part not in current:
                current[part] = {}
            current = current[part]
        current[parts[-1]] = value
    return result


def sort_keys_recursive(data: Any) -> Any:
    """
    Recursively sort all dictionary keys alphabetically.

    Args:
        data: Data structure to sort

    Returns:
        Data structure with sorted keys
    """
    if isinstance(data, dict):
        return {k: sort_keys_recursive(v) for k, v in sorted(data.items())}
    elif isinstance(data, list):
        return [sort_keys_recursive(item) for item in data]
    else:
        return data


# ============================================================================
# TEMPLATE & ENVIRONMENT OPERATIONS
# ============================================================================

def find_template_variables(data: Any, pattern: str = r'\{\{(\w+)\}\}') -> List[str]:
    """
    Find all template variables in data structure.

    Args:
        data: Data structure to scan
        pattern: Regex pattern for variables

    Returns:
        List of unique variable names
    """
    variables = set()

    def scan(obj):
        if isinstance(obj, str):
            matches = re.findall(pattern, obj)
            variables.update(matches)
        elif isinstance(obj, dict):
            for v in obj.values():
                scan(v)
        elif isinstance(obj, list):
            for item in obj:
                scan(item)

    scan(data)
    return sorted(list(variables))


def substitute_variables(data: Any, replacements: Dict[str, str], pattern: str = r'\{\{(\w+)\}\}') -> Any:
    """
    Substitute template variables with values.

    Args:
        data: Data structure with variables
        replacements: Dict mapping variable names to values
        pattern: Regex pattern for variables

    Returns:
        Data with substituted values
    """
    def replace(obj):
        if isinstance(obj, str):
            for var, value in replacements.items():
                obj = re.sub(pattern.replace(r'(\w+)', var), str(value), obj)
            return obj
        elif isinstance(obj, dict):
            return {k: replace(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [replace(item) for item in obj]
        else:
            return obj

    return replace(data)


def inject_env_vars(data: Any) -> Any:
    """
    Replace ${ENV_VAR} patterns with environment variable values.

    Args:
        data: Data structure with environment variable references

    Returns:
        Data with injected environment variables
    """
    def replace_env(obj):
        if isinstance(obj, str):
            # Find all ${VAR} patterns
            def env_replacer(match):
                var_name = match.group(1)
                return os.environ.get(var_name, match.group(0))  # Keep original if not found

            return re.sub(r'\$\{(\w+)\}', env_replacer, obj)
        elif isinstance(obj, dict):
            return {k: replace_env(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [replace_env(item) for item in obj]
        else:
            return obj

    return replace_env(data)


# ============================================================================
# BATCH OPERATIONS
# ============================================================================

def batch_convert(directory: str, output_format: str) -> None:
    """
    Convert all config files in a directory to specified format.

    Args:
        directory: Directory containing config files
        output_format: Target format
    """
    if not os.path.isdir(directory):
        console.print(f"[red]✗[/red] Not a directory: {directory}")
        return

    config_files = []
    for ext_list in FORMAT_EXTENSIONS.values():
        for ext in ext_list:
            config_files.extend(Path(directory).glob(f"*{ext}"))

    if not config_files:
        console.print("[yellow]No config files found in directory[/yellow]")
        return

    console.print(f"[cyan]Found {len(config_files)} config file(s)[/cyan]\n")

    for file in config_files:
        try:
            output = convert_format(str(file), output_format)
            console.print(f"  ✓ {file.name} → {Path(output).name}")
        except Exception as e:
            console.print(f"  ✗ {file.name}: {str(e)}")


# ============================================================================
# DISPLAY & OUTPUT UTILITIES
# ============================================================================

def display_config(filepath: str) -> None:
    """
    Display config file with syntax highlighting.

    Args:
        filepath: Path to config file
    """
    _, fmt = load_config_file(filepath)

    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()

    syntax = Syntax(content, fmt, theme="monokai", line_numbers=True)
    console.print(syntax)


def generate_output_path(base_name: str, operation: str, ext: str) -> str:
    """
    Generate timestamped output file path.

    Args:
        base_name: Original filename without extension
        operation: Operation name
        ext: File extension

    Returns:
        Full output path
    """
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return os.path.join(OUTPUT_DIR, f"{base_name}_{operation}_{timestamp}.{ext}")


# ============================================================================
# INTERACTIVE MENU SYSTEM
# ============================================================================

def show_welcome() -> None:
    """Display welcome banner."""
    banner = """
    ╔═══════════════════════════════════════════════════╗
    ║   Config Converter & Validator                    ║
    ║   JSON · YAML · TOML                              ║
    ╚═══════════════════════════════════════════════════╝
    """
    console.print(Panel(banner, style="bold cyan"))


def select_file(prompt: str = "Select config file") -> str:
    """
    Interactive file selection.

    Args:
        prompt: Prompt message

    Returns:
        Selected file path
    """
    return questionary.path(prompt, only_files=True).ask()


def main_menu() -> None:
    """Main interactive menu loop."""
    show_welcome()

    # Ensure output directory exists
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    operations = [
        "Convert Between Formats",
        "Pretty Print / Format",
        "Minify JSON",
        "Validate Syntax",
        "Validate Against JSON Schema",
        "Diff Two Configs",
        "Merge Configs",
        "Query/Extract Value",
        "Flatten Config",
        "Unflatten Config",
        "Sort Keys",
        "Template Variable Substitution",
        "Environment Variable Injection",
        "Batch Convert Directory",
        "Exit"
    ]

    while True:
        choice = questionary.select(
            "\nSelect operation:",
            choices=operations
        ).ask()

        if choice is None or choice == "Exit":
            console.print("\n[cyan]Goodbye![/cyan]")
            break

        try:
            if choice == "Convert Between Formats":
                input_file = select_file("Select source config file")
                if not input_file:
                    continue

                target_format = questionary.select(
                    "Select target format:",
                    choices=['json', 'yaml', 'toml']
                ).ask()

                indent_choice = questionary.select(
                    "Select indentation:",
                    choices=INDENT_OPTIONS
                ).ask()

                indent = INDENT_MAP[indent_choice]
                output = convert_format(input_file, target_format, indent)

                if questionary.confirm("Display output?").ask():
                    display_config(output)

            elif choice == "Pretty Print / Format":
                input_file = select_file("Select config file to format")
                if not input_file:
                    continue

                indent_choice = questionary.select(
                    "Select indentation:",
                    choices=INDENT_OPTIONS
                ).ask()

                indent = INDENT_MAP[indent_choice]
                output = pretty_print_config(input_file, indent)

                if questionary.confirm("Display output?").ask():
                    display_config(output)

            elif choice == "Minify JSON":
                input_file = select_file("Select JSON file to minify")
                if not input_file:
                    continue

                output = minify_json(input_file)

            elif choice == "Validate Syntax":
                input_file = select_file("Select config file to validate")
                if not input_file:
                    continue

                validate_syntax(input_file)

            elif choice == "Validate Against JSON Schema":
                input_file = select_file("Select JSON file to validate")
                if not input_file:
                    continue

                schema_file = select_file("Select JSON Schema file")
                if not schema_file:
                    continue

                validate_json_schema(input_file, schema_file)

            elif choice == "Diff Two Configs":
                file1 = select_file("Select first config file")
                if not file1:
                    continue

                file2 = select_file("Select second config file")
                if not file2:
                    continue

                diff_configs(file1, file2)

            elif choice == "Merge Configs":
                file1 = select_file("Select base config file")
                if not file1:
                    continue

                file2 = select_file("Select overlay config file")
                if not file2:
                    continue

                strategy = questionary.select(
                    "Conflict resolution strategy:",
                    choices=['left', 'right', 'interactive']
                ).ask()

                output = merge_configs(file1, file2, strategy)

                if questionary.confirm("Display merged output?").ask():
                    display_config(output)

            elif choice == "Query/Extract Value":
                input_file = select_file("Select config file")
                if not input_file:
                    continue

                path = questionary.text("Enter query path (e.g., server.host or items[0].name):").ask()
                if path:
                    query_config(input_file, path)

            elif choice == "Flatten Config":
                input_file = select_file("Select config file to flatten")
                if not input_file:
                    continue

                data, fmt = load_config_file(input_file)
                flattened = flatten_dict(data)

                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                output = os.path.join(OUTPUT_DIR, f"flattened_{timestamp}.json")
                save_config_file(flattened, output, 'json')

                console.print(f"[green]✓[/green] Flattened config saved")

                if questionary.confirm("Display output?").ask():
                    display_config(output)

            elif choice == "Unflatten Config":
                input_file = select_file("Select flattened config file")
                if not input_file:
                    continue

                data, fmt = load_config_file(input_file)
                unflattened = unflatten_dict(data)

                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                output = os.path.join(OUTPUT_DIR, f"unflattened_{timestamp}.json")
                save_config_file(unflattened, output, 'json')

                console.print(f"[green]✓[/green] Unflattened config saved")

                if questionary.confirm("Display output?").ask():
                    display_config(output)

            elif choice == "Sort Keys":
                input_file = select_file("Select config file")
                if not input_file:
                    continue

                data, fmt = load_config_file(input_file)
                sorted_data = sort_keys_recursive(data)

                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                output = os.path.join(OUTPUT_DIR, f"sorted_{timestamp}.{fmt}")
                save_config_file(sorted_data, output, fmt)

                console.print(f"[green]✓[/green] Keys sorted alphabetically")

                if questionary.confirm("Display output?").ask():
                    display_config(output)

            elif choice == "Template Variable Substitution":
                input_file = select_file("Select config file with template variables")
                if not input_file:
                    continue

                data, fmt = load_config_file(input_file)
                variables = find_template_variables(data)

                if not variables:
                    console.print("[yellow]No template variables found ({{variable}} pattern)[/yellow]")
                    continue

                console.print(f"\n[cyan]Found {len(variables)} variable(s):[/cyan] {', '.join(variables)}\n")

                replacements = {}
                for var in variables:
                    value = questionary.text(f"Value for {{{{var}}}}:").ask()
                    if value:
                        replacements[var] = value

                substituted = substitute_variables(data, replacements)

                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                output = os.path.join(OUTPUT_DIR, f"substituted_{timestamp}.{fmt}")
                save_config_file(substituted, output, fmt)

                console.print(f"[green]✓[/green] Variables substituted")

                if questionary.confirm("Display output?").ask():
                    display_config(output)

            elif choice == "Environment Variable Injection":
                input_file = select_file("Select config file with ${ENV_VAR} patterns")
                if not input_file:
                    continue

                data, fmt = load_config_file(input_file)
                injected = inject_env_vars(data)

                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                output = os.path.join(OUTPUT_DIR, f"env_injected_{timestamp}.{fmt}")
                save_config_file(injected, output, fmt)

                console.print(f"[green]✓[/green] Environment variables injected")

                if questionary.confirm("Display output?").ask():
                    display_config(output)

            elif choice == "Batch Convert Directory":
                directory = questionary.path("Select directory with config files:", only_directories=True).ask()
                if not directory:
                    continue

                target_format = questionary.select(
                    "Select target format:",
                    choices=['json', 'yaml', 'toml']
                ).ask()

                batch_convert(directory, target_format)

        except Exception as e:
            console.print(f"\n[red]Error:[/red] {str(e)}\n")


# ============================================================================
# ENTRY POINT
# ============================================================================

if __name__ == "__main__":
    main_menu()
