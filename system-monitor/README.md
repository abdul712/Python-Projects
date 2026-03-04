# System Monitor Dashboard

A real-time terminal dashboard for monitoring CPU, memory, disk, network, processes, and battery status with configurable alerts and export capabilities.

## Features

- **Live Dashboard:** Multiple display modes with configurable refresh rate
- **CPU Monitoring:** Per-core usage, frequency, and temperature (where supported)
- **Memory Monitoring:** RAM and swap usage, per-process memory breakdown
- **Disk Monitoring:** Partition usage and I/O rates
- **Network Monitoring:** Interface speeds, connections, and throughput
- **Process Manager:** Sort and filter processes, view process trees
- **System Info:** OS details, uptime, logged-in users
- **Battery Status:** Percentage, charging status, time remaining
- **Alerts:** Configurable thresholds for CPU, memory, and disk usage
- **Export:** Snapshot system state to JSON

## Installation

```bash
cd system-monitor
pip install -r requirements.txt
```

## Dependencies

- `psutil` — System and process monitoring
- `rich` — Terminal dashboard rendering
- `questionary` — Interactive menus

## Usage

```bash
python3 system_monitor.py
```

Follow the interactive menu to:
1. View the live dashboard (auto-refreshing)
2. Browse detailed views for CPU, memory, disk, or network
3. Manage processes (sort, filter, kill)
4. Configure alert thresholds
5. Export a system snapshot
