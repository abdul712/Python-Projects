# Network Port Scanner

A fully-featured, interactive network port scanner with service detection, banner grabbing, vulnerability hints, and comprehensive reporting.

## Features

- **Host Scanning:** Scan single hosts or IP ranges/subnets
- **Port Ranges:** Common ports, well-known ports, or custom ranges
- **Service Detection:** Identify running services on open ports
- **Banner Grabbing:** Retrieve service banners for version identification
- **Scan Speed Profiles:** Fast, normal, and thorough scanning modes
- **Network Sweep:** Discover live hosts in a subnet
- **Concurrent Scanning:** Multi-threaded for fast results
- **Output Formats:** Terminal table, JSON, and CSV export
- **Rich Terminal UI:** Color-coded results and progress tracking

## Installation

```bash
cd port-scanner
pip install -r requirements.txt
```

## Dependencies

- `questionary` — Interactive menus
- `rich` — Formatted tables and progress bars

## Usage

```bash
python3 port_scanner.py
```

Follow the interactive menu to:
1. Enter target host(s) or IP range
2. Select port range (common, all, or custom)
3. Choose scan speed profile
4. View results with service information
5. Export to JSON or CSV

## Important

Only scan networks you own or have explicit written authorization to test. Unauthorized port scanning may be illegal in your jurisdiction.
