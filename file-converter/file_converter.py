#!/usr/bin/env python3
"""
File Converter - Convert between image, document, and data formats.

Supports:
  - Image: JPEG <-> PNG, WEBP, BMP, TIFF, GIF, ICO
  - Data: CSV <-> JSON, JSON <-> YAML, XML <-> JSON
  - Batch conversion with directory support
"""

import argparse
import csv
import json
import os
import sys
from pathlib import Path

try:
    from PIL import Image
except ImportError:
    Image = None

try:
    import yaml
except ImportError:
    yaml = None

try:
    import xml.etree.ElementTree as ET
except ImportError:
    ET = None


# ── Image Conversion ──────────────────────────────────────────────────────────

IMAGE_FORMATS = {
    "jpeg", "jpg", "png", "webp", "bmp", "tiff", "tif", "gif", "ico"
}

PIL_FORMAT_MAP = {
    "jpg": "JPEG", "jpeg": "JPEG", "png": "PNG", "webp": "WEBP",
    "bmp": "BMP", "tiff": "TIFF", "tif": "TIFF", "gif": "GIF", "ico": "ICO",
}


def convert_image(src: str, dst: str, quality: int = 95):
    """Convert an image file to another format."""
    if Image is None:
        print("ERROR: Pillow is required for image conversion. Install: pip install Pillow")
        sys.exit(1)

    ext = Path(dst).suffix.lstrip(".").lower()
    pil_fmt = PIL_FORMAT_MAP.get(ext)
    if not pil_fmt:
        print(f"ERROR: Unsupported target format '.{ext}'")
        sys.exit(1)

    img = Image.open(src)

    # Handle RGBA -> RGB for JPEG
    if pil_fmt == "JPEG" and img.mode in ("RGBA", "P"):
        img = img.convert("RGB")

    save_kwargs = {}
    if pil_fmt == "JPEG":
        save_kwargs["quality"] = quality
        save_kwargs["optimize"] = True
    elif pil_fmt == "PNG":
        save_kwargs["optimize"] = True
    elif pil_fmt == "WEBP":
        save_kwargs["quality"] = quality

    img.save(dst, format=pil_fmt, **save_kwargs)
    src_size = os.path.getsize(src)
    dst_size = os.path.getsize(dst)
    print(f"  {Path(src).name} -> {Path(dst).name}  ({src_size:,} -> {dst_size:,} bytes)")


def batch_convert_images(src_dir: str, dst_dir: str, target_fmt: str, quality: int = 95):
    """Convert all images in a directory to the target format."""
    src_path = Path(src_dir)
    dst_path = Path(dst_dir)
    dst_path.mkdir(parents=True, exist_ok=True)

    count = 0
    for f in sorted(src_path.iterdir()):
        ext = f.suffix.lstrip(".").lower()
        if ext in IMAGE_FORMATS:
            out = dst_path / f"{f.stem}.{target_fmt}"
            convert_image(str(f), str(out), quality)
            count += 1

    print(f"\nConverted {count} image(s).")


# ── Data Format Conversion ───────────────────────────────────────────────────

def csv_to_json(src: str, dst: str):
    """Convert CSV to JSON."""
    with open(src, "r", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    with open(dst, "w", encoding="utf-8") as f:
        json.dump(rows, f, indent=2, ensure_ascii=False)
    print(f"  {Path(src).name} -> {Path(dst).name}  ({len(rows)} records)")


def json_to_csv(src: str, dst: str):
    """Convert JSON array to CSV."""
    with open(src, "r", encoding="utf-8") as f:
        data = json.load(f)

    if not isinstance(data, list) or len(data) == 0:
        print("ERROR: JSON file must contain a non-empty array of objects.")
        sys.exit(1)

    keys = list(data[0].keys())
    with open(dst, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=keys)
        writer.writeheader()
        writer.writerows(data)
    print(f"  {Path(src).name} -> {Path(dst).name}  ({len(data)} records)")


def json_to_yaml(src: str, dst: str):
    """Convert JSON to YAML."""
    if yaml is None:
        print("ERROR: PyYAML is required. Install: pip install pyyaml")
        sys.exit(1)
    with open(src, "r", encoding="utf-8") as f:
        data = json.load(f)
    with open(dst, "w", encoding="utf-8") as f:
        yaml.dump(data, f, default_flow_style=False, allow_unicode=True)
    print(f"  {Path(src).name} -> {Path(dst).name}")


def yaml_to_json(src: str, dst: str):
    """Convert YAML to JSON."""
    if yaml is None:
        print("ERROR: PyYAML is required. Install: pip install pyyaml")
        sys.exit(1)
    with open(src, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    with open(dst, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print(f"  {Path(src).name} -> {Path(dst).name}")


def xml_to_json(src: str, dst: str):
    """Convert XML to JSON (flat structure)."""
    tree = ET.parse(src)
    root = tree.getroot()

    def elem_to_dict(elem):
        d = {}
        for child in elem:
            tag = child.tag.split("}")[-1] if "}" in child.tag else child.tag
            if len(child):
                d[tag] = elem_to_dict(child)
            else:
                d[tag] = child.text
        return d

    records = [elem_to_dict(child) for child in root]
    with open(dst, "w", encoding="utf-8") as f:
        json.dump(records, f, indent=2, ensure_ascii=False)
    print(f"  {Path(src).name} -> {Path(dst).name}  ({len(records)} records)")


CONVERTERS = {
    ("csv", "json"): csv_to_json,
    ("json", "csv"): json_to_csv,
    ("json", "yaml"): json_to_yaml,
    ("json", "yml"): json_to_yaml,
    ("yaml", "json"): yaml_to_json,
    ("yml", "json"): yaml_to_json,
    ("xml", "json"): xml_to_json,
}


# ── CLI ───────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="File Converter - Convert between image and data formats."
    )
    sub = parser.add_subparsers(dest="command")

    # Image conversion
    img = sub.add_parser("image", help="Convert image files")
    img.add_argument("source", help="Source file or directory")
    img.add_argument("target", help="Target file or directory")
    img.add_argument("-f", "--format", default=None,
                     help="Target format (png, jpg, webp, etc.)")
    img.add_argument("-q", "--quality", type=int, default=95,
                     help="Quality for JPEG/WEBP (1-100, default: 95)")

    # Data conversion
    data = sub.add_parser("data", help="Convert data files (CSV, JSON, YAML, XML)")
    data.add_argument("source", help="Source file")
    data.add_argument("target", help="Target file")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(0)

    if args.command == "image":
        src = Path(args.source)
        tgt = Path(args.target)

        if src.is_dir():
            fmt = args.format or "png"
            batch_convert_images(str(src), str(tgt), fmt, args.quality)
        else:
            if tgt.is_dir():
                fmt = args.format or "png"
                tgt = tgt / f"{src.stem}.{fmt}"
            convert_image(str(src), str(tgt), args.quality)

    elif args.command == "data":
        src_ext = Path(args.source).suffix.lstrip(".").lower()
        dst_ext = Path(args.target).suffix.lstrip(".").lower()
        key = (src_ext, dst_ext)
        converter = CONVERTERS.get(key)
        if not converter:
            print(f"ERROR: Conversion from .{src_ext} to .{dst_ext} is not supported.")
            print(f"Supported: {', '.join(f'.{a} -> .{b}' for a, b in CONVERTERS)}")
            sys.exit(1)
        converter(args.source, args.target)


if __name__ == "__main__":
    main()
