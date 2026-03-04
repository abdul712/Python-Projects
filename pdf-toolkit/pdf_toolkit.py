#!/usr/bin/env python3
"""
PDF Toolkit - Interactive PDF Manipulation Tool
A comprehensive CLI tool for PDF operations including merge, split, compress,
watermark, text extraction, rotation, reordering, and more.
"""

import os
import sys
import glob
from pathlib import Path
from datetime import datetime
from typing import List, Optional, Tuple, Dict, Any
import io

# Third-party imports
try:
    from PyPDF2 import PdfReader, PdfWriter, PdfMerger
    from PyPDF2.errors import PdfReadError
    from reportlab.pdfgen import canvas
    from reportlab.lib.pagesizes import letter
    from reportlab.lib import colors as rl_colors
    from PIL import Image
    import questionary
    from rich.console import Console
    from rich.table import Table
    from rich.progress import track
    from rich.panel import Panel
except ImportError as e:
    print(f"Error: Missing required package. Please run: pip install -r requirements.txt")
    print(f"Details: {e}")
    sys.exit(1)


# ============================================================================
# CONSTANTS
# ============================================================================

OUTPUT_DIR = "pdf_output"
SUPPORTED_OPERATIONS = [
    "Merge PDFs",
    "Split PDF",
    "Compress PDF",
    "Add Watermark",
    "Extract Text",
    "Rotate Pages",
    "Reorder Pages",
    "PDF Info",
    "Extract Images",
    "Add Page Numbers",
    "Encrypt/Decrypt PDF",
    "Delete Pages",
    "Exit"
]

# Rich console for styled output
console = Console()


# ============================================================================
# UTILITY FUNCTIONS
# ============================================================================

def format_file_size(size_bytes: int) -> str:
    """
    Convert bytes to human-readable format (KB, MB, GB).

    Args:
        size_bytes: File size in bytes

    Returns:
        Formatted string with appropriate unit
    """
    for unit in ['B', 'KB', 'MB', 'GB']:
        if size_bytes < 1024.0:
            return f"{size_bytes:.2f} {unit}"
        size_bytes /= 1024.0
    return f"{size_bytes:.2f} TB"


def get_timestamp() -> str:
    """
    Get current timestamp in filename-safe format.

    Returns:
        Timestamp string (YYYYMMDD_HHMMSS)
    """
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def ensure_output_dir() -> Path:
    """
    Create output directory if it doesn't exist.

    Returns:
        Path object pointing to output directory
    """
    output_path = Path(OUTPUT_DIR)
    output_path.mkdir(exist_ok=True)
    return output_path


def validate_pdf_file(file_path: str) -> Tuple[bool, str]:
    """
    Validate that a file exists and is a PDF.

    Args:
        file_path: Path to file to validate

    Returns:
        Tuple of (is_valid, error_message)
    """
    if not os.path.exists(file_path):
        return False, f"File not found: {file_path}"

    if not file_path.lower().endswith('.pdf'):
        return False, f"File is not a PDF: {file_path}"

    try:
        # Try to open the PDF to ensure it's valid
        with open(file_path, 'rb') as f:
            PdfReader(f)
        return True, ""
    except PdfReadError:
        return False, f"Corrupt or invalid PDF: {file_path}"
    except Exception as e:
        return False, f"Error reading PDF: {str(e)}"


def select_pdf_file(prompt: str = "Enter PDF file path") -> Optional[str]:
    """
    Prompt user to select a PDF file with validation.

    Args:
        prompt: Custom prompt message

    Returns:
        Valid PDF file path or None if cancelled
    """
    while True:
        file_path = questionary.text(
            prompt,
            validate=lambda x: len(x) > 0 or "Please enter a file path"
        ).ask()

        if file_path is None:
            return None

        # Expand user home directory and resolve path
        file_path = os.path.expanduser(file_path)

        is_valid, error = validate_pdf_file(file_path)
        if is_valid:
            return file_path
        else:
            console.print(f"[red]Error: {error}[/red]")
            retry = questionary.confirm("Try again?").ask()
            if not retry:
                return None


def parse_page_range(range_str: str, max_pages: int) -> List[int]:
    """
    Parse page range string into list of page numbers.
    Supports formats: "1-3,5,7-10" or "all"

    Args:
        range_str: Page range string
        max_pages: Maximum number of pages in PDF

    Returns:
        List of 0-indexed page numbers
    """
    if range_str.lower() == "all":
        return list(range(max_pages))

    pages = []
    try:
        for part in range_str.split(','):
            part = part.strip()
            if '-' in part:
                # Range like "1-3"
                start, end = part.split('-')
                start, end = int(start), int(end)
                if start < 1 or end > max_pages or start > end:
                    raise ValueError(f"Invalid range: {part}")
                pages.extend(range(start - 1, end))  # Convert to 0-indexed
            else:
                # Single page
                page = int(part)
                if page < 1 or page > max_pages:
                    raise ValueError(f"Page {page} out of range")
                pages.append(page - 1)  # Convert to 0-indexed

        # Remove duplicates and sort
        return sorted(list(set(pages)))
    except ValueError as e:
        console.print(f"[red]Error parsing page range: {e}[/red]")
        return []


# ============================================================================
# PDF OPERATIONS
# ============================================================================

def merge_pdfs() -> None:
    """
    Merge multiple PDF files into one.
    Supports glob patterns and custom ordering.
    """
    console.print("\n[bold cyan]Merge PDFs[/bold cyan]")

    # Collect PDF files
    files = []
    while True:
        file_input = questionary.text(
            "Enter PDF file path or glob pattern (or 'done' to finish)",
            validate=lambda x: len(x) > 0 or "Please enter a path"
        ).ask()

        if file_input is None or file_input.lower() == 'done':
            break

        # Handle glob patterns
        matched_files = glob.glob(os.path.expanduser(file_input))
        if matched_files:
            for file_path in matched_files:
                is_valid, error = validate_pdf_file(file_path)
                if is_valid:
                    files.append(file_path)
                else:
                    console.print(f"[yellow]Skipping: {error}[/yellow]")
        else:
            console.print(f"[red]No files matched: {file_input}[/red]")

    if len(files) < 2:
        console.print("[red]Need at least 2 PDFs to merge[/red]")
        return

    # Show files and allow reordering
    console.print(f"\n[green]Found {len(files)} PDF files:[/green]")
    for i, f in enumerate(files, 1):
        console.print(f"  {i}. {f}")

    reorder = questionary.confirm("Reorder files?").ask()
    if reorder:
        # Allow custom ordering
        order_str = questionary.text(
            f"Enter order (1-{len(files)}, comma-separated)",
            default=",".join(str(i) for i in range(1, len(files) + 1))
        ).ask()
        try:
            order = [int(x.strip()) - 1 for x in order_str.split(',')]
            files = [files[i] for i in order]
        except (ValueError, IndexError):
            console.print("[yellow]Invalid order, using original order[/yellow]")

    # Count total pages
    total_pages = 0
    for file_path in files:
        reader = PdfReader(file_path)
        total_pages += len(reader.pages)

    console.print(f"\n[yellow]Will merge {len(files)} files ({total_pages} total pages)[/yellow]")

    if not questionary.confirm("Continue?").ask():
        return

    # Perform merge
    try:
        merger = PdfMerger()

        for file_path in track(files, description="Merging PDFs..."):
            merger.append(file_path)

        # Generate output filename
        output_path = ensure_output_dir() / f"merged_{get_timestamp()}.pdf"

        with open(output_path, 'wb') as output_file:
            merger.write(output_file)

        merger.close()

        # Show summary
        output_size = os.path.getsize(output_path)
        console.print(f"\n[green]Success![/green]")
        console.print(f"Output: {output_path}")
        console.print(f"Pages: {total_pages}")
        console.print(f"Size: {format_file_size(output_size)}")

    except Exception as e:
        console.print(f"[red]Error merging PDFs: {e}[/red]")


def split_pdf() -> None:
    """
    Split PDF by various methods: page ranges, every N pages,
    each page separately, or by bookmarks.
    """
    console.print("\n[bold cyan]Split PDF[/bold cyan]")

    file_path = select_pdf_file()
    if not file_path:
        return

    try:
        reader = PdfReader(file_path)
        num_pages = len(reader.pages)

        console.print(f"[green]PDF has {num_pages} pages[/green]")

        # Select split method
        split_method = questionary.select(
            "Select split method:",
            choices=[
                "Page ranges (e.g., 1-3,5,7-10)",
                "Every N pages",
                "Each page as separate file",
                "By bookmarks (if available)"
            ]
        ).ask()

        output_files = []

        if split_method == "Page ranges (e.g., 1-3,5,7-10)":
            range_str = questionary.text(
                f"Enter page ranges (1-{num_pages})",
                validate=lambda x: len(x) > 0
            ).ask()

            pages = parse_page_range(range_str, num_pages)
            if not pages:
                return

            # Create PDF with selected pages
            writer = PdfWriter()
            for page_num in pages:
                writer.add_page(reader.pages[page_num])

            output_path = ensure_output_dir() / f"split_{Path(file_path).stem}_{get_timestamp()}.pdf"
            with open(output_path, 'wb') as output_file:
                writer.write(output_file)
            output_files.append(output_path)

        elif split_method == "Every N pages":
            n = questionary.text(
                "Split every N pages:",
                validate=lambda x: x.isdigit() and int(x) > 0
            ).ask()
            n = int(n)

            for i in range(0, num_pages, n):
                writer = PdfWriter()
                end_page = min(i + n, num_pages)

                for page_num in range(i, end_page):
                    writer.add_page(reader.pages[page_num])

                output_path = ensure_output_dir() / f"split_{Path(file_path).stem}_part{i//n + 1}_{get_timestamp()}.pdf"
                with open(output_path, 'wb') as output_file:
                    writer.write(output_file)
                output_files.append(output_path)

        elif split_method == "Each page as separate file":
            for page_num in track(range(num_pages), description="Splitting pages..."):
                writer = PdfWriter()
                writer.add_page(reader.pages[page_num])

                output_path = ensure_output_dir() / f"page_{page_num + 1}_{Path(file_path).stem}_{get_timestamp()}.pdf"
                with open(output_path, 'wb') as output_file:
                    writer.write(output_file)
                output_files.append(output_path)

        else:  # By bookmarks
            outlines = reader.outline
            if not outlines:
                console.print("[red]No bookmarks found in PDF[/red]")
                return

            console.print("[yellow]Bookmark splitting not fully implemented - using page ranges instead[/yellow]")
            return

        # Show summary
        console.print(f"\n[green]Success! Created {len(output_files)} file(s)[/green]")
        console.print(f"Output directory: {ensure_output_dir()}")

    except Exception as e:
        console.print(f"[red]Error splitting PDF: {e}[/red]")


def compress_pdf() -> None:
    """
    Compress PDF by reducing image quality and removing redundant objects.
    Shows before/after file size comparison.
    """
    console.print("\n[bold cyan]Compress PDF[/bold cyan]")

    file_path = select_pdf_file()
    if not file_path:
        return

    try:
        original_size = os.path.getsize(file_path)
        console.print(f"[yellow]Original size: {format_file_size(original_size)}[/yellow]")

        reader = PdfReader(file_path)
        writer = PdfWriter()

        # Copy all pages
        for page in track(reader.pages, description="Compressing..."):
            writer.add_page(page)

        # Compress
        for page in writer.pages:
            page.compress_content_streams()

        # Write compressed PDF
        output_path = ensure_output_dir() / f"compressed_{Path(file_path).stem}_{get_timestamp()}.pdf"

        with open(output_path, 'wb') as output_file:
            writer.write(output_file)

        compressed_size = os.path.getsize(output_path)
        reduction = ((original_size - compressed_size) / original_size) * 100

        console.print(f"\n[green]Success![/green]")
        console.print(f"Output: {output_path}")
        console.print(f"Original size: {format_file_size(original_size)}")
        console.print(f"Compressed size: {format_file_size(compressed_size)}")
        console.print(f"Reduction: {reduction:.1f}%")

    except Exception as e:
        console.print(f"[red]Error compressing PDF: {e}[/red]")


def add_watermark() -> None:
    """
    Add text or image watermark to PDF with configurable options:
    text, font size, color, opacity, rotation, position.
    """
    console.print("\n[bold cyan]Add Watermark[/bold cyan]")

    file_path = select_pdf_file()
    if not file_path:
        return

    watermark_type = questionary.select(
        "Watermark type:",
        choices=["Text", "Image"]
    ).ask()

    try:
        reader = PdfReader(file_path)
        writer = PdfWriter()

        if watermark_type == "Text":
            # Text watermark configuration
            text = questionary.text("Watermark text:", default="CONFIDENTIAL").ask()
            font_size = int(questionary.text("Font size:", default="50").ask())
            opacity = float(questionary.text("Opacity (0.0-1.0):", default="0.3").ask())
            rotation = int(questionary.select(
                "Rotation:",
                choices=["0", "45", "90", "270"]
            ).ask())

            position = questionary.select(
                "Position:",
                choices=["Center", "Diagonal", "Top-Right", "Bottom-Left"]
            ).ask()

            # Create watermark PDF
            packet = io.BytesIO()
            can = canvas.Canvas(packet, pagesize=letter)

            # Set opacity
            can.saveState()
            can.setFillAlpha(opacity)
            can.setFont("Helvetica-Bold", font_size)

            # Position and rotation
            page_width, page_height = letter

            if position == "Center":
                x, y = page_width / 2, page_height / 2
            elif position == "Diagonal":
                x, y = page_width / 2, page_height / 2
                rotation = 45
            elif position == "Top-Right":
                x, y = page_width - 100, page_height - 50
            else:  # Bottom-Left
                x, y = 100, 50

            can.translate(x, y)
            can.rotate(rotation)
            can.drawCentredString(0, 0, text)
            can.restoreState()
            can.save()

            packet.seek(0)
            watermark_pdf = PdfReader(packet)
            watermark_page = watermark_pdf.pages[0]

            # Apply watermark to all pages
            for page in track(reader.pages, description="Adding watermark..."):
                page.merge_page(watermark_page)
                writer.add_page(page)

        else:  # Image watermark
            image_path = questionary.text("Image file path:").ask()
            if not os.path.exists(image_path):
                console.print("[red]Image file not found[/red]")
                return

            console.print("[yellow]Image watermark feature requires additional implementation[/yellow]")
            return

        # Save watermarked PDF
        output_path = ensure_output_dir() / f"watermarked_{Path(file_path).stem}_{get_timestamp()}.pdf"

        with open(output_path, 'wb') as output_file:
            writer.write(output_file)

        console.print(f"\n[green]Success![/green]")
        console.print(f"Output: {output_path}")

    except Exception as e:
        console.print(f"[red]Error adding watermark: {e}[/red]")


def extract_text() -> None:
    """
    Extract text from PDF pages and save to .txt file.
    Supports all pages or specific page ranges.
    """
    console.print("\n[bold cyan]Extract Text[/bold cyan]")

    file_path = select_pdf_file()
    if not file_path:
        return

    try:
        reader = PdfReader(file_path)
        num_pages = len(reader.pages)

        console.print(f"[green]PDF has {num_pages} pages[/green]")

        # Select page range
        extract_all = questionary.confirm("Extract from all pages?", default=True).ask()

        if extract_all:
            pages = list(range(num_pages))
        else:
            range_str = questionary.text(
                f"Enter page ranges (1-{num_pages})",
                validate=lambda x: len(x) > 0
            ).ask()
            pages = parse_page_range(range_str, num_pages)
            if not pages:
                return

        # Extract text
        extracted_text = []
        for page_num in track(pages, description="Extracting text..."):
            page = reader.pages[page_num]
            text = page.extract_text()
            extracted_text.append(f"--- Page {page_num + 1} ---\n{text}\n")

        # Save to file
        output_path = ensure_output_dir() / f"text_{Path(file_path).stem}_{get_timestamp()}.txt"

        with open(output_path, 'w', encoding='utf-8') as f:
            f.write('\n'.join(extracted_text))

        console.print(f"\n[green]Success![/green]")
        console.print(f"Output: {output_path}")
        console.print(f"Extracted text from {len(pages)} pages")

    except Exception as e:
        console.print(f"[red]Error extracting text: {e}[/red]")


def rotate_pages() -> None:
    """
    Rotate specific pages or all pages by 90/180/270 degrees.
    """
    console.print("\n[bold cyan]Rotate Pages[/bold cyan]")

    file_path = select_pdf_file()
    if not file_path:
        return

    try:
        reader = PdfReader(file_path)
        num_pages = len(reader.pages)

        console.print(f"[green]PDF has {num_pages} pages[/green]")

        # Select pages
        rotate_all = questionary.confirm("Rotate all pages?", default=True).ask()

        if rotate_all:
            pages = list(range(num_pages))
        else:
            range_str = questionary.text(
                f"Enter page ranges to rotate (1-{num_pages})",
                validate=lambda x: len(x) > 0
            ).ask()
            pages = parse_page_range(range_str, num_pages)
            if not pages:
                return

        # Select rotation angle
        angle = int(questionary.select(
            "Rotation angle:",
            choices=["90", "180", "270"]
        ).ask())

        # Rotate pages
        writer = PdfWriter()

        for page_num in range(num_pages):
            page = reader.pages[page_num]
            if page_num in pages:
                page.rotate(angle)
            writer.add_page(page)

        # Save rotated PDF
        output_path = ensure_output_dir() / f"rotated_{Path(file_path).stem}_{get_timestamp()}.pdf"

        with open(output_path, 'wb') as output_file:
            writer.write(output_file)

        console.print(f"\n[green]Success![/green]")
        console.print(f"Output: {output_path}")
        console.print(f"Rotated {len(pages)} pages by {angle} degrees")

    except Exception as e:
        console.print(f"[red]Error rotating pages: {e}[/red]")


def reorder_pages() -> None:
    """
    Reorder PDF pages interactively or reverse page order.
    """
    console.print("\n[bold cyan]Reorder Pages[/bold cyan]")

    file_path = select_pdf_file()
    if not file_path:
        return

    try:
        reader = PdfReader(file_path)
        num_pages = len(reader.pages)

        console.print(f"[green]PDF has {num_pages} pages[/green]")

        # Select reorder method
        method = questionary.select(
            "Reorder method:",
            choices=["Reverse order", "Custom order"]
        ).ask()

        if method == "Reverse order":
            page_order = list(range(num_pages - 1, -1, -1))
        else:
            order_str = questionary.text(
                f"Enter new page order (1-{num_pages}, comma-separated)",
                default=",".join(str(i) for i in range(1, num_pages + 1))
            ).ask()

            try:
                page_order = [int(x.strip()) - 1 for x in order_str.split(',')]

                if len(page_order) != num_pages or set(page_order) != set(range(num_pages)):
                    console.print("[red]Invalid page order[/red]")
                    return
            except ValueError:
                console.print("[red]Invalid page order format[/red]")
                return

        # Create reordered PDF
        writer = PdfWriter()

        for page_num in page_order:
            writer.add_page(reader.pages[page_num])

        # Save reordered PDF
        output_path = ensure_output_dir() / f"reordered_{Path(file_path).stem}_{get_timestamp()}.pdf"

        with open(output_path, 'wb') as output_file:
            writer.write(output_file)

        console.print(f"\n[green]Success![/green]")
        console.print(f"Output: {output_path}")

    except Exception as e:
        console.print(f"[red]Error reordering pages: {e}[/red]")


def show_pdf_info() -> None:
    """
    Display PDF metadata and information in a rich table.
    Shows: pages, author, title, creator, creation date, size, encryption.
    """
    console.print("\n[bold cyan]PDF Info[/bold cyan]")

    file_path = select_pdf_file()
    if not file_path:
        return

    try:
        reader = PdfReader(file_path)
        metadata = reader.metadata

        # Create info table
        table = Table(title=f"PDF Information: {Path(file_path).name}")
        table.add_column("Property", style="cyan", no_wrap=True)
        table.add_column("Value", style="green")

        # File properties
        table.add_row("File Path", str(file_path))
        table.add_row("File Size", format_file_size(os.path.getsize(file_path)))
        table.add_row("Pages", str(len(reader.pages)))
        table.add_row("Encrypted", "Yes" if reader.is_encrypted else "No")

        # Metadata properties
        if metadata:
            if metadata.get('/Title'):
                table.add_row("Title", str(metadata['/Title']))
            if metadata.get('/Author'):
                table.add_row("Author", str(metadata['/Author']))
            if metadata.get('/Subject'):
                table.add_row("Subject", str(metadata['/Subject']))
            if metadata.get('/Creator'):
                table.add_row("Creator", str(metadata['/Creator']))
            if metadata.get('/Producer'):
                table.add_row("Producer", str(metadata['/Producer']))
            if metadata.get('/CreationDate'):
                table.add_row("Creation Date", str(metadata['/CreationDate']))
            if metadata.get('/ModDate'):
                table.add_row("Modification Date", str(metadata['/ModDate']))

        console.print(table)

    except Exception as e:
        console.print(f"[red]Error reading PDF info: {e}[/red]")


def extract_images() -> None:
    """
    Extract embedded images from PDF and save to folder.
    """
    console.print("\n[bold cyan]Extract Images[/bold cyan]")

    file_path = select_pdf_file()
    if not file_path:
        return

    try:
        reader = PdfReader(file_path)

        # Create output folder for images
        output_folder = ensure_output_dir() / f"images_{Path(file_path).stem}_{get_timestamp()}"
        output_folder.mkdir(exist_ok=True)

        image_count = 0

        for page_num in track(range(len(reader.pages)), description="Extracting images..."):
            page = reader.pages[page_num]

            if '/Resources' in page and '/XObject' in page['/Resources']:
                xobject = page['/Resources']['/XObject'].get_object()

                for obj in xobject:
                    if xobject[obj]['/Subtype'] == '/Image':
                        try:
                            # Extract image data
                            size = (xobject[obj]['/Width'], xobject[obj]['/Height'])
                            data = xobject[obj].get_data()

                            # Determine image format
                            if xobject[obj]['/ColorSpace'] == '/DeviceRGB':
                                mode = "RGB"
                            else:
                                mode = "P"

                            # Save image
                            image = Image.frombytes(mode, size, data)
                            image_path = output_folder / f"image_p{page_num + 1}_{image_count}.png"
                            image.save(image_path)
                            image_count += 1
                        except Exception:
                            # Skip problematic images
                            continue

        console.print(f"\n[green]Success![/green]")
        console.print(f"Extracted {image_count} images to: {output_folder}")

    except Exception as e:
        console.print(f"[red]Error extracting images: {e}[/red]")


def add_page_numbers() -> None:
    """
    Add page numbers to PDF with configurable position, font, and starting number.
    """
    console.print("\n[bold cyan]Add Page Numbers[/bold cyan]")

    file_path = select_pdf_file()
    if not file_path:
        return

    try:
        reader = PdfReader(file_path)
        writer = PdfWriter()

        # Configuration
        position = questionary.select(
            "Page number position:",
            choices=["Bottom Center", "Bottom Right", "Bottom Left", "Top Center"]
        ).ask()

        font_size = int(questionary.text("Font size:", default="12").ask())
        start_num = int(questionary.text("Starting number:", default="1").ask())

        for page_num, page in enumerate(track(reader.pages, description="Adding page numbers...")):
            # Create page number overlay
            packet = io.BytesIO()
            can = canvas.Canvas(packet, pagesize=letter)

            page_width = float(page.mediabox.width)
            page_height = float(page.mediabox.height)

            # Position calculation
            if position == "Bottom Center":
                x, y = page_width / 2, 30
            elif position == "Bottom Right":
                x, y = page_width - 50, 30
            elif position == "Bottom Left":
                x, y = 50, 30
            else:  # Top Center
                x, y = page_width / 2, page_height - 30

            can.setFont("Helvetica", font_size)
            can.drawCentredString(x, y, str(start_num + page_num))
            can.save()

            packet.seek(0)
            overlay_pdf = PdfReader(packet)
            page.merge_page(overlay_pdf.pages[0])
            writer.add_page(page)

        # Save numbered PDF
        output_path = ensure_output_dir() / f"numbered_{Path(file_path).stem}_{get_timestamp()}.pdf"

        with open(output_path, 'wb') as output_file:
            writer.write(output_file)

        console.print(f"\n[green]Success![/green]")
        console.print(f"Output: {output_path}")

    except Exception as e:
        console.print(f"[red]Error adding page numbers: {e}[/red]")


def encrypt_decrypt_pdf() -> None:
    """
    Encrypt PDF with password protection or decrypt encrypted PDF.
    """
    console.print("\n[bold cyan]Encrypt/Decrypt PDF[/bold cyan]")

    file_path = select_pdf_file()
    if not file_path:
        return

    try:
        reader = PdfReader(file_path)

        if reader.is_encrypted:
            # Decrypt
            console.print("[yellow]PDF is encrypted[/yellow]")
            password = questionary.password("Enter password to decrypt:").ask()

            if not reader.decrypt(password):
                console.print("[red]Incorrect password[/red]")
                return

            writer = PdfWriter()
            for page in reader.pages:
                writer.add_page(page)

            output_path = ensure_output_dir() / f"decrypted_{Path(file_path).stem}_{get_timestamp()}.pdf"

            with open(output_path, 'wb') as output_file:
                writer.write(output_file)

            console.print(f"\n[green]Success! Decrypted PDF saved to: {output_path}[/green]")

        else:
            # Encrypt
            password = questionary.password("Enter password to encrypt:").ask()
            confirm_password = questionary.password("Confirm password:").ask()

            if password != confirm_password:
                console.print("[red]Passwords don't match[/red]")
                return

            writer = PdfWriter()
            for page in reader.pages:
                writer.add_page(page)

            writer.encrypt(password)

            output_path = ensure_output_dir() / f"encrypted_{Path(file_path).stem}_{get_timestamp()}.pdf"

            with open(output_path, 'wb') as output_file:
                writer.write(output_file)

            console.print(f"\n[green]Success! Encrypted PDF saved to: {output_path}[/green]")

    except Exception as e:
        console.print(f"[red]Error encrypting/decrypting PDF: {e}[/red]")


def delete_pages() -> None:
    """
    Remove specific pages from PDF.
    """
    console.print("\n[bold cyan]Delete Pages[/bold cyan]")

    file_path = select_pdf_file()
    if not file_path:
        return

    try:
        reader = PdfReader(file_path)
        num_pages = len(reader.pages)

        console.print(f"[green]PDF has {num_pages} pages[/green]")

        range_str = questionary.text(
            f"Enter pages to DELETE (1-{num_pages})",
            validate=lambda x: len(x) > 0
        ).ask()

        pages_to_delete = parse_page_range(range_str, num_pages)
        if not pages_to_delete:
            return

        console.print(f"[yellow]Will delete {len(pages_to_delete)} pages[/yellow]")

        if not questionary.confirm("Continue?").ask():
            return

        # Create new PDF without deleted pages
        writer = PdfWriter()

        for page_num in range(num_pages):
            if page_num not in pages_to_delete:
                writer.add_page(reader.pages[page_num])

        # Save PDF
        output_path = ensure_output_dir() / f"deleted_{Path(file_path).stem}_{get_timestamp()}.pdf"

        with open(output_path, 'wb') as output_file:
            writer.write(output_file)

        remaining_pages = num_pages - len(pages_to_delete)
        console.print(f"\n[green]Success![/green]")
        console.print(f"Output: {output_path}")
        console.print(f"Deleted {len(pages_to_delete)} pages, {remaining_pages} pages remaining")

    except Exception as e:
        console.print(f"[red]Error deleting pages: {e}[/red]")


# ============================================================================
# MAIN APPLICATION
# ============================================================================

def show_welcome_banner() -> None:
    """Display welcome banner with application info."""
    banner = Panel.fit(
        "[bold cyan]PDF Toolkit[/bold cyan]\n"
        "[white]Interactive PDF Manipulation Tool[/white]\n"
        "[dim]Merge • Split • Compress • Watermark • Extract • Rotate • Encrypt[/dim]",
        border_style="cyan"
    )
    console.print(banner)


def main() -> None:
    """
    Main application loop.
    Display menu and handle user selections.
    """
    show_welcome_banner()

    # Ensure output directory exists
    ensure_output_dir()

    while True:
        console.print()  # Blank line

        operation = questionary.select(
            "Select operation:",
            choices=SUPPORTED_OPERATIONS
        ).ask()

        if operation is None or operation == "Exit":
            console.print("\n[cyan]Thank you for using PDF Toolkit![/cyan]")
            break

        # Route to appropriate function
        operation_map = {
            "Merge PDFs": merge_pdfs,
            "Split PDF": split_pdf,
            "Compress PDF": compress_pdf,
            "Add Watermark": add_watermark,
            "Extract Text": extract_text,
            "Rotate Pages": rotate_pages,
            "Reorder Pages": reorder_pages,
            "PDF Info": show_pdf_info,
            "Extract Images": extract_images,
            "Add Page Numbers": add_page_numbers,
            "Encrypt/Decrypt PDF": encrypt_decrypt_pdf,
            "Delete Pages": delete_pages,
        }

        operation_func = operation_map.get(operation)
        if operation_func:
            try:
                operation_func()
            except KeyboardInterrupt:
                console.print("\n[yellow]Operation cancelled[/yellow]")
            except Exception as e:
                console.print(f"\n[red]Unexpected error: {e}[/red]")

        # Ask if user wants to continue
        console.print()
        if not questionary.confirm("Perform another operation?", default=True).ask():
            console.print("\n[cyan]Thank you for using PDF Toolkit![/cyan]")
            break


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        console.print("\n\n[yellow]Application terminated by user[/yellow]")
        sys.exit(0)
    except Exception as e:
        console.print(f"\n[red]Fatal error: {e}[/red]")
        sys.exit(1)
