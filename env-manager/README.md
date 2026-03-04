# Environment Variable Manager

Manage `.env` files across multiple projects with encryption for sensitive values, environment comparison, template generation, and auto-detection of missing variables.

## Features

- **View/Add/Edit/Delete:** Full CRUD operations on environment variables
- **Encryption:** Encrypt sensitive values (API keys, passwords) with Fernet encryption
- **Environment Comparison:** Diff `.env` files across dev, staging, and production
- **Template Generation:** Generate `.env.example` templates from existing files
- **Auto-Detection:** Scan source code to find missing environment variables
- **Merge:** Combine multiple `.env` files with conflict resolution
- **Validation:** Syntax validation and type checking
- **Bulk Operations:** Add, update, or delete multiple variables at once
- **Export/Import:** JSON, YAML, shell script, and Docker format support
- **Multi-Project:** Manage `.env` files across multiple project directories

## Installation

```bash
cd env-manager
pip install -r requirements.txt
```

## Dependencies

- `cryptography` — Value encryption with Fernet
- `python-dotenv` — `.env` file parsing
- `questionary` — Interactive menus
- `rich` — Tables and formatted output

## Usage

```bash
python3 env_manager.py
```

Follow the interactive menu to:
1. Select or create a `.env` file
2. View, add, edit, or delete variables
3. Encrypt sensitive values
4. Compare environments or generate templates
5. Scan code for missing variables
