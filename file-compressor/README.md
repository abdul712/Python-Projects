# File Compressor

Compress and decompress files and directories using multiple compression algorithms. Uses only Python standard library — zero external dependencies.

## Features

- **Multiple Formats:** ZIP, GZIP, TAR.GZ/TGZ, BZ2, LZMA/XZ
- **Compress Files & Directories:** Works with single files or entire directory trees
- **Configurable Compression Level:** 1 (fastest) to 9 (maximum compression)
- **Auto-Detection:** Automatically detects format on decompression from file extension
- **Archive Info:** View contents, file count, original size, and compression ratio
- **Performance Reporting:** Shows compression ratio, output size, and elapsed time
- **Zero Dependencies:** Uses only Python's standard library modules

## Installation

```bash
cd file-compressor
# No pip install needed — uses only Python standard library
```

## Usage

### Compress

```bash
# Compress a directory to ZIP
python3 file_compressor.py compress mydir/ -f zip

# Compress a file with maximum GZIP compression
python3 file_compressor.py compress large_file.csv -f gzip -l 9

# Create a TAR.GZ archive with custom output name
python3 file_compressor.py compress project/ -f targz -o project_backup.tar.gz

# Compress with BZ2
python3 file_compressor.py compress data.csv -f bz2
```

### Decompress

```bash
# Auto-detect format and extract
python3 file_compressor.py decompress archive.zip -o ./extracted/
python3 file_compressor.py decompress backup.tar.gz
python3 file_compressor.py decompress data.csv.gz
```

### View Archive Info

```bash
python3 file_compressor.py info archive.zip
python3 file_compressor.py info backup.tar.gz
```

## Supported Formats

| Format | Extension | Files | Directories |
|--------|-----------|-------|-------------|
| ZIP | `.zip` | Yes | Yes |
| GZIP | `.gz` | Yes | No |
| TAR.GZ | `.tar.gz`, `.tgz` | Yes | Yes |
| BZ2 | `.bz2` | Yes | No |
| XZ/LZMA | `.xz` | Yes | No |

## CLI Options

| Option | Description | Default |
|--------|-------------|---------|
| `-f, --format` | Compression format | zip |
| `-o, --output` | Output file path | Auto-generated |
| `-l, --level` | Compression level (1-9) | 6 |
