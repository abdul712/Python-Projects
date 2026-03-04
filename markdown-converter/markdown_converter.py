#!/usr/bin/env python3
"""Interactive Markdown to HTML converter with themes and syntax highlighting.

Converts Markdown files to styled HTML pages with multiple built-in themes,
Pygments syntax highlighting, table of contents generation, and live preview mode.
"""

import os
import re
import sys
import time
import webbrowser
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import jinja2
import markdown
import questionary
import yaml
from bs4 import BeautifulSoup
from pygments.formatters import HtmlFormatter
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table

# ============================================================================
# CONSTANTS & CONFIGURATION
# ============================================================================

# Output directory for generated HTML files (created next to script)
OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "html_output")

# Markdown extensions to enable for full GitHub-flavored support
MARKDOWN_EXTENSIONS = [
    "markdown.extensions.extra",        # Tables, fenced code, footnotes, etc.
    "markdown.extensions.codehilite",   # Syntax highlighting via Pygments
    "markdown.extensions.toc",          # Table of contents generation
    "markdown.extensions.smarty",       # Smart quotes and typography
    "markdown.extensions.sane_lists",   # Better list handling
    "markdown.extensions.nl2br",        # Newlines to <br>
    "markdown.extensions.def_list",     # Definition lists
    "markdown.extensions.abbr",         # Abbreviations
    "markdown.extensions.md_in_html",   # Markdown inside HTML blocks
    "markdown.extensions.meta",         # Metadata parsing
]

# Available Pygments syntax highlighting styles
HIGHLIGHT_STYLES = [
    "monokai",
    "github-dark",
    "dracula",
    "one-dark",
    "vs",
    "friendly",
    "tango",
    "autumn",
    "borland",
    "colorful",
    "emacs",
    "igor",
    "lovelace",
    "murphy",
    "native",
    "paraiso-dark",
    "pastie",
    "perldoc",
    "rrt",
    "solarized-dark",
    "solarized-light",
    "vim",
    "xcode",
    "zenburn",
    "default",
]

# Questionary style for consistent UI look
QUESTIONARY_STYLE = questionary.Style([
    ("qmark", "fg:cyan bold"),
    ("question", "fg:white bold"),
    ("answer", "fg:green bold"),
    ("pointer", "fg:cyan bold"),
    ("highlighted", "fg:cyan bold"),
    ("selected", "fg:green"),
])

# ============================================================================
# BUILT-IN CSS THEMES
# Each theme is a complete stylesheet handling all Markdown elements.
# ============================================================================

THEME_LIGHT = """
/* Light Theme — clean, readable, white background */
body {
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif;
    max-width: 900px; margin: 0 auto; padding: 2rem;
    line-height: 1.7; color: #24292e; background: #ffffff;
}
h1, h2, h3, h4, h5, h6 { margin-top: 1.5em; margin-bottom: 0.5em; font-weight: 600; color: #1a1a2e; }
h1 { font-size: 2em; border-bottom: 2px solid #e1e4e8; padding-bottom: 0.3em; }
h2 { font-size: 1.5em; border-bottom: 1px solid #e1e4e8; padding-bottom: 0.3em; }
a { color: #0366d6; text-decoration: none; } a:hover { text-decoration: underline; }
code { background: #f6f8fa; padding: 0.2em 0.4em; border-radius: 3px; font-size: 0.9em; }
pre { background: #f6f8fa; padding: 1rem; border-radius: 6px; overflow-x: auto; line-height: 1.5; }
pre code { background: none; padding: 0; }
blockquote { border-left: 4px solid #0366d6; margin: 1em 0; padding: 0.5em 1em; color: #6a737d; background: #f6f8fa; }
table { border-collapse: collapse; width: 100%; margin: 1em 0; }
th, td { border: 1px solid #e1e4e8; padding: 0.6em 1em; text-align: left; }
th { background: #f6f8fa; font-weight: 600; }
tr:nth-child(even) { background: #fafbfc; }
img { max-width: 100%; height: auto; display: block; margin: 1em auto; border-radius: 4px; }
hr { border: none; border-top: 2px solid #e1e4e8; margin: 2em 0; }
ul, ol { padding-left: 2em; } li { margin: 0.3em 0; }
input[type="checkbox"] { margin-right: 0.5em; }
.toc { background: #f6f8fa; border: 1px solid #e1e4e8; border-radius: 6px; padding: 1rem; margin: 1.5em 0; }
.toc h2 { margin-top: 0; font-size: 1.1em; }
.toc ul { list-style: none; padding-left: 1.2em; } .toc li { margin: 0.2em 0; }
@media print { body { max-width: 100%; padding: 1cm; } }
"""

THEME_DARK = """
/* Dark Theme — easy on the eyes, dark background */
body {
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif;
    max-width: 900px; margin: 0 auto; padding: 2rem;
    line-height: 1.7; color: #c9d1d9; background: #0d1117;
}
h1, h2, h3, h4, h5, h6 { margin-top: 1.5em; margin-bottom: 0.5em; font-weight: 600; color: #e6edf3; }
h1 { font-size: 2em; border-bottom: 2px solid #30363d; padding-bottom: 0.3em; }
h2 { font-size: 1.5em; border-bottom: 1px solid #30363d; padding-bottom: 0.3em; }
a { color: #58a6ff; text-decoration: none; } a:hover { text-decoration: underline; }
code { background: #161b22; padding: 0.2em 0.4em; border-radius: 3px; font-size: 0.9em; color: #e6edf3; }
pre { background: #161b22; padding: 1rem; border-radius: 6px; overflow-x: auto; border: 1px solid #30363d; }
pre code { background: none; padding: 0; }
blockquote { border-left: 4px solid #58a6ff; margin: 1em 0; padding: 0.5em 1em; color: #8b949e; background: #161b22; }
table { border-collapse: collapse; width: 100%; margin: 1em 0; }
th, td { border: 1px solid #30363d; padding: 0.6em 1em; text-align: left; }
th { background: #161b22; font-weight: 600; }
tr:nth-child(even) { background: #0d1117; }
img { max-width: 100%; height: auto; display: block; margin: 1em auto; border-radius: 4px; }
hr { border: none; border-top: 2px solid #30363d; margin: 2em 0; }
ul, ol { padding-left: 2em; } li { margin: 0.3em 0; }
input[type="checkbox"] { margin-right: 0.5em; }
.toc { background: #161b22; border: 1px solid #30363d; border-radius: 6px; padding: 1rem; margin: 1.5em 0; }
.toc h2 { margin-top: 0; font-size: 1.1em; color: #e6edf3; }
.toc ul { list-style: none; padding-left: 1.2em; } .toc li { margin: 0.2em 0; }
@media print { body { color: #000; background: #fff; } }
"""

THEME_GITHUB = """
/* GitHub Theme — authentic GitHub markdown rendering */
body {
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif;
    max-width: 980px; margin: 0 auto; padding: 45px;
    line-height: 1.6; color: #24292e; background: #ffffff; word-wrap: break-word;
}
h1, h2, h3, h4, h5, h6 { margin-top: 24px; margin-bottom: 16px; font-weight: 600; line-height: 1.25; }
h1 { font-size: 2em; border-bottom: 1px solid #eaecef; padding-bottom: 0.3em; }
h2 { font-size: 1.5em; border-bottom: 1px solid #eaecef; padding-bottom: 0.3em; }
h3 { font-size: 1.25em; } h4 { font-size: 1em; } h5 { font-size: 0.875em; } h6 { font-size: 0.85em; color: #6a737d; }
a { color: #0366d6; text-decoration: none; } a:hover { text-decoration: underline; }
code { background-color: rgba(27,31,35,0.05); padding: 0.2em 0.4em; margin: 0; font-size: 85%; border-radius: 3px; font-family: SFMono-Regular, Consolas, monospace; }
pre { padding: 16px; overflow: auto; font-size: 85%; line-height: 1.45; background-color: #f6f8fa; border-radius: 6px; }
pre code { background: transparent; padding: 0; margin: 0; font-size: 100%; }
blockquote { padding: 0 1em; color: #6a737d; border-left: 0.25em solid #dfe2e5; margin: 0 0 16px 0; }
table { display: block; width: 100%; overflow: auto; border-spacing: 0; border-collapse: collapse; margin: 1em 0; }
th, td { padding: 6px 13px; border: 1px solid #dfe2e5; }
th { font-weight: 600; background: #f6f8fa; }
tr:nth-child(2n) { background-color: #f6f8fa; }
img { max-width: 100%; box-sizing: border-box; }
hr { height: 0.25em; padding: 0; margin: 24px 0; background-color: #e1e4e8; border: 0; }
ul, ol { padding-left: 2em; } li + li { margin-top: 0.25em; }
input[type="checkbox"] { margin: 0 0.2em 0.25em -1.6em; vertical-align: middle; }
.toc { background: #f6f8fa; border: 1px solid #e1e4e8; border-radius: 6px; padding: 1rem 1.5rem; margin: 1.5em 0; }
.toc h2 { margin-top: 0; font-size: 1.1em; border: none; }
.toc ul { list-style: none; padding-left: 1.2em; } .toc li { margin: 0.2em 0; }
@media print { body { max-width: 100%; padding: 1cm; } }
"""

THEME_ACADEMIC = """
/* Academic Theme — serif fonts, print-optimized, professional */
body {
    font-family: 'Georgia', 'Times New Roman', Times, serif;
    max-width: 800px; margin: 0 auto; padding: 2.5rem;
    line-height: 1.8; color: #333333; background: #fffff8; font-size: 1.05rem;
}
h1, h2, h3, h4, h5, h6 { font-family: 'Palatino Linotype', 'Book Antiqua', Palatino, serif; margin-top: 1.8em; margin-bottom: 0.6em; color: #1a1a1a; }
h1 { font-size: 2.2em; text-align: center; border-bottom: 2px solid #333; padding-bottom: 0.4em; margin-bottom: 1em; }
h2 { font-size: 1.6em; border-bottom: 1px solid #999; padding-bottom: 0.2em; }
h3 { font-size: 1.3em; font-style: italic; }
a { color: #0055a4; text-decoration: none; border-bottom: 1px dotted #0055a4; } a:hover { border-bottom-style: solid; }
code { background: #f0ede6; padding: 0.15em 0.35em; border-radius: 2px; font-size: 0.88em; font-family: 'Courier New', monospace; }
pre { background: #f0ede6; padding: 1.2rem; border-radius: 4px; border-left: 4px solid #999; overflow-x: auto; line-height: 1.5; }
pre code { background: none; padding: 0; }
blockquote { border-left: 3px solid #666; margin: 1.5em 0; padding: 0.5em 1.5em; font-style: italic; color: #555; background: #f9f7f1; }
table { border-collapse: collapse; width: 100%; margin: 1.5em 0; font-size: 0.95em; }
th, td { border: 1px solid #999; padding: 0.5em 0.8em; text-align: left; }
th { background: #f0ede6; font-weight: bold; font-variant: small-caps; }
tr:nth-child(even) { background: #f9f7f1; }
img { max-width: 100%; height: auto; display: block; margin: 1.5em auto; }
hr { border: none; border-top: 1px solid #999; margin: 2.5em 0; }
ul, ol { padding-left: 2em; } li { margin: 0.4em 0; }
.toc { background: #f9f7f1; border: 1px solid #ccc; border-radius: 4px; padding: 1rem 1.5rem; margin: 2em 0; }
.toc h2 { margin-top: 0; font-size: 1.1em; text-align: left; border: none; font-style: normal; }
.toc ul { list-style: none; padding-left: 1em; } .toc li { margin: 0.2em 0; }
sup { font-size: 0.75em; } /* Footnote references */
@media print { body { max-width: 100%; padding: 1.5cm; font-size: 11pt; } h1 { page-break-before: always; } pre { white-space: pre-wrap; } }
"""

THEME_MINIMAL = """
/* Minimal Theme — clean essentials, no distractions */
body {
    font-family: system-ui, -apple-system, sans-serif;
    max-width: 720px; margin: 0 auto; padding: 2rem;
    line-height: 1.6; color: #222; background: #fff;
}
h1, h2, h3, h4, h5, h6 { margin-top: 1.5em; margin-bottom: 0.5em; font-weight: 700; }
h1 { font-size: 1.8em; } h2 { font-size: 1.4em; } h3 { font-size: 1.15em; }
a { color: #0055cc; }
code { background: #f5f5f5; padding: 0.15em 0.3em; border-radius: 3px; font-size: 0.9em; }
pre { background: #f5f5f5; padding: 1rem; border-radius: 4px; overflow-x: auto; }
pre code { background: none; padding: 0; }
blockquote { border-left: 3px solid #ccc; margin: 1em 0; padding: 0.5em 1em; color: #666; }
table { border-collapse: collapse; width: 100%; margin: 1em 0; }
th, td { border: 1px solid #ddd; padding: 0.5em; text-align: left; }
th { background: #f5f5f5; font-weight: 600; }
img { max-width: 100%; }
hr { border: none; border-top: 1px solid #ddd; margin: 2em 0; }
.toc { border: 1px solid #eee; padding: 1rem; margin: 1em 0; }
.toc h2 { margin-top: 0; font-size: 1em; }
.toc ul { list-style: none; padding-left: 1em; }
@media print { body { max-width: 100%; padding: 1cm; } }
"""

# Map theme names to their CSS content
THEMES = {
    "Light": THEME_LIGHT,
    "Dark": THEME_DARK,
    "GitHub": THEME_GITHUB,
    "Academic": THEME_ACADEMIC,
    "Minimal": THEME_MINIMAL,
}


# ============================================================================
# HTML TEMPLATE (Jinja2)
# ============================================================================

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <meta name="generator" content="Markdown Converter">
    {% if metadata.get('author') %}<meta name="author" content="{{ metadata.author }}">{% endif %}
    {% if metadata.get('date') %}<meta name="date" content="{{ metadata.date }}">{% endif %}
    {% if metadata.get('tags') %}<meta name="keywords" content="{{ metadata.tags | join(', ') }}">{% endif %}
    <title>{{ metadata.get('title', 'Converted Document') }}</title>
    <style>
{{ theme_css }}
    </style>
    <style>
{{ highlight_css }}
    </style>
    {% if custom_css %}
    <style>
{{ custom_css }}
    </style>
    {% endif %}
</head>
<body>
    {% if metadata.get('title') and metadata.title not in content %}
    <h1>{{ metadata.title }}</h1>
    {% endif %}
    {% if metadata.get('author') or metadata.get('date') %}
    <p style="text-align: center; color: #666; font-style: italic;">
        {% if metadata.get('author') %}By {{ metadata.author }}{% endif %}
        {% if metadata.get('author') and metadata.get('date') %} | {% endif %}
        {% if metadata.get('date') %}{{ metadata.date }}{% endif %}
    </p>
    {% endif %}
    {{ content }}
</body>
</html>
"""


# ============================================================================
# CONSOLE SETUP
# ============================================================================

console = Console()


# ============================================================================
# UTILITY FUNCTIONS
# ============================================================================


def show_banner() -> None:
    """Display the welcome banner with tool description."""
    banner_text = (
        "\n  MARKDOWN TO HTML CONVERTER\n"
        "  Professional document conversion with themes\n"
    )
    console.print(Panel(banner_text, style="bold cyan", border_style="cyan"))


def extract_frontmatter(content: str) -> Tuple[Dict, str]:
    """Extract YAML frontmatter metadata from the top of a markdown file.

    Frontmatter is delimited by --- on its own line at the start of the file.
    Returns the metadata dict and the remaining markdown content.

    Args:
        content: Raw markdown file content.

    Returns:
        Tuple of (metadata dict, content without frontmatter).
    """
    # Match YAML block between --- delimiters at the start of content
    frontmatter_pattern = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.DOTALL)
    match = frontmatter_pattern.match(content)

    metadata: Dict = {}
    if match:
        try:
            metadata = yaml.safe_load(match.group(1)) or {}
            # Strip the frontmatter from content so it's not rendered as markdown
            content = content[match.end():]
        except yaml.YAMLError as e:
            console.print(f"[yellow]Warning: Failed to parse frontmatter: {e}[/yellow]")

    return metadata, content


def get_highlight_css(style_name: str) -> str:
    """Generate Pygments CSS for the given syntax highlighting style.

    Args:
        style_name: Name of a Pygments style (e.g., 'monokai', 'github-dark').

    Returns:
        CSS string for .codehilite class, or empty string on failure.
    """
    try:
        formatter = HtmlFormatter(style=style_name)
        return formatter.get_style_defs(".codehilite")
    except Exception as e:
        console.print(f"[yellow]Warning: Style '{style_name}' not found, using default: {e}[/yellow]")
        # Fall back to default Pygments style
        formatter = HtmlFormatter(style="default")
        return formatter.get_style_defs(".codehilite")


def get_file_size_str(file_path: Path) -> str:
    """Format file size in human-readable units.

    Args:
        file_path: Path to the file.

    Returns:
        Formatted string like '12.5 KB' or '3.2 MB'.
    """
    size = file_path.stat().st_size
    for unit in ["B", "KB", "MB", "GB"]:
        if size < 1024.0:
            return f"{size:.1f} {unit}"
        size /= 1024.0
    return f"{size:.1f} TB"


def find_markdown_files(directory: Path, recursive: bool = False) -> List[Path]:
    """Find all .md files in a directory.

    Args:
        directory: Directory path to search.
        recursive: If True, search subdirectories too.

    Returns:
        List of Path objects pointing to markdown files.
    """
    pattern = "**/*.md" if recursive else "*.md"
    return sorted(directory.glob(pattern))


# ============================================================================
# CORE CONVERSION ENGINE
# ============================================================================


def convert_markdown_to_html(
    md_content: str,
    theme: str,
    highlight_style: str,
    enable_toc: bool,
    toc_depth: int = 6,
    custom_css: str = "",
) -> str:
    """Convert raw markdown content to a complete, self-contained HTML document.

    Processes frontmatter, applies markdown extensions, generates TOC if enabled,
    wraps everything in the Jinja2 HTML template with the selected theme CSS.

    Args:
        md_content: Raw markdown text (may include YAML frontmatter).
        theme: Theme name from THEMES dict or 'Custom'.
        highlight_style: Pygments style name for code block highlighting.
        enable_toc: Whether to generate a table of contents from headings.
        toc_depth: Maximum heading depth for TOC (1-6).
        custom_css: Optional extra CSS to inject into the page.

    Returns:
        Complete HTML5 document as a string.
    """
    # Step 1: Extract YAML frontmatter metadata
    metadata, content = extract_frontmatter(md_content)

    # Step 2: Configure markdown extensions
    extension_configs = {
        "markdown.extensions.codehilite": {
            "css_class": "codehilite",
            "linenums": False,
        },
        "markdown.extensions.toc": {
            "toc_depth": f"1-{toc_depth}",
        },
    }

    # Step 3: Convert markdown to HTML fragment
    md = markdown.Markdown(
        extensions=MARKDOWN_EXTENSIONS,
        extension_configs=extension_configs,
    )
    html_content = md.convert(content)

    # Step 4: Prepend table of contents if enabled and headings exist
    if enable_toc and hasattr(md, "toc") and md.toc:
        toc_html = f'<div class="toc"><h2>Table of Contents</h2>{md.toc}</div>'
        html_content = toc_html + html_content

    # Step 5: Look up theme CSS
    theme_css = THEMES.get(theme, THEME_LIGHT)

    # Step 6: Generate syntax highlighting CSS
    highlight_css = get_highlight_css(highlight_style)

    # Step 7: Render final HTML document via Jinja2 template
    template = jinja2.Template(HTML_TEMPLATE)
    final_html = template.render(
        content=html_content,
        metadata=metadata,
        theme_css=theme_css,
        highlight_css=highlight_css,
        custom_css=custom_css,
    )

    return final_html


# ============================================================================
# FILE CONVERSION FUNCTIONS
# ============================================================================


def convert_single_file(
    input_file: Path,
    output_dir: Path,
    theme: str,
    highlight_style: str,
    enable_toc: bool,
    toc_depth: int,
    custom_css: str = "",
    open_browser: bool = False,
) -> bool:
    """Convert a single markdown file to HTML and save it.

    Args:
        input_file: Path to the .md file to convert.
        output_dir: Directory where the .html file will be saved.
        theme: CSS theme name.
        highlight_style: Pygments style for code blocks.
        enable_toc: Whether to include a table of contents.
        toc_depth: Max heading depth for TOC.
        custom_css: Optional extra CSS.
        open_browser: If True, open the output file in the default browser.

    Returns:
        True if conversion succeeded, False otherwise.
    """
    try:
        # Read the markdown source file
        with open(input_file, "r", encoding="utf-8") as f:
            md_content = f.read()

        # Convert to HTML
        html_content = convert_markdown_to_html(
            md_content, theme, highlight_style, enable_toc, toc_depth, custom_css
        )

        # Ensure output directory exists
        output_dir.mkdir(parents=True, exist_ok=True)

        # Write the HTML file with same stem name
        output_file = output_dir / f"{input_file.stem}.html"
        with open(output_file, "w", encoding="utf-8") as f:
            f.write(html_content)

        console.print(f"  [green]>[/green] Converted: {input_file.name} -> {output_file.name}")
        console.print(f"    [dim]Size: {get_file_size_str(output_file)}[/dim]")

        # Open in browser if requested
        if open_browser:
            webbrowser.open(f"file://{output_file.absolute()}")
            console.print("    [dim]Opened in browser[/dim]")

        return True

    except UnicodeDecodeError:
        console.print(f"  [red]x[/red] Encoding error reading {input_file.name} — try saving as UTF-8")
        return False
    except Exception as e:
        console.print(f"  [red]x[/red] Failed to convert {input_file.name}: {e}")
        return False


def convert_batch(
    input_dir: Path,
    output_dir: Path,
    recursive: bool,
    theme: str,
    highlight_style: str,
    enable_toc: bool,
    toc_depth: int,
    custom_css: str = "",
) -> Tuple[int, int]:
    """Convert all markdown files in a directory to HTML.

    Args:
        input_dir: Directory containing .md files.
        output_dir: Base output directory for .html files.
        recursive: If True, search subdirectories.
        theme: CSS theme name.
        highlight_style: Pygments style.
        enable_toc: Include table of contents.
        toc_depth: TOC heading depth.
        custom_css: Optional extra CSS.

    Returns:
        Tuple of (successful_count, failed_count).
    """
    md_files = find_markdown_files(input_dir, recursive)

    if not md_files:
        console.print(f"[yellow]No markdown files found in {input_dir}[/yellow]")
        return 0, 0

    console.print(f"\n[cyan]Found {len(md_files)} markdown file(s)[/cyan]\n")

    successful = 0
    failed = 0

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        task = progress.add_task("[cyan]Converting files...", total=len(md_files))

        for md_file in md_files:
            # Preserve subdirectory structure in output when recursive
            if recursive:
                rel_path = md_file.relative_to(input_dir)
                file_output_dir = output_dir / rel_path.parent
            else:
                file_output_dir = output_dir

            if convert_single_file(
                md_file, file_output_dir, theme, highlight_style,
                enable_toc, toc_depth, custom_css, False
            ):
                successful += 1
            else:
                failed += 1

            progress.advance(task)

    return successful, failed


# ============================================================================
# LIVE PREVIEW (WATCH MODE)
# ============================================================================


def watch_file(
    input_file: Path,
    output_dir: Path,
    theme: str,
    highlight_style: str,
    enable_toc: bool,
    toc_depth: int,
    custom_css: str = "",
) -> None:
    """Watch a markdown file for changes and auto-regenerate HTML.

    Polls the file's modification time every second and reconverts when
    it changes. Opens the output in the browser on first conversion.

    Args:
        input_file: Path to the .md file to watch.
        output_dir: Output directory for HTML.
        theme: CSS theme name.
        highlight_style: Pygments style.
        enable_toc: Include TOC.
        toc_depth: TOC depth.
        custom_css: Optional extra CSS.
    """
    console.print(f"\n[cyan]Watching {input_file.name} for changes...[/cyan]")
    console.print("[dim]Press Ctrl+C to stop[/dim]\n")

    # Initial conversion — open in browser on first run
    convert_single_file(
        input_file, output_dir, theme, highlight_style,
        enable_toc, toc_depth, custom_css, True
    )

    last_modified = input_file.stat().st_mtime

    try:
        while True:
            time.sleep(1)
            current_modified = input_file.stat().st_mtime

            if current_modified != last_modified:
                console.print(f"\n[yellow]Change detected! Regenerating...[/yellow]")
                convert_single_file(
                    input_file, output_dir, theme, highlight_style,
                    enable_toc, toc_depth, custom_css, False
                )
                output_file = output_dir / f"{input_file.stem}.html"
                console.print(f"[green]Updated: {output_file.name}[/green]\n")
                last_modified = current_modified

    except KeyboardInterrupt:
        console.print("\n[cyan]Stopped watching file.[/cyan]")


# ============================================================================
# INTERACTIVE UI HELPERS
# ============================================================================


def select_theme_interactive() -> Tuple[str, str]:
    """Prompt user to select a CSS theme.

    Returns:
        Tuple of (theme_name, custom_css_content).
    """
    theme_choices = [
        questionary.Choice("Light — Clean and readable", value="Light"),
        questionary.Choice("Dark — Easy on the eyes", value="Dark"),
        questionary.Choice("GitHub — Authentic GitHub style", value="GitHub"),
        questionary.Choice("Academic — Serif, print-friendly", value="Academic"),
        questionary.Choice("Minimal — Bare essentials", value="Minimal"),
        questionary.Choice("Custom — Provide your own CSS file", value="Custom"),
    ]

    theme = questionary.select(
        "Select theme:", choices=theme_choices, style=QUESTIONARY_STYLE
    ).ask()

    if theme is None:
        return "Light", ""

    custom_css = ""
    if theme == "Custom":
        css_path = questionary.text(
            "Enter path to custom CSS file:",
            style=QUESTIONARY_STYLE,
        ).ask()
        if css_path and Path(css_path).exists():
            with open(css_path, "r") as f:
                custom_css = f.read()
            # Use Light as the base, custom CSS overrides
            theme = "Light"
        else:
            console.print("[yellow]CSS file not found, falling back to Light theme[/yellow]")
            theme = "Light"

    return theme, custom_css


def configure_toc_interactive() -> Tuple[bool, int]:
    """Prompt user to configure table of contents settings.

    Returns:
        Tuple of (enable_toc, toc_depth).
    """
    enable_toc = questionary.confirm(
        "Generate Table of Contents?", default=True, style=QUESTIONARY_STYLE
    ).ask()

    toc_depth = 6
    if enable_toc:
        depth_str = questionary.select(
            "Max heading depth for TOC:",
            choices=["2", "3", "4", "5", "6"],
            default="6",
            style=QUESTIONARY_STYLE,
        ).ask()
        if depth_str:
            toc_depth = int(depth_str)

    return enable_toc if enable_toc is not None else False, toc_depth


def show_settings_summary(
    mode: str, theme: str, highlight_style: str,
    enable_toc: bool, toc_depth: int,
    input_path: Path, output_dir: Path,
) -> None:
    """Display a summary table of all conversion settings before proceeding.

    Args:
        mode: Conversion mode name.
        theme: Selected theme.
        highlight_style: Selected Pygments style.
        enable_toc: Whether TOC is enabled.
        toc_depth: TOC heading depth.
        input_path: Input file or directory.
        output_dir: Output directory.
    """
    table = Table(title="Conversion Settings", show_header=False, border_style="cyan")
    table.add_column("Setting", style="cyan")
    table.add_column("Value", style="white")

    table.add_row("Mode", mode)
    table.add_row("Input", str(input_path))
    table.add_row("Output", str(output_dir))
    table.add_row("Theme", theme)
    table.add_row("Highlighting", highlight_style)
    toc_label = f"Yes (depth: h1-h{toc_depth})" if enable_toc else "No"
    table.add_row("Table of Contents", toc_label)

    console.print()
    console.print(table)
    console.print()


def show_results_summary(successful: int, failed: int, output_dir: Path) -> None:
    """Display conversion results panel.

    Args:
        successful: Count of successful conversions.
        failed: Count of failed conversions.
        output_dir: Where output files were saved.
    """
    panel_content = (
        f"[green]Successful:[/green] {successful}\n"
        f"[red]Failed:[/red]     {failed}\n"
        f"[cyan]Output:[/cyan]     {output_dir.absolute()}"
    )
    border = "green" if failed == 0 else "yellow"
    console.print()
    console.print(Panel(panel_content, title="Results", border_style=border))


# ============================================================================
# MAIN FUNCTION
# ============================================================================


def main() -> None:
    """Main entry point — interactive menu for markdown conversion."""
    try:
        show_banner()

        # Step 1: Choose conversion mode
        mode = questionary.select(
            "Select conversion mode:",
            choices=[
                "Single File Conversion",
                "Batch Conversion (directory)",
                "Live Preview Mode (watch for changes)",
            ],
            style=QUESTIONARY_STYLE,
        ).ask()
        if mode is None:
            print("Cancelled.")
            return

        output_dir = Path(OUTPUT_DIR)

        # --------------- Single File Mode ---------------
        if mode == "Single File Conversion":
            file_path = questionary.text(
                "Enter path to markdown file:",
                validate=lambda p: os.path.isfile(p) or "File not found",
                style=QUESTIONARY_STYLE,
            ).ask()
            if not file_path:
                return
            input_file = Path(file_path)

            theme, custom_css = select_theme_interactive()
            highlight_style = questionary.select(
                "Select syntax highlighting style:",
                choices=HIGHLIGHT_STYLES,
                default="monokai",
                style=QUESTIONARY_STYLE,
            ).ask() or "monokai"
            enable_toc, toc_depth = configure_toc_interactive()

            show_settings_summary(
                "Single File", theme, highlight_style,
                enable_toc, toc_depth, input_file, output_dir
            )

            proceed = questionary.confirm(
                "Proceed with conversion?", default=True, style=QUESTIONARY_STYLE
            ).ask()
            if not proceed:
                console.print("[yellow]Cancelled.[/yellow]")
                return

            open_browser = questionary.confirm(
                "Open in browser after conversion?", default=True, style=QUESTIONARY_STYLE
            ).ask() or False

            success = convert_single_file(
                input_file, output_dir, theme, highlight_style,
                enable_toc, toc_depth, custom_css, open_browser
            )
            show_results_summary(1 if success else 0, 0 if success else 1, output_dir)

        # --------------- Batch Mode ---------------
        elif mode == "Batch Conversion (directory)":
            dir_path = questionary.text(
                "Enter path to directory with .md files:",
                validate=lambda p: os.path.isdir(p) or "Directory not found",
                style=QUESTIONARY_STYLE,
            ).ask()
            if not dir_path:
                return
            input_dir = Path(dir_path)

            recursive = questionary.confirm(
                "Search subdirectories recursively?", default=False, style=QUESTIONARY_STYLE
            ).ask() or False

            theme, custom_css = select_theme_interactive()
            highlight_style = questionary.select(
                "Select syntax highlighting style:",
                choices=HIGHLIGHT_STYLES,
                default="monokai",
                style=QUESTIONARY_STYLE,
            ).ask() or "monokai"
            enable_toc, toc_depth = configure_toc_interactive()

            mode_label = f"Batch ({'recursive' if recursive else 'flat'})"
            show_settings_summary(
                mode_label, theme, highlight_style,
                enable_toc, toc_depth, input_dir, output_dir
            )

            proceed = questionary.confirm(
                "Proceed with batch conversion?", default=True, style=QUESTIONARY_STYLE
            ).ask()
            if not proceed:
                console.print("[yellow]Cancelled.[/yellow]")
                return

            successful, failed = convert_batch(
                input_dir, output_dir, recursive, theme, highlight_style,
                enable_toc, toc_depth, custom_css
            )
            show_results_summary(successful, failed, output_dir)

        # --------------- Live Preview Mode ---------------
        elif mode == "Live Preview Mode (watch for changes)":
            file_path = questionary.text(
                "Enter path to markdown file to watch:",
                validate=lambda p: os.path.isfile(p) or "File not found",
                style=QUESTIONARY_STYLE,
            ).ask()
            if not file_path:
                return
            input_file = Path(file_path)

            theme, custom_css = select_theme_interactive()
            highlight_style = questionary.select(
                "Select syntax highlighting style:",
                choices=HIGHLIGHT_STYLES,
                default="monokai",
                style=QUESTIONARY_STYLE,
            ).ask() or "monokai"
            enable_toc, toc_depth = configure_toc_interactive()

            show_settings_summary(
                "Live Preview", theme, highlight_style,
                enable_toc, toc_depth, input_file, output_dir
            )

            watch_file(
                input_file, output_dir, theme, highlight_style,
                enable_toc, toc_depth, custom_css
            )

    except KeyboardInterrupt:
        console.print("\n\n[yellow]Operation cancelled.[/yellow]")
        sys.exit(0)
    except Exception as e:
        console.print(f"\n[red]Error: {e}[/red]")
        sys.exit(1)


if __name__ == "__main__":
    main()
