#!/usr/bin/env python3
"""
File Compressor - Compress and decompress files using multiple algorithms.

Supports:
  - ZIP (files and directories)
  - GZIP (single files)
  - TAR.GZ / TGZ (files and directories)
  - BZ2 (single files)
  - LZMA / XZ (single files)
"""

import argparse
import bz2
import gzip
import lzma
import os
import shutil
import sys
import tarfile
import time
import zipfile
from pathlib import Path


def human_size(size_bytes: int) -> str:
    """Convert bytes to human-readable string."""
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size_bytes < 1024:
            return f"{size_bytes:.1f} {unit}"
        size_bytes /= 1024
    return f"{size_bytes:.1f} PB"


def get_dir_size(path: str) -> int:
    """Get total size of a directory."""
    total = 0
    for dirpath, _, filenames in os.walk(path):
        for f in filenames:
            fp = os.path.join(dirpath, f)
            if os.path.isfile(fp):
                total += os.path.getsize(fp)
    return total


def compress_zip(source: str, output: str, level: int = 6):
    """Compress file or directory to ZIP."""
    src = Path(source)
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED, compresslevel=level) as zf:
        if src.is_dir():
            for root, _, files in os.walk(src):
                for file in files:
                    fp = os.path.join(root, file)
                    arcname = os.path.relpath(fp, src.parent)
                    zf.write(fp, arcname)
        else:
            zf.write(source, src.name)


def decompress_zip(source: str, output: str):
    """Extract ZIP archive."""
    with zipfile.ZipFile(source, "r") as zf:
        zf.extractall(output)


def compress_gzip(source: str, output: str, level: int = 6):
    """Compress single file with GZIP."""
    with open(source, "rb") as f_in:
        with gzip.open(output, "wb", compresslevel=level) as f_out:
            shutil.copyfileobj(f_in, f_out)


def decompress_gzip(source: str, output: str):
    """Decompress GZIP file."""
    with gzip.open(source, "rb") as f_in:
        with open(output, "wb") as f_out:
            shutil.copyfileobj(f_in, f_out)


def compress_targz(source: str, output: str, level: int = 6):
    """Compress file or directory to TAR.GZ."""
    with tarfile.open(output, f"w:gz", compresslevel=level) as tar:
        tar.add(source, arcname=Path(source).name)


def decompress_targz(source: str, output: str):
    """Extract TAR.GZ archive."""
    with tarfile.open(source, "r:gz") as tar:
        tar.extractall(output, filter="data")


def compress_bz2(source: str, output: str, level: int = 9):
    """Compress single file with BZ2."""
    with open(source, "rb") as f_in:
        with bz2.open(output, "wb", compresslevel=level) as f_out:
            shutil.copyfileobj(f_in, f_out)


def decompress_bz2(source: str, output: str):
    """Decompress BZ2 file."""
    with bz2.open(source, "rb") as f_in:
        with open(output, "wb") as f_out:
            shutil.copyfileobj(f_in, f_out)


def compress_xz(source: str, output: str, level: int = 6):
    """Compress single file with LZMA/XZ."""
    with open(source, "rb") as f_in:
        with lzma.open(output, "wb", preset=level) as f_out:
            shutil.copyfileobj(f_in, f_out)


def decompress_xz(source: str, output: str):
    """Decompress LZMA/XZ file."""
    with lzma.open(source, "rb") as f_in:
        with open(output, "wb") as f_out:
            shutil.copyfileobj(f_in, f_out)


COMPRESSORS = {
    "zip":    (compress_zip, decompress_zip, ".zip"),
    "gzip":   (compress_gzip, decompress_gzip, ".gz"),
    "gz":     (compress_gzip, decompress_gzip, ".gz"),
    "targz":  (compress_targz, decompress_targz, ".tar.gz"),
    "tgz":    (compress_targz, decompress_targz, ".tar.gz"),
    "bz2":    (compress_bz2, decompress_bz2, ".bz2"),
    "xz":     (compress_xz, decompress_xz, ".xz"),
    "lzma":   (compress_xz, decompress_xz, ".xz"),
}


def main():
    parser = argparse.ArgumentParser(
        description="File Compressor - Compress and decompress files."
    )
    sub = parser.add_subparsers(dest="command")

    # Compress
    comp = sub.add_parser("compress", aliases=["c"], help="Compress files")
    comp.add_argument("source", help="File or directory to compress")
    comp.add_argument("-o", "--output", help="Output file path")
    comp.add_argument("-f", "--format", default="zip",
                      choices=list(COMPRESSORS.keys()),
                      help="Compression format (default: zip)")
    comp.add_argument("-l", "--level", type=int, default=6,
                      help="Compression level 1-9 (default: 6)")

    # Decompress
    decomp = sub.add_parser("decompress", aliases=["d"], help="Decompress files")
    decomp.add_argument("source", help="Compressed file to extract")
    decomp.add_argument("-o", "--output", help="Output file or directory")

    # Info
    info = sub.add_parser("info", aliases=["i"], help="Show archive info")
    info.add_argument("source", help="Archive file to inspect")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(0)

    if args.command in ("compress", "c"):
        fmt = args.format.lower()
        compressor, _, ext = COMPRESSORS[fmt]

        src = Path(args.source)
        if not src.exists():
            print(f"ERROR: '{args.source}' not found.")
            sys.exit(1)

        output = args.output or f"{src.stem}{ext}"

        original_size = get_dir_size(str(src)) if src.is_dir() else src.stat().st_size

        print(f"Compressing: {src.name} ({human_size(original_size)})")
        start = time.time()
        compressor(str(src), output, args.level)
        elapsed = time.time() - start

        compressed_size = os.path.getsize(output)
        ratio = (1 - compressed_size / original_size) * 100 if original_size > 0 else 0

        print(f"Output:      {output} ({human_size(compressed_size)})")
        print(f"Ratio:       {ratio:.1f}% reduction")
        print(f"Time:        {elapsed:.2f}s")

    elif args.command in ("decompress", "d"):
        src = Path(args.source)
        if not src.exists():
            print(f"ERROR: '{args.source}' not found.")
            sys.exit(1)

        # Auto-detect format
        name = src.name.lower()
        if name.endswith(".tar.gz") or name.endswith(".tgz"):
            _, decompressor, _ = COMPRESSORS["targz"]
            default_out = "."
        elif name.endswith(".zip"):
            _, decompressor, _ = COMPRESSORS["zip"]
            default_out = "."
        elif name.endswith(".gz"):
            _, decompressor, _ = COMPRESSORS["gzip"]
            default_out = src.stem
        elif name.endswith(".bz2"):
            _, decompressor, _ = COMPRESSORS["bz2"]
            default_out = src.stem
        elif name.endswith(".xz") or name.endswith(".lzma"):
            _, decompressor, _ = COMPRESSORS["xz"]
            default_out = src.stem
        else:
            print(f"ERROR: Cannot detect format of '{src.name}'")
            sys.exit(1)

        output = args.output or default_out

        print(f"Decompressing: {src.name}")
        start = time.time()
        decompressor(str(src), output)
        elapsed = time.time() - start

        print(f"Output:        {output}")
        print(f"Time:          {elapsed:.2f}s")

    elif args.command in ("info", "i"):
        src = Path(args.source)
        if not src.exists():
            print(f"ERROR: '{args.source}' not found.")
            sys.exit(1)

        print(f"Archive:  {src.name}")
        print(f"Size:     {human_size(src.stat().st_size)}")

        if src.suffix == ".zip":
            with zipfile.ZipFile(str(src), "r") as zf:
                infos = zf.infolist()
                total_orig = sum(i.file_size for i in infos)
                total_comp = sum(i.compress_size for i in infos)
                print(f"Format:   ZIP")
                print(f"Files:    {len(infos)}")
                print(f"Original: {human_size(total_orig)}")
                print(f"Ratio:    {(1 - total_comp / total_orig) * 100:.1f}% reduction" if total_orig else "N/A")
                print(f"\nContents:")
                for i in infos[:50]:
                    print(f"  {i.filename:50s}  {human_size(i.file_size)}")
                if len(infos) > 50:
                    print(f"  ... and {len(infos) - 50} more files")
        elif src.name.endswith((".tar.gz", ".tgz")):
            with tarfile.open(str(src), "r:gz") as tar:
                members = tar.getmembers()
                print(f"Format:   TAR.GZ")
                print(f"Files:    {len(members)}")
                print(f"\nContents:")
                for m in members[:50]:
                    print(f"  {m.name:50s}  {human_size(m.size)}")
                if len(members) > 50:
                    print(f"  ... and {len(members) - 50} more entries")
        else:
            print("(Detailed info only available for ZIP and TAR.GZ)")


if __name__ == "__main__":
    main()
