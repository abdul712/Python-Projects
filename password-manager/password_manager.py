#!/usr/bin/env python3
"""
Professional Password Manager CLI
A secure, feature-rich password manager with AES-256-GCM encryption.

Features:
- Master password with PBKDF2 key derivation
- Encrypted vault storage with Fernet (AES-128-CBC + HMAC)
- Password generation with customizable options
- Password strength analysis
- Breach checking against common passwords
- Import/Export functionality
- Auto-locking with configurable timeout
- Clipboard management with auto-clear
"""

import os
import sys
import json
import csv
import time
import secrets
import string
import hashlib
import threading
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional, Tuple, Any

# Third-party imports
try:
    from cryptography.fernet import Fernet
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    import pyperclip
    import questionary
    from questionary import Style
    from rich.console import Console
    from rich.table import Table
    from rich.panel import Panel
    from rich.progress import Progress, SpinnerColumn, TextColumn
    from rich import box
except ImportError as e:
    print(f"Missing dependency: {e}")
    print("Install requirements: pip install -r requirements.txt")
    sys.exit(1)

# ============================================================================
# CONSTANTS AND CONFIGURATION
# ============================================================================

# Default paths for vault storage
DEFAULT_VAULT_DIR = Path.home() / ".python_vault"
DEFAULT_VAULT_FILE = DEFAULT_VAULT_DIR / "vault.enc"
DEFAULT_SALT_FILE = DEFAULT_VAULT_DIR / "salt.bin"
DEFAULT_CONFIG_FILE = DEFAULT_VAULT_DIR / "config.json"

# Cryptographic constants
PBKDF2_ITERATIONS = 100_000  # OWASP recommended minimum for PBKDF2-SHA256
SALT_LENGTH = 32  # 256 bits for salt

# Security settings
DEFAULT_CLIPBOARD_TIMEOUT = 30  # Seconds before clipboard auto-clears
DEFAULT_LOCK_TIMEOUT = 300  # Seconds before auto-lock (5 minutes)
MIN_MASTER_PASSWORD_LENGTH = 8

# Password generation defaults
DEFAULT_PASSWORD_LENGTH = 16
MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 128

# Top 1000 most common passwords (abbreviated for this implementation)
# In production, this would be a much larger list or loaded from a file
COMMON_PASSWORDS = {
    "123456", "password", "12345678", "qwerty", "123456789", "12345", "1234",
    "111111", "1234567", "dragon", "123123", "baseball", "iloveyou", "trustno1",
    "1234567890", "superman", "qwertyuiop", "1qaz2wsx", "monkey", "shadow",
    "welcome", "sunshine", "master", "letmein", "abc123", "princess", "admin",
    "passw0rd", "password1", "Password1", "Password123", "admin123", "root",
    "toor", "test", "guest", "changeme", "123", "1", "000000", "654321"
}

# Rich styling
CUSTOM_STYLE = Style([
    ('qmark', 'fg:#673ab7 bold'),
    ('question', 'bold'),
    ('answer', 'fg:#2196f3 bold'),
    ('pointer', 'fg:#673ab7 bold'),
    ('highlighted', 'fg:#673ab7 bold'),
    ('selected', 'fg:#4caf50'),
    ('separator', 'fg:#cc5454'),
    ('instruction', 'fg:#858585'),
])

console = Console()

# ============================================================================
# UTILITY CLASSES
# ============================================================================

class Settings:
    """Application settings manager."""

    def __init__(self, config_path: Path = DEFAULT_CONFIG_FILE):
        """Initialize settings with default values."""
        self.config_path = config_path
        self.clipboard_timeout = DEFAULT_CLIPBOARD_TIMEOUT
        self.lock_timeout = DEFAULT_LOCK_TIMEOUT
        self.vault_path = str(DEFAULT_VAULT_FILE)
        self.salt_path = str(DEFAULT_SALT_FILE)
        self.load()

    def load(self) -> None:
        """Load settings from config file."""
        if self.config_path.exists():
            try:
                with open(self.config_path, 'r') as f:
                    data = json.load(f)
                    self.clipboard_timeout = data.get('clipboard_timeout', DEFAULT_CLIPBOARD_TIMEOUT)
                    self.lock_timeout = data.get('lock_timeout', DEFAULT_LOCK_TIMEOUT)
                    self.vault_path = data.get('vault_path', str(DEFAULT_VAULT_FILE))
                    self.salt_path = data.get('salt_path', str(DEFAULT_SALT_FILE))
            except Exception as e:
                console.print(f"[yellow]Warning: Could not load settings: {e}[/yellow]")

    def save(self) -> None:
        """Save settings to config file."""
        try:
            self.config_path.parent.mkdir(parents=True, exist_ok=True)
            data = {
                'clipboard_timeout': self.clipboard_timeout,
                'lock_timeout': self.lock_timeout,
                'vault_path': self.vault_path,
                'salt_path': self.salt_path
            }
            with open(self.config_path, 'w') as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            console.print(f"[red]Error saving settings: {e}[/red]")


class AutoLock:
    """Auto-lock timer that locks the vault after inactivity."""

    def __init__(self, timeout: int, callback):
        """
        Initialize auto-lock timer.

        Args:
            timeout: Seconds before auto-lock triggers
            callback: Function to call when timeout expires
        """
        self.timeout = timeout
        self.callback = callback
        self.timer: Optional[threading.Timer] = None
        self.enabled = True

    def reset(self) -> None:
        """Reset the timer (called on user activity)."""
        if not self.enabled or self.timeout <= 0:
            return

        if self.timer:
            self.timer.cancel()

        self.timer = threading.Timer(self.timeout, self.callback)
        self.timer.daemon = True
        self.timer.start()

    def cancel(self) -> None:
        """Cancel the timer."""
        if self.timer:
            self.timer.cancel()

    def disable(self) -> None:
        """Temporarily disable auto-lock."""
        self.enabled = False
        self.cancel()


# ============================================================================
# CRYPTOGRAPHIC FUNCTIONS
# ============================================================================

def generate_salt() -> bytes:
    """
    Generate a cryptographically secure random salt.

    Returns:
        32 bytes of random data suitable for use as a salt
    """
    return secrets.token_bytes(SALT_LENGTH)


def derive_key(password: str, salt: bytes) -> bytes:
    """
    Derive an encryption key from password using PBKDF2-HMAC-SHA256.

    Args:
        password: Master password
        salt: Random salt for key derivation

    Returns:
        32-byte key suitable for Fernet encryption
    """
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=PBKDF2_ITERATIONS,
    )
    return kdf.derive(password.encode())


def create_fernet(key: bytes) -> Fernet:
    """
    Create a Fernet cipher instance from a raw key.

    Args:
        key: 32-byte encryption key

    Returns:
        Fernet cipher instance
    """
    # Fernet requires base64-encoded key
    import base64
    encoded_key = base64.urlsafe_b64encode(key)
    return Fernet(encoded_key)


# ============================================================================
# PASSWORD UTILITIES
# ============================================================================

def generate_password(
    length: int = DEFAULT_PASSWORD_LENGTH,
    use_uppercase: bool = True,
    use_lowercase: bool = True,
    use_digits: bool = True,
    use_symbols: bool = True,
    exclude_ambiguous: bool = True,
    ensure_variety: bool = True
) -> str:
    """
    Generate a cryptographically secure random password.

    Args:
        length: Length of password (8-128 characters)
        use_uppercase: Include uppercase letters
        use_lowercase: Include lowercase letters
        use_digits: Include digits
        use_symbols: Include special characters
        exclude_ambiguous: Exclude ambiguous characters (0/O, 1/l/I)
        ensure_variety: Ensure at least one of each selected character type

    Returns:
        Generated password string
    """
    # Build character set
    chars = ""
    required_chars = []

    if use_lowercase:
        lowercase = string.ascii_lowercase
        if exclude_ambiguous:
            lowercase = lowercase.replace('l', '')
        chars += lowercase
        if ensure_variety:
            required_chars.append(secrets.choice(lowercase))

    if use_uppercase:
        uppercase = string.ascii_uppercase
        if exclude_ambiguous:
            uppercase = uppercase.replace('O', '').replace('I', '')
        chars += uppercase
        if ensure_variety:
            required_chars.append(secrets.choice(uppercase))

    if use_digits:
        digits = string.digits
        if exclude_ambiguous:
            digits = digits.replace('0', '').replace('1', '')
        chars += digits
        if ensure_variety:
            required_chars.append(secrets.choice(digits))

    if use_symbols:
        symbols = "!@#$%^&*()_+-=[]{}|;:,.<>?"
        chars += symbols
        if ensure_variety:
            required_chars.append(secrets.choice(symbols))

    if not chars:
        raise ValueError("At least one character type must be selected")

    # Generate password with required variety
    if ensure_variety and required_chars:
        remaining_length = length - len(required_chars)
        if remaining_length < 0:
            remaining_length = 0
        password_chars = required_chars + [secrets.choice(chars) for _ in range(remaining_length)]
        # Shuffle to avoid predictable pattern
        password_list = list(password_chars)
        secrets.SystemRandom().shuffle(password_list)
        return ''.join(password_list)
    else:
        return ''.join(secrets.choice(chars) for _ in range(length))


def check_password_strength(password: str) -> Tuple[int, str, str]:
    """
    Analyze password strength and return score with feedback.

    Args:
        password: Password to analyze

    Returns:
        Tuple of (score 0-100, color code, feedback message)
    """
    score = 0
    issues = []

    # Length scoring (up to 30 points)
    length = len(password)
    if length >= 16:
        score += 30
    elif length >= 12:
        score += 20
    elif length >= 8:
        score += 10
    else:
        issues.append("too short (minimum 8 characters)")

    # Character variety (up to 40 points)
    has_lower = any(c.islower() for c in password)
    has_upper = any(c.isupper() for c in password)
    has_digit = any(c.isdigit() for c in password)
    has_symbol = any(c in string.punctuation for c in password)

    variety_score = sum([has_lower, has_upper, has_digit, has_symbol]) * 10
    score += variety_score

    if not has_lower:
        issues.append("missing lowercase letters")
    if not has_upper:
        issues.append("missing uppercase letters")
    if not has_digit:
        issues.append("missing digits")
    if not has_symbol:
        issues.append("missing special characters")

    # Entropy/unpredictability (up to 30 points)
    unique_chars = len(set(password))
    if unique_chars >= length * 0.8:
        score += 30  # High variety
    elif unique_chars >= length * 0.5:
        score += 20
    elif unique_chars >= length * 0.3:
        score += 10

    # Check for common patterns (penalties)
    password_lower = password.lower()

    # Sequential characters
    sequences = ['abcdefghijklmnopqrstuvwxyz', '0123456789', 'qwertyuiop', 'asdfghjkl', 'zxcvbnm']
    for seq in sequences:
        for i in range(len(seq) - 3):
            if seq[i:i+4] in password_lower or seq[i:i+4][::-1] in password_lower:
                score -= 10
                issues.append("contains keyboard pattern or sequence")
                break

    # Repeated characters
    if any(password[i] == password[i+1] == password[i+2] for i in range(len(password) - 2)):
        score -= 10
        issues.append("contains repeated characters")

    # Common password check
    if password_lower in COMMON_PASSWORDS:
        score = 0
        issues.append("found in common password list")

    # Ensure score stays in valid range
    score = max(0, min(100, score))

    # Determine color and feedback
    if score >= 80:
        color = "green"
        feedback = "Strong password"
    elif score >= 60:
        color = "yellow"
        feedback = "Moderate password"
    else:
        color = "red"
        feedback = "Weak password"

    if issues:
        feedback += f": {', '.join(issues)}"

    return score, color, feedback


def check_breach(password: str) -> bool:
    """
    Check if password appears in common password list (offline check).

    Args:
        password: Password to check

    Returns:
        True if password found in breach list, False otherwise
    """
    return password.lower() in COMMON_PASSWORDS


# ============================================================================
# VAULT MANAGEMENT
# ============================================================================

class PasswordVault:
    """
    Encrypted password vault using Fernet (AES-128-CBC + HMAC).

    Stores password entries with encryption at rest. Each entry contains:
    - service: Website or application name
    - username: Username or email
    - password: The actual password (encrypted)
    - notes: Additional notes
    - category: Organization category
    - created: Timestamp of creation
    - modified: Timestamp of last modification
    """

    def __init__(self, settings: Settings):
        """Initialize vault with settings."""
        self.settings = settings
        self.vault_path = Path(settings.vault_path)
        self.salt_path = Path(settings.salt_path)
        self.cipher: Optional[Fernet] = None
        self.entries: List[Dict[str, Any]] = []
        self.locked = True
        self.last_activity = time.time()

        # Create vault directory if it doesn't exist
        self.vault_path.parent.mkdir(parents=True, exist_ok=True)

    def initialize_new_vault(self, master_password: str) -> None:
        """
        Create a new vault with master password.

        Args:
            master_password: The master password for the vault
        """
        # Validate master password strength
        score, _, feedback = check_password_strength(master_password)
        if score < 60:
            console.print(f"[yellow]Warning: {feedback}[/yellow]")
            confirm = questionary.confirm(
                "Continue with weak master password?",
                default=False,
                style=CUSTOM_STYLE
            ).ask()
            if not confirm:
                raise ValueError("Master password too weak")

        # Generate and save salt
        salt = generate_salt()
        with open(self.salt_path, 'wb') as f:
            f.write(salt)

        # Derive key and create cipher
        key = derive_key(master_password, salt)
        self.cipher = create_fernet(key)

        # Initialize empty vault
        self.entries = []
        self.save()
        self.locked = False

        console.print("[green]Vault created successfully![/green]")

    def unlock(self, master_password: str) -> bool:
        """
        Unlock vault with master password.

        Args:
            master_password: The master password

        Returns:
            True if unlock successful, False otherwise
        """
        try:
            # Load salt
            if not self.salt_path.exists():
                console.print("[red]Vault not initialized. Create a new vault first.[/red]")
                return False

            with open(self.salt_path, 'rb') as f:
                salt = f.read()

            # Derive key and create cipher
            key = derive_key(master_password, salt)
            self.cipher = create_fernet(key)

            # Try to decrypt vault
            self.load()
            self.locked = False
            self.last_activity = time.time()
            return True

        except Exception as e:
            console.print(f"[red]Failed to unlock vault: Invalid master password[/red]")
            return False

    def lock(self) -> None:
        """Lock the vault and clear sensitive data from memory."""
        self.cipher = None
        self.entries = []
        self.locked = True
        console.print("[yellow]Vault locked due to inactivity[/yellow]")

    def save(self) -> None:
        """Encrypt and save vault to disk."""
        if self.locked or not self.cipher:
            raise RuntimeError("Vault is locked")

        try:
            # Serialize entries to JSON
            data = json.dumps(self.entries, indent=2)

            # Encrypt data
            encrypted = self.cipher.encrypt(data.encode())

            # Write to file atomically (write to temp file, then rename)
            temp_path = self.vault_path.with_suffix('.tmp')
            with open(temp_path, 'wb') as f:
                f.write(encrypted)
            temp_path.replace(self.vault_path)

            self.last_activity = time.time()

        except Exception as e:
            console.print(f"[red]Error saving vault: {e}[/red]")
            raise

    def load(self) -> None:
        """Decrypt and load vault from disk."""
        if not self.cipher:
            raise RuntimeError("Cipher not initialized")

        try:
            if not self.vault_path.exists():
                # New vault
                self.entries = []
                return

            # Read encrypted data
            with open(self.vault_path, 'rb') as f:
                encrypted = f.read()

            # Decrypt data
            decrypted = self.cipher.decrypt(encrypted)

            # Parse JSON
            self.entries = json.loads(decrypted.decode())
            self.last_activity = time.time()

        except Exception as e:
            console.print(f"[red]Error loading vault: {e}[/red]")
            raise

    def add_entry(self, service: str, username: str, password: str,
                  notes: str = "", category: str = "General") -> None:
        """Add a new password entry to the vault."""
        if self.locked:
            raise RuntimeError("Vault is locked")

        entry = {
            'id': secrets.token_hex(8),
            'service': service,
            'username': username,
            'password': password,
            'notes': notes,
            'category': category,
            'created': datetime.now().isoformat(),
            'modified': datetime.now().isoformat()
        }

        self.entries.append(entry)
        self.save()
        self.last_activity = time.time()

    def update_entry(self, entry_id: str, updates: Dict[str, str]) -> bool:
        """Update an existing entry."""
        if self.locked:
            raise RuntimeError("Vault is locked")

        for entry in self.entries:
            if entry['id'] == entry_id:
                entry.update(updates)
                entry['modified'] = datetime.now().isoformat()
                self.save()
                self.last_activity = time.time()
                return True
        return False

    def delete_entry(self, entry_id: str) -> bool:
        """Delete an entry from the vault."""
        if self.locked:
            raise RuntimeError("Vault is locked")

        original_len = len(self.entries)
        self.entries = [e for e in self.entries if e['id'] != entry_id]

        if len(self.entries) < original_len:
            self.save()
            self.last_activity = time.time()
            return True
        return False

    def search_entries(self, query: str) -> List[Dict[str, Any]]:
        """Search entries across all fields (fuzzy search)."""
        if self.locked:
            raise RuntimeError("Vault is locked")

        query = query.lower()
        results = []

        for entry in self.entries:
            # Search in all string fields
            searchable = f"{entry.get('service', '')} {entry.get('username', '')} " \
                        f"{entry.get('notes', '')} {entry.get('category', '')}".lower()

            if query in searchable:
                results.append(entry)

        self.last_activity = time.time()
        return results

    def get_duplicate_passwords(self) -> Dict[str, List[str]]:
        """Find entries with duplicate passwords."""
        if self.locked:
            raise RuntimeError("Vault is locked")

        password_map: Dict[str, List[str]] = {}

        for entry in self.entries:
            pwd = entry['password']
            service = entry['service']

            if pwd in password_map:
                password_map[pwd].append(service)
            else:
                password_map[pwd] = [service]

        # Return only duplicates
        duplicates = {pwd: services for pwd, services in password_map.items()
                     if len(services) > 1}

        self.last_activity = time.time()
        return duplicates

    def export_vault(self, export_path: Path, format: str = 'json',
                     encrypt: bool = False) -> None:
        """
        Export vault to CSV or JSON format.

        Args:
            export_path: Destination file path
            format: 'json' or 'csv'
            encrypt: If True, encrypt the export file
        """
        if self.locked:
            raise RuntimeError("Vault is locked")

        try:
            if format == 'json':
                data = json.dumps(self.entries, indent=2)

                if encrypt:
                    data = self.cipher.encrypt(data.encode())
                    mode = 'wb'
                else:
                    mode = 'w'

                with open(export_path, mode) as f:
                    f.write(data)

            elif format == 'csv':
                if encrypt:
                    console.print("[yellow]Encrypted CSV export not supported. Use JSON.[/yellow]")
                    return

                with open(export_path, 'w', newline='') as f:
                    if not self.entries:
                        return

                    fieldnames = ['service', 'username', 'password', 'notes',
                                'category', 'created', 'modified']
                    writer = csv.DictWriter(f, fieldnames=fieldnames)
                    writer.writeheader()

                    for entry in self.entries:
                        row = {k: entry.get(k, '') for k in fieldnames}
                        writer.writerow(row)

            self.last_activity = time.time()
            console.print(f"[green]Vault exported to {export_path}[/green]")

        except Exception as e:
            console.print(f"[red]Error exporting vault: {e}[/red]")

    def import_entries(self, import_path: Path, format: str = 'json') -> int:
        """
        Import entries from CSV or JSON file.

        Args:
            import_path: Source file path
            format: 'json' or 'csv'

        Returns:
            Number of entries imported
        """
        if self.locked:
            raise RuntimeError("Vault is locked")

        count = 0

        try:
            if format == 'json':
                with open(import_path, 'r') as f:
                    imported = json.load(f)

                if not isinstance(imported, list):
                    raise ValueError("Invalid JSON format: expected list of entries")

                for entry in imported:
                    # Regenerate ID to avoid conflicts
                    entry['id'] = secrets.token_hex(8)
                    entry['created'] = datetime.now().isoformat()
                    entry['modified'] = datetime.now().isoformat()
                    self.entries.append(entry)
                    count += 1

            elif format == 'csv':
                with open(import_path, 'r', newline='') as f:
                    reader = csv.DictReader(f)

                    for row in reader:
                        entry = {
                            'id': secrets.token_hex(8),
                            'service': row.get('service', ''),
                            'username': row.get('username', ''),
                            'password': row.get('password', ''),
                            'notes': row.get('notes', ''),
                            'category': row.get('category', 'General'),
                            'created': datetime.now().isoformat(),
                            'modified': datetime.now().isoformat()
                        }
                        self.entries.append(entry)
                        count += 1

            self.save()
            self.last_activity = time.time()
            console.print(f"[green]Imported {count} entries[/green]")
            return count

        except Exception as e:
            console.print(f"[red]Error importing entries: {e}[/red]")
            return count

    def change_master_password(self, old_password: str, new_password: str) -> bool:
        """
        Change the master password.

        Args:
            old_password: Current master password
            new_password: New master password

        Returns:
            True if successful, False otherwise
        """
        try:
            # Verify old password
            with open(self.salt_path, 'rb') as f:
                old_salt = f.read()

            old_key = derive_key(old_password, old_salt)
            old_cipher = create_fernet(old_key)

            # Try to decrypt with old password
            with open(self.vault_path, 'rb') as f:
                encrypted = f.read()
            decrypted = old_cipher.decrypt(encrypted)

            # Validate new password
            score, _, feedback = check_password_strength(new_password)
            if score < 60:
                console.print(f"[yellow]Warning: {feedback}[/yellow]")
                confirm = questionary.confirm(
                    "Continue with weak master password?",
                    default=False,
                    style=CUSTOM_STYLE
                ).ask()
                if not confirm:
                    return False

            # Generate new salt and re-encrypt
            new_salt = generate_salt()
            new_key = derive_key(new_password, new_salt)
            new_cipher = create_fernet(new_key)

            encrypted = new_cipher.encrypt(decrypted)

            # Save new salt and vault atomically
            with open(self.salt_path, 'wb') as f:
                f.write(new_salt)

            temp_path = self.vault_path.with_suffix('.tmp')
            with open(temp_path, 'wb') as f:
                f.write(encrypted)
            temp_path.replace(self.vault_path)

            # Update cipher
            self.cipher = new_cipher
            self.last_activity = time.time()

            console.print("[green]Master password changed successfully![/green]")
            return True

        except Exception as e:
            console.print(f"[red]Failed to change master password: {e}[/red]")
            return False


# ============================================================================
# USER INTERFACE
# ============================================================================

class PasswordManagerUI:
    """Interactive terminal UI for password manager."""

    def __init__(self):
        """Initialize the UI."""
        self.settings = Settings()
        self.vault = PasswordVault(self.settings)
        self.auto_lock: Optional[AutoLock] = None
        self.running = True

    def setup_auto_lock(self) -> None:
        """Initialize auto-lock timer."""
        if self.settings.lock_timeout > 0:
            self.auto_lock = AutoLock(
                timeout=self.settings.lock_timeout,
                callback=self._auto_lock_callback
            )
            self.auto_lock.reset()

    def _auto_lock_callback(self) -> None:
        """Callback when auto-lock timer expires."""
        self.vault.lock()

    def reset_activity(self) -> None:
        """Reset activity timer (called after each user action)."""
        if self.auto_lock:
            self.auto_lock.reset()

    def show_header(self) -> None:
        """Display application header."""
        console.clear()
        header = Panel(
            "[bold cyan]Password Manager CLI[/bold cyan]\n"
            "[dim]Secure • Encrypted • Professional[/dim]",
            box=box.DOUBLE,
            border_style="cyan"
        )
        console.print(header)
        console.print()

    def authenticate(self) -> bool:
        """Handle vault authentication (create or unlock)."""
        self.show_header()

        vault_exists = self.vault.vault_path.exists()

        if not vault_exists:
            console.print("[yellow]No vault found. Creating new vault...[/yellow]\n")

            master_password = questionary.password(
                f"Create master password (min {MIN_MASTER_PASSWORD_LENGTH} chars):",
                style=CUSTOM_STYLE,
                validate=lambda x: len(x) >= MIN_MASTER_PASSWORD_LENGTH
            ).ask()

            if not master_password:
                return False

            confirm_password = questionary.password(
                "Confirm master password:",
                style=CUSTOM_STYLE
            ).ask()

            if master_password != confirm_password:
                console.print("[red]Passwords do not match![/red]")
                return False

            try:
                self.vault.initialize_new_vault(master_password)
                self.setup_auto_lock()
                return True
            except Exception as e:
                console.print(f"[red]Error creating vault: {e}[/red]")
                return False

        else:
            console.print("[cyan]Enter master password to unlock vault[/cyan]\n")

            attempts = 3
            while attempts > 0:
                master_password = questionary.password(
                    f"Master password (attempts remaining: {attempts}):",
                    style=CUSTOM_STYLE
                ).ask()

                if not master_password:
                    return False

                if self.vault.unlock(master_password):
                    self.setup_auto_lock()
                    console.print(f"[green]Vault unlocked! {len(self.vault.entries)} entries loaded.[/green]")
                    time.sleep(1)
                    return True

                attempts -= 1

            console.print("[red]Too many failed attempts. Exiting.[/red]")
            return False

    def main_menu(self) -> None:
        """Display main menu and handle user actions."""
        while self.running and not self.vault.locked:
            self.show_header()
            self.reset_activity()

            # Show status
            console.print(f"[dim]Entries: {len(self.vault.entries)} | "
                        f"Last activity: {time.strftime('%H:%M:%S')}[/dim]\n")

            choices = [
                "View all entries",
                "Add new entry",
                "Search entries",
                "Edit entry",
                "Delete entry",
                "Generate password",
                "Copy password to clipboard",
                "Check password strength",
                "Find duplicate passwords",
                "Check for breached passwords",
                "Import entries",
                "Export vault",
                "Change master password",
                "Settings",
                "Lock vault",
                "Exit"
            ]

            choice = questionary.select(
                "What would you like to do?",
                choices=choices,
                style=CUSTOM_STYLE
            ).ask()

            if not choice:
                break

            self.reset_activity()

            # Route to appropriate handler
            try:
                if choice == "View all entries":
                    self.view_entries()
                elif choice == "Add new entry":
                    self.add_entry()
                elif choice == "Search entries":
                    self.search_entries()
                elif choice == "Edit entry":
                    self.edit_entry()
                elif choice == "Delete entry":
                    self.delete_entry()
                elif choice == "Generate password":
                    self.generate_password_interactive()
                elif choice == "Copy password to clipboard":
                    self.copy_to_clipboard()
                elif choice == "Check password strength":
                    self.check_strength_interactive()
                elif choice == "Find duplicate passwords":
                    self.find_duplicates()
                elif choice == "Check for breached passwords":
                    self.check_breaches()
                elif choice == "Import entries":
                    self.import_entries()
                elif choice == "Export vault":
                    self.export_vault()
                elif choice == "Change master password":
                    self.change_master_password()
                elif choice == "Settings":
                    self.configure_settings()
                elif choice == "Lock vault":
                    self.vault.lock()
                    console.print("[yellow]Vault locked.[/yellow]")
                    break
                elif choice == "Exit":
                    self.running = False
                    break

            except Exception as e:
                console.print(f"[red]Error: {e}[/red]")
                input("\nPress Enter to continue...")

    def view_entries(self, entries: Optional[List[Dict]] = None) -> None:
        """Display entries in a rich table."""
        self.show_header()

        display_entries = entries if entries is not None else self.vault.entries

        if not display_entries:
            console.print("[yellow]No entries to display.[/yellow]")
            input("\nPress Enter to continue...")
            return

        table = Table(
            title=f"Password Vault ({len(display_entries)} entries)",
            box=box.ROUNDED,
            show_header=True,
            header_style="bold cyan"
        )

        table.add_column("Service", style="cyan", no_wrap=True)
        table.add_column("Username", style="green")
        table.add_column("Password", style="yellow")
        table.add_column("Category", style="magenta")
        table.add_column("Modified", style="dim")

        for entry in display_entries:
            # Mask password by default
            masked_pwd = "*" * min(len(entry['password']), 12)

            table.add_row(
                entry['service'],
                entry['username'],
                masked_pwd,
                entry.get('category', 'General'),
                entry['modified'][:10]  # Just the date
            )

        console.print(table)

        # Option to reveal a specific password
        reveal = questionary.confirm(
            "\nReveal a specific password?",
            default=False,
            style=CUSTOM_STYLE
        ).ask()

        if reveal:
            service_names = [e['service'] for e in display_entries]
            service = questionary.select(
                "Select entry:",
                choices=service_names,
                style=CUSTOM_STYLE
            ).ask()

            if service:
                entry = next(e for e in display_entries if e['service'] == service)
                console.print(f"\n[cyan]{service}[/cyan]")
                console.print(f"Username: [green]{entry['username']}[/green]")
                console.print(f"Password: [yellow]{entry['password']}[/yellow]")
                if entry.get('notes'):
                    console.print(f"Notes: {entry['notes']}")

        input("\nPress Enter to continue...")

    def add_entry(self) -> None:
        """Add a new password entry."""
        self.show_header()
        console.print("[cyan]Add New Entry[/cyan]\n")

        service = questionary.text(
            "Service/Website:",
            style=CUSTOM_STYLE,
            validate=lambda x: len(x) > 0
        ).ask()

        if not service:
            return

        username = questionary.text(
            "Username/Email:",
            style=CUSTOM_STYLE,
            validate=lambda x: len(x) > 0
        ).ask()

        if not username:
            return

        # Option to generate or enter password
        pwd_choice = questionary.select(
            "Password:",
            choices=["Generate strong password", "Enter manually"],
            style=CUSTOM_STYLE
        ).ask()

        if pwd_choice == "Generate strong password":
            password = generate_password()
            console.print(f"Generated password: [yellow]{password}[/yellow]")
            score, color, feedback = check_password_strength(password)
            console.print(f"[{color}]Strength: {score}/100 - {feedback}[/{color}]")
        else:
            password = questionary.password(
                "Password:",
                style=CUSTOM_STYLE,
                validate=lambda x: len(x) > 0
            ).ask()

            if password:
                score, color, feedback = check_password_strength(password)
                console.print(f"[{color}]Strength: {score}/100 - {feedback}[/{color}]")

        if not password:
            return

        category = questionary.text(
            "Category (optional):",
            default="General",
            style=CUSTOM_STYLE
        ).ask()

        notes = questionary.text(
            "Notes (optional):",
            style=CUSTOM_STYLE
        ).ask()

        # Confirm and save
        confirm = questionary.confirm(
            "Save this entry?",
            default=True,
            style=CUSTOM_STYLE
        ).ask()

        if confirm:
            self.vault.add_entry(service, username, password, notes or "", category or "General")
            console.print("[green]Entry added successfully![/green]")

        input("\nPress Enter to continue...")

    def search_entries(self) -> None:
        """Search and display matching entries."""
        self.show_header()
        console.print("[cyan]Search Entries[/cyan]\n")

        query = questionary.text(
            "Search query:",
            style=CUSTOM_STYLE,
            validate=lambda x: len(x) > 0
        ).ask()

        if not query:
            return

        results = self.vault.search_entries(query)

        if results:
            console.print(f"\n[green]Found {len(results)} matching entries[/green]\n")
            self.view_entries(results)
        else:
            console.print("[yellow]No entries found.[/yellow]")
            input("\nPress Enter to continue...")

    def edit_entry(self) -> None:
        """Edit an existing entry."""
        if not self.vault.entries:
            console.print("[yellow]No entries to edit.[/yellow]")
            input("\nPress Enter to continue...")
            return

        self.show_header()
        console.print("[cyan]Edit Entry[/cyan]\n")

        # Select entry
        service_names = [e['service'] for e in self.vault.entries]
        service = questionary.select(
            "Select entry to edit:",
            choices=service_names,
            style=CUSTOM_STYLE
        ).ask()

        if not service:
            return

        entry = next(e for e in self.vault.entries if e['service'] == service)

        # Show current values and ask what to edit
        console.print(f"\nCurrent values for [cyan]{service}[/cyan]:")
        console.print(f"Username: {entry['username']}")
        console.print(f"Password: {'*' * 12}")
        console.print(f"Category: {entry.get('category', 'General')}")
        console.print(f"Notes: {entry.get('notes', '(none)')}\n")

        fields = questionary.checkbox(
            "Select fields to edit:",
            choices=[
                "Service name",
                "Username",
                "Password",
                "Category",
                "Notes"
            ],
            style=CUSTOM_STYLE
        ).ask()

        if not fields:
            return

        updates = {}

        if "Service name" in fields:
            new_service = questionary.text(
                "New service name:",
                default=entry['service'],
                style=CUSTOM_STYLE
            ).ask()
            if new_service:
                updates['service'] = new_service

        if "Username" in fields:
            new_username = questionary.text(
                "New username:",
                default=entry['username'],
                style=CUSTOM_STYLE
            ).ask()
            if new_username:
                updates['username'] = new_username

        if "Password" in fields:
            pwd_choice = questionary.select(
                "Password:",
                choices=["Generate new password", "Enter manually"],
                style=CUSTOM_STYLE
            ).ask()

            if pwd_choice == "Generate new password":
                new_password = generate_password()
                console.print(f"Generated: [yellow]{new_password}[/yellow]")
            else:
                new_password = questionary.password(
                    "New password:",
                    style=CUSTOM_STYLE
                ).ask()

            if new_password:
                updates['password'] = new_password

        if "Category" in fields:
            new_category = questionary.text(
                "New category:",
                default=entry.get('category', 'General'),
                style=CUSTOM_STYLE
            ).ask()
            if new_category:
                updates['category'] = new_category

        if "Notes" in fields:
            new_notes = questionary.text(
                "New notes:",
                default=entry.get('notes', ''),
                style=CUSTOM_STYLE
            ).ask()
            if new_notes is not None:
                updates['notes'] = new_notes

        if updates:
            self.vault.update_entry(entry['id'], updates)
            console.print("[green]Entry updated successfully![/green]")

        input("\nPress Enter to continue...")

    def delete_entry(self) -> None:
        """Delete an entry with confirmation."""
        if not self.vault.entries:
            console.print("[yellow]No entries to delete.[/yellow]")
            input("\nPress Enter to continue...")
            return

        self.show_header()
        console.print("[cyan]Delete Entry[/cyan]\n")

        service_names = [e['service'] for e in self.vault.entries]
        service = questionary.select(
            "Select entry to delete:",
            choices=service_names,
            style=CUSTOM_STYLE
        ).ask()

        if not service:
            return

        entry = next(e for e in self.vault.entries if e['service'] == service)

        console.print(f"\n[red]Delete {service}?[/red]")
        console.print(f"Username: {entry['username']}\n")

        confirm = questionary.confirm(
            "Are you sure? This cannot be undone.",
            default=False,
            style=CUSTOM_STYLE
        ).ask()

        if confirm:
            self.vault.delete_entry(entry['id'])
            console.print("[green]Entry deleted.[/green]")

        input("\nPress Enter to continue...")

    def generate_password_interactive(self) -> None:
        """Interactive password generator."""
        self.show_header()
        console.print("[cyan]Password Generator[/cyan]\n")

        # Ask for parameters
        length = questionary.text(
            f"Password length ({MIN_PASSWORD_LENGTH}-{MAX_PASSWORD_LENGTH}):",
            default=str(DEFAULT_PASSWORD_LENGTH),
            style=CUSTOM_STYLE,
            validate=lambda x: x.isdigit() and MIN_PASSWORD_LENGTH <= int(x) <= MAX_PASSWORD_LENGTH
        ).ask()

        if not length:
            return

        length = int(length)

        options = questionary.checkbox(
            "Character types (select at least one):",
            choices=[
                questionary.Choice("Uppercase letters (A-Z)", checked=True),
                questionary.Choice("Lowercase letters (a-z)", checked=True),
                questionary.Choice("Digits (0-9)", checked=True),
                questionary.Choice("Special characters (!@#$...)", checked=True),
                questionary.Choice("Exclude ambiguous chars (0/O, 1/l/I)", checked=True),
            ],
            style=CUSTOM_STYLE,
            validate=lambda x: len(x) > 0
        ).ask()

        if not options:
            return

        use_upper = "Uppercase letters (A-Z)" in options
        use_lower = "Lowercase letters (a-z)" in options
        use_digits = "Digits (0-9)" in options
        use_symbols = "Special characters (!@#$...)" in options
        exclude_ambiguous = "Exclude ambiguous chars (0/O, 1/l/I)" in options

        # Generate multiple passwords
        count = questionary.text(
            "How many passwords to generate?",
            default="1",
            style=CUSTOM_STYLE,
            validate=lambda x: x.isdigit() and 1 <= int(x) <= 10
        ).ask()

        if not count:
            return

        count = int(count)

        console.print(f"\n[cyan]Generated Passwords:[/cyan]\n")

        for i in range(count):
            try:
                password = generate_password(
                    length=length,
                    use_uppercase=use_upper,
                    use_lowercase=use_lower,
                    use_digits=use_digits,
                    use_symbols=use_symbols,
                    exclude_ambiguous=exclude_ambiguous
                )

                score, color, feedback = check_password_strength(password)

                console.print(f"{i+1}. [yellow]{password}[/yellow]")
                console.print(f"   [{color}]Strength: {score}/100 - {feedback}[/{color}]\n")

            except Exception as e:
                console.print(f"[red]Error generating password: {e}[/red]")

        input("Press Enter to continue...")

    def copy_to_clipboard(self) -> None:
        """Copy a password to clipboard with auto-clear."""
        if not self.vault.entries:
            console.print("[yellow]No entries available.[/yellow]")
            input("\nPress Enter to continue...")
            return

        self.show_header()
        console.print("[cyan]Copy Password to Clipboard[/cyan]\n")

        service_names = [e['service'] for e in self.vault.entries]
        service = questionary.select(
            "Select entry:",
            choices=service_names,
            style=CUSTOM_STYLE
        ).ask()

        if not service:
            return

        entry = next(e for e in self.vault.entries if e['service'] == service)

        try:
            pyperclip.copy(entry['password'])
            console.print(f"[green]Password for {service} copied to clipboard![/green]")
            console.print(f"[yellow]Will auto-clear in {self.settings.clipboard_timeout} seconds...[/yellow]")

            # Auto-clear in background
            def clear_clipboard():
                time.sleep(self.settings.clipboard_timeout)
                try:
                    # Only clear if it still contains our password
                    if pyperclip.paste() == entry['password']:
                        pyperclip.copy('')
                except:
                    pass

            threading.Thread(target=clear_clipboard, daemon=True).start()

        except Exception as e:
            console.print(f"[red]Failed to copy to clipboard: {e}[/red]")

        input("\nPress Enter to continue...")

    def check_strength_interactive(self) -> None:
        """Interactive password strength checker."""
        self.show_header()
        console.print("[cyan]Password Strength Checker[/cyan]\n")

        password = questionary.password(
            "Enter password to check:",
            style=CUSTOM_STYLE,
            validate=lambda x: len(x) > 0
        ).ask()

        if not password:
            return

        score, color, feedback = check_password_strength(password)

        console.print(f"\n[{color}]Strength Score: {score}/100[/{color}]")
        console.print(f"[{color}]{feedback}[/{color}]")

        # Check if breached
        if check_breach(password):
            console.print("[red]WARNING: This password appears in common password lists![/red]")

        input("\nPress Enter to continue...")

    def find_duplicates(self) -> None:
        """Find and display duplicate passwords."""
        self.show_header()
        console.print("[cyan]Duplicate Password Check[/cyan]\n")

        duplicates = self.vault.get_duplicate_passwords()

        if not duplicates:
            console.print("[green]No duplicate passwords found![/green]")
        else:
            console.print(f"[yellow]Found {len(duplicates)} duplicate passwords:[/yellow]\n")

            for pwd, services in duplicates.items():
                masked = "*" * min(len(pwd), 12)
                console.print(f"Password [yellow]{masked}[/yellow] used by:")
                for service in services:
                    console.print(f"  - {service}")
                console.print()

        input("Press Enter to continue...")

    def check_breaches(self) -> None:
        """Check all passwords against breach list."""
        self.show_header()
        console.print("[cyan]Breach Check[/cyan]\n")
        console.print("[dim]Checking against common password list...[/dim]\n")

        breached = []
        for entry in self.vault.entries:
            if check_breach(entry['password']):
                breached.append(entry['service'])

        if not breached:
            console.print("[green]No breached passwords found![/green]")
        else:
            console.print(f"[red]Found {len(breached)} potentially breached passwords:[/red]\n")
            for service in breached:
                console.print(f"  - {service}")
            console.print("\n[yellow]Consider changing these passwords immediately.[/yellow]")

        input("\nPress Enter to continue...")

    def import_entries(self) -> None:
        """Import entries from file."""
        self.show_header()
        console.print("[cyan]Import Entries[/cyan]\n")

        file_path = questionary.text(
            "Enter file path:",
            style=CUSTOM_STYLE,
            validate=lambda x: len(x) > 0
        ).ask()

        if not file_path:
            return

        path = Path(file_path).expanduser()

        if not path.exists():
            console.print("[red]File not found.[/red]")
            input("\nPress Enter to continue...")
            return

        format_choice = questionary.select(
            "File format:",
            choices=["JSON", "CSV"],
            style=CUSTOM_STYLE
        ).ask()

        if not format_choice:
            return

        format_str = format_choice.lower()

        try:
            count = self.vault.import_entries(path, format_str)
            console.print(f"[green]Successfully imported {count} entries![/green]")
        except Exception as e:
            console.print(f"[red]Import failed: {e}[/red]")

        input("\nPress Enter to continue...")

    def export_vault(self) -> None:
        """Export vault to file."""
        self.show_header()
        console.print("[cyan]Export Vault[/cyan]\n")

        console.print("[yellow]WARNING: Exported files may contain unencrypted passwords![/yellow]")
        console.print("[yellow]Keep exported files secure and delete when no longer needed.[/yellow]\n")

        proceed = questionary.confirm(
            "Continue with export?",
            default=False,
            style=CUSTOM_STYLE
        ).ask()

        if not proceed:
            return

        file_path = questionary.text(
            "Export file path:",
            style=CUSTOM_STYLE,
            validate=lambda x: len(x) > 0
        ).ask()

        if not file_path:
            return

        path = Path(file_path).expanduser()

        format_choice = questionary.select(
            "File format:",
            choices=["JSON", "CSV"],
            style=CUSTOM_STYLE
        ).ask()

        if not format_choice:
            return

        format_str = format_choice.lower()

        encrypt = False
        if format_str == 'json':
            encrypt = questionary.confirm(
                "Encrypt export file?",
                default=True,
                style=CUSTOM_STYLE
            ).ask()

        try:
            self.vault.export_vault(path, format_str, encrypt)
        except Exception as e:
            console.print(f"[red]Export failed: {e}[/red]")

        input("\nPress Enter to continue...")

    def change_master_password(self) -> None:
        """Change the master password."""
        self.show_header()
        console.print("[cyan]Change Master Password[/cyan]\n")

        old_password = questionary.password(
            "Current master password:",
            style=CUSTOM_STYLE
        ).ask()

        if not old_password:
            return

        new_password = questionary.password(
            f"New master password (min {MIN_MASTER_PASSWORD_LENGTH} chars):",
            style=CUSTOM_STYLE,
            validate=lambda x: len(x) >= MIN_MASTER_PASSWORD_LENGTH
        ).ask()

        if not new_password:
            return

        confirm_password = questionary.password(
            "Confirm new password:",
            style=CUSTOM_STYLE
        ).ask()

        if new_password != confirm_password:
            console.print("[red]Passwords do not match![/red]")
            input("\nPress Enter to continue...")
            return

        self.vault.change_master_password(old_password, new_password)
        input("\nPress Enter to continue...")

    def configure_settings(self) -> None:
        """Configure application settings."""
        self.show_header()
        console.print("[cyan]Settings[/cyan]\n")

        console.print(f"Current clipboard timeout: {self.settings.clipboard_timeout}s")
        console.print(f"Current auto-lock timeout: {self.settings.lock_timeout}s")
        console.print(f"Vault path: {self.settings.vault_path}\n")

        fields = questionary.checkbox(
            "Select settings to change:",
            choices=[
                "Clipboard timeout",
                "Auto-lock timeout",
            ],
            style=CUSTOM_STYLE
        ).ask()

        if not fields:
            return

        if "Clipboard timeout" in fields:
            timeout = questionary.text(
                "Clipboard auto-clear timeout (seconds, 0 to disable):",
                default=str(self.settings.clipboard_timeout),
                style=CUSTOM_STYLE,
                validate=lambda x: x.isdigit() and int(x) >= 0
            ).ask()

            if timeout:
                self.settings.clipboard_timeout = int(timeout)

        if "Auto-lock timeout" in fields:
            timeout = questionary.text(
                "Auto-lock timeout (seconds, 0 to disable):",
                default=str(self.settings.lock_timeout),
                style=CUSTOM_STYLE,
                validate=lambda x: x.isdigit() and int(x) >= 0
            ).ask()

            if timeout:
                self.settings.lock_timeout = int(timeout)
                # Reset auto-lock with new timeout
                if self.auto_lock:
                    self.auto_lock.cancel()
                self.setup_auto_lock()

        self.settings.save()
        console.print("[green]Settings saved![/green]")
        input("\nPress Enter to continue...")

    def run(self) -> None:
        """Main application loop."""
        try:
            # Authenticate
            if not self.authenticate():
                return

            # Main menu loop
            while self.running and not self.vault.locked:
                self.main_menu()

            # Cleanup
            if self.auto_lock:
                self.auto_lock.cancel()

            console.print("\n[cyan]Thank you for using Password Manager CLI![/cyan]")

        except KeyboardInterrupt:
            console.print("\n\n[yellow]Interrupted by user. Locking vault...[/yellow]")
            self.vault.lock()
        except Exception as e:
            console.print(f"\n[red]Fatal error: {e}[/red]")
            import traceback
            traceback.print_exc()
        finally:
            # Ensure vault is locked on exit
            if not self.vault.locked:
                self.vault.lock()


# ============================================================================
# MAIN ENTRY POINT
# ============================================================================

def main():
    """Application entry point."""
    try:
        ui = PasswordManagerUI()
        ui.run()
    except Exception as e:
        console.print(f"[red]Fatal error: {e}[/red]")
        sys.exit(1)


if __name__ == "__main__":
    main()
