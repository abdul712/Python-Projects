# Database Backup Tool

Automated backup and restore for databases. Supports SQLite, PostgreSQL, and MySQL with compression, scheduling, rotation policies, and backup comparison.

## Features

- **Multi-Database Support:** SQLite (native), PostgreSQL (pg_dump/psql), MySQL (mysqldump/mysql)
- **Compression:** Backup to compressed archives (.gz, .zip)
- **Restore:** Restore databases from backup files
- **Scheduling:** Automated backups on configurable schedules
- **Rotation Policies:** Keep last N backups, auto-delete old ones
- **Backup Comparison:** Compare two backup files for differences
- **Integrity Checks:** Verify backup file integrity with checksums
- **Rich Terminal UI:** Progress bars and tree-view backup listings

## Installation

```bash
cd db-backup
pip install -r requirements.txt
```

## Dependencies

- `questionary` — Interactive menus
- `rich` — Progress bars and formatted output
- `schedule` — Job scheduling
- `pyyaml` — Configuration file support

## External Requirements

- **PostgreSQL:** Requires `pg_dump` and `psql` on PATH
- **MySQL:** Requires `mysqldump` and `mysql` on PATH
- **SQLite:** No external tools needed (uses Python's built-in sqlite3)

## Usage

```bash
python3 db_backup.py
```

Follow the interactive menu to:
1. Configure database connection settings
2. Create manual or scheduled backups
3. Browse and restore from existing backups
4. Set rotation policies for automatic cleanup
