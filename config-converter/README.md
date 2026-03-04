# JSON/YAML/TOML Converter

Convert, validate, diff, merge, and query configuration files. Supports bidirectional conversion between JSON, YAML, and TOML with schema validation.

## Features

- **Format Conversion:** Convert between JSON, YAML, and TOML in any direction
- **Pretty-Print & Minify:** Format output for readability or compactness
- **Schema Validation:** Validate config files against JSON Schema (Draft 7)
- **Deep Diff:** Compare two config files and show structural differences
- **Merge:** Combine multiple config files with conflict resolution
- **Query:** Extract values using dot-notation paths
- **Batch Conversion:** Convert multiple files at once
- **Syntax Highlighting:** Color-coded output in the terminal
- **Rich Terminal UI:** Interactive menus and formatted tables

## Installation

```bash
cd config-converter
pip install -r requirements.txt
```

## Dependencies

- `pyyaml` — YAML reading and writing
- `toml` — TOML reading and writing
- `questionary` — Interactive menus
- `rich` — Syntax highlighting and formatting
- `jsonschema` — Schema validation

## Usage

```bash
python3 config_converter.py
```

Follow the interactive menu to:
1. Select an operation (convert, validate, diff, merge, query)
2. Choose input file(s) and target format
3. View results with syntax highlighting
4. Save output to file
