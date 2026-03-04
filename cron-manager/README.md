# Cron Job Manager

Create, list, edit, and manage scheduled cron jobs with a user-friendly terminal interface. Supports natural language scheduling, job templates, and execution logging.

## Features

- **Natural Language Scheduling:** Convert phrases like "every Monday at 9am" to cron expressions
- **Cron Expression Explainer:** Get human-readable descriptions of any cron expression
- **Job Templates:** Pre-built templates for common tasks (backups, log rotation, etc.)
- **List & Manage:** View all current cron jobs with human-readable descriptions
- **Enable/Disable:** Toggle jobs on and off without deleting them
- **Import/Export:** Share cron configurations between machines
- **Job History:** Track execution history and logging
- **Next Run Calculator:** See when each job will run next
- **Duplicate Detection:** Warns about duplicate or conflicting jobs
- **Backup:** Automatic backup before any modifications

## Installation

```bash
cd cron-manager
pip install -r requirements.txt
```

## Dependencies

- `python-crontab` — Cron job manipulation
- `questionary` — Interactive menus
- `rich` — Formatted terminal output

## Usage

```bash
python3 cron_manager.py
```

Follow the interactive menu to:
1. List current cron jobs
2. Add a new job using natural language or cron syntax
3. Edit or delete existing jobs
4. View job history and next run times
5. Import/export cron configurations
