#!/usr/bin/env python3
"""
Professional Image Batch Processor
A comprehensive CLI tool for batch image processing with 12+ operations.

Features:
- Batch resize (exact, percentage, max dimensions, fit within box)
- Format conversion (PNG, JPG, WebP, BMP, TIFF, GIF, ICO)
- Quality-based compression
- Text and image watermarks
- Filters (grayscale, sepia, blur, sharpen, brightness, contrast, etc.)
- Crop operations (pixels, percentage, aspect ratio)
- Rotate and flip
- EXIF data viewing and manipulation
- Thumbnail generation
- Color adjustments
- Border/frame addition
"""

import os
import glob
import shutil
from pathlib import Path
from typing import List, Tuple, Dict, Optional, Any
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor

from PIL import Image, ImageFilter, ImageEnhance, ImageDraw, ImageFont, ImageOps, ExifTags
import questionary
from rich.console import Console
from rich.table import Table
from rich.progress import Progress, BarColumn, TextColumn, TimeRemainingColumn, TimeElapsedColumn
from rich.panel import Panel
from rich import box

# ============================================================================
# CONSTANTS
# ============================================================================

SUPPORTED_FORMATS = {
    "PNG": {"ext": ".png", "quality_param": "compress_level", "quality_range": (0, 9)},
    "JPEG": {"ext": ".jpg", "quality_param": "quality", "quality_range": (1, 100)},
    "WebP": {"ext": ".webp", "quality_param": "quality", "quality_range": (1, 100)},
    "BMP": {"ext": ".bmp", "quality_param": None, "quality_range": None},
    "TIFF": {"ext": ".tiff", "quality_param": "compression", "quality_range": None},
    "GIF": {"ext": ".gif", "quality_param": None, "quality_range": None},
    "ICO": {"ext": ".ico", "quality_param": None, "quality_range": None},
}

POSITION_MAP = {
    "top-left": (0.05, 0.05),
    "top-center": (0.5, 0.05),
    "top-right": (0.95, 0.05),
    "middle-left": (0.05, 0.5),
    "center": (0.5, 0.5),
    "middle-right": (0.95, 0.5),
    "bottom-left": (0.05, 0.95),
    "bottom-center": (0.5, 0.95),
    "bottom-right": (0.95, 0.95),
    "diagonal": (0.5, 0.5),
}

ASPECT_RATIOS = {
    "16:9": 16/9,
    "4:3": 4/3,
    "1:1": 1.0,
    "3:2": 3/2,
    "21:9": 21/9,
    "9:16": 9/16,
}

console = Console()

# ============================================================================
# FILE DISCOVERY AND VALIDATION
# ============================================================================

def discover_images(source_type: str) -> List[Path]:
    """
    Discover image files based on user selection (single, multiple, directory).

    Args:
        source_type: Type of source ("single", "multiple", "directory")

    Returns:
        List of Path objects for discovered images
    """
    images = []

    if source_type == "single":
        file_path = questionary.path("Enter image file path:").ask()
        if file_path and os.path.isfile(file_path):
            images.append(Path(file_path))

    elif source_type == "multiple":
        pattern = questionary.text(
            "Enter glob pattern (e.g., *.jpg, images/*.png):",
            default="*.jpg"
        ).ask()
        images = [Path(f) for f in glob.glob(pattern)]

    elif source_type == "directory":
        dir_path = questionary.path("Enter directory path:").ask()
        if dir_path and os.path.isdir(dir_path):
            recursive = questionary.confirm("Scan subdirectories recursively?", default=False).ask()

            pattern = questionary.text(
                "File pattern (e.g., *.jpg, *.png, * for all):",
                default="*"
            ).ask()

            if recursive:
                images = list(Path(dir_path).rglob(pattern))
            else:
                images = list(Path(dir_path).glob(pattern))

            # Filter only image files
            images = [img for img in images if img.is_file() and is_image_file(img)]

    return images


def is_image_file(file_path: Path) -> bool:
    """
    Check if a file is a valid image based on extension.

    Args:
        file_path: Path to check

    Returns:
        True if file appears to be an image
    """
    image_extensions = {'.jpg', '.jpeg', '.png', '.gif', '.bmp', '.tiff', '.webp', '.ico'}
    return file_path.suffix.lower() in image_extensions


def get_image_info(image_path: Path) -> Dict[str, Any]:
    """
    Get comprehensive information about an image file.

    Args:
        image_path: Path to image file

    Returns:
        Dictionary with image metadata
    """
    try:
        img = Image.open(image_path)
        file_size = os.path.getsize(image_path)

        return {
            "path": image_path,
            "format": img.format,
            "mode": img.mode,
            "size": img.size,
            "width": img.size[0],
            "height": img.size[1],
            "file_size": file_size,
            "file_size_mb": file_size / (1024 * 1024),
        }
    except Exception as e:
        return {"path": image_path, "error": str(e)}


# ============================================================================
# RESIZE OPERATIONS
# ============================================================================

def resize_exact(img: Image.Image, width: int, height: int) -> Image.Image:
    """Resize to exact dimensions (may distort aspect ratio)."""
    return img.resize((width, height), Image.Resampling.LANCZOS)


def resize_percentage(img: Image.Image, percentage: float) -> Image.Image:
    """Resize by percentage while maintaining aspect ratio."""
    new_width = int(img.width * (percentage / 100))
    new_height = int(img.height * (percentage / 100))
    return img.resize((new_width, new_height), Image.Resampling.LANCZOS)


def resize_max_dimension(img: Image.Image, max_width: Optional[int] = None,
                         max_height: Optional[int] = None) -> Image.Image:
    """
    Resize to fit within max width/height while preserving aspect ratio.

    Args:
        img: PIL Image object
        max_width: Maximum width (None = unlimited)
        max_height: Maximum height (None = unlimited)

    Returns:
        Resized image
    """
    width, height = img.size
    aspect_ratio = width / height

    if max_width and width > max_width:
        width = max_width
        height = int(width / aspect_ratio)

    if max_height and height > max_height:
        height = max_height
        width = int(height * aspect_ratio)

    return img.resize((width, height), Image.Resampling.LANCZOS)


def resize_fit_box(img: Image.Image, box_width: int, box_height: int) -> Image.Image:
    """Resize to fit within a box while maintaining aspect ratio."""
    img.thumbnail((box_width, box_height), Image.Resampling.LANCZOS)
    return img


# ============================================================================
# FILTER OPERATIONS
# ============================================================================

def apply_grayscale(img: Image.Image) -> Image.Image:
    """Convert image to grayscale."""
    return ImageOps.grayscale(img).convert("RGB")


def apply_sepia(img: Image.Image) -> Image.Image:
    """Apply sepia tone filter."""
    grayscale = ImageOps.grayscale(img)
    sepia = Image.new("RGB", img.size)
    pixels = sepia.load()
    gray_pixels = grayscale.load()

    for y in range(img.height):
        for x in range(img.width):
            gray = gray_pixels[x, y]
            # Sepia tone formula
            r = min(255, int(gray * 1.0))
            g = min(255, int(gray * 0.95))
            b = min(255, int(gray * 0.82))
            pixels[x, y] = (r, g, b)

    return sepia


def apply_blur(img: Image.Image, radius: int = 2) -> Image.Image:
    """Apply Gaussian blur filter."""
    return img.filter(ImageFilter.GaussianBlur(radius=radius))


def apply_sharpen(img: Image.Image) -> Image.Image:
    """Apply sharpen filter."""
    return img.filter(ImageFilter.SHARPEN)


def apply_edge_detection(img: Image.Image) -> Image.Image:
    """Apply edge detection filter."""
    return img.filter(ImageFilter.FIND_EDGES)


def apply_emboss(img: Image.Image) -> Image.Image:
    """Apply emboss filter."""
    return img.filter(ImageFilter.EMBOSS)


def invert_colors(img: Image.Image) -> Image.Image:
    """Invert all colors in the image."""
    return ImageOps.invert(img.convert("RGB"))


# ============================================================================
# COLOR ADJUSTMENTS
# ============================================================================

def adjust_brightness(img: Image.Image, factor: float) -> Image.Image:
    """
    Adjust image brightness.

    Args:
        img: PIL Image
        factor: Brightness factor (0.5 = darker, 1.0 = original, 2.0 = brighter)
    """
    enhancer = ImageEnhance.Brightness(img)
    return enhancer.enhance(factor)


def adjust_contrast(img: Image.Image, factor: float) -> Image.Image:
    """
    Adjust image contrast.

    Args:
        img: PIL Image
        factor: Contrast factor (0.5 = less contrast, 1.0 = original, 2.0 = more contrast)
    """
    enhancer = ImageEnhance.Contrast(img)
    return enhancer.enhance(factor)


def adjust_saturation(img: Image.Image, factor: float) -> Image.Image:
    """
    Adjust color saturation.

    Args:
        img: PIL Image
        factor: Saturation factor (0.0 = grayscale, 1.0 = original, 2.0 = highly saturated)
    """
    enhancer = ImageEnhance.Color(img)
    return enhancer.enhance(factor)


# ============================================================================
# WATERMARK OPERATIONS
# ============================================================================

def add_text_watermark(img: Image.Image, text: str, position: str = "bottom-right",
                       font_size: int = 36, color: str = "white",
                       opacity: int = 128, repeat: bool = False) -> Image.Image:
    """
    Add text watermark to image.

    Args:
        img: PIL Image
        text: Watermark text
        position: Position key from POSITION_MAP
        font_size: Font size in pixels
        color: Text color name or hex
        opacity: Alpha value (0-255)
        repeat: If True, tile watermark across image

    Returns:
        Image with watermark applied
    """
    # Create a transparent overlay
    overlay = Image.new('RGBA', img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    # Try to use a default font, fallback to PIL default
    try:
        font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", font_size)
    except:
        font = ImageFont.load_default()

    # Parse color and add opacity
    if color.startswith('#'):
        # Hex color
        r, g, b = tuple(int(color[i:i+2], 16) for i in (1, 3, 5))
    else:
        # Named colors
        color_map = {"white": (255, 255, 255), "black": (0, 0, 0), "red": (255, 0, 0)}
        r, g, b = color_map.get(color.lower(), (255, 255, 255))

    fill_color = (r, g, b, opacity)

    if repeat:
        # Tile watermark across image
        bbox = draw.textbbox((0, 0), text, font=font)
        text_width = bbox[2] - bbox[0]
        text_height = bbox[3] - bbox[1]

        for y in range(0, img.height, text_height * 3):
            for x in range(0, img.width, text_width * 2):
                draw.text((x, y), text, font=font, fill=fill_color)
    else:
        # Single watermark at specified position
        bbox = draw.textbbox((0, 0), text, font=font)
        text_width = bbox[2] - bbox[0]
        text_height = bbox[3] - bbox[1]

        if position == "diagonal":
            # Rotate and place diagonally
            angle = -45
            overlay_rotated = overlay.rotate(angle, expand=True)
            draw_rotated = ImageDraw.Draw(overlay_rotated)
            x = overlay_rotated.width // 2 - text_width // 2
            y = overlay_rotated.height // 2 - text_height // 2
            draw_rotated.text((x, y), text, font=font, fill=fill_color)
            # Paste rotated overlay back
            img_with_watermark = Image.alpha_composite(img.convert('RGBA'), overlay_rotated)
            return img_with_watermark.convert(img.mode)
        else:
            x_ratio, y_ratio = POSITION_MAP[position]
            x = int(img.width * x_ratio - text_width * x_ratio)
            y = int(img.height * y_ratio - text_height * y_ratio)
            draw.text((x, y), text, font=font, fill=fill_color)

    # Composite the overlay onto the original image
    img_with_watermark = Image.alpha_composite(img.convert('RGBA'), overlay)
    return img_with_watermark.convert(img.mode)


def add_image_watermark(img: Image.Image, watermark_path: str,
                        position: str = "bottom-right", opacity: int = 128,
                        scale: float = 1.0) -> Image.Image:
    """
    Add image watermark overlay.

    Args:
        img: Base image
        watermark_path: Path to watermark image
        position: Position from POSITION_MAP
        opacity: Alpha value (0-255)
        scale: Scale factor for watermark (1.0 = 100%)

    Returns:
        Image with watermark applied
    """
    watermark = Image.open(watermark_path).convert('RGBA')

    # Scale watermark
    if scale != 1.0:
        new_size = (int(watermark.width * scale), int(watermark.height * scale))
        watermark = watermark.resize(new_size, Image.Resampling.LANCZOS)

    # Adjust opacity
    alpha = watermark.split()[3]
    alpha = ImageEnhance.Brightness(alpha).enhance(opacity / 255.0)
    watermark.putalpha(alpha)

    # Calculate position
    x_ratio, y_ratio = POSITION_MAP[position]
    x = int(img.width * x_ratio - watermark.width * x_ratio)
    y = int(img.height * y_ratio - watermark.height * y_ratio)

    # Create composite
    img_rgba = img.convert('RGBA')
    img_rgba.paste(watermark, (x, y), watermark)
    return img_rgba.convert(img.mode)


# ============================================================================
# CROP OPERATIONS
# ============================================================================

def crop_exact(img: Image.Image, left: int, top: int, right: int, bottom: int) -> Image.Image:
    """Crop image to exact pixel coordinates."""
    return img.crop((left, top, right, bottom))


def crop_percentage(img: Image.Image, top_pct: float, right_pct: float,
                    bottom_pct: float, left_pct: float) -> Image.Image:
    """
    Crop by percentage from edges.

    Args:
        img: PIL Image
        top_pct: Percentage to crop from top (0-100)
        right_pct: Percentage to crop from right (0-100)
        bottom_pct: Percentage to crop from bottom (0-100)
        left_pct: Percentage to crop from left (0-100)
    """
    left = int(img.width * left_pct / 100)
    top = int(img.height * top_pct / 100)
    right = int(img.width * (100 - right_pct) / 100)
    bottom = int(img.height * (100 - bottom_pct) / 100)

    return img.crop((left, top, right, bottom))


def crop_aspect_ratio(img: Image.Image, aspect_ratio: float) -> Image.Image:
    """
    Crop to specified aspect ratio (center crop).

    Args:
        img: PIL Image
        aspect_ratio: Target aspect ratio (width/height)
    """
    current_ratio = img.width / img.height

    if current_ratio > aspect_ratio:
        # Image is too wide
        new_width = int(img.height * aspect_ratio)
        left = (img.width - new_width) // 2
        return img.crop((left, 0, left + new_width, img.height))
    else:
        # Image is too tall
        new_height = int(img.width / aspect_ratio)
        top = (img.height - new_height) // 2
        return img.crop((0, top, img.width, top + new_height))


# ============================================================================
# ROTATION AND FLIP
# ============================================================================

def rotate_image(img: Image.Image, degrees: float) -> Image.Image:
    """Rotate image by specified degrees (counter-clockwise)."""
    return img.rotate(degrees, expand=True, resample=Image.Resampling.BICUBIC)


def flip_horizontal(img: Image.Image) -> Image.Image:
    """Flip image horizontally (mirror)."""
    return ImageOps.mirror(img)


def flip_vertical(img: Image.Image) -> Image.Image:
    """Flip image vertically."""
    return ImageOps.flip(img)


# ============================================================================
# EXIF OPERATIONS
# ============================================================================

def get_exif_data(image_path: Path) -> Dict[str, Any]:
    """
    Extract EXIF data from image.

    Args:
        image_path: Path to image file

    Returns:
        Dictionary of EXIF tags and values
    """
    try:
        img = Image.open(image_path)
        exif_data = {}

        if hasattr(img, '_getexif') and img._getexif():
            exif = img._getexif()
            for tag_id, value in exif.items():
                tag = ExifTags.TAGS.get(tag_id, tag_id)
                exif_data[tag] = value

        return exif_data
    except Exception as e:
        return {"error": str(e)}


def strip_exif(img: Image.Image) -> Image.Image:
    """Remove all EXIF data from image (for privacy)."""
    data = list(img.getdata())
    image_without_exif = Image.new(img.mode, img.size)
    image_without_exif.putdata(data)
    return image_without_exif


# ============================================================================
# BORDER OPERATIONS
# ============================================================================

def add_border(img: Image.Image, width: int, color: str = "black") -> Image.Image:
    """
    Add solid color border around image.

    Args:
        img: PIL Image
        width: Border width in pixels
        color: Border color (name or hex)

    Returns:
        Image with border
    """
    return ImageOps.expand(img, border=width, fill=color)


# ============================================================================
# THUMBNAIL GENERATION
# ============================================================================

def generate_thumbnails(img: Image.Image, sizes: List[Tuple[int, int]]) -> Dict[str, Image.Image]:
    """
    Generate multiple thumbnail sizes.

    Args:
        img: Source image
        sizes: List of (width, height) tuples

    Returns:
        Dictionary mapping size string to thumbnail image
    """
    thumbnails = {}
    for width, height in sizes:
        thumb = img.copy()
        thumb.thumbnail((width, height), Image.Resampling.LANCZOS)
        thumbnails[f"{width}x{height}"] = thumb

    return thumbnails


# ============================================================================
# MAIN PROCESSING PIPELINE
# ============================================================================

def process_image(image_path: Path, operation: str, options: Dict[str, Any],
                  output_path: Path) -> Dict[str, Any]:
    """
    Process a single image with specified operation and options.

    Args:
        image_path: Source image path
        operation: Operation name
        options: Operation-specific options
        output_path: Where to save processed image

    Returns:
        Dictionary with processing results
    """
    try:
        img = Image.open(image_path)
        original_size = os.path.getsize(image_path)
        processed_img = img

        # Execute operation based on type
        if operation == "resize":
            resize_type = options.get("type")
            if resize_type == "exact":
                processed_img = resize_exact(img, options["width"], options["height"])
            elif resize_type == "percentage":
                processed_img = resize_percentage(img, options["percentage"])
            elif resize_type == "max_dimension":
                processed_img = resize_max_dimension(img, options.get("max_width"), options.get("max_height"))
            elif resize_type == "fit_box":
                processed_img = resize_fit_box(img, options["box_width"], options["box_height"])

        elif operation == "convert":
            # Format conversion handled in save step
            pass

        elif operation == "compress":
            # Compression handled in save step
            pass

        elif operation == "text_watermark":
            processed_img = add_text_watermark(
                img, options["text"], options.get("position", "bottom-right"),
                options.get("font_size", 36), options.get("color", "white"),
                options.get("opacity", 128), options.get("repeat", False)
            )

        elif operation == "image_watermark":
            processed_img = add_image_watermark(
                img, options["watermark_path"], options.get("position", "bottom-right"),
                options.get("opacity", 128), options.get("scale", 1.0)
            )

        elif operation == "filter":
            filter_type = options.get("type")
            if filter_type == "grayscale":
                processed_img = apply_grayscale(img)
            elif filter_type == "sepia":
                processed_img = apply_sepia(img)
            elif filter_type == "blur":
                processed_img = apply_blur(img, options.get("radius", 2))
            elif filter_type == "sharpen":
                processed_img = apply_sharpen(img)
            elif filter_type == "edge_detection":
                processed_img = apply_edge_detection(img)
            elif filter_type == "emboss":
                processed_img = apply_emboss(img)
            elif filter_type == "invert":
                processed_img = invert_colors(img)

        elif operation == "crop":
            crop_type = options.get("type")
            if crop_type == "exact":
                processed_img = crop_exact(img, options["left"], options["top"],
                                          options["right"], options["bottom"])
            elif crop_type == "percentage":
                processed_img = crop_percentage(img, options["top"], options["right"],
                                               options["bottom"], options["left"])
            elif crop_type == "aspect_ratio":
                processed_img = crop_aspect_ratio(img, options["ratio"])

        elif operation == "rotate":
            if options.get("flip_h"):
                processed_img = flip_horizontal(img)
            elif options.get("flip_v"):
                processed_img = flip_vertical(img)
            else:
                processed_img = rotate_image(img, options.get("degrees", 0))

        elif operation == "color_adjust":
            if "brightness" in options:
                processed_img = adjust_brightness(processed_img, options["brightness"])
            if "contrast" in options:
                processed_img = adjust_contrast(processed_img, options["contrast"])
            if "saturation" in options:
                processed_img = adjust_saturation(processed_img, options["saturation"])

        elif operation == "border":
            processed_img = add_border(img, options["width"], options.get("color", "black"))

        elif operation == "strip_exif":
            processed_img = strip_exif(img)

        elif operation == "thumbnail":
            # Special handling for multiple thumbnails
            sizes = options.get("sizes", [(128, 128), (256, 256)])
            thumbnails = generate_thumbnails(img, sizes)

            # Save all thumbnails
            results = []
            for size_name, thumb in thumbnails.items():
                thumb_path = output_path.parent / f"{output_path.stem}_{size_name}{output_path.suffix}"
                thumb.save(thumb_path)
                results.append({
                    "status": "success",
                    "output_path": thumb_path,
                    "size_name": size_name
                })
            return {"status": "success", "thumbnails": results}

        # Save processed image
        save_kwargs = {}

        # Handle format conversion
        if operation == "convert" and "format" in options:
            output_format = options["format"]
            format_info = SUPPORTED_FORMATS[output_format]

            # Update output path extension
            output_path = output_path.with_suffix(format_info["ext"])

            # Set quality parameters
            if format_info["quality_param"]:
                if output_format == "PNG":
                    save_kwargs[format_info["quality_param"]] = options.get("quality", 6)
                else:
                    save_kwargs[format_info["quality_param"]] = options.get("quality", 85)

        # Handle compression
        elif operation == "compress":
            save_kwargs["quality"] = options.get("quality", 85)
            save_kwargs["optimize"] = True

        # Ensure output directory exists
        output_path.parent.mkdir(parents=True, exist_ok=True)

        # Convert RGBA to RGB if saving as JPEG
        if output_path.suffix.lower() in ['.jpg', '.jpeg'] and processed_img.mode == 'RGBA':
            processed_img = processed_img.convert('RGB')

        processed_img.save(output_path, **save_kwargs)

        new_size = os.path.getsize(output_path)

        return {
            "status": "success",
            "original_size": original_size,
            "new_size": new_size,
            "output_path": output_path,
            "dimensions": processed_img.size
        }

    except Exception as e:
        return {
            "status": "error",
            "error": str(e),
            "path": image_path
        }


def batch_process(images: List[Path], operation: str, options: Dict[str, Any],
                  output_settings: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Process multiple images in batch with progress tracking.

    Args:
        images: List of image paths
        operation: Operation name
        options: Operation options
        output_settings: Output configuration

    Returns:
        List of processing results
    """
    results = []
    output_dir = Path(output_settings.get("directory", "processed_images"))
    overwrite = output_settings.get("overwrite", False)
    suffix = output_settings.get("suffix", "_processed")
    preserve_structure = output_settings.get("preserve_structure", False)

    with Progress(
        TextColumn("[bold blue]{task.description}"),
        BarColumn(),
        TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
        TextColumn("({task.completed}/{task.total})"),
        TimeElapsedColumn(),
        TimeRemainingColumn(),
        console=console
    ) as progress:

        task = progress.add_task("Processing images...", total=len(images))

        for img_path in images:
            # Determine output path
            if overwrite:
                output_path = img_path
            else:
                if preserve_structure:
                    # Maintain directory structure
                    relative_path = img_path.relative_to(img_path.parent.parent)
                    output_path = output_dir / relative_path.parent / f"{img_path.stem}{suffix}{img_path.suffix}"
                else:
                    output_path = output_dir / f"{img_path.stem}{suffix}{img_path.suffix}"

            result = process_image(img_path, operation, options, output_path)
            result["source"] = img_path
            results.append(result)

            progress.advance(task)

    return results


# ============================================================================
# INTERACTIVE UI
# ============================================================================

def show_welcome_banner():
    """Display welcome banner with tool information."""
    banner = """
[bold cyan]╔═══════════════════════════════════════════════════════╗[/bold cyan]
[bold cyan]║[/bold cyan]  [bold white]Professional Image Batch Processor v1.0[/bold white]          [bold cyan]║[/bold cyan]
[bold cyan]║[/bold cyan]  12+ Operations | Batch Processing | EXIF Support  [bold cyan]║[/bold cyan]
[bold cyan]╚═══════════════════════════════════════════════════════╝[/bold cyan]
    """
    console.print(Panel(banner, box=box.ROUNDED, border_style="cyan"))


def select_operation() -> str:
    """Interactive menu for selecting processing operation."""
    return questionary.select(
        "Select processing operation:",
        choices=[
            "Batch Resize",
            "Format Conversion",
            "Compression",
            "Text Watermark",
            "Image Watermark",
            "Apply Filter",
            "Crop Image",
            "Rotate/Flip",
            "View EXIF Data",
            "Strip EXIF Data",
            "Generate Thumbnails",
            "Color Adjustments",
            "Add Border/Frame",
            "Exit"
        ]
    ).ask()


def configure_resize_options() -> Dict[str, Any]:
    """Configure resize operation options."""
    resize_type = questionary.select(
        "Resize method:",
        choices=["Exact dimensions", "Percentage", "Max width/height", "Fit within box"]
    ).ask()

    options = {}

    if resize_type == "Exact dimensions":
        options["type"] = "exact"
        options["width"] = int(questionary.text("Enter width (pixels):").ask())
        options["height"] = int(questionary.text("Enter height (pixels):").ask())

    elif resize_type == "Percentage":
        options["type"] = "percentage"
        options["percentage"] = float(questionary.text("Enter percentage (e.g., 50 for 50%):").ask())

    elif resize_type == "Max width/height":
        options["type"] = "max_dimension"
        if questionary.confirm("Set max width?").ask():
            options["max_width"] = int(questionary.text("Max width:").ask())
        if questionary.confirm("Set max height?").ask():
            options["max_height"] = int(questionary.text("Max height:").ask())

    elif resize_type == "Fit within box":
        options["type"] = "fit_box"
        options["box_width"] = int(questionary.text("Box width:").ask())
        options["box_height"] = int(questionary.text("Box height:").ask())

    return options


def configure_format_options() -> Dict[str, Any]:
    """Configure format conversion options."""
    format_choice = questionary.select(
        "Convert to format:",
        choices=list(SUPPORTED_FORMATS.keys())
    ).ask()

    options = {"format": format_choice}

    format_info = SUPPORTED_FORMATS[format_choice]
    if format_info["quality_param"]:
        if format_choice == "PNG":
            quality = int(questionary.text("Compression level (0-9, 6 recommended):", default="6").ask())
        else:
            quality = int(questionary.text("Quality (1-100, 85 recommended):", default="85").ask())
        options["quality"] = quality

    return options


def configure_output_settings() -> Dict[str, Any]:
    """Configure output options."""
    output_type = questionary.select(
        "Output method:",
        choices=["Save to new folder", "Overwrite originals", "Save with suffix"]
    ).ask()

    settings = {}

    if output_type == "Save to new folder":
        settings["overwrite"] = False
        settings["directory"] = questionary.text(
            "Output directory:",
            default="processed_images"
        ).ask()
        settings["preserve_structure"] = questionary.confirm(
            "Preserve directory structure?",
            default=False
        ).ask()

    elif output_type == "Overwrite originals":
        confirm = questionary.confirm(
            "WARNING: This will overwrite original files. Continue?",
            default=False
        ).ask()
        if not confirm:
            return configure_output_settings()
        settings["overwrite"] = True

    elif output_type == "Save with suffix":
        settings["overwrite"] = False
        settings["suffix"] = questionary.text("Filename suffix:", default="_processed").ask()
        settings["directory"] = Path.cwd()

    return settings


def display_preview(images: List[Path]):
    """Display preview table of images to be processed."""
    table = Table(title="Images to Process", box=box.ROUNDED)
    table.add_column("File", style="cyan")
    table.add_column("Format", style="magenta")
    table.add_column("Dimensions", style="green")
    table.add_column("Size", style="yellow")

    for img_path in images[:10]:  # Show first 10
        info = get_image_info(img_path)
        if "error" not in info:
            table.add_row(
                img_path.name,
                info["format"] or "Unknown",
                f"{info['width']}x{info['height']}",
                f"{info['file_size_mb']:.2f} MB"
            )

    if len(images) > 10:
        table.add_row("...", "...", "...", f"... and {len(images) - 10} more")

    console.print(table)


def display_results(results: List[Dict[str, Any]]):
    """Display processing results summary."""
    table = Table(title="Processing Results", box=box.ROUNDED)
    table.add_column("File", style="cyan")
    table.add_column("Status", style="bold")
    table.add_column("Original Size", style="yellow")
    table.add_column("New Size", style="green")
    table.add_column("Savings", style="magenta")

    total_original = 0
    total_new = 0
    success_count = 0
    error_count = 0

    for result in results:
        if result["status"] == "success":
            success_count += 1
            original = result.get("original_size", 0)
            new = result.get("new_size", 0)
            total_original += original
            total_new += new

            savings = ((original - new) / original * 100) if original > 0 else 0

            table.add_row(
                result["source"].name,
                "[green]Success[/green]",
                f"{original / 1024:.1f} KB",
                f"{new / 1024:.1f} KB",
                f"{savings:.1f}%"
            )
        else:
            error_count += 1
            table.add_row(
                result.get("path", "Unknown").name if hasattr(result.get("path", ""), "name") else "Unknown",
                "[red]Error[/red]",
                "-",
                "-",
                result.get("error", "Unknown error")
            )

    console.print(table)

    # Summary statistics
    summary = f"""
[bold]Summary:[/bold]
  Processed: {success_count} files
  Errors: {error_count} files
  Total original size: {total_original / (1024 * 1024):.2f} MB
  Total new size: {total_new / (1024 * 1024):.2f} MB
  Total savings: {((total_original - total_new) / total_original * 100) if total_original > 0 else 0:.1f}%
    """
    console.print(Panel(summary, title="Statistics", border_style="green"))


def view_exif_data_interactive(images: List[Path]):
    """Interactive EXIF data viewer."""
    for img_path in images:
        exif = get_exif_data(img_path)

        table = Table(title=f"EXIF Data - {img_path.name}", box=box.ROUNDED)
        table.add_column("Tag", style="cyan")
        table.add_column("Value", style="yellow")

        if "error" in exif:
            table.add_row("Error", exif["error"])
        elif not exif:
            table.add_row("No EXIF data", "-")
        else:
            for tag, value in exif.items():
                # Convert bytes to string if needed
                if isinstance(value, bytes):
                    value = value.decode('utf-8', errors='ignore')
                table.add_row(str(tag), str(value)[:100])  # Limit value length

        console.print(table)

        if len(images) > 1:
            if not questionary.confirm("View next image?", default=True).ask():
                break


# ============================================================================
# MAIN APPLICATION
# ============================================================================

def main():
    """Main application entry point."""
    show_welcome_banner()

    while True:
        # Step 1: Select source
        source_type = questionary.select(
            "Select image source:",
            choices=["Single file", "Multiple files (glob)", "Directory", "Exit"]
        ).ask()

        if source_type == "Exit":
            console.print("[bold green]Thank you for using Image Processor![/bold green]")
            break

        source_map = {
            "Single file": "single",
            "Multiple files (glob)": "multiple",
            "Directory": "directory"
        }

        images = discover_images(source_map[source_type])

        if not images:
            console.print("[bold red]No images found![/bold red]")
            continue

        console.print(f"[bold green]Found {len(images)} image(s)[/bold green]")

        # Step 2: Select operation
        operation = select_operation()

        if operation == "Exit":
            console.print("[bold green]Thank you for using Image Processor![/bold green]")
            break

        # Step 3: Configure operation
        options = {}

        if operation == "Batch Resize":
            options = configure_resize_options()
            operation_key = "resize"

        elif operation == "Format Conversion":
            options = configure_format_options()
            operation_key = "convert"

        elif operation == "Compression":
            quality = int(questionary.text("Quality (1-100, lower = more compression):", default="85").ask())
            options = {"quality": quality}
            operation_key = "compress"

        elif operation == "Text Watermark":
            options = {
                "text": questionary.text("Watermark text:").ask(),
                "position": questionary.select("Position:", choices=list(POSITION_MAP.keys())).ask(),
                "font_size": int(questionary.text("Font size:", default="36").ask()),
                "color": questionary.text("Color (white/black/red or #hex):", default="white").ask(),
                "opacity": int(questionary.text("Opacity (0-255):", default="128").ask()),
                "repeat": questionary.confirm("Tile watermark?", default=False).ask()
            }
            operation_key = "text_watermark"

        elif operation == "Image Watermark":
            options = {
                "watermark_path": questionary.path("Watermark image path:").ask(),
                "position": questionary.select("Position:", choices=list(POSITION_MAP.keys())).ask(),
                "opacity": int(questionary.text("Opacity (0-255):", default="128").ask()),
                "scale": float(questionary.text("Scale (1.0 = 100%):", default="1.0").ask())
            }
            operation_key = "image_watermark"

        elif operation == "Apply Filter":
            filter_type = questionary.select(
                "Select filter:",
                choices=["grayscale", "sepia", "blur", "sharpen", "edge_detection", "emboss", "invert"]
            ).ask()
            options = {"type": filter_type}
            if filter_type == "blur":
                options["radius"] = int(questionary.text("Blur radius:", default="2").ask())
            operation_key = "filter"

        elif operation == "Crop Image":
            crop_type = questionary.select(
                "Crop method:",
                choices=["Exact pixels", "Percentage from edges", "Aspect ratio"]
            ).ask()

            if crop_type == "Exact pixels":
                options = {
                    "type": "exact",
                    "left": int(questionary.text("Left:").ask()),
                    "top": int(questionary.text("Top:").ask()),
                    "right": int(questionary.text("Right:").ask()),
                    "bottom": int(questionary.text("Bottom:").ask())
                }
            elif crop_type == "Percentage from edges":
                options = {
                    "type": "percentage",
                    "top": float(questionary.text("Top %:", default="0").ask()),
                    "right": float(questionary.text("Right %:", default="0").ask()),
                    "bottom": float(questionary.text("Bottom %:", default="0").ask()),
                    "left": float(questionary.text("Left %:", default="0").ask())
                }
            else:
                ratio_name = questionary.select("Aspect ratio:", choices=list(ASPECT_RATIOS.keys())).ask()
                options = {
                    "type": "aspect_ratio",
                    "ratio": ASPECT_RATIOS[ratio_name]
                }
            operation_key = "crop"

        elif operation == "Rotate/Flip":
            transform = questionary.select(
                "Transform:",
                choices=["Rotate by degrees", "Flip horizontal", "Flip vertical"]
            ).ask()

            if transform == "Rotate by degrees":
                options = {"degrees": float(questionary.text("Degrees (counter-clockwise):").ask())}
            elif transform == "Flip horizontal":
                options = {"flip_h": True}
            else:
                options = {"flip_v": True}
            operation_key = "rotate"

        elif operation == "View EXIF Data":
            view_exif_data_interactive(images)
            continue

        elif operation == "Strip EXIF Data":
            operation_key = "strip_exif"

        elif operation == "Generate Thumbnails":
            num_sizes = int(questionary.text("How many thumbnail sizes?", default="3").ask())
            sizes = []
            for i in range(num_sizes):
                width = int(questionary.text(f"Size {i+1} width:").ask())
                height = int(questionary.text(f"Size {i+1} height:").ask())
                sizes.append((width, height))
            options = {"sizes": sizes}
            operation_key = "thumbnail"

        elif operation == "Color Adjustments":
            options = {}
            if questionary.confirm("Adjust brightness?").ask():
                options["brightness"] = float(questionary.text("Brightness (0.5-2.0, 1.0=original):", default="1.0").ask())
            if questionary.confirm("Adjust contrast?").ask():
                options["contrast"] = float(questionary.text("Contrast (0.5-2.0, 1.0=original):", default="1.0").ask())
            if questionary.confirm("Adjust saturation?").ask():
                options["saturation"] = float(questionary.text("Saturation (0.0-2.0, 1.0=original):", default="1.0").ask())
            operation_key = "color_adjust"

        elif operation == "Add Border/Frame":
            options = {
                "width": int(questionary.text("Border width (pixels):", default="10").ask()),
                "color": questionary.text("Border color (name or #hex):", default="black").ask()
            }
            operation_key = "border"

        # Step 4: Preview
        display_preview(images)

        if not questionary.confirm("Proceed with processing?", default=True).ask():
            continue

        # Step 5: Configure output
        output_settings = configure_output_settings()

        # Step 6: Process
        console.print(f"\n[bold cyan]Processing {len(images)} image(s)...[/bold cyan]\n")
        results = batch_process(images, operation_key, options, output_settings)

        # Step 7: Display results
        display_results(results)

        # Continue?
        if not questionary.confirm("\nProcess more images?", default=True).ask():
            console.print("[bold green]Thank you for using Image Processor![/bold green]")
            break


if __name__ == "__main__":
    main()
