# File Format Converter

Convert between image formats and data formats from the command line. Supports batch conversion of entire directories with quality control.

## Features

### Image Conversion
- **Formats:** JPEG, PNG, WEBP, BMP, TIFF, GIF, ICO
- **Quality Control:** Configurable quality for JPEG and WEBP (1-100)
- **Batch Mode:** Convert all images in a directory at once
- **Smart Handling:** Automatic RGBA to RGB conversion for JPEG compatibility
- **Optimization:** Built-in optimization for PNG and JPEG output

### Data Conversion
- **CSV to JSON** and **JSON to CSV**
- **JSON to YAML** and **YAML to JSON**
- **XML to JSON** (flat structure conversion)
- Record count reporting after conversion

## Installation

```bash
cd file-converter
pip install -r requirements.txt
```

## Dependencies

- `Pillow` — Image format conversion
- `PyYAML` — YAML reading and writing

## Usage

### Image Conversion

```bash
# Single file
python3 file_converter.py image photo.jpg photo.png

# Batch convert a directory
python3 file_converter.py image ./photos/ ./converted/ -f webp -q 85

# Convert to specific format
python3 file_converter.py image input.bmp output.jpg -q 90
```

### Data Conversion

```bash
# CSV to JSON
python3 file_converter.py data input.csv output.json

# JSON to YAML
python3 file_converter.py data config.json config.yaml

# XML to JSON
python3 file_converter.py data data.xml data.json
```

## CLI Options

| Option | Description | Default |
|--------|-------------|---------|
| `-f, --format` | Target image format | Auto-detect |
| `-q, --quality` | JPEG/WEBP quality (1-100) | 95 |
