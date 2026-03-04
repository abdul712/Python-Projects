# Password Manager

A secure, feature-rich command-line password manager with AES-256 encryption. Store, retrieve, search, and generate strong passwords from the terminal.

## Features

- **AES-256 Encrypted Vault:** All passwords stored in an encrypted local vault file
- **PBKDF2 Key Derivation:** Master password secured with industry-standard key stretching
- **Password Generator:** Customizable length and complexity (uppercase, lowercase, digits, symbols)
- **Strength Analysis:** Real-time password strength scoring and feedback
- **Breach Checking:** Check passwords against known compromised password databases
- **Clipboard Integration:** Auto-copy passwords with configurable auto-clear timeout
- **Import/Export:** Move passwords in and out via CSV
- **Auto-Lock:** Configurable session timeout for security

## Installation

```bash
cd password-manager
pip install -r requirements.txt
```

## Dependencies

- `cryptography` — AES encryption and key derivation
- `pyperclip` — Clipboard copy/paste
- `questionary` — Interactive terminal menus
- `rich` — Formatted terminal output

## Usage

```bash
python3 password_manager.py
```

On first run, you'll create a master password. Then use the menu to:
- Add new password entries (website, username, password)
- Search and retrieve stored passwords
- Generate strong random passwords
- Check password strength and breach status
- Import/export your vault

## Security Notes

- The vault file is encrypted at rest — without the master password, data is inaccessible
- Master password is never stored; only a derived key is used
- Clipboard auto-clears after a configurable timeout to prevent leaks
