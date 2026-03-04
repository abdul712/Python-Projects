# QR Code Generator

Generate QR codes for multiple data types with full customization — text/URLs, Wi-Fi credentials, vCard contacts, email, SMS, phone, geo locations, and calendar events.

## Features

- **Multiple Data Types:** Text/URL, Wi-Fi, vCard, Email (mailto), SMS, Phone, Geo Location, Calendar Events
- **Custom Styling:** Colors, sizes, error correction levels, and embedded logos
- **Batch Generation:** Generate multiple QR codes from a CSV file
- **Output Formats:** PNG, SVG, and PDF
- **Standards Compliant:** Wi-Fi (ZXing), vCard 3.0 (RFC 2426), mailto (RFC 6068), geo (RFC 5870)
- **Rich Terminal UI:** Preview and formatted output

## Installation

```bash
cd qr-code-generator
pip install -r requirements.txt
```

## Dependencies

- `qrcode[pil]` — QR code generation
- `Pillow` — Image processing and logo embedding
- `questionary` — Interactive menus
- `rich` — Terminal formatting

## Usage

```bash
python3 qr_generator.py
```

Follow the interactive menu to:
1. Select data type (URL, Wi-Fi, vCard, etc.)
2. Enter the relevant information
3. Customize colors, size, and error correction
4. Optionally embed a logo
5. Save as PNG, SVG, or PDF
