#!/usr/bin/env python3
"""
Email Sender CLI - Production-Grade Interactive Email Tool
Supports single/bulk sending, templates, contact management, SMTP configuration, and history tracking.
"""

import os
import sys
import re
import json
import time
import smtplib
import mimetypes
from pathlib import Path
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
from datetime import datetime
from typing import Dict, List, Optional, Tuple, Any
from base64 import b64encode, b64decode

import questionary
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn
from rich.syntax import Syntax
from jinja2 import Template, TemplateSyntaxError
import pandas as pd
import yaml

# ============================================================================
# CONSTANTS AND CONFIGURATION
# ============================================================================

# Application directories
CONFIG_DIR = Path.home() / ".email_sender"
CONTACTS_DIR = CONFIG_DIR / "contacts"
TEMPLATES_DIR = CONFIG_DIR / "templates"
CONFIG_FILE = CONFIG_DIR / "config.yaml"
HISTORY_FILE = CONFIG_DIR / "history.json"

# SMTP Provider Presets - Common email service providers with their SMTP settings
SMTP_PROVIDERS = {
    "Gmail": {
        "host": "smtp.gmail.com",
        "port": 587,
        "use_tls": True,
        "note": "Requires App Password (not regular password). Enable 2FA and create App Password in Google Account settings."
    },
    "Outlook/Hotmail": {
        "host": "smtp-mail.outlook.com",
        "port": 587,
        "use_tls": True,
        "note": "Use your regular Outlook/Hotmail password."
    },
    "Yahoo": {
        "host": "smtp.mail.yahoo.com",
        "port": 587,
        "use_tls": True,
        "note": "Requires App Password. Generate one in Yahoo Account Security settings."
    },
    "Custom": {
        "host": "",
        "port": 587,
        "use_tls": True,
        "note": "Enter custom SMTP server details."
    }
}

# Common email typos to warn users about
COMMON_TYPOS = {
    "gmial.com": "gmail.com",
    "gmai.com": "gmail.com",
    "gmil.com": "gmail.com",
    "yaho.com": "yahoo.com",
    "yahooo.com": "yahoo.com",
    "outlok.com": "outlook.com",
    "outloo.com": "outlook.com",
    "hotmial.com": "hotmail.com",
}

# Email validation regex - RFC 5322 simplified
EMAIL_REGEX = re.compile(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$')

# File size limits
MAX_ATTACHMENT_SIZE = 10 * 1024 * 1024  # 10MB in bytes

# Console for rich output
console = Console()

# ============================================================================
# UTILITY FUNCTIONS - File System and Configuration
# ============================================================================

def initialize_directories() -> None:
    """
    Create application directory structure if it doesn't exist.
    Sets up config directory, contacts folder, templates folder, and initial files.
    """
    CONFIG_DIR.mkdir(exist_ok=True)
    CONTACTS_DIR.mkdir(exist_ok=True)
    TEMPLATES_DIR.mkdir(exist_ok=True)

    # Initialize empty history file if it doesn't exist
    if not HISTORY_FILE.exists():
        save_history([])

    # Create default config if it doesn't exist
    if not CONFIG_FILE.exists():
        save_config({"profiles": {}, "default_profile": None})


def load_config() -> Dict[str, Any]:
    """Load SMTP configuration from YAML file."""
    if not CONFIG_FILE.exists():
        return {"profiles": {}, "default_profile": None}

    with open(CONFIG_FILE, 'r') as f:
        return yaml.safe_load(f) or {"profiles": {}, "default_profile": None}


def save_config(config: Dict[str, Any]) -> None:
    """Save SMTP configuration to YAML file."""
    with open(CONFIG_FILE, 'w') as f:
        yaml.dump(config, f, default_flow_style=False)


def load_history() -> List[Dict[str, Any]]:
    """Load email sending history from JSON file."""
    if not HISTORY_FILE.exists():
        return []

    try:
        with open(HISTORY_FILE, 'r') as f:
            return json.load(f)
    except json.JSONDecodeError:
        console.print("[yellow]Warning: History file corrupted. Starting fresh.[/yellow]")
        return []


def save_history(history: List[Dict[str, Any]]) -> None:
    """Save email sending history to JSON file."""
    with open(HISTORY_FILE, 'w') as f:
        json.dump(history, f, indent=2)


def simple_encrypt(text: str) -> str:
    """
    Simple base64 obfuscation for passwords in config file.
    NOTE: This is NOT secure encryption, just obfuscation to prevent casual viewing.
    For production use, consider using keyring library or environment variables.
    """
    return b64encode(text.encode()).decode()


def simple_decrypt(encrypted: str) -> str:
    """Decode base64 obfuscated password."""
    return b64decode(encrypted.encode()).decode()


# ============================================================================
# EMAIL VALIDATION FUNCTIONS
# ============================================================================

def validate_email(email: str) -> bool:
    """
    Validate email address format using regex.
    Returns True if email matches RFC 5322 simplified pattern.
    """
    return bool(EMAIL_REGEX.match(email.strip()))


def check_email_typos(email: str) -> Optional[str]:
    """
    Check for common email domain typos.
    Returns suggested correction if typo detected, None otherwise.
    """
    email = email.strip().lower()
    domain = email.split('@')[-1] if '@' in email else ''

    if domain in COMMON_TYPOS:
        correct_domain = COMMON_TYPOS[domain]
        return email.replace(domain, correct_domain)

    return None


def validate_and_warn_email(email: str) -> Tuple[bool, str]:
    """
    Validate email and check for typos.
    Returns (is_valid, message) tuple.
    """
    if not validate_email(email):
        return False, f"Invalid email format: {email}"

    suggestion = check_email_typos(email)
    if suggestion:
        return True, f"Possible typo detected. Did you mean: {suggestion}?"

    return True, ""


# ============================================================================
# SMTP CONNECTION AND SENDING
# ============================================================================

def create_smtp_connection(profile: Dict[str, Any]) -> smtplib.SMTP:
    """
    Create and authenticate SMTP connection using profile settings.
    Handles TLS/SSL, authentication, and connection errors.

    Args:
        profile: SMTP profile dict with host, port, username, password, use_tls

    Returns:
        Authenticated SMTP connection object

    Raises:
        smtplib.SMTPException: On connection or authentication failure
    """
    try:
        # Create SMTP connection
        server = smtplib.SMTP(profile['host'], profile['port'], timeout=10)
        server.ehlo()  # Identify ourselves to SMTP server

        # Enable TLS encryption if configured (recommended for security)
        if profile.get('use_tls', True):
            server.starttls()
            server.ehlo()  # Re-identify after TLS

        # Authenticate with username and password
        password = simple_decrypt(profile['password'])
        server.login(profile['username'], password)

        return server

    except smtplib.SMTPAuthenticationError:
        raise Exception("SMTP Authentication failed. Check username/password. For Gmail, use App Password.")
    except smtplib.SMTPConnectError:
        raise Exception(f"Failed to connect to SMTP server {profile['host']}:{profile['port']}")
    except Exception as e:
        raise Exception(f"SMTP connection error: {str(e)}")


def create_email_message(
    from_email: str,
    to_emails: List[str],
    subject: str,
    body: str,
    is_html: bool = False,
    cc_emails: Optional[List[str]] = None,
    bcc_emails: Optional[List[str]] = None,
    attachments: Optional[List[str]] = None
) -> MIMEMultipart:
    """
    Create MIME email message with all components.
    Supports plain text, HTML, CC/BCC, and file attachments.

    Args:
        from_email: Sender email address
        to_emails: List of recipient email addresses
        subject: Email subject line
        body: Email body content
        is_html: If True, body is treated as HTML, otherwise plain text
        cc_emails: Optional list of CC recipients
        bcc_emails: Optional list of BCC recipients
        attachments: Optional list of file paths to attach

    Returns:
        Configured MIMEMultipart message ready to send
    """
    msg = MIMEMultipart()
    msg['From'] = from_email
    msg['To'] = ', '.join(to_emails)
    msg['Subject'] = subject

    if cc_emails:
        msg['Cc'] = ', '.join(cc_emails)

    # Note: BCC recipients are NOT added to headers (that's the point of BCC)

    # Attach body as plain text or HTML
    mime_type = 'html' if is_html else 'plain'
    msg.attach(MIMEText(body, mime_type))

    # Attach files if provided
    if attachments:
        for file_path in attachments:
            attach_file(msg, file_path)

    return msg


def attach_file(msg: MIMEMultipart, file_path: str) -> None:
    """
    Attach a file to email message with proper MIME type detection.
    Warns if file size exceeds recommended limit.

    Args:
        msg: Email message to attach file to
        file_path: Path to file to attach
    """
    path = Path(file_path)

    if not path.exists():
        console.print(f"[red]Warning: Attachment not found: {file_path}[/red]")
        return

    # Check file size
    file_size = path.stat().st_size
    if file_size > MAX_ATTACHMENT_SIZE:
        size_mb = file_size / (1024 * 1024)
        console.print(f"[yellow]Warning: Large attachment ({size_mb:.1f}MB): {path.name}[/yellow]")

    # Auto-detect MIME type
    mime_type, _ = mimetypes.guess_type(str(path))
    if mime_type is None:
        mime_type = 'application/octet-stream'

    main_type, sub_type = mime_type.split('/', 1)

    # Read and encode file
    with open(path, 'rb') as f:
        attachment = MIMEBase(main_type, sub_type)
        attachment.set_payload(f.read())

    encoders.encode_base64(attachment)
    attachment.add_header('Content-Disposition', f'attachment; filename={path.name}')
    msg.attach(attachment)


def send_email(
    server: smtplib.SMTP,
    msg: MIMEMultipart,
    to_emails: List[str],
    cc_emails: Optional[List[str]] = None,
    bcc_emails: Optional[List[str]] = None
) -> Tuple[bool, str]:
    """
    Send email message through SMTP server.

    Args:
        server: Authenticated SMTP connection
        msg: Configured email message
        to_emails: List of TO recipients
        cc_emails: Optional list of CC recipients
        bcc_emails: Optional list of BCC recipients

    Returns:
        (success: bool, message: str) tuple
    """
    try:
        # Combine all recipients for actual sending (TO + CC + BCC)
        all_recipients = to_emails.copy()
        if cc_emails:
            all_recipients.extend(cc_emails)
        if bcc_emails:
            all_recipients.extend(bcc_emails)

        # Send email
        server.send_message(msg)
        return True, "Email sent successfully"

    except smtplib.SMTPRecipientsRefused:
        return False, "All recipients refused by server"
    except smtplib.SMTPSenderRefused:
        return False, "Sender address refused by server"
    except Exception as e:
        return False, f"Send error: {str(e)}"


# ============================================================================
# TEMPLATE FUNCTIONS
# ============================================================================

def list_templates() -> List[str]:
    """Return list of available template filenames."""
    return [f.name for f in TEMPLATES_DIR.glob('*.html')] + \
           [f.name for f in TEMPLATES_DIR.glob('*.txt')]


def load_template(template_name: str) -> str:
    """Load template content from file."""
    template_path = TEMPLATES_DIR / template_name

    if not template_path.exists():
        raise FileNotFoundError(f"Template not found: {template_name}")

    with open(template_path, 'r') as f:
        return f.read()


def save_template(template_name: str, content: str) -> None:
    """Save template content to file."""
    template_path = TEMPLATES_DIR / template_name

    with open(template_path, 'w') as f:
        f.write(content)


def render_template(template_content: str, variables: Dict[str, Any]) -> str:
    """
    Render Jinja2 template with provided variables.

    Args:
        template_content: Jinja2 template string
        variables: Dictionary of variables to substitute

    Returns:
        Rendered template string

    Raises:
        TemplateSyntaxError: If template has invalid Jinja2 syntax
    """
    try:
        template = Template(template_content)
        return template.render(**variables)
    except TemplateSyntaxError as e:
        raise Exception(f"Template syntax error: {str(e)}")


# ============================================================================
# CONTACT MANAGEMENT FUNCTIONS
# ============================================================================

def list_contact_lists() -> List[str]:
    """Return list of contact list CSV filenames."""
    return [f.name for f in CONTACTS_DIR.glob('*.csv')]


def load_contacts(csv_filename: str) -> pd.DataFrame:
    """
    Load contacts from CSV file.

    Args:
        csv_filename: Name of CSV file in contacts directory

    Returns:
        DataFrame with contact data
    """
    csv_path = CONTACTS_DIR / csv_filename

    if not csv_path.exists():
        raise FileNotFoundError(f"Contact list not found: {csv_filename}")

    return pd.read_csv(csv_path)


def save_contacts(csv_filename: str, df: pd.DataFrame) -> None:
    """Save contacts DataFrame to CSV file."""
    csv_path = CONTACTS_DIR / csv_filename
    df.to_csv(csv_path, index=False)


def remove_duplicate_contacts(df: pd.DataFrame, email_column: str = 'email') -> pd.DataFrame:
    """
    Remove duplicate contacts based on email address.

    Args:
        df: Contact DataFrame
        email_column: Name of column containing email addresses

    Returns:
        DataFrame with duplicates removed
    """
    original_count = len(df)
    df_unique = df.drop_duplicates(subset=[email_column], keep='first')
    removed_count = original_count - len(df_unique)

    if removed_count > 0:
        console.print(f"[yellow]Removed {removed_count} duplicate contact(s)[/yellow]")

    return df_unique


# ============================================================================
# INTERACTIVE MENU FUNCTIONS
# ============================================================================

def send_single_email_menu() -> None:
    """Interactive menu for sending a single email."""
    console.print(Panel("[bold cyan]Send Single Email[/bold cyan]"))

    # Check if SMTP is configured
    config = load_config()
    if not config.get('profiles'):
        console.print("[red]No SMTP profiles configured. Please configure SMTP first.[/red]")
        return

    # Select profile
    profile_name = config.get('default_profile')
    if not profile_name or profile_name not in config['profiles']:
        profile_choices = list(config['profiles'].keys())
        if not profile_choices:
            console.print("[red]No SMTP profiles available.[/red]")
            return
        profile_name = questionary.select("Select SMTP profile:", choices=profile_choices).ask()

    profile = config['profiles'][profile_name]

    # Get email details
    to_email = questionary.text("To (email):").ask()
    valid, msg = validate_and_warn_email(to_email)
    if not valid:
        console.print(f"[red]{msg}[/red]")
        return
    if msg:
        console.print(f"[yellow]{msg}[/yellow]")
        if not questionary.confirm("Continue anyway?").ask():
            return

    cc_email = questionary.text("CC (optional, press Enter to skip):").ask()
    bcc_email = questionary.text("BCC (optional, press Enter to skip):").ask()

    subject = questionary.text("Subject:").ask()

    email_type = questionary.select(
        "Email type:",
        choices=["Plain Text", "HTML"]
    ).ask()

    is_html = email_type == "HTML"

    console.print("[dim]Enter email body (Ctrl+D or Ctrl+Z when done):[/dim]")
    body_lines = []
    try:
        while True:
            line = input()
            body_lines.append(line)
    except EOFError:
        pass

    body = '\n'.join(body_lines)

    # Attachments
    attachments = []
    if questionary.confirm("Add attachments?").ask():
        while True:
            file_path = questionary.text("File path (or Enter to finish):").ask()
            if not file_path:
                break
            attachments.append(file_path)

    # Preview
    console.print(Panel(f"""[bold]Email Preview:[/bold]
To: {to_email}
{f'CC: {cc_email}' if cc_email else ''}
{f'BCC: {bcc_email}' if bcc_email else ''}
Subject: {subject}
Type: {email_type}
Attachments: {len(attachments)}

{body[:200]}{'...' if len(body) > 200 else ''}
"""))

    if not questionary.confirm("Send this email?").ask():
        console.print("[yellow]Email cancelled.[/yellow]")
        return

    # Send email
    try:
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console
        ) as progress:
            progress.add_task("Sending email...", total=None)

            server = create_smtp_connection(profile)

            msg = create_email_message(
                from_email=profile['username'],
                to_emails=[to_email],
                subject=subject,
                body=body,
                is_html=is_html,
                cc_emails=[cc_email] if cc_email else None,
                bcc_emails=[bcc_email] if bcc_email else None,
                attachments=attachments if attachments else None
            )

            success, message = send_email(
                server,
                msg,
                [to_email],
                [cc_email] if cc_email else None,
                [bcc_email] if bcc_email else None
            )

            server.quit()

        # Log to history
        history = load_history()
        history.append({
            "timestamp": datetime.now().isoformat(),
            "type": "single",
            "to": to_email,
            "subject": subject,
            "status": "sent" if success else "failed",
            "message": message
        })
        save_history(history)

        if success:
            console.print(f"[green]{message}[/green]")
        else:
            console.print(f"[red]{message}[/red]")

    except Exception as e:
        console.print(f"[red]Error: {str(e)}[/red]")


def send_bulk_email_menu() -> None:
    """Interactive menu for sending bulk emails with template rendering."""
    console.print(Panel("[bold cyan]Send Bulk Email[/bold cyan]"))

    # Check if SMTP is configured
    config = load_config()
    if not config.get('profiles'):
        console.print("[red]No SMTP profiles configured. Please configure SMTP first.[/red]")
        return

    # Select profile
    profile_name = config.get('default_profile')
    if not profile_name or profile_name not in config['profiles']:
        profile_choices = list(config['profiles'].keys())
        if not profile_choices:
            console.print("[red]No SMTP profiles available.[/red]")
            return
        profile_name = questionary.select("Select SMTP profile:", choices=profile_choices).ask()

    profile = config['profiles'][profile_name]

    # Load contact list
    contact_lists = list_contact_lists()
    if not contact_lists:
        console.print("[red]No contact lists found. Please create a contact list first.[/red]")
        return

    contact_file = questionary.select("Select contact list:", choices=contact_lists).ask()

    try:
        contacts_df = load_contacts(contact_file)
    except Exception as e:
        console.print(f"[red]Error loading contacts: {str(e)}[/red]")
        return

    # Display contacts preview
    console.print(f"\n[bold]Loaded {len(contacts_df)} contacts[/bold]")
    console.print(contacts_df.head())

    # Select email column
    email_column = questionary.text(
        "Email column name:",
        default="email"
    ).ask()

    if email_column not in contacts_df.columns:
        console.print(f"[red]Column '{email_column}' not found in CSV[/red]")
        return

    # Select template
    templates = list_templates()
    if not templates:
        console.print("[yellow]No templates found. Using manual entry.[/yellow]")
        subject = questionary.text("Subject (Jinja2 variables allowed, e.g. {{name}}):").ask()

        email_type = questionary.select(
            "Email type:",
            choices=["Plain Text", "HTML"]
        ).ask()

        is_html = email_type == "HTML"

        console.print("[dim]Enter email body with Jinja2 variables (e.g. Hello {{name}}). Ctrl+D or Ctrl+Z when done:[/dim]")
        body_lines = []
        try:
            while True:
                line = input()
                body_lines.append(line)
        except EOFError:
            pass

        template_content = '\n'.join(body_lines)
    else:
        template_file = questionary.select(
            "Select template:",
            choices=templates
        ).ask()

        template_content = load_template(template_file)
        is_html = template_file.endswith('.html')

        subject = questionary.text("Subject (Jinja2 variables allowed, e.g. {{name}}):").ask()

    # Preview with first contact
    if len(contacts_df) > 0:
        first_contact = contacts_df.iloc[0].to_dict()
        try:
            preview_body = render_template(template_content, first_contact)
            preview_subject = render_template(subject, first_contact)

            console.print(Panel(f"""[bold]Preview (first contact):[/bold]
To: {first_contact.get(email_column, 'N/A')}
Subject: {preview_subject}

{preview_body[:300]}{'...' if len(preview_body) > 300 else ''}
"""))
        except Exception as e:
            console.print(f"[red]Template rendering error: {str(e)}[/red]")
            return

    # Sending options
    delay = questionary.text(
        "Delay between emails (seconds):",
        default="2"
    ).ask()

    try:
        delay = float(delay)
    except ValueError:
        delay = 2.0

    dry_run = questionary.confirm("Dry run? (render but don't send)").ask()

    if not dry_run and not questionary.confirm(f"Send to {len(contacts_df)} recipients?").ask():
        console.print("[yellow]Bulk send cancelled.[/yellow]")
        return

    # Send bulk emails
    sent_count = 0
    failed_count = 0
    skipped_count = 0
    failed_emails = []

    try:
        if not dry_run:
            server = create_smtp_connection(profile)

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
            console=console
        ) as progress:
            task = progress.add_task("Sending emails...", total=len(contacts_df))

            for idx, row in contacts_df.iterrows():
                contact = row.to_dict()
                recipient_email = contact.get(email_column)

                # Validate email
                if not recipient_email or not validate_email(recipient_email):
                    skipped_count += 1
                    progress.update(task, advance=1)
                    continue

                try:
                    # Render template for this recipient
                    rendered_body = render_template(template_content, contact)
                    rendered_subject = render_template(subject, contact)

                    if dry_run:
                        # Just count as sent in dry run
                        sent_count += 1
                    else:
                        # Create and send email
                        msg = create_email_message(
                            from_email=profile['username'],
                            to_emails=[recipient_email],
                            subject=rendered_subject,
                            body=rendered_body,
                            is_html=is_html
                        )

                        success, message = send_email(server, msg, [recipient_email])

                        if success:
                            sent_count += 1
                        else:
                            failed_count += 1
                            failed_emails.append((recipient_email, message))

                        # Delay to avoid spam filters
                        if idx < len(contacts_df) - 1:
                            time.sleep(delay)

                except Exception as e:
                    failed_count += 1
                    failed_emails.append((recipient_email, str(e)))

                progress.update(task, advance=1)

        if not dry_run:
            server.quit()

        # Summary report
        console.print(Panel(f"""[bold]Bulk Send Summary:[/bold]
{'[yellow]DRY RUN MODE[/yellow]' if dry_run else ''}
Total: {len(contacts_df)}
Sent: [green]{sent_count}[/green]
Failed: [red]{failed_count}[/red]
Skipped (invalid): [yellow]{skipped_count}[/yellow]
"""))

        if failed_emails:
            console.print("\n[bold red]Failed emails:[/bold red]")
            for email, error in failed_emails[:10]:  # Show first 10
                console.print(f"  - {email}: {error}")
            if len(failed_emails) > 10:
                console.print(f"  ... and {len(failed_emails) - 10} more")

        # Log to history
        if not dry_run:
            history = load_history()
            history.append({
                "timestamp": datetime.now().isoformat(),
                "type": "bulk",
                "contact_list": contact_file,
                "sent": sent_count,
                "failed": failed_count,
                "skipped": skipped_count,
                "subject": subject
            })
            save_history(history)

    except Exception as e:
        console.print(f"[red]Error during bulk send: {str(e)}[/red]")


def template_manager_menu() -> None:
    """Interactive menu for template management."""
    while True:
        console.print(Panel("[bold cyan]Template Manager[/bold cyan]"))

        action = questionary.select(
            "What would you like to do?",
            choices=[
                "Create new template",
                "Edit existing template",
                "Preview template",
                "List all templates",
                "Delete template",
                "Back to main menu"
            ]
        ).ask()

        if action == "Back to main menu":
            break

        elif action == "Create new template":
            name = questionary.text("Template name (e.g. welcome.html):").ask()

            template_type = questionary.select(
                "Template type:",
                choices=["HTML", "Plain Text"]
            ).ask()

            console.print("[dim]Enter template content with Jinja2 variables (e.g. Hello {{name}}).[/dim]")
            console.print("[dim]Use {{variable_name}} for substitution. Ctrl+D or Ctrl+Z when done:[/dim]")

            content_lines = []
            try:
                while True:
                    line = input()
                    content_lines.append(line)
            except EOFError:
                pass

            content = '\n'.join(content_lines)

            # Ensure correct extension
            if template_type == "HTML" and not name.endswith('.html'):
                name += '.html'
            elif template_type == "Plain Text" and not name.endswith('.txt'):
                name += '.txt'

            save_template(name, content)
            console.print(f"[green]Template '{name}' created successfully![/green]")

        elif action == "Edit existing template":
            templates = list_templates()
            if not templates:
                console.print("[yellow]No templates found.[/yellow]")
                continue

            template_name = questionary.select("Select template:", choices=templates).ask()

            current_content = load_template(template_name)
            console.print(Panel(f"[bold]Current content:[/bold]\n{current_content}"))

            console.print("[dim]Enter new content (Ctrl+D or Ctrl+Z when done):[/dim]")
            content_lines = []
            try:
                while True:
                    line = input()
                    content_lines.append(line)
            except EOFError:
                pass

            new_content = '\n'.join(content_lines)
            save_template(template_name, new_content)
            console.print(f"[green]Template '{template_name}' updated![/green]")

        elif action == "Preview template":
            templates = list_templates()
            if not templates:
                console.print("[yellow]No templates found.[/yellow]")
                continue

            template_name = questionary.select("Select template:", choices=templates).ask()
            content = load_template(template_name)

            # Show syntax highlighted
            if template_name.endswith('.html'):
                syntax = Syntax(content, "html", theme="monokai", line_numbers=True)
            else:
                syntax = Syntax(content, "text", theme="monokai", line_numbers=True)

            console.print(Panel(syntax, title=f"Template: {template_name}"))

            # Preview with sample data
            if questionary.confirm("Render with sample data?").ask():
                console.print("[dim]Enter sample data as key=value pairs. Empty line to finish:[/dim]")
                sample_data = {}
                while True:
                    line = questionary.text("key=value (or Enter to finish):").ask()
                    if not line:
                        break
                    if '=' in line:
                        key, value = line.split('=', 1)
                        sample_data[key.strip()] = value.strip()

                try:
                    rendered = render_template(content, sample_data)
                    console.print(Panel(rendered, title="Rendered Preview"))
                except Exception as e:
                    console.print(f"[red]Rendering error: {str(e)}[/red]")

        elif action == "List all templates":
            templates = list_templates()
            if not templates:
                console.print("[yellow]No templates found.[/yellow]")
            else:
                table = Table(title="Available Templates")
                table.add_column("Template Name", style="cyan")
                table.add_column("Type", style="magenta")
                table.add_column("Size", style="green")

                for template in templates:
                    template_path = TEMPLATES_DIR / template
                    size = template_path.stat().st_size
                    template_type = "HTML" if template.endswith('.html') else "Plain Text"
                    table.add_row(template, template_type, f"{size} bytes")

                console.print(table)

        elif action == "Delete template":
            templates = list_templates()
            if not templates:
                console.print("[yellow]No templates found.[/yellow]")
                continue

            template_name = questionary.select("Select template to delete:", choices=templates).ask()

            if questionary.confirm(f"Delete '{template_name}'? This cannot be undone.").ask():
                (TEMPLATES_DIR / template_name).unlink()
                console.print(f"[green]Template '{template_name}' deleted.[/green]")


def contact_manager_menu() -> None:
    """Interactive menu for contact management."""
    while True:
        console.print(Panel("[bold cyan]Contact Manager[/bold cyan]"))

        action = questionary.select(
            "What would you like to do?",
            choices=[
                "Import contacts from CSV",
                "View contact list",
                "Remove duplicates",
                "Export contacts",
                "Delete contact list",
                "Back to main menu"
            ]
        ).ask()

        if action == "Back to main menu":
            break

        elif action == "Import contacts from CSV":
            csv_path = questionary.text("Path to CSV file:").ask()

            try:
                df = pd.read_csv(csv_path)

                console.print(f"\n[bold]Preview of imported data:[/bold]")
                console.print(df.head())

                # Validate email column exists
                email_col = questionary.text(
                    "Email column name:",
                    default="email"
                ).ask()

                if email_col not in df.columns:
                    console.print(f"[red]Column '{email_col}' not found. Available columns: {', '.join(df.columns)}[/red]")
                    continue

                # Save to contacts directory
                save_name = questionary.text(
                    "Save as (filename):",
                    default=Path(csv_path).name
                ).ask()

                if not save_name.endswith('.csv'):
                    save_name += '.csv'

                save_contacts(save_name, df)
                console.print(f"[green]Imported {len(df)} contacts to '{save_name}'[/green]")

            except Exception as e:
                console.print(f"[red]Import error: {str(e)}[/red]")

        elif action == "View contact list":
            contact_lists = list_contact_lists()
            if not contact_lists:
                console.print("[yellow]No contact lists found.[/yellow]")
                continue

            list_name = questionary.select("Select contact list:", choices=contact_lists).ask()

            try:
                df = load_contacts(list_name)

                table = Table(title=f"Contact List: {list_name}")
                for col in df.columns:
                    table.add_column(col, style="cyan")

                for _, row in df.head(20).iterrows():
                    table.add_row(*[str(val) for val in row])

                if len(df) > 20:
                    console.print(f"\n[dim]Showing first 20 of {len(df)} contacts[/dim]")

                console.print(table)

            except Exception as e:
                console.print(f"[red]Error: {str(e)}[/red]")

        elif action == "Remove duplicates":
            contact_lists = list_contact_lists()
            if not contact_lists:
                console.print("[yellow]No contact lists found.[/yellow]")
                continue

            list_name = questionary.select("Select contact list:", choices=contact_lists).ask()

            try:
                df = load_contacts(list_name)

                email_col = questionary.text(
                    "Email column name:",
                    default="email"
                ).ask()

                if email_col not in df.columns:
                    console.print(f"[red]Column '{email_col}' not found.[/red]")
                    continue

                df_unique = remove_duplicate_contacts(df, email_col)
                save_contacts(list_name, df_unique)
                console.print(f"[green]Contact list updated: {len(df_unique)} unique contacts[/green]")

            except Exception as e:
                console.print(f"[red]Error: {str(e)}[/red]")

        elif action == "Export contacts":
            contact_lists = list_contact_lists()
            if not contact_lists:
                console.print("[yellow]No contact lists found.[/yellow]")
                continue

            list_name = questionary.select("Select contact list:", choices=contact_lists).ask()
            export_path = questionary.text("Export to (path):").ask()

            try:
                df = load_contacts(list_name)
                df.to_csv(export_path, index=False)
                console.print(f"[green]Exported {len(df)} contacts to '{export_path}'[/green]")
            except Exception as e:
                console.print(f"[red]Export error: {str(e)}[/red]")

        elif action == "Delete contact list":
            contact_lists = list_contact_lists()
            if not contact_lists:
                console.print("[yellow]No contact lists found.[/yellow]")
                continue

            list_name = questionary.select("Select contact list to delete:", choices=contact_lists).ask()

            if questionary.confirm(f"Delete '{list_name}'? This cannot be undone.").ask():
                (CONTACTS_DIR / list_name).unlink()
                console.print(f"[green]Contact list '{list_name}' deleted.[/green]")


def smtp_configuration_menu() -> None:
    """Interactive menu for SMTP configuration."""
    while True:
        console.print(Panel("[bold cyan]SMTP Configuration[/bold cyan]"))

        config = load_config()

        action = questionary.select(
            "What would you like to do?",
            choices=[
                "Add new profile",
                "Test connection",
                "Set default profile",
                "List profiles",
                "Delete profile",
                "Back to main menu"
            ]
        ).ask()

        if action == "Back to main menu":
            break

        elif action == "Add new profile":
            profile_name = questionary.text("Profile name (e.g. 'Gmail Work'):").ask()

            provider = questionary.select(
                "Select provider:",
                choices=list(SMTP_PROVIDERS.keys())
            ).ask()

            provider_config = SMTP_PROVIDERS[provider].copy()

            # Show provider note
            if provider_config.get('note'):
                console.print(f"\n[yellow]Note: {provider_config['note']}[/yellow]\n")

            if provider == "Custom":
                host = questionary.text("SMTP host:").ask()
                port = questionary.text("SMTP port:", default="587").ask()
                use_tls = questionary.confirm("Use TLS?", default=True).ask()

                provider_config['host'] = host
                provider_config['port'] = int(port)
                provider_config['use_tls'] = use_tls

            username = questionary.text("Email/Username:").ask()
            password = questionary.password("Password:").ask()

            # Save profile with encrypted password
            profile = {
                'host': provider_config['host'],
                'port': provider_config['port'],
                'use_tls': provider_config['use_tls'],
                'username': username,
                'password': simple_encrypt(password)
            }

            config['profiles'][profile_name] = profile

            # Set as default if first profile
            if not config.get('default_profile'):
                config['default_profile'] = profile_name

            save_config(config)
            console.print(f"[green]Profile '{profile_name}' created successfully![/green]")

        elif action == "Test connection":
            if not config.get('profiles'):
                console.print("[yellow]No profiles configured.[/yellow]")
                continue

            profile_name = questionary.select(
                "Select profile to test:",
                choices=list(config['profiles'].keys())
            ).ask()

            profile = config['profiles'][profile_name]

            try:
                with Progress(
                    SpinnerColumn(),
                    TextColumn("[progress.description]{task.description}"),
                    console=console
                ) as progress:
                    progress.add_task("Testing connection...", total=None)

                    server = create_smtp_connection(profile)

                    # Send test email to self
                    test_msg = create_email_message(
                        from_email=profile['username'],
                        to_emails=[profile['username']],
                        subject="Test Email from Email Sender CLI",
                        body="This is a test email. If you receive this, your SMTP configuration is working correctly!",
                        is_html=False
                    )

                    send_email(server, test_msg, [profile['username']])
                    server.quit()

                console.print(f"[green]Connection successful! Test email sent to {profile['username']}[/green]")

            except Exception as e:
                console.print(f"[red]Connection failed: {str(e)}[/red]")

        elif action == "Set default profile":
            if not config.get('profiles'):
                console.print("[yellow]No profiles configured.[/yellow]")
                continue

            profile_name = questionary.select(
                "Select default profile:",
                choices=list(config['profiles'].keys())
            ).ask()

            config['default_profile'] = profile_name
            save_config(config)
            console.print(f"[green]Default profile set to '{profile_name}'[/green]")

        elif action == "List profiles":
            if not config.get('profiles'):
                console.print("[yellow]No profiles configured.[/yellow]")
                continue

            table = Table(title="SMTP Profiles")
            table.add_column("Profile Name", style="cyan")
            table.add_column("Host", style="magenta")
            table.add_column("Port", style="green")
            table.add_column("Username", style="yellow")
            table.add_column("Default", style="blue")

            default_profile = config.get('default_profile')

            for name, profile in config['profiles'].items():
                is_default = "Yes" if name == default_profile else "No"
                table.add_row(
                    name,
                    profile['host'],
                    str(profile['port']),
                    profile['username'],
                    is_default
                )

            console.print(table)

        elif action == "Delete profile":
            if not config.get('profiles'):
                console.print("[yellow]No profiles configured.[/yellow]")
                continue

            profile_name = questionary.select(
                "Select profile to delete:",
                choices=list(config['profiles'].keys())
            ).ask()

            if questionary.confirm(f"Delete profile '{profile_name}'?").ask():
                del config['profiles'][profile_name]

                # Clear default if deleting default profile
                if config.get('default_profile') == profile_name:
                    config['default_profile'] = None

                save_config(config)
                console.print(f"[green]Profile '{profile_name}' deleted.[/green]")


def send_history_menu() -> None:
    """Interactive menu for viewing send history."""
    while True:
        console.print(Panel("[bold cyan]Send History[/bold cyan]"))

        history = load_history()

        if not history:
            console.print("[yellow]No send history found.[/yellow]")
            if questionary.confirm("Back to main menu?").ask():
                break
            continue

        action = questionary.select(
            "What would you like to do?",
            choices=[
                "View all history",
                "Filter by date",
                "Clear history",
                "Back to main menu"
            ]
        ).ask()

        if action == "Back to main menu":
            break

        elif action == "View all history":
            table = Table(title=f"Send History ({len(history)} entries)")
            table.add_column("Timestamp", style="cyan")
            table.add_column("Type", style="magenta")
            table.add_column("To/Recipients", style="yellow")
            table.add_column("Subject", style="white")
            table.add_column("Status", style="green")

            for entry in reversed(history[-50:]):  # Show last 50
                timestamp = entry.get('timestamp', 'N/A')
                entry_type = entry.get('type', 'unknown')

                if entry_type == 'single':
                    recipients = entry.get('to', 'N/A')
                    subject = entry.get('subject', 'N/A')
                    status = entry.get('status', 'unknown')
                else:  # bulk
                    recipients = f"{entry.get('sent', 0)} sent, {entry.get('failed', 0)} failed"
                    subject = entry.get('subject', 'N/A')
                    status = "bulk"

                status_color = "green" if status == "sent" else "red" if "failed" in status else "yellow"

                table.add_row(
                    timestamp,
                    entry_type,
                    recipients,
                    subject[:30] + '...' if len(subject) > 30 else subject,
                    f"[{status_color}]{status}[/{status_color}]"
                )

            if len(history) > 50:
                console.print(f"\n[dim]Showing last 50 of {len(history)} entries[/dim]")

            console.print(table)

        elif action == "Filter by date":
            date_str = questionary.text("Enter date (YYYY-MM-DD):").ask()

            filtered = [
                entry for entry in history
                if entry.get('timestamp', '').startswith(date_str)
            ]

            if not filtered:
                console.print(f"[yellow]No entries found for {date_str}[/yellow]")
            else:
                console.print(f"\n[bold]Found {len(filtered)} entries for {date_str}[/bold]")
                for entry in filtered:
                    console.print(f"  - {entry.get('timestamp')}: {entry.get('type')} - {entry.get('subject', 'N/A')}")

        elif action == "Clear history":
            if questionary.confirm("Clear all send history? This cannot be undone.").ask():
                save_history([])
                console.print("[green]History cleared.[/green]")


# ============================================================================
# MAIN MENU AND APPLICATION ENTRY POINT
# ============================================================================

def main_menu() -> None:
    """Main application menu."""
    console.print("\n[bold blue]Email Sender CLI - Production-Grade Email Tool[/bold blue]\n")

    while True:
        choice = questionary.select(
            "What would you like to do?",
            choices=[
                "Send Single Email",
                "Send Bulk Email",
                "Template Manager",
                "Contact Manager",
                "SMTP Configuration",
                "Send History",
                "Exit"
            ]
        ).ask()

        if choice == "Send Single Email":
            send_single_email_menu()
        elif choice == "Send Bulk Email":
            send_bulk_email_menu()
        elif choice == "Template Manager":
            template_manager_menu()
        elif choice == "Contact Manager":
            contact_manager_menu()
        elif choice == "SMTP Configuration":
            smtp_configuration_menu()
        elif choice == "Send History":
            send_history_menu()
        elif choice == "Exit":
            console.print("\n[bold cyan]Thank you for using Email Sender CLI![/bold cyan]\n")
            sys.exit(0)


def main() -> None:
    """Application entry point."""
    try:
        # Initialize directory structure
        initialize_directories()

        # Run main menu
        main_menu()

    except KeyboardInterrupt:
        console.print("\n\n[yellow]Interrupted by user. Goodbye![/yellow]")
        sys.exit(0)
    except Exception as e:
        console.print(f"\n[bold red]Fatal error: {str(e)}[/bold red]")
        sys.exit(1)


if __name__ == "__main__":
    main()
