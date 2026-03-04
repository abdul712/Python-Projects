# Git Repository Analyzer

Analyze git repositories to generate detailed insights on commits, contributors, code churn, file activity, and commit patterns with visual charts.

## Features

- **Commit Frequency:** Analyze commit patterns over time (daily, weekly, monthly)
- **Contributor Stats:** Top contributors by commits, lines added/removed
- **Code Churn:** Identify the most frequently changed files
- **Commit Message Analysis:** Word frequency, length statistics, and conventional commit breakdown
- **Branch Comparison:** Compare branches by commits, changes, and contributors
- **File Activity:** Track which files are most active and recently modified
- **Charts:** Matplotlib-powered visualizations (bar, line, pie charts)
- **Reports:** Export analysis results as HTML or Markdown
- **Rich Terminal UI:** Interactive menus and formatted tables

## Installation

```bash
cd git-analyzer
pip install -r requirements.txt
```

## Dependencies

- `gitpython` — Git repository access
- `matplotlib` — Chart generation
- `pandas` — Data analysis
- `questionary` — Interactive menus
- `rich` — Terminal formatting

## Usage

```bash
python3 git_analyzer.py
```

Follow the interactive menu to:
1. Select a git repository to analyze (or use current directory)
2. Choose analysis type (commits, contributors, churn, etc.)
3. Set a date range or branch
4. View results in the terminal or export charts
