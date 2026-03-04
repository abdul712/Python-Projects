#!/usr/bin/env python3
"""
Git Repository Analyzer - A comprehensive tool for analyzing git repositories

This tool provides detailed insights into repository activity, contributor statistics,
code churn, commit patterns, and much more. It uses GitPython for git operations,
matplotlib for visualizations, and rich for beautiful terminal output.

Author: Auto-generated
License: MIT
"""

import os
import sys
import json
import re
from datetime import datetime, timedelta
from pathlib import Path
from collections import Counter, defaultdict
from typing import Dict, List, Tuple, Optional, Any
import warnings

# Suppress matplotlib backend warnings
warnings.filterwarnings('ignore')

try:
    import git
    from git import Repo, GitCommandError, InvalidGitRepositoryError
except ImportError:
    print("Error: GitPython not installed. Run: pip install gitpython")
    sys.exit(1)

try:
    import matplotlib
    matplotlib.use('Agg')  # Use non-interactive backend
    import matplotlib.pyplot as plt
    import matplotlib.dates as mdates
    from matplotlib.patches import Rectangle
except ImportError:
    print("Error: matplotlib not installed. Run: pip install matplotlib")
    sys.exit(1)

try:
    import pandas as pd
except ImportError:
    print("Error: pandas not installed. Run: pip install pandas")
    sys.exit(1)

try:
    import questionary
    from questionary import Style
except ImportError:
    print("Error: questionary not installed. Run: pip install questionary")
    sys.exit(1)

try:
    from rich.console import Console
    from rich.table import Table
    from rich.panel import Panel
    from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn
    from rich.tree import Tree
    from rich.markdown import Markdown
    from rich import box
except ImportError:
    print("Error: rich not installed. Run: pip install rich")
    sys.exit(1)


# ============================================================================
# CONSTANTS AND CONFIGURATION
# ============================================================================

# Stop words for commit message analysis (common English words to exclude)
STOP_WORDS = {
    'the', 'be', 'to', 'of', 'and', 'a', 'in', 'that', 'have', 'i', 'it', 'for',
    'not', 'on', 'with', 'he', 'as', 'you', 'do', 'at', 'this', 'but', 'his', 'by',
    'from', 'they', 'we', 'say', 'her', 'she', 'or', 'an', 'will', 'my', 'one', 'all',
    'would', 'there', 'their', 'what', 'so', 'up', 'out', 'if', 'about', 'who', 'get',
    'which', 'go', 'me', 'when', 'make', 'can', 'like', 'time', 'no', 'just', 'him',
    'know', 'take', 'people', 'into', 'year', 'your', 'good', 'some', 'could', 'them',
    'see', 'other', 'than', 'then', 'now', 'look', 'only', 'come', 'its', 'over',
    'think', 'also', 'back', 'after', 'use', 'two', 'how', 'our', 'work', 'first',
    'well', 'way', 'even', 'new', 'want', 'because', 'any', 'these', 'give', 'day',
    'most', 'us', 'is', 'was', 'are', 'been', 'has', 'had', 'were', 'did', 'am'
}

# Conventional commit types (https://www.conventionalcommits.org/)
CONVENTIONAL_COMMIT_TYPES = [
    'feat', 'fix', 'docs', 'style', 'refactor', 'perf', 'test', 'build',
    'ci', 'chore', 'revert', 'merge', 'wip'
]

# File type categories for analysis
FILE_TYPE_CATEGORIES = {
    'Python': ['.py', '.pyw', '.pyx'],
    'JavaScript': ['.js', '.jsx', '.mjs'],
    'TypeScript': ['.ts', '.tsx'],
    'Java': ['.java'],
    'C/C++': ['.c', '.cpp', '.cc', '.h', '.hpp'],
    'Go': ['.go'],
    'Rust': ['.rs'],
    'Ruby': ['.rb'],
    'PHP': ['.php'],
    'HTML': ['.html', '.htm'],
    'CSS': ['.css', '.scss', '.sass', '.less'],
    'Markdown': ['.md', '.markdown'],
    'JSON': ['.json'],
    'YAML': ['.yml', '.yaml'],
    'XML': ['.xml'],
    'SQL': ['.sql'],
    'Shell': ['.sh', '.bash', '.zsh'],
}

# Custom questionary style
CUSTOM_STYLE = Style([
    ('qmark', 'fg:#673ab7 bold'),
    ('question', 'bold'),
    ('answer', 'fg:#2196f3 bold'),
    ('pointer', 'fg:#673ab7 bold'),
    ('highlighted', 'fg:#673ab7 bold'),
    ('selected', 'fg:#4caf50'),
    ('separator', 'fg:#cc5454'),
    ('instruction', ''),
    ('text', ''),
])

# Rich console instance
console = Console()


# ============================================================================
# DATA MODELS AND CACHE
# ============================================================================

class GitAnalyzerCache:
    """Cache for parsed commit data to improve performance on repeated analysis."""

    def __init__(self):
        self.commits: List[Dict[str, Any]] = []
        self.authors: Dict[str, Dict] = {}
        self.file_changes: Dict[str, Dict] = {}
        self.branches: List[Dict] = []
        self.tags: List[Dict] = []
        self.is_cached = False

    def clear(self):
        """Clear all cached data."""
        self.commits = []
        self.authors = {}
        self.file_changes = {}
        self.branches = []
        self.tags = []
        self.is_cached = False


# Global cache instance
cache = GitAnalyzerCache()


# ============================================================================
# UTILITY FUNCTIONS
# ============================================================================

def get_repo_path() -> str:
    """
    Prompt user for repository path with validation.

    Returns:
        str: Validated absolute path to git repository
    """
    default_path = os.getcwd()

    path = questionary.path(
        "Enter git repository path:",
        default=default_path,
        style=CUSTOM_STYLE
    ).ask()

    if not path:
        console.print("[red]No path provided. Exiting.[/red]")
        sys.exit(0)

    # Expand and resolve path
    path = os.path.abspath(os.path.expanduser(path))

    # Validate it's a git repository
    try:
        repo = Repo(path)
        if repo.bare:
            console.print("[red]Error: Bare repositories are not supported.[/red]")
            sys.exit(1)
        return path
    except InvalidGitRepositoryError:
        console.print(f"[red]Error: {path} is not a valid git repository.[/red]")
        sys.exit(1)
    except Exception as e:
        console.print(f"[red]Error accessing repository: {e}[/red]")
        sys.exit(1)


def load_repository(repo_path: str) -> Repo:
    """
    Load and validate a git repository.

    Args:
        repo_path: Path to the repository

    Returns:
        Repo: GitPython repository object
    """
    try:
        repo = Repo(repo_path)
        return repo
    except Exception as e:
        console.print(f"[red]Failed to load repository: {e}[/red]")
        sys.exit(1)


def parse_commits(repo: Repo, branch: Optional[str] = None,
                 since: Optional[datetime] = None,
                 until: Optional[datetime] = None,
                 author: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    Parse all commits in the repository with optional filters.

    This function iterates through all commits and extracts relevant data.
    For large repos (100k+ commits), this can take time, so we cache results.

    Args:
        repo: GitPython repository object
        branch: Branch name to analyze (None = all branches)
        since: Only commits after this date
        until: Only commits before this date
        author: Filter by author name/email

    Returns:
        List of commit dictionaries with parsed data
    """
    commits = []

    try:
        # Build git log arguments
        kwargs = {}
        if branch:
            kwargs['rev'] = branch
        else:
            kwargs['all'] = True

        if since:
            kwargs['since'] = since.isoformat()
        if until:
            kwargs['until'] = until.isoformat()
        if author:
            kwargs['author'] = author

        # Iterate through commits
        for commit in repo.iter_commits(**kwargs):
            try:
                commit_data = {
                    'hexsha': commit.hexsha,
                    'author': commit.author.name,
                    'author_email': commit.author.email,
                    'date': datetime.fromtimestamp(commit.authored_date),
                    'message': commit.message.strip(),
                    'stats': commit.stats.total,
                    'files_changed': len(commit.stats.files),
                    'insertions': commit.stats.total['insertions'],
                    'deletions': commit.stats.total['deletions'],
                    'files': list(commit.stats.files.keys()),
                    'parents': len(commit.parents),
                }
                commits.append(commit_data)
            except Exception as e:
                # Skip commits with corrupt data
                console.print(f"[yellow]Warning: Skipped commit {commit.hexsha[:7]}: {e}[/yellow]")
                continue

    except GitCommandError as e:
        console.print(f"[red]Git command error: {e}[/red]")
        return []

    return commits


def create_output_dir(repo_path: str) -> Path:
    """
    Create output directory for reports and charts.

    Args:
        repo_path: Path to the repository

    Returns:
        Path object for the output directory
    """
    output_dir = Path(repo_path) / "git_reports"
    output_dir.mkdir(exist_ok=True)
    return output_dir


def get_repo_name(repo_path: str) -> str:
    """Extract repository name from path."""
    return Path(repo_path).name


# ============================================================================
# ANALYSIS FUNCTIONS - REPOSITORY OVERVIEW
# ============================================================================

def analyze_repository_overview(repo: Repo, commits: List[Dict]) -> Dict[str, Any]:
    """
    Generate comprehensive repository overview statistics.

    Args:
        repo: GitPython repository object
        commits: List of parsed commits

    Returns:
        Dictionary with overview statistics
    """
    if not commits:
        return {
            'total_commits': 0,
            'contributors': 0,
            'branches': len(list(repo.branches)),
            'tags': len(list(repo.tags)),
        }

    # Basic stats
    total_commits = len(commits)
    contributors = len(set(c['author'] for c in commits))
    branches = len(list(repo.branches))
    tags = len(list(repo.tags))

    # Date range
    dates = [c['date'] for c in commits]
    first_commit = min(dates)
    last_commit = max(dates)

    # Active days (unique dates with commits)
    active_days = len(set(d.date() for d in dates))

    # Repository size (working directory)
    try:
        repo_size = sum(f.stat().st_size for f in Path(repo.working_dir).rglob('*') if f.is_file())
        repo_size_mb = repo_size / (1024 * 1024)
    except Exception:
        repo_size_mb = 0

    # Total lines changed
    total_insertions = sum(c['insertions'] for c in commits)
    total_deletions = sum(c['deletions'] for c in commits)

    return {
        'total_commits': total_commits,
        'contributors': contributors,
        'branches': branches,
        'tags': tags,
        'first_commit': first_commit,
        'last_commit': last_commit,
        'active_days': active_days,
        'repo_size_mb': repo_size_mb,
        'total_insertions': total_insertions,
        'total_deletions': total_deletions,
        'avg_commit_size': (total_insertions + total_deletions) / total_commits if total_commits > 0 else 0,
    }


def display_repository_overview(overview: Dict[str, Any]):
    """Display repository overview in a rich panel."""

    content = f"""
[bold cyan]Repository Statistics[/bold cyan]

[bold]Commits:[/bold] {overview['total_commits']:,}
[bold]Contributors:[/bold] {overview['contributors']}
[bold]Branches:[/bold] {overview['branches']}
[bold]Tags:[/bold] {overview['tags']}

[bold cyan]Timeline[/bold cyan]
[bold]First Commit:[/bold] {overview['first_commit'].strftime('%Y-%m-%d %H:%M:%S')}
[bold]Last Commit:[/bold] {overview['last_commit'].strftime('%Y-%m-%d %H:%M:%S')}
[bold]Active Days:[/bold] {overview['active_days']:,}

[bold cyan]Code Changes[/bold cyan]
[bold]Total Insertions:[/bold] {overview['total_insertions']:,} lines
[bold]Total Deletions:[/bold] {overview['total_deletions']:,} lines
[bold]Average Commit Size:[/bold] {overview['avg_commit_size']:.1f} lines

[bold cyan]Repository Size[/bold cyan]
[bold]Working Directory:[/bold] {overview['repo_size_mb']:.2f} MB
    """.strip()

    console.print(Panel(content, title="[bold]Repository Overview[/bold]", border_style="cyan"))


# ============================================================================
# ANALYSIS FUNCTIONS - COMMIT FREQUENCY
# ============================================================================

def analyze_commit_frequency(commits: List[Dict]) -> Dict[str, Any]:
    """
    Analyze commit frequency patterns including daily, weekly, monthly activity.

    Args:
        commits: List of parsed commits

    Returns:
        Dictionary with frequency statistics
    """
    if not commits:
        return {}

    dates = [c['date'] for c in commits]

    # Commits per day/week/month/year
    commits_by_date = Counter(d.date() for d in dates)
    commits_by_week = Counter(d.isocalendar()[:2] for d in dates)  # (year, week)
    commits_by_month = Counter((d.year, d.month) for d in dates)
    commits_by_year = Counter(d.year for d in dates)

    # Day of week analysis (0 = Monday, 6 = Sunday)
    day_names = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
    commits_by_day_of_week = Counter(d.weekday() for d in dates)
    commits_by_day_of_week_named = {day_names[k]: v for k, v in sorted(commits_by_day_of_week.items())}

    # Hour of day analysis
    commits_by_hour = Counter(d.hour for d in dates)

    # Heatmap data (hour × day of week)
    heatmap_data = defaultdict(lambda: defaultdict(int))
    for d in dates:
        heatmap_data[d.weekday()][d.hour] += 1

    # Commit streaks (consecutive days with commits)
    sorted_dates = sorted(set(d.date() for d in dates))
    current_streak = 1
    max_streak = 1

    for i in range(1, len(sorted_dates)):
        if (sorted_dates[i] - sorted_dates[i-1]).days == 1:
            current_streak += 1
            max_streak = max(max_streak, current_streak)
        else:
            current_streak = 1

    # Average commits per period
    total_days = (max(dates) - min(dates)).days + 1
    total_weeks = total_days / 7
    total_months = len(commits_by_month)

    return {
        'commits_by_date': commits_by_date,
        'commits_by_week': commits_by_week,
        'commits_by_month': commits_by_month,
        'commits_by_year': commits_by_year,
        'commits_by_day_of_week': commits_by_day_of_week_named,
        'commits_by_hour': commits_by_hour,
        'heatmap_data': heatmap_data,
        'longest_streak': max_streak,
        'avg_commits_per_day': len(commits) / total_days if total_days > 0 else 0,
        'avg_commits_per_week': len(commits) / total_weeks if total_weeks > 0 else 0,
        'avg_commits_per_month': len(commits) / total_months if total_months > 0 else 0,
        'most_active_day': max(commits_by_day_of_week_named.items(), key=lambda x: x[1])[0],
        'most_active_hour': max(commits_by_hour.items(), key=lambda x: x[1])[0],
    }


def display_commit_frequency(freq: Dict[str, Any]):
    """Display commit frequency analysis."""

    # Summary panel
    summary = f"""
[bold cyan]Frequency Statistics[/bold cyan]

[bold]Average Commits:[/bold]
  • Per Day: {freq['avg_commits_per_day']:.2f}
  • Per Week: {freq['avg_commits_per_week']:.2f}
  • Per Month: {freq['avg_commits_per_month']:.2f}

[bold]Peak Activity:[/bold]
  • Most Active Day: {freq['most_active_day']}
  • Most Active Hour: {freq['most_active_hour']}:00

[bold]Commit Streak:[/bold]
  • Longest Streak: {freq['longest_streak']} consecutive days
    """.strip()

    console.print(Panel(summary, title="[bold]Commit Frequency Analysis[/bold]", border_style="cyan"))

    # Day of week table
    table = Table(title="Commits by Day of Week", box=box.ROUNDED)
    table.add_column("Day", style="cyan", no_wrap=True)
    table.add_column("Commits", style="magenta", justify="right")
    table.add_column("Bar", style="green")

    max_commits = max(freq['commits_by_day_of_week'].values())
    for day, count in freq['commits_by_day_of_week'].items():
        bar_length = int((count / max_commits) * 40)
        bar = "█" * bar_length
        table.add_row(day, str(count), bar)

    console.print(table)

    # Hour of day table
    table = Table(title="Commits by Hour of Day", box=box.ROUNDED)
    table.add_column("Hour", style="cyan", no_wrap=True)
    table.add_column("Commits", style="magenta", justify="right")
    table.add_column("Bar", style="green")

    max_commits = max(freq['commits_by_hour'].values()) if freq['commits_by_hour'] else 1
    for hour in range(24):
        count = freq['commits_by_hour'].get(hour, 0)
        bar_length = int((count / max_commits) * 40)
        bar = "█" * bar_length
        table.add_row(f"{hour:02d}:00", str(count), bar)

    console.print(table)


# ============================================================================
# ANALYSIS FUNCTIONS - CONTRIBUTOR STATISTICS
# ============================================================================

def analyze_contributors(commits: List[Dict]) -> Dict[str, Any]:
    """
    Analyze contributor statistics including commits, lines changed, and activity.

    Args:
        commits: List of parsed commits

    Returns:
        Dictionary with contributor statistics
    """
    if not commits:
        return {}

    contributors = defaultdict(lambda: {
        'commits': 0,
        'insertions': 0,
        'deletions': 0,
        'files_changed': set(),
        'first_commit': None,
        'last_commit': None,
    })

    for commit in commits:
        author = commit['author']
        contributors[author]['commits'] += 1
        contributors[author]['insertions'] += commit['insertions']
        contributors[author]['deletions'] += commit['deletions']
        contributors[author]['files_changed'].update(commit['files'])

        if contributors[author]['first_commit'] is None:
            contributors[author]['first_commit'] = commit['date']
        else:
            contributors[author]['first_commit'] = min(contributors[author]['first_commit'], commit['date'])

        if contributors[author]['last_commit'] is None:
            contributors[author]['last_commit'] = commit['date']
        else:
            contributors[author]['last_commit'] = max(contributors[author]['last_commit'], commit['date'])

    # Convert sets to counts
    for author in contributors:
        contributors[author]['files_changed'] = len(contributors[author]['files_changed'])
        contributors[author]['total_changes'] = (contributors[author]['insertions'] +
                                                  contributors[author]['deletions'])

    # Calculate percentages
    total_commits = len(commits)
    for author in contributors:
        contributors[author]['commit_percentage'] = (contributors[author]['commits'] / total_commits) * 100

    # Sort by commits
    sorted_contributors = sorted(contributors.items(), key=lambda x: x[1]['commits'], reverse=True)

    return {
        'contributors': dict(sorted_contributors),
        'total_contributors': len(contributors),
    }


def display_contributor_stats(stats: Dict[str, Any]):
    """Display contributor statistics."""

    table = Table(title="Top Contributors", box=box.ROUNDED)
    table.add_column("Rank", style="cyan", no_wrap=True, justify="right")
    table.add_column("Author", style="yellow")
    table.add_column("Commits", style="magenta", justify="right")
    table.add_column("%", style="green", justify="right")
    table.add_column("Insertions", style="green", justify="right")
    table.add_column("Deletions", style="red", justify="right")
    table.add_column("Files", style="blue", justify="right")

    for rank, (author, data) in enumerate(list(stats['contributors'].items())[:20], 1):
        table.add_row(
            str(rank),
            author[:30],
            f"{data['commits']:,}",
            f"{data['commit_percentage']:.1f}",
            f"{data['insertions']:,}",
            f"{data['deletions']:,}",
            f"{data['files_changed']:,}",
        )

    console.print(table)

    # Show summary
    summary = f"""
[bold cyan]Contributor Summary[/bold cyan]

[bold]Total Contributors:[/bold] {stats['total_contributors']}
[bold]Top Contributor:[/bold] {list(stats['contributors'].keys())[0]}
[bold]Most Active:[/bold] {list(stats['contributors'].values())[0]['commits']:,} commits
    """.strip()

    console.print(Panel(summary, border_style="cyan"))


# ============================================================================
# ANALYSIS FUNCTIONS - CODE CHURN
# ============================================================================

def analyze_code_churn(commits: List[Dict]) -> Dict[str, Any]:
    """
    Analyze code churn: files changed most frequently, hotspots, etc.

    Args:
        commits: List of parsed commits

    Returns:
        Dictionary with code churn statistics
    """
    if not commits:
        return {}

    file_stats = defaultdict(lambda: {
        'changes': 0,
        'insertions': 0,
        'deletions': 0,
        'authors': set(),
    })

    for commit in commits:
        author = commit['author']
        for file_path in commit['files']:
            file_stats[file_path]['changes'] += 1
            file_stats[file_path]['authors'].add(author)
            # Note: Per-file stats not available in commit.stats.total
            # Using proportional distribution as approximation
            files_in_commit = len(commit['files'])
            if files_in_commit > 0:
                file_stats[file_path]['insertions'] += commit['insertions'] // files_in_commit
                file_stats[file_path]['deletions'] += commit['deletions'] // files_in_commit

    # Convert sets to counts
    for file_path in file_stats:
        file_stats[file_path]['author_count'] = len(file_stats[file_path]['authors'])
        file_stats[file_path]['authors'] = list(file_stats[file_path]['authors'])
        file_stats[file_path]['total_churn'] = (file_stats[file_path]['insertions'] +
                                                 file_stats[file_path]['deletions'])

    # Sort by different criteria
    most_changed = sorted(file_stats.items(), key=lambda x: x[1]['changes'], reverse=True)[:20]
    most_churn = sorted(file_stats.items(), key=lambda x: x[1]['total_churn'], reverse=True)[:20]
    hotspots = sorted(file_stats.items(), key=lambda x: x[1]['author_count'], reverse=True)[:20]

    return {
        'file_stats': dict(file_stats),
        'most_changed': most_changed,
        'most_churn': most_churn,
        'hotspots': hotspots,
        'total_files': len(file_stats),
    }


def display_code_churn(churn: Dict[str, Any]):
    """Display code churn analysis."""

    # Most changed files
    table = Table(title="Most Frequently Changed Files (Top 20)", box=box.ROUNDED)
    table.add_column("Rank", style="cyan", justify="right")
    table.add_column("File", style="yellow")
    table.add_column("Changes", style="magenta", justify="right")
    table.add_column("Authors", style="green", justify="right")
    table.add_column("Churn", style="red", justify="right")

    for rank, (file_path, stats) in enumerate(churn['most_changed'], 1):
        table.add_row(
            str(rank),
            file_path[:60],
            f"{stats['changes']:,}",
            str(stats['author_count']),
            f"{stats['total_churn']:,}",
        )

    console.print(table)

    # Hotspots (files changed by many authors)
    table = Table(title="Hotspots (Most Authors Per File)", box=box.ROUNDED)
    table.add_column("Rank", style="cyan", justify="right")
    table.add_column("File", style="yellow")
    table.add_column("Authors", style="magenta", justify="right")
    table.add_column("Changes", style="green", justify="right")

    for rank, (file_path, stats) in enumerate(churn['hotspots'], 1):
        table.add_row(
            str(rank),
            file_path[:60],
            str(stats['author_count']),
            f"{stats['changes']:,}",
        )

    console.print(table)


# ============================================================================
# ANALYSIS FUNCTIONS - BRANCHES
# ============================================================================

def analyze_branches(repo: Repo) -> Dict[str, Any]:
    """
    Analyze branch statistics.

    Args:
        repo: GitPython repository object

    Returns:
        Dictionary with branch statistics
    """
    branches_data = []

    for branch in repo.branches:
        try:
            commit = branch.commit
            branches_data.append({
                'name': branch.name,
                'last_commit_date': datetime.fromtimestamp(commit.authored_date),
                'last_author': commit.author.name,
                'commit_count': sum(1 for _ in repo.iter_commits(branch)),
            })
        except Exception as e:
            console.print(f"[yellow]Warning: Could not analyze branch {branch.name}: {e}[/yellow]")
            continue

    # Sort by last commit date
    branches_data.sort(key=lambda x: x['last_commit_date'], reverse=True)

    # Identify stale branches (no activity in 90 days)
    stale_threshold = datetime.now() - timedelta(days=90)
    stale_branches = [b for b in branches_data if b['last_commit_date'] < stale_threshold]

    return {
        'branches': branches_data,
        'total_branches': len(branches_data),
        'stale_branches': stale_branches,
        'stale_count': len(stale_branches),
    }


def display_branch_analysis(branch_data: Dict[str, Any]):
    """Display branch analysis."""

    table = Table(title="Repository Branches", box=box.ROUNDED)
    table.add_column("Branch", style="cyan")
    table.add_column("Last Commit", style="yellow")
    table.add_column("Last Author", style="green")
    table.add_column("Commits", style="magenta", justify="right")
    table.add_column("Status", style="white")

    stale_threshold = datetime.now() - timedelta(days=90)

    for branch in branch_data['branches']:
        status = "[red]Stale[/red]" if branch['last_commit_date'] < stale_threshold else "[green]Active[/green]"
        table.add_row(
            branch['name'],
            branch['last_commit_date'].strftime('%Y-%m-%d'),
            branch['last_author'][:30],
            f"{branch['commit_count']:,}",
            status,
        )

    console.print(table)

    summary = f"""
[bold cyan]Branch Summary[/bold cyan]

[bold]Total Branches:[/bold] {branch_data['total_branches']}
[bold]Stale Branches:[/bold] {branch_data['stale_count']} (no activity in 90+ days)
    """.strip()

    console.print(Panel(summary, border_style="cyan"))


# ============================================================================
# ANALYSIS FUNCTIONS - FILE TYPES
# ============================================================================

def analyze_file_types(repo: Repo) -> Dict[str, Any]:
    """
    Analyze file types and language distribution in the repository.

    Args:
        repo: GitPython repository object

    Returns:
        Dictionary with file type statistics
    """
    file_type_stats = Counter()
    file_count_by_type = Counter()

    # Walk through working directory
    for root, dirs, files in os.walk(repo.working_dir):
        # Skip .git directory
        if '.git' in root:
            continue

        for file in files:
            file_path = Path(root) / file
            ext = file_path.suffix.lower()

            try:
                # Count files
                file_count_by_type[ext] += 1

                # Count lines for text files
                if ext in [e for exts in FILE_TYPE_CATEGORIES.values() for e in exts]:
                    try:
                        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                            lines = sum(1 for _ in f)
                            file_type_stats[ext] += lines
                    except Exception:
                        pass
            except Exception:
                continue

    # Categorize by language
    language_stats = defaultdict(int)
    language_file_counts = defaultdict(int)

    for ext, lines in file_type_stats.items():
        for lang, extensions in FILE_TYPE_CATEGORIES.items():
            if ext in extensions:
                language_stats[lang] += lines
                language_file_counts[lang] += file_count_by_type[ext]
                break

    return {
        'file_type_stats': dict(file_type_stats),
        'file_count_by_type': dict(file_count_by_type),
        'language_stats': dict(language_stats),
        'language_file_counts': dict(language_file_counts),
        'total_files': sum(file_count_by_type.values()),
        'total_lines': sum(file_type_stats.values()),
    }


def display_file_type_analysis(file_types: Dict[str, Any]):
    """Display file type analysis."""

    table = Table(title="Language Distribution", box=box.ROUNDED)
    table.add_column("Language", style="cyan")
    table.add_column("Files", style="magenta", justify="right")
    table.add_column("Lines", style="green", justify="right")
    table.add_column("Percentage", style="yellow", justify="right")

    total_lines = file_types['total_lines']
    sorted_langs = sorted(file_types['language_stats'].items(), key=lambda x: x[1], reverse=True)

    for lang, lines in sorted_langs:
        files = file_types['language_file_counts'].get(lang, 0)
        percentage = (lines / total_lines * 100) if total_lines > 0 else 0
        table.add_row(
            lang,
            f"{files:,}",
            f"{lines:,}",
            f"{percentage:.1f}%",
        )

    console.print(table)

    summary = f"""
[bold cyan]File Type Summary[/bold cyan]

[bold]Total Files:[/bold] {file_types['total_files']:,}
[bold]Total Lines:[/bold] {file_types['total_lines']:,}
[bold]Languages:[/bold] {len(file_types['language_stats'])}
    """.strip()

    console.print(Panel(summary, border_style="cyan"))


# ============================================================================
# ANALYSIS FUNCTIONS - COMMIT MESSAGES
# ============================================================================

def analyze_commit_messages(commits: List[Dict]) -> Dict[str, Any]:
    """
    Analyze commit message patterns and conventions.

    Args:
        commits: List of parsed commits

    Returns:
        Dictionary with commit message statistics
    """
    if not commits:
        return {}

    messages = [c['message'] for c in commits]

    # Message length statistics
    message_lengths = [len(m) for m in messages]
    avg_length = sum(message_lengths) / len(message_lengths)

    # Very short messages (< 10 chars)
    short_messages = sum(1 for m in messages if len(m) < 10)

    # Empty messages
    empty_messages = sum(1 for m in messages if not m.strip())

    # Conventional commit analysis
    conventional_commits = Counter()
    for message in messages:
        # Extract type from message (e.g., "feat:", "fix:")
        match = re.match(r'^(\w+)(?:\([\w-]+\))?:', message.lower())
        if match:
            commit_type = match.group(1)
            if commit_type in CONVENTIONAL_COMMIT_TYPES:
                conventional_commits[commit_type] += 1

    # Word frequency (exclude stop words)
    all_words = []
    for message in messages:
        # Extract words, convert to lowercase
        words = re.findall(r'\b\w+\b', message.lower())
        all_words.extend([w for w in words if w not in STOP_WORDS and len(w) > 2])

    word_frequency = Counter(all_words).most_common(30)

    return {
        'total_messages': len(messages),
        'avg_length': avg_length,
        'short_messages': short_messages,
        'empty_messages': empty_messages,
        'conventional_commits': dict(conventional_commits),
        'conventional_percentage': (sum(conventional_commits.values()) / len(messages)) * 100,
        'word_frequency': word_frequency,
    }


def display_commit_message_analysis(msg_stats: Dict[str, Any]):
    """Display commit message analysis."""

    summary = f"""
[bold cyan]Commit Message Statistics[/bold cyan]

[bold]Total Commits:[/bold] {msg_stats['total_messages']:,}
[bold]Average Message Length:[/bold] {msg_stats['avg_length']:.1f} characters
[bold]Short Messages:[/bold] {msg_stats['short_messages']} (< 10 chars)
[bold]Empty Messages:[/bold] {msg_stats['empty_messages']}

[bold cyan]Conventional Commits[/bold cyan]
[bold]Following Convention:[/bold] {msg_stats['conventional_percentage']:.1f}%
    """.strip()

    console.print(Panel(summary, border_style="cyan"))

    # Conventional commit breakdown
    if msg_stats['conventional_commits']:
        table = Table(title="Conventional Commit Types", box=box.ROUNDED)
        table.add_column("Type", style="cyan")
        table.add_column("Count", style="magenta", justify="right")
        table.add_column("Percentage", style="green", justify="right")

        total = sum(msg_stats['conventional_commits'].values())
        for commit_type, count in sorted(msg_stats['conventional_commits'].items(),
                                        key=lambda x: x[1], reverse=True):
            percentage = (count / total) * 100
            table.add_row(commit_type, f"{count:,}", f"{percentage:.1f}%")

        console.print(table)

    # Word frequency
    table = Table(title="Most Common Words in Commit Messages", box=box.ROUNDED)
    table.add_column("Rank", style="cyan", justify="right")
    table.add_column("Word", style="yellow")
    table.add_column("Count", style="magenta", justify="right")

    for rank, (word, count) in enumerate(msg_stats['word_frequency'][:20], 1):
        table.add_row(str(rank), word, f"{count:,}")

    console.print(table)


# ============================================================================
# VISUALIZATION FUNCTIONS
# ============================================================================

def generate_commits_over_time_chart(commits: List[Dict], output_dir: Path, repo_name: str):
    """Generate line chart of commits over time."""

    if not commits:
        return

    df = pd.DataFrame(commits)
    df['date'] = pd.to_datetime(df['date'])
    df = df.set_index('date')

    # Resample by month
    monthly_commits = df.resample('M').size()

    plt.figure(figsize=(12, 6))
    plt.plot(monthly_commits.index, monthly_commits.values, linewidth=2, color='#2196f3')
    plt.fill_between(monthly_commits.index, monthly_commits.values, alpha=0.3, color='#2196f3')
    plt.title('Commits Over Time', fontsize=16, fontweight='bold')
    plt.xlabel('Date', fontsize=12)
    plt.ylabel('Commits', fontsize=12)
    plt.grid(True, alpha=0.3)
    plt.tight_layout()

    filename = output_dir / f"{repo_name}_commits_over_time_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
    plt.savefig(filename, dpi=150)
    plt.close()

    console.print(f"[green]✓[/green] Saved: {filename}")


def generate_contributor_pie_chart(stats: Dict[str, Any], output_dir: Path, repo_name: str):
    """Generate pie chart of contributor breakdown."""

    contributors = stats['contributors']
    if not contributors:
        return

    # Top 10 contributors + "Others"
    top_10 = list(contributors.items())[:10]
    labels = [author[:20] for author, _ in top_10]
    sizes = [data['commits'] for _, data in top_10]

    if len(contributors) > 10:
        others_commits = sum(data['commits'] for _, data in list(contributors.items())[10:])
        labels.append('Others')
        sizes.append(others_commits)

    plt.figure(figsize=(10, 8))
    colors = plt.cm.Set3(range(len(labels)))
    plt.pie(sizes, labels=labels, autopct='%1.1f%%', startangle=90, colors=colors)
    plt.title('Contributor Breakdown', fontsize=16, fontweight='bold')
    plt.axis('equal')
    plt.tight_layout()

    filename = output_dir / f"{repo_name}_contributors_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
    plt.savefig(filename, dpi=150)
    plt.close()

    console.print(f"[green]✓[/green] Saved: {filename}")


def generate_activity_heatmap(freq: Dict[str, Any], output_dir: Path, repo_name: str):
    """Generate heatmap of activity by hour and day of week."""

    heatmap_data = freq['heatmap_data']
    if not heatmap_data:
        return

    # Create matrix (7 days × 24 hours)
    day_names = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
    matrix = [[heatmap_data[day][hour] for hour in range(24)] for day in range(7)]

    plt.figure(figsize=(16, 6))
    plt.imshow(matrix, cmap='YlOrRd', aspect='auto')
    plt.colorbar(label='Commits')
    plt.yticks(range(7), day_names)
    plt.xticks(range(24), [f"{h:02d}" for h in range(24)])
    plt.xlabel('Hour of Day', fontsize=12)
    plt.ylabel('Day of Week', fontsize=12)
    plt.title('Commit Activity Heatmap', fontsize=16, fontweight='bold')
    plt.tight_layout()

    filename = output_dir / f"{repo_name}_activity_heatmap_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
    plt.savefig(filename, dpi=150)
    plt.close()

    console.print(f"[green]✓[/green] Saved: {filename}")


def generate_language_distribution_chart(file_types: Dict[str, Any], output_dir: Path, repo_name: str):
    """Generate pie chart of language distribution."""

    language_stats = file_types['language_stats']
    if not language_stats:
        return

    # Sort by lines of code
    sorted_langs = sorted(language_stats.items(), key=lambda x: x[1], reverse=True)

    # Top languages + "Others"
    top_langs = sorted_langs[:8]
    labels = [lang for lang, _ in top_langs]
    sizes = [lines for _, lines in top_langs]

    if len(sorted_langs) > 8:
        others_lines = sum(lines for _, lines in sorted_langs[8:])
        labels.append('Others')
        sizes.append(others_lines)

    plt.figure(figsize=(10, 8))
    colors = plt.cm.Paired(range(len(labels)))
    plt.pie(sizes, labels=labels, autopct='%1.1f%%', startangle=90, colors=colors)
    plt.title('Language Distribution (by LOC)', fontsize=16, fontweight='bold')
    plt.axis('equal')
    plt.tight_layout()

    filename = output_dir / f"{repo_name}_languages_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
    plt.savefig(filename, dpi=150)
    plt.close()

    console.print(f"[green]✓[/green] Saved: {filename}")


def generate_all_charts(repo: Repo, commits: List[Dict], repo_path: str):
    """Generate all visualization charts."""

    output_dir = create_output_dir(repo_path)
    repo_name = get_repo_name(repo_path)

    console.print("\n[bold cyan]Generating Charts...[/bold cyan]")

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console
    ) as progress:

        task = progress.add_task("Creating visualizations...", total=None)

        # Commits over time
        generate_commits_over_time_chart(commits, output_dir, repo_name)

        # Contributor breakdown
        contributor_stats = analyze_contributors(commits)
        generate_contributor_pie_chart(contributor_stats, output_dir, repo_name)

        # Activity heatmap
        frequency_stats = analyze_commit_frequency(commits)
        generate_activity_heatmap(frequency_stats, output_dir, repo_name)

        # Language distribution
        file_type_stats = analyze_file_types(repo)
        generate_language_distribution_chart(file_type_stats, output_dir, repo_name)

        progress.update(task, completed=True)

    console.print(f"\n[green]✓[/green] All charts saved to: {output_dir}")


# ============================================================================
# EXPORT FUNCTIONS
# ============================================================================

def export_markdown_report(repo: Repo, commits: List[Dict], repo_path: str):
    """Export comprehensive Markdown report."""

    output_dir = create_output_dir(repo_path)
    repo_name = get_repo_name(repo_path)
    filename = output_dir / f"{repo_name}_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md"

    # Gather all statistics
    overview = analyze_repository_overview(repo, commits)
    frequency = analyze_commit_frequency(commits)
    contributors = analyze_contributors(commits)
    churn = analyze_code_churn(commits)
    branches = analyze_branches(repo)
    file_types = analyze_file_types(repo)
    messages = analyze_commit_messages(commits)

    # Build Markdown report
    report = f"""# Git Repository Analysis Report

**Repository:** {repo_name}
**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
**Path:** {repo_path}

---

## Repository Overview

- **Total Commits:** {overview['total_commits']:,}
- **Contributors:** {overview['contributors']}
- **Branches:** {overview['branches']}
- **Tags:** {overview['tags']}
- **First Commit:** {overview['first_commit'].strftime('%Y-%m-%d %H:%M:%S')}
- **Last Commit:** {overview['last_commit'].strftime('%Y-%m-%d %H:%M:%S')}
- **Active Days:** {overview['active_days']:,}
- **Repository Size:** {overview['repo_size_mb']:.2f} MB

## Code Changes

- **Total Insertions:** {overview['total_insertions']:,} lines
- **Total Deletions:** {overview['total_deletions']:,} lines
- **Average Commit Size:** {overview['avg_commit_size']:.1f} lines

---

## Commit Frequency Analysis

### Summary

- **Average Commits per Day:** {frequency['avg_commits_per_day']:.2f}
- **Average Commits per Week:** {frequency['avg_commits_per_week']:.2f}
- **Average Commits per Month:** {frequency['avg_commits_per_month']:.2f}
- **Longest Commit Streak:** {frequency['longest_streak']} consecutive days
- **Most Active Day:** {frequency['most_active_day']}
- **Most Active Hour:** {frequency['most_active_hour']}:00

### Commits by Day of Week

| Day | Commits |
|-----|---------|
"""

    for day, count in frequency['commits_by_day_of_week'].items():
        report += f"| {day} | {count:,} |\n"

    report += f"""
---

## Top Contributors

| Rank | Author | Commits | % | Insertions | Deletions | Files |
|------|--------|---------|---|------------|-----------|-------|
"""

    for rank, (author, data) in enumerate(list(contributors['contributors'].items())[:20], 1):
        report += f"| {rank} | {author[:30]} | {data['commits']:,} | {data['commit_percentage']:.1f}% | {data['insertions']:,} | {data['deletions']:,} | {data['files_changed']:,} |\n"

    report += f"""
---

## Code Churn Analysis

### Most Changed Files

| Rank | File | Changes | Authors | Churn |
|------|------|---------|---------|-------|
"""

    for rank, (file_path, stats) in enumerate(churn['most_changed'][:20], 1):
        report += f"| {rank} | {file_path} | {stats['changes']:,} | {stats['author_count']} | {stats['total_churn']:,} |\n"

    report += f"""
---

## Language Distribution

| Language | Files | Lines | Percentage |
|----------|-------|-------|------------|
"""

    total_lines = file_types['total_lines']
    sorted_langs = sorted(file_types['language_stats'].items(), key=lambda x: x[1], reverse=True)

    for lang, lines in sorted_langs:
        files = file_types['language_file_counts'].get(lang, 0)
        percentage = (lines / total_lines * 100) if total_lines > 0 else 0
        report += f"| {lang} | {files:,} | {lines:,} | {percentage:.1f}% |\n"

    report += f"""
---

## Commit Message Analysis

- **Total Commits:** {messages['total_messages']:,}
- **Average Message Length:** {messages['avg_length']:.1f} characters
- **Short Messages:** {messages['short_messages']} (< 10 chars)
- **Empty Messages:** {messages['empty_messages']}
- **Following Convention:** {messages['conventional_percentage']:.1f}%

### Most Common Words

| Rank | Word | Count |
|------|------|-------|
"""

    for rank, (word, count) in enumerate(messages['word_frequency'][:20], 1):
        report += f"| {rank} | {word} | {count:,} |\n"

    report += """
---

*Report generated by Git Analyzer*
"""

    # Write to file
    with open(filename, 'w', encoding='utf-8') as f:
        f.write(report)

    console.print(f"[green]✓[/green] Markdown report saved: {filename}")


def export_json_data(repo: Repo, commits: List[Dict], repo_path: str):
    """Export all data as JSON."""

    output_dir = create_output_dir(repo_path)
    repo_name = get_repo_name(repo_path)
    filename = output_dir / f"{repo_name}_data_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"

    # Gather all statistics
    overview = analyze_repository_overview(repo, commits)
    frequency = analyze_commit_frequency(commits)
    contributors = analyze_contributors(commits)
    churn = analyze_code_churn(commits)
    branches = analyze_branches(repo)
    file_types = analyze_file_types(repo)
    messages = analyze_commit_messages(commits)

    # Convert datetime objects to strings
    def serialize_datetime(obj):
        if isinstance(obj, datetime):
            return obj.isoformat()
        raise TypeError(f"Type {type(obj)} not serializable")

    data = {
        'repository': repo_name,
        'path': repo_path,
        'generated': datetime.now().isoformat(),
        'overview': overview,
        'frequency': {k: v for k, v in frequency.items() if k not in ['commits_by_date', 'commits_by_week', 'commits_by_month', 'commits_by_year', 'heatmap_data']},
        'contributors': contributors,
        'file_types': file_types,
        'messages': messages,
    }

    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, default=serialize_datetime)

    console.print(f"[green]✓[/green] JSON data saved: {filename}")


# ============================================================================
# MAIN MENU AND INTERACTIVE FLOW
# ============================================================================

def show_banner():
    """Display welcome banner."""

    banner = """
╔═══════════════════════════════════════════════════════════════╗
║                                                               ║
║                    GIT REPOSITORY ANALYZER                    ║
║                                                               ║
║        Comprehensive Git Repository Analysis Tool            ║
║        Analyze commits, contributors, code churn & more       ║
║                                                               ║
╚═══════════════════════════════════════════════════════════════╝
    """

    console.print(banner, style="bold cyan")


def main_menu() -> str:
    """Display main menu and get user choice."""

    choices = [
        "Repository Overview",
        "Commit Frequency Analysis",
        "Contributor Statistics",
        "Code Churn Analysis",
        "Branch Analysis",
        "File Type Statistics",
        "Commit Message Analysis",
        "Generate All Charts",
        "Export Markdown Report",
        "Export JSON Data",
        "Run Complete Analysis",
        "Exit"
    ]

    choice = questionary.select(
        "What would you like to analyze?",
        choices=choices,
        style=CUSTOM_STYLE
    ).ask()

    return choice


def run_analysis(repo_path: str):
    """Main analysis orchestration function."""

    # Load repository
    repo = load_repository(repo_path)
    repo_name = get_repo_name(repo_path)

    console.print(f"\n[bold green]✓[/bold green] Loaded repository: [cyan]{repo_name}[/cyan]")

    # Parse commits with progress bar
    if not cache.is_cached:
        console.print("\n[bold cyan]Parsing commits...[/bold cyan]")

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
            console=console
        ) as progress:
            task = progress.add_task("Loading commit history...", total=None)
            commits = parse_commits(repo)
            cache.commits = commits
            cache.is_cached = True
            progress.update(task, completed=True)

        console.print(f"[green]✓[/green] Parsed {len(commits):,} commits")
    else:
        commits = cache.commits
        console.print(f"[green]✓[/green] Using cached data ({len(commits):,} commits)")

    # Main interaction loop
    while True:
        choice = main_menu()

        if choice == "Exit":
            console.print("\n[bold cyan]Thank you for using Git Analyzer![/bold cyan]")
            break

        console.print(f"\n[bold cyan]Running: {choice}[/bold cyan]\n")

        if choice == "Repository Overview":
            overview = analyze_repository_overview(repo, commits)
            display_repository_overview(overview)

        elif choice == "Commit Frequency Analysis":
            frequency = analyze_commit_frequency(commits)
            display_commit_frequency(frequency)

        elif choice == "Contributor Statistics":
            contributors = analyze_contributors(commits)
            display_contributor_stats(contributors)

        elif choice == "Code Churn Analysis":
            churn = analyze_code_churn(commits)
            display_code_churn(churn)

        elif choice == "Branch Analysis":
            branches = analyze_branches(repo)
            display_branch_analysis(branches)

        elif choice == "File Type Statistics":
            file_types = analyze_file_types(repo)
            display_file_type_analysis(file_types)

        elif choice == "Commit Message Analysis":
            messages = analyze_commit_messages(commits)
            display_commit_message_analysis(messages)

        elif choice == "Generate All Charts":
            generate_all_charts(repo, commits, repo_path)

        elif choice == "Export Markdown Report":
            export_markdown_report(repo, commits, repo_path)

        elif choice == "Export JSON Data":
            export_json_data(repo, commits, repo_path)

        elif choice == "Run Complete Analysis":
            console.print("[bold cyan]Running complete analysis...[/bold cyan]\n")

            overview = analyze_repository_overview(repo, commits)
            display_repository_overview(overview)
            console.print()

            frequency = analyze_commit_frequency(commits)
            display_commit_frequency(frequency)
            console.print()

            contributors = analyze_contributors(commits)
            display_contributor_stats(contributors)
            console.print()

            churn = analyze_code_churn(commits)
            display_code_churn(churn)
            console.print()

            branches = analyze_branches(repo)
            display_branch_analysis(branches)
            console.print()

            file_types = analyze_file_types(repo)
            display_file_type_analysis(file_types)
            console.print()

            messages = analyze_commit_messages(commits)
            display_commit_message_analysis(messages)
            console.print()

            generate_all_charts(repo, commits, repo_path)
            export_markdown_report(repo, commits, repo_path)
            export_json_data(repo, commits, repo_path)

        # Pause before returning to menu
        console.print()
        questionary.press_any_key_to_continue("Press any key to continue...").ask()
        console.clear()
        show_banner()


def main():
    """Main entry point."""

    try:
        show_banner()
        repo_path = get_repo_path()
        run_analysis(repo_path)
    except KeyboardInterrupt:
        console.print("\n\n[yellow]Analysis interrupted by user.[/yellow]")
        sys.exit(0)
    except Exception as e:
        console.print(f"\n[red]Unexpected error: {e}[/red]")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
