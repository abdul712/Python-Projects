#!/usr/bin/env python3
"""
System Monitor - Comprehensive Real-Time System Monitoring Dashboard

A feature-rich terminal-based system monitor that provides real-time monitoring
of CPU, memory, disk, network, processes, and battery status with configurable
alerts and export capabilities.

Features:
- Live dashboard with multiple display modes
- CPU monitoring (per-core usage, frequency, temperature)
- Memory monitoring (RAM, swap, per-process)
- Disk monitoring (partitions, I/O rates)
- Network monitoring (interfaces, speeds, connections)
- Process manager (sort, filter, process tree)
- System information (OS, uptime, users)
- Battery monitoring (percentage, charging status)
- Configurable alerts and thresholds
- Export snapshots to JSON

Author: System Monitor CLI
License: MIT
"""

import psutil
import time
import json
import re
import platform
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional, Any
from pathlib import Path

from rich.console import Console, Group
from rich.layout import Layout
from rich.live import Live
from rich.panel import Panel
from rich.table import Table
from rich.progress import Progress, BarColumn, TextColumn
from rich.text import Text
from rich import box
from rich.align import Align
import questionary
from questionary import Style

# ============================================================================
# CONSTANTS AND CONFIGURATION
# ============================================================================

REFRESH_DEFAULT = 2  # Default refresh rate in seconds
REFRESH_MIN = 1
REFRESH_MAX = 10

# Default alert thresholds (percentage)
ALERT_CPU_THRESHOLD = 80
ALERT_MEMORY_THRESHOLD = 85
ALERT_DISK_THRESHOLD = 90

# Color ranges for visual feedback
COLOR_LOW = "green"
COLOR_MEDIUM = "yellow"
COLOR_HIGH = "red"

# Thresholds for color transitions
THRESHOLD_MEDIUM = 60
THRESHOLD_HIGH = 80

# Display modes
MODE_FULL_DASHBOARD = "Full Dashboard"
MODE_CPU_FOCUS = "CPU Focus"
MODE_MEMORY_FOCUS = "Memory Focus"
MODE_DISK_FOCUS = "Disk Focus"
MODE_NETWORK_FOCUS = "Network Focus"
MODE_PROCESS_LIST = "Process List"
MODE_QUICK_SNAPSHOT = "Quick Snapshot"

# Process table configuration
PROCESS_TOP_N = 10
PROCESS_COLUMNS = ["PID", "Name", "CPU%", "Memory%", "Status", "User"]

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

console = Console()

# ============================================================================
# UTILITY FUNCTIONS
# ============================================================================

def bytes_to_human(bytes_val: int) -> str:
    """
    Convert bytes to human-readable format (KB, MB, GB, TB).

    Args:
        bytes_val: Number of bytes to convert

    Returns:
        Human-readable string representation
    """
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if bytes_val < 1024.0:
            return f"{bytes_val:.2f} {unit}"
        bytes_val /= 1024.0
    return f"{bytes_val:.2f} PB"


def get_color_for_percentage(percentage: float) -> str:
    """
    Get color code based on percentage thresholds.

    Args:
        percentage: Value between 0-100

    Returns:
        Color string for rich formatting
    """
    if percentage >= THRESHOLD_HIGH:
        return COLOR_HIGH
    elif percentage >= THRESHOLD_MEDIUM:
        return COLOR_MEDIUM
    else:
        return COLOR_LOW


def format_uptime(boot_timestamp: float) -> str:
    """
    Format system uptime from boot timestamp.

    Args:
        boot_timestamp: Unix timestamp of system boot time

    Returns:
        Formatted uptime string (e.g., "2 days, 3:45:12")
    """
    uptime_seconds = time.time() - boot_timestamp
    uptime_delta = timedelta(seconds=int(uptime_seconds))
    days = uptime_delta.days
    hours, remainder = divmod(uptime_delta.seconds, 3600)
    minutes, seconds = divmod(remainder, 60)

    if days > 0:
        return f"{days} days, {hours:02d}:{minutes:02d}:{seconds:02d}"
    else:
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


def create_progress_bar(percentage: float, width: int = 30) -> str:
    """
    Create an ASCII progress bar with color coding.

    Args:
        percentage: Value between 0-100
        width: Width of the progress bar in characters

    Returns:
        Colored progress bar string
    """
    filled = int((percentage / 100) * width)
    bar = "█" * filled + "░" * (width - filled)
    color = get_color_for_percentage(percentage)
    return f"[{color}]{bar}[/{color}] {percentage:.1f}%"


# ============================================================================
# SYSTEM DATA COLLECTION FUNCTIONS
# ============================================================================

def get_cpu_info() -> Dict[str, Any]:
    """
    Collect comprehensive CPU information including per-core usage, frequency,
    load averages, and temperature (if available).

    Returns:
        Dictionary containing CPU metrics
    """
    cpu_percent = psutil.cpu_percent(interval=0.1)
    cpu_per_core = psutil.cpu_percent(interval=0.1, percpu=True)
    cpu_count_logical = psutil.cpu_count(logical=True)
    cpu_count_physical = psutil.cpu_count(logical=False)

    # CPU frequency (may not be available on all platforms)
    try:
        cpu_freq = psutil.cpu_freq()
        freq_info = {
            'current': cpu_freq.current if cpu_freq else 0,
            'min': cpu_freq.min if cpu_freq else 0,
            'max': cpu_freq.max if cpu_freq else 0,
        }
    except (AttributeError, NotImplementedError):
        freq_info = {'current': 0, 'min': 0, 'max': 0}

    # Load averages (Unix-like systems only)
    try:
        load_avg = psutil.getloadavg()
        load_1, load_5, load_15 = load_avg
    except (AttributeError, OSError):
        load_1, load_5, load_15 = 0, 0, 0

    # CPU temperature (platform-dependent, may require root/admin)
    temp = None
    try:
        temps = psutil.sensors_temperatures()
        if temps:
            # Try common temperature sensor names
            for name in ['coretemp', 'cpu_thermal', 'k10temp', 'zenpower']:
                if name in temps:
                    temp = temps[name][0].current
                    break
    except (AttributeError, OSError):
        pass

    return {
        'percent': cpu_percent,
        'per_core': cpu_per_core,
        'count_logical': cpu_count_logical,
        'count_physical': cpu_count_physical,
        'frequency': freq_info,
        'load_average': {'1min': load_1, '5min': load_5, '15min': load_15},
        'temperature': temp
    }


def get_memory_info() -> Dict[str, Any]:
    """
    Collect memory information including RAM and swap usage.

    Returns:
        Dictionary containing memory metrics
    """
    virtual_mem = psutil.virtual_memory()
    swap_mem = psutil.swap_memory()

    return {
        'total': virtual_mem.total,
        'available': virtual_mem.available,
        'used': virtual_mem.used,
        'percent': virtual_mem.percent,
        'swap_total': swap_mem.total,
        'swap_used': swap_mem.used,
        'swap_percent': swap_mem.percent
    }


def get_disk_info() -> List[Dict[str, Any]]:
    """
    Collect disk partition information and I/O statistics.

    Returns:
        List of dictionaries containing disk partition data
    """
    partitions = []

    # Get all disk partitions
    for partition in psutil.disk_partitions():
        try:
            usage = psutil.disk_usage(partition.mountpoint)
            partitions.append({
                'device': partition.device,
                'mountpoint': partition.mountpoint,
                'fstype': partition.fstype,
                'total': usage.total,
                'used': usage.used,
                'free': usage.free,
                'percent': usage.percent
            })
        except (PermissionError, OSError):
            # Skip partitions we can't access
            continue

    return partitions


def get_disk_io() -> Dict[str, int]:
    """
    Get disk I/O counters (read/write bytes).

    Returns:
        Dictionary with read_bytes and write_bytes
    """
    try:
        io_counters = psutil.disk_io_counters()
        return {
            'read_bytes': io_counters.read_bytes,
            'write_bytes': io_counters.write_bytes
        }
    except (AttributeError, RuntimeError):
        return {'read_bytes': 0, 'write_bytes': 0}


def get_network_info() -> Dict[str, Any]:
    """
    Collect network interface statistics and connection information.

    Returns:
        Dictionary containing network metrics
    """
    net_io = psutil.net_io_counters(pernic=True)

    interfaces = {}
    for interface, stats in net_io.items():
        interfaces[interface] = {
            'bytes_sent': stats.bytes_sent,
            'bytes_recv': stats.bytes_recv,
            'packets_sent': stats.packets_sent,
            'packets_recv': stats.packets_recv
        }

    # Get connection statistics
    try:
        connections = psutil.net_connections()
        conn_status = {}
        for conn in connections:
            status = conn.status
            conn_status[status] = conn_status.get(status, 0) + 1
    except (PermissionError, psutil.AccessDenied):
        # Requires elevated privileges on some systems
        conn_status = {}

    return {
        'interfaces': interfaces,
        'connections': conn_status
    }


def get_process_list(sort_by: str = 'cpu', top_n: int = PROCESS_TOP_N,
                    filter_pattern: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    Get list of running processes with detailed information.

    Args:
        sort_by: Sort processes by 'cpu', 'memory', 'pid', or 'name'
        top_n: Number of top processes to return
        filter_pattern: Regex pattern to filter process names

    Returns:
        List of process dictionaries
    """
    processes = []

    for proc in psutil.process_iter(['pid', 'name', 'cpu_percent', 'memory_percent',
                                     'status', 'username']):
        try:
            pinfo = proc.info

            # Apply filter if specified
            if filter_pattern:
                if not re.search(filter_pattern, pinfo['name'], re.IGNORECASE):
                    continue

            processes.append({
                'pid': pinfo['pid'],
                'name': pinfo['name'],
                'cpu_percent': pinfo['cpu_percent'] or 0,
                'memory_percent': pinfo['memory_percent'] or 0,
                'status': pinfo['status'],
                'username': pinfo['username'] or 'N/A'
            })
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            # Process terminated or access denied during iteration
            continue

    # Sort processes
    sort_keys = {
        'cpu': lambda p: p['cpu_percent'],
        'memory': lambda p: p['memory_percent'],
        'pid': lambda p: p['pid'],
        'name': lambda p: p['name'].lower()
    }

    if sort_by in sort_keys:
        processes.sort(key=sort_keys[sort_by], reverse=(sort_by in ['cpu', 'memory']))

    return processes[:top_n] if top_n > 0 else processes


def get_system_info() -> Dict[str, Any]:
    """
    Collect general system information.

    Returns:
        Dictionary containing system information
    """
    boot_time = psutil.boot_time()

    # Get logged-in users
    users = []
    try:
        for user in psutil.users():
            users.append({
                'name': user.name,
                'terminal': user.terminal,
                'host': user.host,
                'started': datetime.fromtimestamp(user.started).strftime('%Y-%m-%d %H:%M:%S')
            })
    except (AttributeError, RuntimeError):
        pass

    return {
        'os_name': platform.system(),
        'os_version': platform.version(),
        'hostname': platform.node(),
        'architecture': platform.machine(),
        'python_version': platform.python_version(),
        'boot_time': boot_time,
        'uptime': format_uptime(boot_time),
        'users': users
    }


def get_battery_info() -> Optional[Dict[str, Any]]:
    """
    Get battery information (if available on laptop).

    Returns:
        Dictionary with battery data or None if no battery present
    """
    try:
        battery = psutil.sensors_battery()
        if battery:
            return {
                'percent': battery.percent,
                'power_plugged': battery.power_plugged,
                'time_left': battery.secsleft if battery.secsleft != psutil.POWER_TIME_UNLIMITED else None
            }
    except (AttributeError, NotImplementedError):
        pass

    return None


# ============================================================================
# RENDERING FUNCTIONS
# ============================================================================

def render_cpu_panel(cpu_info: Dict[str, Any], alerts: Dict[str, float]) -> Panel:
    """
    Render CPU information panel with per-core usage bars.

    Args:
        cpu_info: CPU information dictionary
        alerts: Alert threshold configuration

    Returns:
        Rich Panel object
    """
    content = []

    # Overall CPU usage
    overall_color = get_color_for_percentage(cpu_info['percent'])
    content.append(f"[bold]Overall CPU:[/bold] [{overall_color}]{cpu_info['percent']:.1f}%[/{overall_color}]")

    # Alert if threshold exceeded
    if cpu_info['percent'] > alerts.get('cpu', ALERT_CPU_THRESHOLD):
        content.append(f"[bold red]⚠ CPU Alert: Above {alerts['cpu']}% threshold![/bold red]")

    # Per-core usage
    content.append("\n[bold]Per-Core Usage:[/bold]")
    for i, core_percent in enumerate(cpu_info['per_core']):
        bar = create_progress_bar(core_percent, width=20)
        content.append(f"Core {i:2d}: {bar}")

    # CPU frequency
    freq = cpu_info['frequency']
    if freq['current'] > 0:
        content.append(f"\n[bold]Frequency:[/bold] {freq['current']:.0f} MHz (Min: {freq['min']:.0f}, Max: {freq['max']:.0f})")

    # Load average
    load = cpu_info['load_average']
    if load['1min'] > 0:
        content.append(f"[bold]Load Avg:[/bold] {load['1min']:.2f} (1m), {load['5min']:.2f} (5m), {load['15min']:.2f} (15m)")

    # Temperature
    if cpu_info['temperature']:
        temp_color = "green" if cpu_info['temperature'] < 70 else "yellow" if cpu_info['temperature'] < 85 else "red"
        content.append(f"[bold]Temperature:[/bold] [{temp_color}]{cpu_info['temperature']:.1f}°C[/{temp_color}]")

    # CPU cores
    content.append(f"[bold]Cores:[/bold] {cpu_info['count_physical']} physical, {cpu_info['count_logical']} logical")

    return Panel("\n".join(content), title="[bold cyan]CPU Information[/bold cyan]", border_style="cyan")


def render_memory_panel(memory_info: Dict[str, Any], alerts: Dict[str, float]) -> Panel:
    """
    Render memory information panel with usage bars.

    Args:
        memory_info: Memory information dictionary
        alerts: Alert threshold configuration

    Returns:
        Rich Panel object
    """
    content = []

    # RAM usage
    mem_percent = memory_info['percent']
    mem_color = get_color_for_percentage(mem_percent)
    content.append(f"[bold]RAM Usage:[/bold] [{mem_color}]{mem_percent:.1f}%[/{mem_color}]")
    content.append(create_progress_bar(mem_percent, width=30))

    # Alert if threshold exceeded
    if mem_percent > alerts.get('memory', ALERT_MEMORY_THRESHOLD):
        content.append(f"[bold red]⚠ Memory Alert: Above {alerts['memory']}% threshold![/bold red]")

    # Memory details
    content.append(f"\n[bold]Total:[/bold] {bytes_to_human(memory_info['total'])}")
    content.append(f"[bold]Used:[/bold] {bytes_to_human(memory_info['used'])}")
    content.append(f"[bold]Available:[/bold] {bytes_to_human(memory_info['available'])}")

    # Swap usage
    if memory_info['swap_total'] > 0:
        swap_percent = memory_info['swap_percent']
        swap_color = get_color_for_percentage(swap_percent)
        content.append(f"\n[bold]Swap Usage:[/bold] [{swap_color}]{swap_percent:.1f}%[/{swap_color}]")
        content.append(create_progress_bar(swap_percent, width=30))
        content.append(f"[bold]Swap Used:[/bold] {bytes_to_human(memory_info['swap_used'])} / {bytes_to_human(memory_info['swap_total'])}")

    return Panel("\n".join(content), title="[bold green]Memory Information[/bold green]", border_style="green")


def render_disk_panel(disk_info: List[Dict[str, Any]], alerts: Dict[str, float]) -> Panel:
    """
    Render disk partitions information as a table.

    Args:
        disk_info: List of disk partition dictionaries
        alerts: Alert threshold configuration

    Returns:
        Rich Panel object
    """
    table = Table(box=box.SIMPLE, show_header=True, header_style="bold magenta")
    table.add_column("Mount Point", style="cyan")
    table.add_column("Device", style="white")
    table.add_column("FS Type", style="white")
    table.add_column("Total", justify="right")
    table.add_column("Used", justify="right")
    table.add_column("Free", justify="right")
    table.add_column("Usage %", justify="right")

    for partition in disk_info:
        usage_color = get_color_for_percentage(partition['percent'])
        alert_marker = " ⚠" if partition['percent'] > alerts.get('disk', ALERT_DISK_THRESHOLD) else ""

        table.add_row(
            partition['mountpoint'],
            partition['device'],
            partition['fstype'],
            bytes_to_human(partition['total']),
            bytes_to_human(partition['used']),
            bytes_to_human(partition['free']),
            f"[{usage_color}]{partition['percent']:.1f}%{alert_marker}[/{usage_color}]"
        )

    return Panel(table, title="[bold magenta]Disk Partitions[/bold magenta]", border_style="magenta")


def render_network_panel(network_info: Dict[str, Any], prev_network: Optional[Dict] = None,
                         interval: float = 1.0) -> Panel:
    """
    Render network interfaces and statistics.

    Args:
        network_info: Current network information
        prev_network: Previous network information for speed calculation
        interval: Time interval between measurements

    Returns:
        Rich Panel object
    """
    table = Table(box=box.SIMPLE, show_header=True, header_style="bold yellow")
    table.add_column("Interface", style="cyan")
    table.add_column("Sent", justify="right")
    table.add_column("Received", justify="right")
    table.add_column("Upload Speed", justify="right", style="green")
    table.add_column("Download Speed", justify="right", style="blue")

    for interface, stats in network_info['interfaces'].items():
        sent = bytes_to_human(stats['bytes_sent'])
        recv = bytes_to_human(stats['bytes_recv'])

        # Calculate speeds if previous data available
        if prev_network and interface in prev_network['interfaces']:
            prev_stats = prev_network['interfaces'][interface]
            upload_speed = (stats['bytes_sent'] - prev_stats['bytes_sent']) / interval
            download_speed = (stats['bytes_recv'] - prev_stats['bytes_recv']) / interval
            upload_str = f"{bytes_to_human(int(upload_speed))}/s"
            download_str = f"{bytes_to_human(int(download_speed))}/s"
        else:
            upload_str = "N/A"
            download_str = "N/A"

        table.add_row(interface, sent, recv, upload_str, download_str)

    content = [table]

    # Connection statistics
    if network_info['connections']:
        content.append("\n[bold]Active Connections:[/bold]")
        for status, count in sorted(network_info['connections'].items()):
            content.append(f"  {status}: {count}")

    return Panel(Group(*content), title="[bold yellow]Network Information[/bold yellow]", border_style="yellow")


def render_process_table(processes: List[Dict[str, Any]]) -> Panel:
    """
    Render process list as a table.

    Args:
        processes: List of process dictionaries

    Returns:
        Rich Panel object
    """
    table = Table(box=box.SIMPLE, show_header=True, header_style="bold cyan")
    table.add_column("PID", justify="right", style="cyan")
    table.add_column("Name", style="white", overflow="fold")
    table.add_column("CPU %", justify="right")
    table.add_column("Memory %", justify="right")
    table.add_column("Status", style="yellow")
    table.add_column("User", style="green")

    for proc in processes:
        cpu_color = get_color_for_percentage(proc['cpu_percent'])
        mem_color = get_color_for_percentage(proc['memory_percent'])

        table.add_row(
            str(proc['pid']),
            proc['name'][:40],  # Truncate long names
            f"[{cpu_color}]{proc['cpu_percent']:.1f}[/{cpu_color}]",
            f"[{mem_color}]{proc['memory_percent']:.1f}[/{mem_color}]",
            proc['status'],
            proc['username'][:15]
        )

    return Panel(table, title=f"[bold cyan]Top {len(processes)} Processes[/bold cyan]", border_style="cyan")


def render_system_info_panel(system_info: Dict[str, Any], battery_info: Optional[Dict]) -> Panel:
    """
    Render system information panel.

    Args:
        system_info: System information dictionary
        battery_info: Battery information or None

    Returns:
        Rich Panel object
    """
    content = []

    content.append(f"[bold]OS:[/bold] {system_info['os_name']}")
    content.append(f"[bold]Version:[/bold] {system_info['os_version']}")
    content.append(f"[bold]Hostname:[/bold] {system_info['hostname']}")
    content.append(f"[bold]Architecture:[/bold] {system_info['architecture']}")
    content.append(f"[bold]Python:[/bold] {system_info['python_version']}")
    content.append(f"[bold]Uptime:[/bold] {system_info['uptime']}")
    content.append(f"[bold]Boot Time:[/bold] {datetime.fromtimestamp(system_info['boot_time']).strftime('%Y-%m-%d %H:%M:%S')}")

    # Battery information
    if battery_info:
        status = "🔌 Charging" if battery_info['power_plugged'] else "🔋 On Battery"
        battery_color = get_color_for_percentage(100 - battery_info['percent'])  # Inverted: low battery is bad
        content.append(f"\n[bold]Battery:[/bold] [{battery_color}]{battery_info['percent']:.0f}%[/{battery_color}] {status}")

        if battery_info['time_left'] and not battery_info['power_plugged']:
            time_left_str = str(timedelta(seconds=battery_info['time_left']))
            content.append(f"[bold]Time Remaining:[/bold] {time_left_str}")

    # Logged-in users
    if system_info['users']:
        content.append("\n[bold]Logged-in Users:[/bold]")
        for user in system_info['users']:
            content.append(f"  {user['name']} @ {user['terminal']} (since {user['started']})")

    return Panel("\n".join(content), title="[bold white]System Information[/bold white]", border_style="white")


def render_header(system_info: Dict[str, Any]) -> Panel:
    """
    Render header bar with hostname, uptime, and current time.

    Args:
        system_info: System information dictionary

    Returns:
        Rich Panel object
    """
    current_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    content = f"[bold cyan]{system_info['hostname']}[/bold cyan] | Uptime: [green]{system_info['uptime']}[/green] | Time: [yellow]{current_time}[/yellow]"
    return Panel(Align.center(content), border_style="blue")


# ============================================================================
# DISPLAY MODE FUNCTIONS
# ============================================================================

def generate_full_dashboard(alerts: Dict[str, float], refresh_rate: int) -> Layout:
    """
    Generate the full dashboard layout with all panels.

    Args:
        alerts: Alert threshold configuration
        refresh_rate: Refresh rate in seconds

    Returns:
        Rich Layout object
    """
    # Collect all data
    cpu_info = get_cpu_info()
    memory_info = get_memory_info()
    disk_info = get_disk_info()
    network_info = get_network_info()
    processes = get_process_list(sort_by='cpu', top_n=5)
    system_info = get_system_info()
    battery_info = get_battery_info()

    # Create layout
    layout = Layout()
    layout.split_column(
        Layout(name="header", size=3),
        Layout(name="main", ratio=1),
        Layout(name="footer", size=12)
    )

    layout["main"].split_row(
        Layout(name="left"),
        Layout(name="right")
    )

    layout["left"].split_column(
        Layout(name="cpu"),
        Layout(name="disk")
    )

    layout["right"].split_column(
        Layout(name="memory"),
        Layout(name="network")
    )

    # Populate layout
    layout["header"].update(render_header(system_info))
    layout["cpu"].update(render_cpu_panel(cpu_info, alerts))
    layout["memory"].update(render_memory_panel(memory_info, alerts))
    layout["disk"].update(render_disk_panel(disk_info, alerts))
    layout["network"].update(render_network_panel(network_info))
    layout["footer"].update(render_process_table(processes))

    return layout


def generate_cpu_focus(alerts: Dict[str, float]) -> Panel:
    """Generate detailed CPU focus view."""
    cpu_info = get_cpu_info()
    processes = get_process_list(sort_by='cpu', top_n=10)

    content = []
    content.append(render_cpu_panel(cpu_info, alerts))
    content.append(render_process_table(processes))

    return Panel(Group(*content), title="[bold cyan]CPU Focus Mode[/bold cyan]", border_style="cyan")


def generate_memory_focus(alerts: Dict[str, float]) -> Panel:
    """Generate detailed memory focus view."""
    memory_info = get_memory_info()
    processes = get_process_list(sort_by='memory', top_n=10)

    content = []
    content.append(render_memory_panel(memory_info, alerts))
    content.append(render_process_table(processes))

    return Panel(Group(*content), title="[bold green]Memory Focus Mode[/bold green]", border_style="green")


def generate_disk_focus(alerts: Dict[str, float], disk_io_prev: Optional[Dict] = None,
                       interval: float = 1.0) -> Panel:
    """Generate detailed disk focus view with I/O rates."""
    disk_info = get_disk_info()
    disk_io = get_disk_io()

    content = []
    content.append(render_disk_panel(disk_info, alerts))

    # Show I/O rates if previous data available
    if disk_io_prev:
        read_rate = (disk_io['read_bytes'] - disk_io_prev['read_bytes']) / interval
        write_rate = (disk_io['write_bytes'] - disk_io_prev['write_bytes']) / interval

        io_text = f"\n[bold]Disk I/O Rates:[/bold]\n"
        io_text += f"Read:  [green]{bytes_to_human(int(read_rate))}/s[/green]\n"
        io_text += f"Write: [yellow]{bytes_to_human(int(write_rate))}/s[/yellow]"
        content.append(Panel(io_text, border_style="magenta"))

    return Panel(Group(*content), title="[bold magenta]Disk Focus Mode[/bold magenta]", border_style="magenta")


def generate_network_focus(prev_network: Optional[Dict] = None, interval: float = 1.0) -> Panel:
    """Generate detailed network focus view."""
    network_info = get_network_info()

    content = []
    content.append(render_network_panel(network_info, prev_network, interval))

    # Show active connections table if available
    try:
        connections = psutil.net_connections()[:20]  # Top 20 connections

        if connections:
            conn_table = Table(box=box.SIMPLE, show_header=True, header_style="bold yellow")
            conn_table.add_column("Local Address", style="cyan")
            conn_table.add_column("Remote Address", style="white")
            conn_table.add_column("Status", style="green")
            conn_table.add_column("PID", justify="right", style="yellow")

            for conn in connections:
                local = f"{conn.laddr.ip}:{conn.laddr.port}" if conn.laddr else "N/A"
                remote = f"{conn.raddr.ip}:{conn.raddr.port}" if conn.raddr else "N/A"
                status = conn.status
                pid = str(conn.pid) if conn.pid else "N/A"

                conn_table.add_row(local, remote, status, pid)

            content.append(Panel(conn_table, title="Active Connections", border_style="yellow"))
    except (PermissionError, psutil.AccessDenied):
        content.append(Panel("[yellow]⚠ Elevated privileges required to view connections[/yellow]", border_style="yellow"))

    return Panel(Group(*content), title="[bold yellow]Network Focus Mode[/bold yellow]", border_style="yellow")


def generate_process_list_view(sort_by: str = 'cpu', top_n: int = 20) -> Panel:
    """Generate process list view."""
    processes = get_process_list(sort_by=sort_by, top_n=top_n)

    total_processes = len(list(psutil.process_iter()))
    header_text = f"[bold]Total Processes:[/bold] {total_processes} | [bold]Showing:[/bold] Top {len(processes)} by {sort_by.upper()}"

    content = []
    content.append(Panel(header_text, border_style="cyan"))
    content.append(render_process_table(processes))

    return Panel(Group(*content), title="[bold cyan]Process Manager[/bold cyan]", border_style="cyan")


def generate_quick_snapshot() -> Dict[str, Any]:
    """Generate a complete snapshot of all system statistics."""
    snapshot = {
        'timestamp': datetime.now().isoformat(),
        'cpu': get_cpu_info(),
        'memory': get_memory_info(),
        'disk': get_disk_info(),
        'network': get_network_info(),
        'processes': get_process_list(top_n=20),
        'system': get_system_info(),
        'battery': get_battery_info()
    }

    return snapshot


def display_quick_snapshot():
    """Display a one-time snapshot of all statistics."""
    console.print("\n[bold cyan]System Snapshot[/bold cyan]\n", style="bold")

    alerts = {'cpu': ALERT_CPU_THRESHOLD, 'memory': ALERT_MEMORY_THRESHOLD, 'disk': ALERT_DISK_THRESHOLD}

    system_info = get_system_info()
    battery_info = get_battery_info()

    console.print(render_header(system_info))
    console.print(render_system_info_panel(system_info, battery_info))
    console.print(render_cpu_panel(get_cpu_info(), alerts))
    console.print(render_memory_panel(get_memory_info(), alerts))
    console.print(render_disk_panel(get_disk_info(), alerts))
    console.print(render_network_panel(get_network_info()))
    console.print(render_process_table(get_process_list(sort_by='cpu', top_n=10)))


# ============================================================================
# INTERACTIVE MENU AND MAIN FUNCTION
# ============================================================================

def show_welcome_banner():
    """Display welcome banner with system summary."""
    console.clear()

    banner = """
╔══════════════════════════════════════════════════════════════╗
║                                                              ║
║           SYSTEM MONITOR - Real-Time Dashboard              ║
║                                                              ║
╚══════════════════════════════════════════════════════════════╝
    """

    console.print(banner, style="bold cyan")

    # Quick system summary
    system_info = get_system_info()
    cpu_info = get_cpu_info()
    memory_info = get_memory_info()

    summary = f"""
[bold]System:[/bold] {system_info['hostname']} | {system_info['os_name']} {system_info['architecture']}
[bold]Uptime:[/bold] {system_info['uptime']}
[bold]CPU:[/bold] {cpu_info['count_logical']} cores @ {cpu_info['percent']:.1f}% usage
[bold]Memory:[/bold] {bytes_to_human(memory_info['used'])} / {bytes_to_human(memory_info['total'])} ({memory_info['percent']:.1f}% used)
    """

    console.print(Panel(summary.strip(), title="System Summary", border_style="green"))
    console.print()


def configure_alerts() -> Dict[str, float]:
    """
    Interactive alert threshold configuration.

    Returns:
        Dictionary with alert thresholds
    """
    console.print("\n[bold cyan]Configure Alert Thresholds[/bold cyan]")

    cpu_threshold = questionary.text(
        "CPU usage alert threshold (%):",
        default=str(ALERT_CPU_THRESHOLD),
        style=CUSTOM_STYLE
    ).ask()

    memory_threshold = questionary.text(
        "Memory usage alert threshold (%):",
        default=str(ALERT_MEMORY_THRESHOLD),
        style=CUSTOM_STYLE
    ).ask()

    disk_threshold = questionary.text(
        "Disk usage alert threshold (%):",
        default=str(ALERT_DISK_THRESHOLD),
        style=CUSTOM_STYLE
    ).ask()

    return {
        'cpu': float(cpu_threshold),
        'memory': float(memory_threshold),
        'disk': float(disk_threshold)
    }


def run_live_dashboard(mode: str, refresh_rate: int, alerts: Dict[str, float]):
    """
    Run the live dashboard with auto-refresh.

    Args:
        mode: Display mode selected by user
        refresh_rate: Refresh interval in seconds
        alerts: Alert threshold configuration
    """
    console.clear()
    console.print(f"\n[bold green]Starting {mode}...[/bold green]")
    console.print(f"[yellow]Refresh rate: {refresh_rate}s | Press Ctrl+C to exit[/yellow]\n")

    # Initialize state for speed calculations
    prev_network = None
    prev_disk_io = None

    try:
        with Live(console=console, refresh_per_second=1) as live:
            while True:
                # Generate display based on mode
                if mode == MODE_FULL_DASHBOARD:
                    display = generate_full_dashboard(alerts, refresh_rate)
                elif mode == MODE_CPU_FOCUS:
                    display = generate_cpu_focus(alerts)
                elif mode == MODE_MEMORY_FOCUS:
                    display = generate_memory_focus(alerts)
                elif mode == MODE_DISK_FOCUS:
                    display = generate_disk_focus(alerts, prev_disk_io, refresh_rate)
                    prev_disk_io = get_disk_io()
                elif mode == MODE_NETWORK_FOCUS:
                    display = generate_network_focus(prev_network, refresh_rate)
                    prev_network = get_network_info()
                elif mode == MODE_PROCESS_LIST:
                    display = generate_process_list_view(sort_by='cpu', top_n=30)
                else:
                    display = Panel("[red]Unknown display mode[/red]")

                live.update(display)
                time.sleep(refresh_rate)

    except KeyboardInterrupt:
        console.print("\n[yellow]Dashboard stopped by user[/yellow]")


def export_snapshot_to_file():
    """Export current system snapshot to JSON file."""
    snapshot = generate_quick_snapshot()

    # Generate filename with timestamp
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    filename = f"system_snapshot_{timestamp}.json"
    filepath = Path.cwd() / filename

    # Write to file
    with open(filepath, 'w') as f:
        json.dump(snapshot, f, indent=2, default=str)

    console.print(f"\n[bold green]✓ Snapshot exported to:[/bold green] {filepath}")
    console.print(f"[dim]File size: {filepath.stat().st_size} bytes[/dim]")


def main():
    """Main entry point for the system monitor application."""
    try:
        # Show welcome banner
        show_welcome_banner()

        # Select display mode
        mode = questionary.select(
            "Choose display mode:",
            choices=[
                MODE_FULL_DASHBOARD,
                MODE_CPU_FOCUS,
                MODE_MEMORY_FOCUS,
                MODE_DISK_FOCUS,
                MODE_NETWORK_FOCUS,
                MODE_PROCESS_LIST,
                MODE_QUICK_SNAPSHOT
            ],
            style=CUSTOM_STYLE
        ).ask()

        # Quick snapshot mode doesn't need further configuration
        if mode == MODE_QUICK_SNAPSHOT:
            display_quick_snapshot()

            if questionary.confirm("Export snapshot to JSON file?", style=CUSTOM_STYLE).ask():
                export_snapshot_to_file()
            return

        # Configure refresh rate
        refresh_rate = questionary.text(
            f"Enter refresh rate in seconds ({REFRESH_MIN}-{REFRESH_MAX}):",
            default=str(REFRESH_DEFAULT),
            style=CUSTOM_STYLE
        ).ask()

        refresh_rate = max(REFRESH_MIN, min(REFRESH_MAX, int(refresh_rate)))

        # Configure alerts
        if questionary.confirm("Configure custom alert thresholds?", default=False, style=CUSTOM_STYLE).ask():
            alerts = configure_alerts()
        else:
            alerts = {
                'cpu': ALERT_CPU_THRESHOLD,
                'memory': ALERT_MEMORY_THRESHOLD,
                'disk': ALERT_DISK_THRESHOLD
            }

        # Run the dashboard
        run_live_dashboard(mode, refresh_rate, alerts)

        # After exit, offer to save snapshot
        if questionary.confirm("\nSave current snapshot to file?", style=CUSTOM_STYLE).ask():
            export_snapshot_to_file()

        console.print("\n[bold green]Thank you for using System Monitor![/bold green]\n")

    except KeyboardInterrupt:
        console.print("\n\n[yellow]Exiting System Monitor...[/yellow]")
    except Exception as e:
        console.print(f"\n[bold red]Error:[/bold red] {str(e)}")
        raise


if __name__ == "__main__":
    main()
