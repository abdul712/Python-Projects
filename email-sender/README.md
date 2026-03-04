# Email Sender

Send emails programmatically via SMTP — supports single and bulk sending, Jinja2 templates, contact management, attachments, and scheduling.

## Features

- **Single & Bulk Sending:** Send to one recipient or an entire contact list
- **HTML Templates:** Jinja2-powered templates with variable substitution
- **Contact Management:** Import contacts from CSV files
- **Attachments:** Attach files of any type with automatic MIME detection
- **Multiple SMTP Providers:** Pre-configured for Gmail, Outlook, Yahoo, or custom SMTP
- **Rate Limiting:** Configurable delays between sends for bulk operations
- **Scheduling:** Schedule emails to send at a specified time
- **History Tracking:** Log all sent emails with timestamps and status
- **Rich Terminal UI:** Progress bars and formatted output

## Installation

```bash
cd email-sender
pip install -r requirements.txt
```

## Dependencies

- `questionary` — Interactive menus
- `rich` — Progress bars and terminal formatting
- `jinja2` — Email template engine
- `pandas` — CSV contact list handling
- `pyyaml` — Configuration file support

## Usage

```bash
python3 email_sender.py
```

Follow the interactive menu to:
1. Configure SMTP settings (or use a saved profile)
2. Compose or select a template
3. Choose recipients (single, multiple, or from CSV)
4. Attach files if needed
5. Send immediately or schedule for later

## SMTP Setup

For Gmail, enable "App Passwords" in your Google Account security settings and use the generated app password instead of your regular password.
