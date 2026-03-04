# Text File Diff Tool

Compare two text files side-by-side with highlighted differences, interactive merge mode, directory comparison, and patch generation.

## Features

- **Side-by-Side Diff:** Color-coded comparison in the terminal
- **Inline/Unified Diff:** Standard unified diff output
- **Word-Level Diffs:** Highlight changes at the word or character level
- **Interactive Merge:** Resolve conflicts interactively, choosing left or right for each change
- **Three-Way Merge:** Merge with a common ancestor for complex scenarios
- **Directory Comparison:** Recursively compare all files in two directories
- **Patch Generation:** Generate and apply patch files
- **Ignore Options:** Ignore whitespace, case, blank lines, or comments
- **Syntax-Aware:** Highlighting respects file syntax

## Installation

```bash
cd text-diff
pip install -r requirements.txt
```

## Dependencies

- `questionary` — Interactive menus
- `rich` — Color-coded terminal output

## Usage

```bash
python3 text_diff.py
```

Follow the interactive menu to:
1. Select two files to compare
2. Choose diff mode (side-by-side, unified, word-level)
3. Enter interactive merge mode to resolve conflicts
4. Generate patch files for sharing changes
