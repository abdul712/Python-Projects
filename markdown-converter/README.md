# Markdown to HTML Converter

Convert Markdown files to styled HTML pages with multiple built-in themes, Pygments syntax highlighting, table of contents generation, and live preview mode.

## Features

- **Full Markdown Support:** CommonMark and GitHub-flavored Markdown (tables, task lists, fenced code)
- **5 Built-in Themes:** Choose from multiple CSS themes for styled output
- **Syntax Highlighting:** Pygments-powered code block highlighting for 100+ languages
- **Table of Contents:** Auto-generated TOC from document headings
- **Batch Conversion:** Convert multiple Markdown files at once
- **Live Preview:** Watch mode that re-converts on file changes and opens in browser
- **Template Engine:** Jinja2-based HTML templates for custom layouts
- **Metadata Support:** YAML front matter parsing

## Installation

```bash
cd markdown-converter
pip install -r requirements.txt
```

## Dependencies

- `markdown` — Markdown to HTML conversion
- `pygments` — Syntax highlighting
- `jinja2` — HTML template engine
- `questionary` — Interactive menus
- `rich` — Terminal formatting
- `beautifulsoup4` — HTML post-processing

## Usage

```bash
python3 markdown_converter.py
```

Follow the interactive menu to:
1. Select a Markdown file (or directory for batch mode)
2. Choose a theme
3. Enable/disable TOC and syntax highlighting
4. Convert and optionally preview in your browser
