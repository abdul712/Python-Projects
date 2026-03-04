#!/usr/bin/env python3
"""
QR Code Generator - Production-Grade Interactive CLI Tool

Generates QR codes for multiple data types with full customization:
- Text/URL, Wi-Fi, vCard, Email, SMS, Phone, Geo Location, Calendar Events
- Batch generation from CSV files
- Custom styling (colors, logos, sizes, error correction)
- Multiple output formats (PNG, SVG, PDF)

Standards Compliance:
- Wi-Fi QR: ZXing WIFI format specification
- vCard: vCard 3.0 (RFC 2426)
- Email: mailto URI scheme (RFC 6068)
- SMS: smsto URI scheme
- Geo: geo URI scheme (RFC 5870)
- Calendar: vCalendar 1.0 format
"""

import os
import csv
import qrcode
import questionary
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Tuple, Optional, Any
from PIL import Image, ImageDraw, ImageFont
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.progress import track

# ============================================================================
# CONSTANTS AND CONFIGURATION
# ============================================================================

OUTPUT_DIR = "qr_output"

# QR Code Error Correction Levels (Reed-Solomon error correction)
ERROR_CORRECTION_LEVELS = {
    "L": {
        "level": qrcode.constants.ERROR_CORRECT_L,
        "description": "Low (7% recovery) - More data capacity, less error tolerance",
    },
    "M": {
        "level": qrcode.constants.ERROR_CORRECT_M,
        "description": "Medium (15% recovery) - Balanced data/error correction",
    },
    "Q": {
        "level": qrcode.constants.ERROR_CORRECT_Q,
        "description": "Quartile (25% recovery) - Good error tolerance",
    },
    "H": {
        "level": qrcode.constants.ERROR_CORRECT_H,
        "description": "High (30% recovery) - Required for logo overlays",
    },
}

# Wi-Fi encryption types per ZXing WIFI format specification
WIFI_ENCRYPTION_TYPES = ["WPA", "WPA2", "WEP", "nopass"]

# QR Code Types
QR_TYPES = [
    "Text/URL",
    "Wi-Fi",
    "vCard (Contact)",
    "Email",
    "SMS",
    "Phone Call",
    "Geo Location",
    "Calendar Event",
    "Batch Generation (CSV)",
]

# Default styling
DEFAULT_COLORS = {
    "foreground": "black",
    "background": "white",
}

DEFAULT_BOX_SIZE = 10
DEFAULT_BORDER = 4

# Output formats
OUTPUT_FORMATS = ["PNG", "SVG", "PDF"]

# Console for rich output
console = Console()

# ============================================================================
# UTILITY FUNCTIONS
# ============================================================================


def ensure_output_dir() -> Path:
    """
    Create output directory if it doesn't exist.

    Returns:
        Path: Path object for the output directory
    """
    output_path = Path(OUTPUT_DIR)
    output_path.mkdir(exist_ok=True)
    return output_path


def get_timestamp() -> str:
    """
    Generate timestamp string for filenames.

    Returns:
        str: Formatted timestamp (YYYYMMDD_HHMMSS)
    """
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def validate_hex_color(color: str) -> bool:
    """
    Validate hex color format.

    Args:
        color: Color string to validate

    Returns:
        bool: True if valid hex color or named color
    """
    if color.startswith("#"):
        return len(color) == 7 and all(c in "0123456789ABCDEFabcdef" for c in color[1:])
    return True  # Allow named colors like 'red', 'blue', etc.


def calculate_qr_capacity(error_correction: str) -> str:
    """
    Get human-readable QR code capacity info.

    Args:
        error_correction: Error correction level (L/M/Q/H)

    Returns:
        str: Capacity description
    """
    capacities = {
        "L": "~2953 numeric / ~1817 alphanumeric / ~1273 binary characters",
        "M": "~2331 numeric / ~1435 alphanumeric / ~1001 binary characters",
        "Q": "~1663 numeric / ~1024 alphanumeric / ~715 binary characters",
        "H": "~1273 numeric / ~784 alphanumeric / ~549 binary characters",
    }
    return capacities.get(error_correction, "Unknown")


# ============================================================================
# QR CODE DATA FORMATTERS
# ============================================================================


def format_wifi_data(ssid: str, password: str, encryption: str, hidden: bool) -> str:
    """
    Format Wi-Fi credentials into ZXing WIFI format.

    ZXing WIFI Format: WIFI:T:{encryption};S:{ssid};P:{password};H:{hidden};;

    Args:
        ssid: Network SSID
        password: Network password
        encryption: Encryption type (WPA/WPA2/WEP/nopass)
        hidden: Whether network is hidden

    Returns:
        str: Formatted Wi-Fi QR data
    """
    # Escape special characters in SSID and password
    ssid = ssid.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace(":", "\\:")
    password = password.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace(":", "\\:")

    hidden_flag = "true" if hidden else "false"
    return f"WIFI:T:{encryption};S:{ssid};P:{password};H:{hidden_flag};;"


def format_vcard_data(
    first_name: str,
    last_name: str,
    phone: str,
    email: str,
    organization: str = "",
    title: str = "",
    address: str = "",
    website: str = "",
    note: str = "",
) -> str:
    """
    Format contact information into vCard 3.0 format (RFC 2426).

    Args:
        first_name: Contact's first name
        last_name: Contact's last name
        phone: Phone number
        email: Email address
        organization: Company/organization name
        title: Job title
        address: Physical address
        website: Website URL
        note: Additional notes

    Returns:
        str: Formatted vCard data
    """
    vcard = "BEGIN:VCARD\nVERSION:3.0\n"
    vcard += f"N:{last_name};{first_name};;;\n"
    vcard += f"FN:{first_name} {last_name}\n"

    if phone:
        vcard += f"TEL;TYPE=CELL:{phone}\n"
    if email:
        vcard += f"EMAIL:{email}\n"
    if organization:
        vcard += f"ORG:{organization}\n"
    if title:
        vcard += f"TITLE:{title}\n"
    if address:
        vcard += f"ADR:;;{address};;;;\n"
    if website:
        vcard += f"URL:{website}\n"
    if note:
        vcard += f"NOTE:{note}\n"

    vcard += "END:VCARD"
    return vcard


def format_email_data(to: str, subject: str = "", body: str = "") -> str:
    """
    Format email data into mailto URI scheme (RFC 6068).

    Args:
        to: Recipient email address
        subject: Email subject line
        body: Email body text

    Returns:
        str: Formatted mailto URI
    """
    from urllib.parse import quote

    uri = f"mailto:{to}"
    params = []

    if subject:
        params.append(f"subject={quote(subject)}")
    if body:
        params.append(f"body={quote(body)}")

    if params:
        uri += "?" + "&".join(params)

    return uri


def format_sms_data(phone: str, message: str = "") -> str:
    """
    Format SMS data into smsto URI scheme.

    Args:
        phone: Phone number
        message: Pre-filled message text

    Returns:
        str: Formatted smsto URI
    """
    if message:
        return f"smsto:{phone}:{message}"
    return f"smsto:{phone}"


def format_phone_data(phone: str) -> str:
    """
    Format phone number into tel URI scheme.

    Args:
        phone: Phone number

    Returns:
        str: Formatted tel URI
    """
    return f"tel:{phone}"


def format_geo_data(latitude: str, longitude: str) -> str:
    """
    Format geographic coordinates into geo URI scheme (RFC 5870).

    Args:
        latitude: Latitude coordinate
        longitude: Longitude coordinate

    Returns:
        str: Formatted geo URI
    """
    return f"geo:{latitude},{longitude}"


def format_event_data(
    title: str,
    start_date: str,
    start_time: str,
    end_date: str,
    end_time: str,
    location: str = "",
    description: str = "",
) -> str:
    """
    Format calendar event into vCalendar 1.0 format.

    Args:
        title: Event title
        start_date: Start date (YYYYMMDD)
        start_time: Start time (HHMMSS)
        end_date: End date (YYYYMMDD)
        end_time: End time (HHMMSS)
        location: Event location
        description: Event description

    Returns:
        str: Formatted vCalendar data
    """
    vcal = "BEGIN:VCALENDAR\nVERSION:1.0\nBEGIN:VEVENT\n"
    vcal += f"SUMMARY:{title}\n"
    vcal += f"DTSTART:{start_date}T{start_time}\n"
    vcal += f"DTEND:{end_date}T{end_time}\n"

    if location:
        vcal += f"LOCATION:{location}\n"
    if description:
        vcal += f"DESCRIPTION:{description}\n"

    vcal += "END:VEVENT\nEND:VCALENDAR"
    return vcal


# ============================================================================
# QR CODE GENERATION
# ============================================================================


def create_qr_code(
    data: str,
    error_correction: str = "M",
    box_size: int = DEFAULT_BOX_SIZE,
    border: int = DEFAULT_BORDER,
    fill_color: str = DEFAULT_COLORS["foreground"],
    back_color: str = DEFAULT_COLORS["background"],
) -> qrcode.QRCode:
    """
    Create QR code object with specified parameters.

    Args:
        data: Data to encode in QR code
        error_correction: Error correction level (L/M/Q/H)
        box_size: Size of each QR module in pixels
        border: Border size (quiet zone) in modules
        fill_color: Foreground color
        back_color: Background color

    Returns:
        qrcode.QRCode: Generated QR code object
    """
    qr = qrcode.QRCode(
        version=None,  # Auto-determine version based on data
        error_correction=ERROR_CORRECTION_LEVELS[error_correction]["level"],
        box_size=box_size,
        border=border,
    )

    qr.add_data(data)
    qr.make(fit=True)

    return qr


def add_logo_to_qr(qr_image: Image.Image, logo_path: str) -> Image.Image:
    """
    Overlay a logo image on the center of QR code.

    Automatically resizes logo to 30% of QR size to preserve scannability.
    Requires error correction level H (30%) for reliable scanning.

    Args:
        qr_image: Base QR code image
        logo_path: Path to logo image file

    Returns:
        Image.Image: QR code with logo overlay

    Raises:
        FileNotFoundError: If logo file doesn't exist
        IOError: If logo file cannot be opened
    """
    if not os.path.exists(logo_path):
        raise FileNotFoundError(f"Logo file not found: {logo_path}")

    try:
        logo = Image.open(logo_path)
    except Exception as e:
        raise IOError(f"Cannot open logo file: {e}")

    # Calculate logo size (max 30% of QR size)
    qr_width, qr_height = qr_image.size
    logo_max_size = min(qr_width, qr_height) * 0.3

    # Resize logo maintaining aspect ratio
    logo.thumbnail((logo_max_size, logo_max_size), Image.Resampling.LANCZOS)

    # Calculate center position
    logo_position = (
        (qr_width - logo.size[0]) // 2,
        (qr_height - logo.size[1]) // 2,
    )

    # Convert QR to RGBA if needed
    if qr_image.mode != "RGBA":
        qr_image = qr_image.convert("RGBA")

    # Convert logo to RGBA if needed
    if logo.mode != "RGBA":
        logo = logo.convert("RGBA")

    # Paste logo onto QR code
    qr_image.paste(logo, logo_position, logo)

    return qr_image


def save_qr_code(
    qr: qrcode.QRCode,
    filename: str,
    format: str,
    fill_color: str,
    back_color: str,
    logo_path: Optional[str] = None,
) -> Tuple[str, int, int]:
    """
    Save QR code to file in specified format.

    Args:
        qr: QR code object
        filename: Output filename (without extension)
        format: Output format (PNG/SVG/PDF)
        fill_color: Foreground color
        back_color: Background color
        logo_path: Optional path to logo image

    Returns:
        Tuple[str, int, int]: (file_path, file_size_bytes, qr_version)
    """
    output_path = ensure_output_dir()
    ext = format.lower()
    file_path = output_path / f"{filename}.{ext}"

    if format == "SVG":
        # SVG generation
        import qrcode.image.svg
        factory = qrcode.image.svg.SvgPathImage
        img = qr.make_image(image_factory=factory, fill_color=fill_color, back_color=back_color)
        with open(file_path, "wb") as f:
            img.save(f)
    else:
        # PNG/PDF generation
        img = qr.make_image(fill_color=fill_color, back_color=back_color)

        # Add logo if specified
        if logo_path:
            img = add_logo_to_qr(img, logo_path)

        if format == "PDF":
            # Convert to RGB for PDF
            if img.mode == "RGBA":
                # Create white background
                background = Image.new("RGB", img.size, (255, 255, 255))
                background.paste(img, mask=img.split()[3])  # Use alpha channel as mask
                img = background
            elif img.mode != "RGB":
                img = img.convert("RGB")

        img.save(file_path, format)

    file_size = os.path.getsize(file_path)
    qr_version = qr.version

    return str(file_path), file_size, qr_version


def generate_multiple_sizes(
    qr: qrcode.QRCode,
    filename: str,
    format: str,
    fill_color: str,
    back_color: str,
    sizes: List[int],
    logo_path: Optional[str] = None,
) -> List[Tuple[str, int, int]]:
    """
    Generate QR code at multiple sizes.

    Args:
        qr: QR code object
        filename: Base output filename
        format: Output format
        fill_color: Foreground color
        back_color: Background color
        sizes: List of sizes in pixels
        logo_path: Optional path to logo image

    Returns:
        List[Tuple[str, int, int]]: List of (file_path, file_size, qr_version) for each size
    """
    results = []

    for size in sizes:
        # Calculate box_size to achieve target size
        # QR version determines number of modules
        modules = qr.modules_count
        box_size = size // modules

        # Create new QR with specific box size
        sized_qr = qrcode.QRCode(
            version=qr.version,
            error_correction=qr.error_correction,
            box_size=max(1, box_size),
            border=qr.border,
        )
        sized_qr.add_data(qr.data_list[0])
        sized_qr.make(fit=False)

        sized_filename = f"{filename}_{size}px"
        result = save_qr_code(sized_qr, sized_filename, format, fill_color, back_color, logo_path)
        results.append(result)

    return results


# ============================================================================
# INTERACTIVE PROMPTS
# ============================================================================


def get_qr_type() -> str:
    """
    Prompt user to select QR code type.

    Returns:
        str: Selected QR type
    """
    return questionary.select(
        "Select QR Code Type:",
        choices=QR_TYPES,
    ).ask()


def get_text_url_data() -> str:
    """Get text or URL data from user."""
    return questionary.text(
        "Enter text or URL:",
        validate=lambda x: len(x) > 0 or "Cannot be empty",
    ).ask()


def get_wifi_data() -> Dict[str, Any]:
    """Get Wi-Fi credentials from user."""
    console.print("\n[bold cyan]Wi-Fi QR Code Configuration[/bold cyan]")

    ssid = questionary.text(
        "Network SSID (name):",
        validate=lambda x: len(x) > 0 or "SSID cannot be empty",
    ).ask()

    encryption = questionary.select(
        "Encryption type:",
        choices=WIFI_ENCRYPTION_TYPES,
    ).ask()

    password = ""
    if encryption != "nopass":
        password = questionary.password(
            "Network password:",
            validate=lambda x: len(x) > 0 or "Password required for encrypted networks",
        ).ask()

    hidden = questionary.confirm(
        "Hidden network?",
        default=False,
    ).ask()

    return {
        "ssid": ssid,
        "password": password,
        "encryption": encryption,
        "hidden": hidden,
    }


def get_vcard_data() -> Dict[str, str]:
    """Get vCard contact data from user."""
    console.print("\n[bold cyan]vCard Contact Information[/bold cyan]")

    return {
        "first_name": questionary.text("First name:", validate=lambda x: len(x) > 0 or "Required").ask(),
        "last_name": questionary.text("Last name:", validate=lambda x: len(x) > 0 or "Required").ask(),
        "phone": questionary.text("Phone number:").ask(),
        "email": questionary.text("Email address:").ask(),
        "organization": questionary.text("Organization (optional):").ask(),
        "title": questionary.text("Job title (optional):").ask(),
        "address": questionary.text("Address (optional):").ask(),
        "website": questionary.text("Website (optional):").ask(),
        "note": questionary.text("Note (optional):").ask(),
    }


def get_email_data() -> Dict[str, str]:
    """Get email data from user."""
    console.print("\n[bold cyan]Email QR Code[/bold cyan]")

    return {
        "to": questionary.text(
            "To (email address):",
            validate=lambda x: len(x) > 0 or "Email address required",
        ).ask(),
        "subject": questionary.text("Subject (optional):").ask(),
        "body": questionary.text("Body (optional):").ask(),
    }


def get_sms_data() -> Dict[str, str]:
    """Get SMS data from user."""
    console.print("\n[bold cyan]SMS QR Code[/bold cyan]")

    return {
        "phone": questionary.text(
            "Phone number:",
            validate=lambda x: len(x) > 0 or "Phone number required",
        ).ask(),
        "message": questionary.text("Message (optional):").ask(),
    }


def get_phone_data() -> str:
    """Get phone number from user."""
    return questionary.text(
        "Phone number:",
        validate=lambda x: len(x) > 0 or "Phone number required",
    ).ask()


def get_geo_data() -> Dict[str, str]:
    """Get geographic coordinates from user."""
    console.print("\n[bold cyan]Geo Location QR Code[/bold cyan]")

    return {
        "latitude": questionary.text(
            "Latitude:",
            validate=lambda x: len(x) > 0 or "Latitude required",
        ).ask(),
        "longitude": questionary.text(
            "Longitude:",
            validate=lambda x: len(x) > 0 or "Longitude required",
        ).ask(),
    }


def get_event_data() -> Dict[str, str]:
    """Get calendar event data from user."""
    console.print("\n[bold cyan]Calendar Event QR Code[/bold cyan]")
    console.print("[yellow]Date format: YYYYMMDD (e.g., 20260315)[/yellow]")
    console.print("[yellow]Time format: HHMMSS (e.g., 143000)[/yellow]")

    return {
        "title": questionary.text("Event title:", validate=lambda x: len(x) > 0 or "Required").ask(),
        "start_date": questionary.text("Start date (YYYYMMDD):").ask(),
        "start_time": questionary.text("Start time (HHMMSS):").ask(),
        "end_date": questionary.text("End date (YYYYMMDD):").ask(),
        "end_time": questionary.text("End time (HHMMSS):").ask(),
        "location": questionary.text("Location (optional):").ask(),
        "description": questionary.text("Description (optional):").ask(),
    }


def get_styling_options(has_logo: bool = False) -> Dict[str, Any]:
    """
    Get QR code styling options from user.

    Args:
        has_logo: Whether a logo will be added (forces error correction to H)

    Returns:
        Dict containing styling options
    """
    console.print("\n[bold cyan]QR Code Styling[/bold cyan]")

    fill_color = questionary.text(
        "Foreground color (hex #RRGGBB or name):",
        default="black",
        validate=lambda x: validate_hex_color(x) or "Invalid color format",
    ).ask()

    back_color = questionary.text(
        "Background color (hex #RRGGBB or name):",
        default="white",
        validate=lambda x: validate_hex_color(x) or "Invalid color format",
    ).ask()

    box_size = questionary.text(
        "Box size (pixel size of each module):",
        default=str(DEFAULT_BOX_SIZE),
        validate=lambda x: x.isdigit() and int(x) > 0 or "Must be positive integer",
    ).ask()

    border = questionary.text(
        "Border size (quiet zone in modules):",
        default=str(DEFAULT_BORDER),
        validate=lambda x: x.isdigit() and int(x) >= 0 or "Must be non-negative integer",
    ).ask()

    if has_logo:
        console.print("[yellow]Logo overlay detected - Error correction automatically set to H (30%)[/yellow]")
        error_correction = "H"
    else:
        console.print("\n[bold]Error Correction Levels:[/bold]")
        for level, info in ERROR_CORRECTION_LEVELS.items():
            console.print(f"  [cyan]{level}[/cyan]: {info['description']}")

        error_correction = questionary.select(
            "Select error correction level:",
            choices=list(ERROR_CORRECTION_LEVELS.keys()),
            default="M",
        ).ask()

    return {
        "fill_color": fill_color,
        "back_color": back_color,
        "box_size": int(box_size),
        "border": int(border),
        "error_correction": error_correction,
    }


def get_output_options() -> Dict[str, Any]:
    """Get output format and filename options from user."""
    console.print("\n[bold cyan]Output Options[/bold cyan]")

    format = questionary.select(
        "Output format:",
        choices=OUTPUT_FORMATS,
        default="PNG",
    ).ask()

    custom_filename = questionary.confirm(
        "Use custom filename?",
        default=False,
    ).ask()

    if custom_filename:
        filename = questionary.text(
            "Filename (without extension):",
            validate=lambda x: len(x) > 0 or "Filename cannot be empty",
        ).ask()
    else:
        filename = None

    multiple_sizes = questionary.confirm(
        "Generate multiple sizes?",
        default=False,
    ).ask()

    sizes = []
    if multiple_sizes:
        sizes_input = questionary.text(
            "Enter sizes in pixels (comma-separated, e.g., 200,500,1000):",
            default="200,500,1000",
        ).ask()
        sizes = [int(s.strip()) for s in sizes_input.split(",")]

    return {
        "format": format,
        "filename": filename,
        "multiple_sizes": multiple_sizes,
        "sizes": sizes,
    }


# ============================================================================
# BATCH GENERATION
# ============================================================================


def load_csv_file(csv_path: str) -> Tuple[List[str], List[Dict[str, str]]]:
    """
    Load CSV file and return headers and rows.

    Args:
        csv_path: Path to CSV file

    Returns:
        Tuple[List[str], List[Dict[str, str]]]: (headers, rows)

    Raises:
        FileNotFoundError: If CSV file doesn't exist
        csv.Error: If CSV file is malformed
    """
    if not os.path.exists(csv_path):
        raise FileNotFoundError(f"CSV file not found: {csv_path}")

    with open(csv_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        headers = reader.fieldnames
        rows = list(reader)

    return headers, rows


def batch_generate_qr_codes(
    csv_path: str,
    qr_type: str,
    column_mapping: Dict[str, str],
    styling: Dict[str, Any],
    output_format: str,
) -> List[Dict[str, Any]]:
    """
    Generate QR codes from CSV file data.

    Args:
        csv_path: Path to CSV file
        qr_type: Type of QR code to generate
        column_mapping: Mapping of QR fields to CSV columns
        styling: Styling options
        output_format: Output format (PNG/SVG/PDF)

    Returns:
        List[Dict[str, Any]]: Results for each generated QR code
    """
    headers, rows = load_csv_file(csv_path)
    results = []

    console.print(f"\n[bold green]Generating {len(rows)} QR codes...[/bold green]")

    for idx, row in track(enumerate(rows, 1), description="Processing", total=len(rows)):
        try:
            # Map CSV data to QR data based on type
            if qr_type == "Text/URL":
                data = row[column_mapping["text"]]
            elif qr_type == "Wi-Fi":
                data = format_wifi_data(
                    row[column_mapping["ssid"]],
                    row[column_mapping["password"]],
                    row[column_mapping["encryption"]],
                    row[column_mapping["hidden"]].lower() == "true",
                )
            elif qr_type == "vCard (Contact)":
                data = format_vcard_data(
                    row[column_mapping["first_name"]],
                    row[column_mapping["last_name"]],
                    row.get(column_mapping.get("phone", ""), ""),
                    row.get(column_mapping.get("email", ""), ""),
                    row.get(column_mapping.get("organization", ""), ""),
                    row.get(column_mapping.get("title", ""), ""),
                    row.get(column_mapping.get("address", ""), ""),
                    row.get(column_mapping.get("website", ""), ""),
                    row.get(column_mapping.get("note", ""), ""),
                )
            else:
                results.append({"row": idx, "status": "error", "message": f"Unsupported QR type: {qr_type}"})
                continue

            # Generate QR code
            qr = create_qr_code(
                data,
                styling["error_correction"],
                styling["box_size"],
                styling["border"],
                styling["fill_color"],
                styling["back_color"],
            )

            # Use row number or first column value for filename
            filename = f"qr_batch_{idx}_{get_timestamp()}"

            file_path, file_size, qr_version = save_qr_code(
                qr,
                filename,
                output_format,
                styling["fill_color"],
                styling["back_color"],
            )

            results.append({
                "row": idx,
                "status": "success",
                "file_path": file_path,
                "file_size": file_size,
                "qr_version": qr_version,
            })

        except Exception as e:
            results.append({"row": idx, "status": "error", "message": str(e)})

    return results


def get_batch_generation_config() -> Optional[Dict[str, Any]]:
    """
    Get batch generation configuration from user.

    Returns:
        Optional[Dict[str, Any]]: Configuration dict or None if cancelled
    """
    console.print("\n[bold cyan]Batch Generation from CSV[/bold cyan]")

    csv_path = questionary.path(
        "Path to CSV file:",
        validate=lambda x: os.path.exists(x) or "File not found",
    ).ask()

    try:
        headers, rows = load_csv_file(csv_path)
    except Exception as e:
        console.print(f"[bold red]Error loading CSV: {e}[/bold red]")
        return None

    console.print(f"\n[green]Found {len(rows)} rows with columns:[/green]")
    for header in headers:
        console.print(f"  - {header}")

    # Select QR type for batch
    qr_type = questionary.select(
        "\nSelect QR type for batch generation:",
        choices=["Text/URL", "Wi-Fi", "vCard (Contact)"],
    ).ask()

    # Map columns based on QR type
    column_mapping = {}

    if qr_type == "Text/URL":
        column_mapping["text"] = questionary.select(
            "Column containing text/URL:",
            choices=headers,
        ).ask()
    elif qr_type == "Wi-Fi":
        column_mapping["ssid"] = questionary.select("Column for SSID:", choices=headers).ask()
        column_mapping["password"] = questionary.select("Column for password:", choices=headers).ask()
        column_mapping["encryption"] = questionary.select("Column for encryption:", choices=headers).ask()
        column_mapping["hidden"] = questionary.select("Column for hidden (true/false):", choices=headers).ask()
    elif qr_type == "vCard (Contact)":
        column_mapping["first_name"] = questionary.select("Column for first name:", choices=headers).ask()
        column_mapping["last_name"] = questionary.select("Column for last name:", choices=headers).ask()
        column_mapping["phone"] = questionary.select("Column for phone (optional):", choices=[""] + headers).ask()
        column_mapping["email"] = questionary.select("Column for email (optional):", choices=[""] + headers).ask()

    return {
        "csv_path": csv_path,
        "qr_type": qr_type,
        "column_mapping": column_mapping,
        "row_count": len(rows),
    }


# ============================================================================
# MAIN APPLICATION
# ============================================================================


def display_welcome_banner():
    """Display welcome banner with feature list."""
    banner = """
[bold cyan]╔═══════════════════════════════════════════════════════════╗
║                                                           ║
║           QR CODE GENERATOR - Production Edition          ║
║                                                           ║
╚═══════════════════════════════════════════════════════════╝[/bold cyan]

[bold]Features:[/bold]
  • Text/URL QR Codes
  • Wi-Fi Connection QR Codes (WPA/WPA2/WEP)
  • vCard Contact Cards
  • Email, SMS, Phone Call QR Codes
  • Geo Location & Calendar Events
  • Batch Generation from CSV
  • Custom Colors & Logo Overlays
  • Multiple Output Formats (PNG/SVG/PDF)
  • Multiple Size Generation
"""
    console.print(Panel(banner, border_style="cyan"))


def display_data_preview(qr_type: str, data: str):
    """
    Display preview of QR code data.

    Args:
        qr_type: Type of QR code
        data: Encoded data
    """
    preview = f"[bold]QR Type:[/bold] {qr_type}\n\n"
    preview += f"[bold]Encoded Data:[/bold]\n{data[:500]}"
    if len(data) > 500:
        preview += f"\n... ({len(data) - 500} more characters)"

    console.print(Panel(preview, title="Data Preview", border_style="green"))


def display_generation_summary(
    file_path: str,
    file_size: int,
    qr_version: int,
    error_correction: str,
):
    """
    Display summary after QR code generation.

    Args:
        file_path: Path to generated file
        file_size: File size in bytes
        qr_version: QR code version
        error_correction: Error correction level
    """
    summary = f"""
[bold green]✓ QR Code Generated Successfully![/bold green]

[bold]File Path:[/bold] {file_path}
[bold]File Size:[/bold] {file_size:,} bytes ({file_size / 1024:.2f} KB)
[bold]QR Version:[/bold] {qr_version}
[bold]Error Correction:[/bold] {error_correction} - {ERROR_CORRECTION_LEVELS[error_correction]['description']}
[bold]Data Capacity:[/bold] {calculate_qr_capacity(error_correction)}
"""
    console.print(Panel(summary, title="Generation Summary", border_style="green"))


def display_batch_results(results: List[Dict[str, Any]]):
    """
    Display batch generation results in a table.

    Args:
        results: List of generation results
    """
    table = Table(title="Batch Generation Results", show_header=True, header_style="bold cyan")
    table.add_column("Row", style="dim", width=6)
    table.add_column("Status", width=10)
    table.add_column("Details", width=80)

    success_count = 0
    failure_count = 0

    for result in results:
        if result["status"] == "success":
            success_count += 1
            table.add_row(
                str(result["row"]),
                "[green]✓ Success[/green]",
                f"{result['file_path']} ({result['file_size']:,} bytes, v{result['qr_version']})",
            )
        else:
            failure_count += 1
            table.add_row(
                str(result["row"]),
                "[red]✗ Error[/red]",
                result["message"],
            )

    console.print(table)
    console.print(f"\n[bold]Summary:[/bold] {success_count} successful, {failure_count} failed")


def main():
    """Main application entry point."""
    display_welcome_banner()

    # Get QR type
    qr_type = get_qr_type()

    # Handle batch generation separately
    if qr_type == "Batch Generation (CSV)":
        batch_config = get_batch_generation_config()
        if not batch_config:
            console.print("[yellow]Batch generation cancelled.[/yellow]")
            return

        # Get styling and output options
        styling = get_styling_options()
        output_format = questionary.select(
            "Output format for batch:",
            choices=OUTPUT_FORMATS,
            default="PNG",
        ).ask()

        # Generate batch
        results = batch_generate_qr_codes(
            batch_config["csv_path"],
            batch_config["qr_type"],
            batch_config["column_mapping"],
            styling,
            output_format,
        )

        display_batch_results(results)
        return

    # Get data based on QR type
    if qr_type == "Text/URL":
        data = get_text_url_data()
    elif qr_type == "Wi-Fi":
        wifi_data = get_wifi_data()
        data = format_wifi_data(**wifi_data)
    elif qr_type == "vCard (Contact)":
        vcard_data = get_vcard_data()
        data = format_vcard_data(**vcard_data)
    elif qr_type == "Email":
        email_data = get_email_data()
        data = format_email_data(**email_data)
    elif qr_type == "SMS":
        sms_data = get_sms_data()
        data = format_sms_data(**sms_data)
    elif qr_type == "Phone Call":
        phone = get_phone_data()
        data = format_phone_data(phone)
    elif qr_type == "Geo Location":
        geo_data = get_geo_data()
        data = format_geo_data(**geo_data)
    elif qr_type == "Calendar Event":
        event_data = get_event_data()
        data = format_event_data(**event_data)
    else:
        console.print(f"[bold red]Unknown QR type: {qr_type}[/bold red]")
        return

    # Display data preview
    display_data_preview(qr_type, data)

    # Ask about logo
    add_logo = questionary.confirm(
        "\nAdd logo overlay to center of QR code?",
        default=False,
    ).ask()

    logo_path = None
    if add_logo:
        logo_path = questionary.path(
            "Path to logo image (PNG/JPG):",
            validate=lambda x: os.path.exists(x) or "File not found",
        ).ask()

    # Get styling options
    styling = get_styling_options(has_logo=add_logo)

    # Get output options
    output_options = get_output_options()

    # Generate filename if not custom
    if output_options["filename"] is None:
        qr_type_slug = qr_type.lower().replace("/", "_").replace(" ", "_").replace("(", "").replace(")", "")
        output_options["filename"] = f"qr_{qr_type_slug}_{get_timestamp()}"

    # Generate QR code
    try:
        qr = create_qr_code(
            data,
            styling["error_correction"],
            styling["box_size"],
            styling["border"],
            styling["fill_color"],
            styling["back_color"],
        )

        if output_options["multiple_sizes"]:
            # Generate multiple sizes
            results = generate_multiple_sizes(
                qr,
                output_options["filename"],
                output_options["format"],
                styling["fill_color"],
                styling["back_color"],
                output_options["sizes"],
                logo_path,
            )

            console.print("\n[bold green]✓ Multiple QR Codes Generated![/bold green]")
            for file_path, file_size, qr_version in results:
                console.print(f"  • {file_path} ({file_size:,} bytes)")
        else:
            # Generate single QR
            file_path, file_size, qr_version = save_qr_code(
                qr,
                output_options["filename"],
                output_options["format"],
                styling["fill_color"],
                styling["back_color"],
                logo_path,
            )

            display_generation_summary(
                file_path,
                file_size,
                qr_version,
                styling["error_correction"],
            )

    except Exception as e:
        console.print(f"\n[bold red]Error generating QR code:[/bold red] {e}")


if __name__ == "__main__":
    main()
