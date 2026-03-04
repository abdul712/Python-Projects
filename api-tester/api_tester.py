#!/usr/bin/env python3
"""
Interactive REST API Testing Tool
A comprehensive CLI tool for testing REST APIs with profiles, environments, and history.
"""

import os
import sys
import json
import yaml
import re
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple
from urllib.parse import urlencode

import requests
import questionary
from questionary import Style
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.syntax import Syntax
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich import box

# ============================================================================
# CONSTANTS AND CONFIGURATION
# ============================================================================

HTTP_METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"]

STATUS_COLORS = {
    "2xx": "green",
    "3xx": "yellow",
    "4xx": "red",
    "5xx": "red",
    "default": "white"
}

METHOD_COLORS = {
    "GET": "cyan",
    "POST": "green",
    "PUT": "blue",
    "PATCH": "magenta",
    "DELETE": "red",
    "HEAD": "yellow",
    "OPTIONS": "white"
}

# Application directories - stored in user's home directory
BASE_DIR = Path.home() / ".api_tester"
PROFILES_DIR = BASE_DIR / "profiles"
ENVIRONMENTS_DIR = BASE_DIR / "environments"
HISTORY_FILE = BASE_DIR / "history.json"
VARIABLES_FILE = BASE_DIR / "variables.json"

DEFAULT_TIMEOUT = 30
MAX_HISTORY_DISPLAY = 50

# Custom questionary style for better UX
custom_style = Style([
    ('qmark', 'fg:#673ab7 bold'),
    ('question', 'bold'),
    ('answer', 'fg:#f44336 bold'),
    ('pointer', 'fg:#673ab7 bold'),
    ('highlighted', 'fg:#673ab7 bold'),
    ('selected', 'fg:#cc5454'),
    ('separator', 'fg:#cc5454'),
    ('instruction', ''),
    ('text', ''),
])

console = Console()

# ============================================================================
# INITIALIZATION AND SETUP
# ============================================================================

def initialize_app() -> None:
    """
    Create necessary directories and files on first run.
    Ensures the application has a clean working environment.
    """
    BASE_DIR.mkdir(exist_ok=True)
    PROFILES_DIR.mkdir(exist_ok=True)
    ENVIRONMENTS_DIR.mkdir(exist_ok=True)

    if not HISTORY_FILE.exists():
        HISTORY_FILE.write_text("[]")

    if not VARIABLES_FILE.exists():
        VARIABLES_FILE.write_text("{}")


# ============================================================================
# VARIABLE INTERPOLATION AND ENVIRONMENT MANAGEMENT
# ============================================================================

def load_active_environment() -> Dict[str, str]:
    """
    Load the currently active environment variables.
    Returns empty dict if no environment is active.
    """
    try:
        variables = json.loads(VARIABLES_FILE.read_text())
        active_env = variables.get("active_environment")
        if active_env:
            env_file = ENVIRONMENTS_DIR / f"{active_env}.yaml"
            if env_file.exists():
                with open(env_file, 'r') as f:
                    return yaml.safe_load(f) or {}
        return variables.get("variables", {})
    except Exception as e:
        console.print(f"[yellow]Warning: Could not load environment: {e}[/yellow]")
        return {}


def interpolate_variables(text: str, variables: Dict[str, str]) -> str:
    """
    Replace {{variable_name}} placeholders with actual values from the environment.
    Uses regex to find all instances and substitute them.
    """
    if not text:
        return text

    def replace_match(match):
        var_name = match.group(1)
        return variables.get(var_name, match.group(0))

    return re.sub(r'\{\{(\w+)\}\}', replace_match, text)


def save_variable(key: str, value: str) -> None:
    """
    Save a variable to the global variables store.
    Used for request chaining where response values are extracted.
    """
    try:
        variables = json.loads(VARIABLES_FILE.read_text())
        if "variables" not in variables:
            variables["variables"] = {}
        variables["variables"][key] = value
        VARIABLES_FILE.write_text(json.dumps(variables, indent=2))
        console.print(f"[green]Variable '{key}' saved successfully[/green]")
    except Exception as e:
        console.print(f"[red]Error saving variable: {e}[/red]")


def extract_from_json(data: Any, path: str) -> Optional[str]:
    """
    Extract a value from JSON using dot notation (e.g., 'data.user.token').
    Handles nested dictionaries and arrays.
    """
    try:
        keys = path.split('.')
        value = data
        for key in keys:
            if isinstance(value, dict):
                value = value.get(key)
            elif isinstance(value, list) and key.isdigit():
                value = value[int(key)]
            else:
                return None
        return str(value) if value is not None else None
    except Exception:
        return None


# ============================================================================
# ENVIRONMENT MANAGEMENT
# ============================================================================

def list_environments() -> List[str]:
    """Get a list of all saved environment names."""
    return [f.stem for f in ENVIRONMENTS_DIR.glob("*.yaml")]


def create_environment() -> None:
    """
    Interactive creation of a new environment.
    Prompts for name and key-value pairs.
    """
    name = questionary.text(
        "Environment name:",
        style=custom_style
    ).ask()

    if not name:
        return

    variables = {}
    console.print("\n[cyan]Add environment variables (leave key empty to finish)[/cyan]")

    while True:
        key = questionary.text("Variable name:", style=custom_style).ask()
        if not key:
            break
        value = questionary.text(f"Value for '{key}':", style=custom_style).ask()
        variables[key] = value

    env_file = ENVIRONMENTS_DIR / f"{name}.yaml"
    with open(env_file, 'w') as f:
        yaml.dump(variables, f)

    console.print(f"[green]Environment '{name}' created successfully[/green]")


def switch_environment() -> None:
    """
    Switch the active environment.
    All requests will use variables from the selected environment.
    """
    environments = list_environments()
    if not environments:
        console.print("[yellow]No environments found. Create one first.[/yellow]")
        return

    choice = questionary.select(
        "Select environment:",
        choices=environments + ["[None - Clear active environment]"],
        style=custom_style
    ).ask()

    if not choice:
        return

    variables = json.loads(VARIABLES_FILE.read_text()) if VARIABLES_FILE.exists() else {}

    if choice == "[None - Clear active environment]":
        variables["active_environment"] = None
        console.print("[yellow]Active environment cleared[/yellow]")
    else:
        variables["active_environment"] = choice
        console.print(f"[green]Switched to environment: {choice}[/green]")

    VARIABLES_FILE.write_text(json.dumps(variables, indent=2))


def view_environments() -> None:
    """
    Display all environments in a formatted table.
    Shows which environment is currently active.
    """
    environments = list_environments()
    if not environments:
        console.print("[yellow]No environments found[/yellow]")
        return

    variables = json.loads(VARIABLES_FILE.read_text()) if VARIABLES_FILE.exists() else {}
    active_env = variables.get("active_environment")

    table = Table(title="Environments", box=box.ROUNDED)
    table.add_column("Name", style="cyan")
    table.add_column("Variables", style="white")
    table.add_column("Status", style="green")

    for env_name in environments:
        env_file = ENVIRONMENTS_DIR / f"{env_name}.yaml"
        with open(env_file, 'r') as f:
            env_vars = yaml.safe_load(f) or {}

        var_count = len(env_vars)
        status = "ACTIVE" if env_name == active_env else ""
        table.add_row(env_name, str(var_count), status)

    console.print(table)


# ============================================================================
# REQUEST HISTORY MANAGEMENT
# ============================================================================

def load_history() -> List[Dict]:
    """Load request history from JSON file."""
    try:
        return json.loads(HISTORY_FILE.read_text())
    except Exception:
        return []


def save_to_history(request_data: Dict, response_data: Dict) -> None:
    """
    Save a completed request to history with timestamp and response metadata.
    Keeps a rolling log of all API interactions.
    """
    history = load_history()

    entry = {
        "timestamp": datetime.now().isoformat(),
        "method": request_data["method"],
        "url": request_data["url"],
        "status_code": response_data.get("status_code"),
        "response_time_ms": response_data.get("response_time_ms"),
        "request": request_data,
        "response_size": response_data.get("size", 0)
    }

    history.append(entry)
    HISTORY_FILE.write_text(json.dumps(history, indent=2))


def view_history() -> None:
    """
    Display request history in a rich table.
    Shows recent requests with key metrics.
    """
    history = load_history()
    if not history:
        console.print("[yellow]No request history found[/yellow]")
        return

    # Show most recent first
    history = list(reversed(history))[:MAX_HISTORY_DISPLAY]

    table = Table(title=f"Request History (Last {len(history)})", box=box.ROUNDED)
    table.add_column("#", style="dim", width=4)
    table.add_column("Timestamp", style="cyan")
    table.add_column("Method", style="bold")
    table.add_column("URL", style="white", overflow="fold")
    table.add_column("Status", style="bold")
    table.add_column("Time (ms)", justify="right")

    for idx, entry in enumerate(history, 1):
        method = entry["method"]
        status = entry.get("status_code", "N/A")
        status_color = get_status_color(status if isinstance(status, int) else 0)
        method_color = METHOD_COLORS.get(method, "white")

        table.add_row(
            str(idx),
            entry["timestamp"][:19],
            f"[{method_color}]{method}[/{method_color}]",
            entry["url"][:60],
            f"[{status_color}]{status}[/{status_color}]",
            str(entry.get("response_time_ms", "N/A"))
        )

    console.print(table)


def clear_history() -> None:
    """Clear all request history after confirmation."""
    confirm = questionary.confirm(
        "Are you sure you want to clear all history?",
        style=custom_style,
        default=False
    ).ask()

    if confirm:
        HISTORY_FILE.write_text("[]")
        console.print("[green]History cleared successfully[/green]")


# ============================================================================
# REQUEST PROFILE MANAGEMENT
# ============================================================================

def save_profile(request_data: Dict) -> None:
    """
    Save a request configuration as a reusable profile.
    Stores as YAML for easy editing.
    """
    name = questionary.text(
        "Profile name:",
        style=custom_style
    ).ask()

    if not name:
        return

    profile_file = PROFILES_DIR / f"{name}.yaml"
    with open(profile_file, 'w') as f:
        yaml.dump(request_data, f, default_flow_style=False)

    console.print(f"[green]Profile '{name}' saved successfully[/green]")


def load_profile() -> Optional[Dict]:
    """
    Load a saved request profile.
    Returns the profile data or None if cancelled.
    """
    profiles = [f.stem for f in PROFILES_DIR.glob("*.yaml")]
    if not profiles:
        console.print("[yellow]No profiles found[/yellow]")
        return None

    choice = questionary.select(
        "Select a profile:",
        choices=profiles,
        style=custom_style
    ).ask()

    if not choice:
        return None

    profile_file = PROFILES_DIR / f"{choice}.yaml"
    with open(profile_file, 'r') as f:
        return yaml.safe_load(f)


def list_profiles() -> None:
    """Display all saved profiles in a table."""
    profiles = list(PROFILES_DIR.glob("*.yaml"))
    if not profiles:
        console.print("[yellow]No profiles found[/yellow]")
        return

    table = Table(title="Saved Profiles", box=box.ROUNDED)
    table.add_column("Name", style="cyan")
    table.add_column("Method", style="bold")
    table.add_column("URL", style="white", overflow="fold")

    for profile_file in profiles:
        with open(profile_file, 'r') as f:
            data = yaml.safe_load(f)

        method = data.get("method", "N/A")
        method_color = METHOD_COLORS.get(method, "white")

        table.add_row(
            profile_file.stem,
            f"[{method_color}]{method}[/{method_color}]",
            data.get("url", "N/A")[:60]
        )

    console.print(table)


def delete_profile() -> None:
    """Delete a saved profile after confirmation."""
    profiles = [f.stem for f in PROFILES_DIR.glob("*.yaml")]
    if not profiles:
        console.print("[yellow]No profiles found[/yellow]")
        return

    choice = questionary.select(
        "Select profile to delete:",
        choices=profiles,
        style=custom_style
    ).ask()

    if not choice:
        return

    confirm = questionary.confirm(
        f"Delete profile '{choice}'?",
        style=custom_style,
        default=False
    ).ask()

    if confirm:
        profile_file = PROFILES_DIR / f"{choice}.yaml"
        profile_file.unlink()
        console.print(f"[green]Profile '{choice}' deleted successfully[/green]")


# ============================================================================
# REQUEST BUILDING
# ============================================================================

def build_headers() -> Dict[str, str]:
    """
    Interactive header builder.
    Allows adding multiple key-value pairs.
    """
    headers = {}
    console.print("\n[cyan]Add headers (leave key empty to finish)[/cyan]")

    while True:
        key = questionary.text("Header name:", style=custom_style).ask()
        if not key:
            break
        value = questionary.text(f"Value for '{key}':", style=custom_style).ask()
        headers[key] = value

    return headers


def build_query_params() -> Dict[str, str]:
    """
    Interactive query parameter builder.
    Parameters will be URL-encoded and appended to the URL.
    """
    params = {}
    console.print("\n[cyan]Add query parameters (leave key empty to finish)[/cyan]")

    while True:
        key = questionary.text("Parameter name:", style=custom_style).ask()
        if not key:
            break
        value = questionary.text(f"Value for '{key}':", style=custom_style).ask()
        params[key] = value

    return params


def build_request_body() -> Tuple[Optional[Any], str]:
    """
    Interactive request body builder.
    Supports JSON, form data, and raw text.
    Returns (body_data, content_type).
    """
    body_type = questionary.select(
        "Request body type:",
        choices=["None", "JSON", "Form Data", "Raw Text"],
        style=custom_style
    ).ask()

    if body_type == "None":
        return None, ""

    if body_type == "JSON":
        console.print("\n[cyan]Enter JSON body (multiline - Ctrl+D or Ctrl+Z when done):[/cyan]")
        lines = []
        try:
            while True:
                line = input()
                lines.append(line)
        except EOFError:
            pass

        json_text = "\n".join(lines)
        try:
            json_data = json.loads(json_text)
            return json_data, "application/json"
        except json.JSONDecodeError as e:
            console.print(f"[red]Invalid JSON: {e}[/red]")
            return None, ""

    elif body_type == "Form Data":
        form_data = {}
        console.print("\n[cyan]Add form fields (leave key empty to finish)[/cyan]")
        while True:
            key = questionary.text("Field name:", style=custom_style).ask()
            if not key:
                break
            value = questionary.text(f"Value for '{key}':", style=custom_style).ask()
            form_data[key] = value
        return form_data, "application/x-www-form-urlencoded"

    else:  # Raw Text
        text = questionary.text("Enter raw text:", style=custom_style).ask()
        return text, "text/plain"


def configure_authentication(headers: Dict[str, str], params: Dict[str, str]) -> None:
    """
    Configure authentication for the request.
    Modifies headers or params in-place based on auth type.
    """
    auth_type = questionary.select(
        "Authentication type:",
        choices=["None", "Bearer Token", "Basic Auth", "API Key (Header)", "API Key (Query)"],
        style=custom_style
    ).ask()

    if auth_type == "Bearer Token":
        token = questionary.text("Bearer token:", style=custom_style).ask()
        headers["Authorization"] = f"Bearer {token}"

    elif auth_type == "Basic Auth":
        username = questionary.text("Username:", style=custom_style).ask()
        password = questionary.password("Password:", style=custom_style).ask()
        import base64
        credentials = base64.b64encode(f"{username}:{password}".encode()).decode()
        headers["Authorization"] = f"Basic {credentials}"

    elif auth_type == "API Key (Header)":
        key_name = questionary.text("Header name:", style=custom_style).ask()
        key_value = questionary.text("API Key:", style=custom_style).ask()
        headers[key_name] = key_value

    elif auth_type == "API Key (Query)":
        key_name = questionary.text("Parameter name:", style=custom_style).ask()
        key_value = questionary.text("API Key:", style=custom_style).ask()
        params[key_name] = key_value


# ============================================================================
# REQUEST EXECUTION
# ============================================================================

def get_status_color(status_code: int) -> str:
    """
    Get color for status code based on HTTP conventions.
    2xx = success (green), 3xx = redirect (yellow), 4xx/5xx = error (red).
    """
    if 200 <= status_code < 300:
        return STATUS_COLORS["2xx"]
    elif 300 <= status_code < 400:
        return STATUS_COLORS["3xx"]
    elif 400 <= status_code < 500:
        return STATUS_COLORS["4xx"]
    elif 500 <= status_code < 600:
        return STATUS_COLORS["5xx"]
    return STATUS_COLORS["default"]


def send_request(request_data: Dict) -> Optional[Dict]:
    """
    Execute the HTTP request and return response data.
    Handles all error cases and displays results with Rich formatting.
    """
    # Load environment variables for interpolation
    env_vars = load_active_environment()

    # Interpolate variables in URL, headers, and body
    url = interpolate_variables(request_data["url"], env_vars)
    headers = {k: interpolate_variables(v, env_vars) for k, v in request_data.get("headers", {}).items()}
    params = request_data.get("params", {})

    # Interpolate body if it's a string or dict
    body = request_data.get("body")
    if isinstance(body, str):
        body = interpolate_variables(body, env_vars)
    elif isinstance(body, dict):
        body = {k: interpolate_variables(str(v), env_vars) for k, v in body.items()}

    timeout = request_data.get("timeout", DEFAULT_TIMEOUT)
    method = request_data["method"]

    console.print(f"\n[bold cyan]Sending {method} request to:[/bold cyan] {url}")

    try:
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
            transient=True
        ) as progress:
            progress.add_task(description="Sending request...", total=None)

            start_time = datetime.now()

            # Prepare request based on content type
            if request_data.get("content_type") == "application/json" and body:
                response = requests.request(
                    method=method,
                    url=url,
                    headers=headers,
                    params=params,
                    json=body,
                    timeout=timeout
                )
            else:
                response = requests.request(
                    method=method,
                    url=url,
                    headers=headers,
                    params=params,
                    data=body,
                    timeout=timeout
                )

            end_time = datetime.now()
            response_time_ms = int((end_time - start_time).total_seconds() * 1000)

        # Format response data
        response_data = {
            "status_code": response.status_code,
            "headers": dict(response.headers),
            "response_time_ms": response_time_ms,
            "size": len(response.content),
            "body": response.text
        }

        # Display response
        display_response(response_data)

        # Save to history
        save_to_history(request_data, response_data)

        return response_data

    except requests.exceptions.ConnectionError:
        console.print("[red]Connection Error: Could not connect to the server[/red]")
        return None
    except requests.exceptions.Timeout:
        console.print(f"[red]Timeout Error: Request took longer than {timeout} seconds[/red]")
        return None
    except requests.exceptions.RequestException as e:
        console.print(f"[red]Request Error: {e}[/red]")
        return None
    except Exception as e:
        console.print(f"[red]Unexpected Error: {e}[/red]")
        return None


def display_response(response_data: Dict) -> None:
    """
    Display response data using Rich formatting.
    Shows status, headers, body with syntax highlighting, and metrics.
    """
    status_code = response_data["status_code"]
    status_color = get_status_color(status_code)

    # Status line
    console.print(f"\n[{status_color}]Status: {status_code}[/{status_color}]")
    console.print(f"[cyan]Response Time: {response_data['response_time_ms']} ms[/cyan]")
    console.print(f"[cyan]Size: {response_data['size']} bytes[/cyan]\n")

    # Headers table
    if response_data.get("headers"):
        headers_table = Table(title="Response Headers", box=box.SIMPLE)
        headers_table.add_column("Header", style="cyan")
        headers_table.add_column("Value", style="white")

        for key, value in response_data["headers"].items():
            headers_table.add_row(key, str(value)[:80])

        console.print(headers_table)
        console.print()

    # Response body
    body = response_data.get("body", "")
    if body:
        # Try to parse and pretty-print JSON
        try:
            json_data = json.loads(body)
            json_formatted = json.dumps(json_data, indent=2)
            syntax = Syntax(json_formatted, "json", theme="monokai", line_numbers=True)
            console.print(Panel(syntax, title="Response Body", border_style="green"))
        except json.JSONDecodeError:
            # Not JSON, display as plain text
            console.print(Panel(body[:1000], title="Response Body (Text)", border_style="blue"))
    else:
        console.print("[dim]No response body[/dim]")


# ============================================================================
# CURL EXPORT
# ============================================================================

def generate_curl_command(request_data: Dict) -> str:
    """
    Convert request data to a cURL command string.
    Useful for sharing requests or using in scripts.
    """
    method = request_data["method"]
    url = request_data["url"]
    headers = request_data.get("headers", {})
    params = request_data.get("params", {})
    body = request_data.get("body")

    # Start with basic curl command
    parts = [f"curl -X {method}"]

    # Add headers
    for key, value in headers.items():
        parts.append(f"-H '{key}: {value}'")

    # Add query params to URL
    if params:
        url += "?" + urlencode(params)

    # Add body
    if body:
        if isinstance(body, dict):
            body_str = json.dumps(body)
        else:
            body_str = str(body)
        parts.append(f"-d '{body_str}'")

    # Add URL (always last)
    parts.append(f"'{url}'")

    return " \\\n  ".join(parts)


# ============================================================================
# INTERACTIVE REQUEST BUILDER
# ============================================================================

def new_request() -> None:
    """
    Main interactive flow for creating and sending a new request.
    Walks through all request configuration options.
    """
    # Select HTTP method
    method = questionary.select(
        "Select HTTP method:",
        choices=HTTP_METHODS,
        style=custom_style
    ).ask()

    if not method:
        return

    # Enter URL
    url = questionary.text(
        "Enter URL (supports {{variables}}):",
        style=custom_style
    ).ask()

    if not url:
        return

    # Build headers
    add_headers = questionary.confirm(
        "Add custom headers?",
        style=custom_style,
        default=False
    ).ask()

    headers = build_headers() if add_headers else {}

    # Build query parameters
    add_params = questionary.confirm(
        "Add query parameters?",
        style=custom_style,
        default=False
    ).ask()

    params = build_query_params() if add_params else {}

    # Configure authentication
    add_auth = questionary.confirm(
        "Configure authentication?",
        style=custom_style,
        default=False
    ).ask()

    if add_auth:
        configure_authentication(headers, params)

    # Build request body (for methods that support it)
    body = None
    content_type = ""
    if method in ["POST", "PUT", "PATCH"]:
        add_body = questionary.confirm(
            "Add request body?",
            style=custom_style,
            default=False
        ).ask()

        if add_body:
            body, content_type = build_request_body()
            if content_type and "Content-Type" not in headers:
                headers["Content-Type"] = content_type

    # Set timeout
    timeout = questionary.text(
        f"Timeout in seconds (default {DEFAULT_TIMEOUT}):",
        style=custom_style,
        default=str(DEFAULT_TIMEOUT)
    ).ask()

    try:
        timeout = int(timeout)
    except ValueError:
        timeout = DEFAULT_TIMEOUT

    # Build request data structure
    request_data = {
        "method": method,
        "url": url,
        "headers": headers,
        "params": params,
        "body": body,
        "content_type": content_type,
        "timeout": timeout
    }

    # Send request
    response_data = send_request(request_data)

    if response_data:
        # Post-request actions
        post_request_actions(request_data, response_data)


def post_request_actions(request_data: Dict, response_data: Dict) -> None:
    """
    Actions available after a successful request.
    Save profile, extract variables, copy as cURL, etc.
    """
    while True:
        action = questionary.select(
            "\nWhat would you like to do?",
            choices=[
                "Save as profile",
                "Extract value to variable",
                "Copy as cURL command",
                "Save response to file",
                "Edit and resend",
                "Back to main menu"
            ],
            style=custom_style
        ).ask()

        if not action or action == "Back to main menu":
            break

        if action == "Save as profile":
            save_profile(request_data)

        elif action == "Extract value to variable":
            extract_variable_from_response(response_data)

        elif action == "Copy as cURL command":
            curl_cmd = generate_curl_command(request_data)
            console.print("\n[green]cURL Command:[/green]")
            console.print(Panel(curl_cmd, border_style="cyan"))
            # Note: Actual clipboard copy would require pyperclip library
            console.print("[dim]Copy the command above manually[/dim]")

        elif action == "Save response to file":
            save_response_to_file(response_data)

        elif action == "Edit and resend":
            # Would need to re-implement the full request flow
            console.print("[yellow]Feature coming soon - use 'Load Profile' to edit saved requests[/yellow]")


def extract_variable_from_response(response_data: Dict) -> None:
    """
    Extract a value from JSON response and save as variable for request chaining.
    Uses dot notation to navigate nested structures.
    """
    body = response_data.get("body", "")
    try:
        json_data = json.loads(body)
    except json.JSONDecodeError:
        console.print("[red]Response is not JSON - cannot extract variables[/red]")
        return

    path = questionary.text(
        "Enter JSON path (e.g., 'data.token' or 'items.0.id'):",
        style=custom_style
    ).ask()

    if not path:
        return

    value = extract_from_json(json_data, path)
    if value is None:
        console.print(f"[red]Could not find value at path: {path}[/red]")
        return

    var_name = questionary.text(
        "Variable name:",
        style=custom_style
    ).ask()

    if var_name:
        save_variable(var_name, value)
        console.print(f"[green]Extracted value: {value}[/green]")


def save_response_to_file(response_data: Dict) -> None:
    """Save response body to a file."""
    filename = questionary.text(
        "Filename:",
        style=custom_style
    ).ask()

    if not filename:
        return

    try:
        filepath = Path(filename).expanduser()
        filepath.write_text(response_data.get("body", ""))
        console.print(f"[green]Response saved to: {filepath.absolute()}[/green]")
    except Exception as e:
        console.print(f"[red]Error saving file: {e}[/red]")


# ============================================================================
# MAIN MENU AND APPLICATION FLOW
# ============================================================================

def manage_environments_menu() -> None:
    """Submenu for environment management."""
    while True:
        action = questionary.select(
            "Environment Management:",
            choices=[
                "View environments",
                "Create new environment",
                "Switch active environment",
                "Back to main menu"
            ],
            style=custom_style
        ).ask()

        if not action or action == "Back to main menu":
            break

        if action == "View environments":
            view_environments()
        elif action == "Create new environment":
            create_environment()
        elif action == "Switch active environment":
            switch_environment()


def manage_profiles_menu() -> None:
    """Submenu for profile management."""
    while True:
        action = questionary.select(
            "Profile Management:",
            choices=[
                "List all profiles",
                "Load and execute profile",
                "Delete profile",
                "Back to main menu"
            ],
            style=custom_style
        ).ask()

        if not action or action == "Back to main menu":
            break

        if action == "List all profiles":
            list_profiles()
        elif action == "Load and execute profile":
            profile_data = load_profile()
            if profile_data:
                response_data = send_request(profile_data)
                if response_data:
                    post_request_actions(profile_data, response_data)
        elif action == "Delete profile":
            delete_profile()


def history_menu() -> None:
    """Submenu for history management."""
    while True:
        action = questionary.select(
            "Request History:",
            choices=[
                "View history",
                "Clear history",
                "Back to main menu"
            ],
            style=custom_style
        ).ask()

        if not action or action == "Back to main menu":
            break

        if action == "View history":
            view_history()
        elif action == "Clear history":
            clear_history()


def main_menu() -> None:
    """Main application menu loop."""
    console.print("\n[bold cyan]API Tester - Interactive REST API Testing Tool[/bold cyan]\n")

    while True:
        choice = questionary.select(
            "What would you like to do?",
            choices=[
                "New Request",
                "Load Profile",
                "Manage Profiles",
                "View History",
                "Manage Environments",
                "Exit"
            ],
            style=custom_style
        ).ask()

        if not choice or choice == "Exit":
            console.print("\n[cyan]Goodbye![/cyan]")
            break

        if choice == "New Request":
            new_request()
        elif choice == "Load Profile":
            profile_data = load_profile()
            if profile_data:
                response_data = send_request(profile_data)
                if response_data:
                    post_request_actions(profile_data, response_data)
        elif choice == "Manage Profiles":
            manage_profiles_menu()
        elif choice == "View History":
            history_menu()
        elif choice == "Manage Environments":
            manage_environments_menu()


# ============================================================================
# APPLICATION ENTRY POINT
# ============================================================================

def main() -> None:
    """
    Application entry point.
    Initialize directories and start the main menu loop.
    """
    try:
        initialize_app()
        main_menu()
    except KeyboardInterrupt:
        console.print("\n\n[yellow]Interrupted by user[/yellow]")
        sys.exit(0)
    except Exception as e:
        console.print(f"\n[red]Fatal error: {e}[/red]")
        sys.exit(1)


if __name__ == "__main__":
    main()
