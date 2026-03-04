# PDF Toolkit

An all-in-one PDF manipulation tool. Merge, split, compress, watermark, encrypt, extract text, rotate, and reorder pages — all from the terminal.

## Features

- **Merge:** Combine multiple PDF files into one
- **Split:** Extract specific page ranges into separate files
- **Compress:** Reduce PDF file size
- **Watermark:** Add text or image watermarks to every page
- **Encrypt/Decrypt:** Password-protect PDFs or remove protection
- **Extract Text:** Pull text content from specific pages
- **Rotate Pages:** Rotate individual or all pages by 90/180/270 degrees
- **Reorder Pages:** Rearrange page order interactively
- **Page Info:** View page count, dimensions, and metadata
- **Rich Terminal UI:** Progress tracking and formatted output

## Installation

```bash
cd pdf-toolkit
pip install -r requirements.txt
```

## Dependencies

- `PyPDF2` — PDF reading and writing
- `reportlab` — PDF generation (for watermarks)
- `Pillow` — Image handling for image watermarks
- `questionary` — Interactive menus
- `rich` — Terminal formatting

## Usage

```bash
python3 pdf_toolkit.py
```

Follow the interactive menu to select an operation and provide the required inputs (file paths, page ranges, watermark text, etc.).
