# Image Batch Processor

A comprehensive CLI tool for batch image processing with 12+ operations including resize, convert, compress, watermark, filters, crop, rotate, and EXIF manipulation.

## Features

- **Batch Resize:** Exact dimensions, percentage, max dimensions, or fit within a box (preserves aspect ratio)
- **Format Conversion:** PNG, JPG, WebP, BMP, TIFF, GIF, ICO
- **Compression:** Quality-based compression for JPEG and WebP
- **Watermarks:** Add text or image watermarks with positioning and opacity control
- **Filters:** Grayscale, sepia, blur, sharpen, brightness, contrast, edge detection, emboss
- **Crop:** By pixels, percentage, or aspect ratio
- **Rotate & Flip:** Rotate by any angle, horizontal/vertical flip
- **EXIF Data:** View and strip EXIF metadata
- **Thumbnails:** Generate thumbnail versions of images
- **Color Adjustments:** Brightness, contrast, saturation, hue
- **Borders/Frames:** Add colored borders to images
- **Multi-threaded:** Concurrent processing for large batches

## Installation

```bash
cd image-processor
pip install -r requirements.txt
```

## Dependencies

- `Pillow` — Image processing
- `questionary` — Interactive menus
- `rich` — Progress bars and terminal formatting

## Usage

```bash
python3 image_processor.py
```

Follow the interactive menu to:
1. Select the input directory or files
2. Choose an operation (resize, convert, filter, etc.)
3. Configure operation-specific settings
4. Process images with real-time progress feedback
