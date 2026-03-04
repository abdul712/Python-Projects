# File Organizer

Automatically sort and organize files in a directory by type, date, size, or custom rules. Features dry-run preview, duplicate detection, watch mode, and full undo support.

## Features

- **Organization Modes:** Sort by file type (extension), creation/modification date, or file size
- **Custom Rules:** Define rules like "move all PDFs older than 30 days to archive"
- **Dry-Run Preview:** See exactly what will happen before any files move
- **Duplicate Detection:** Find duplicates using SHA-256 file hashing
- **Watch Mode:** Monitor a directory in real-time and auto-organize new files
- **Undo/Redo System:** Reverse any operation with a complete move log
- **Recursive Scanning:** Process nested directories with rich progress feedback
- **50+ File Type Mappings:** Built-in categorization for common file extensions

## Installation

```bash
cd file-organizer
pip install -r requirements.txt
```

## Dependencies

- `questionary` — Interactive terminal menus
- `rich` — Formatted tables and progress bars
- `watchdog` — File system event monitoring for watch mode

## Usage

```bash
python3 file_organizer.py
```

Follow the interactive menu to:
1. Choose a directory to organize
2. Select organization mode (by type, date, or size)
3. Preview changes in dry-run mode
4. Apply changes or undo previous operations
