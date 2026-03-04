# Log File Analyzer

Parse and analyze log files to find patterns, count errors, and generate human-readable summaries. Supports multiple log formats with real-time tail mode.

## Features

- **Auto-Detection:** Automatically identifies Apache, Nginx, syslog, JSON, and Python log formats
- **Custom Patterns:** Define custom regex patterns for non-standard log formats
- **Filtering:** Filter by date range, severity level, or keyword
- **Error Analysis:** Frequency analysis and trending of errors over time
- **Top Insights:** Most active IP addresses, endpoints, user agents, and error codes
- **Anomaly Detection:** Identify unusual patterns and spikes in log activity
- **Real-Time Tail:** Monitor logs in real-time with live filtering
- **Log Comparison:** Compare two log files for differences
- **Reports:** Generate summary reports in the terminal or export to file

## Installation

```bash
cd log-analyzer
pip install -r requirements.txt
```

## Dependencies

- `questionary` — Interactive menus
- `rich` — Tables and formatted output
- `pandas` — Data analysis and aggregation

## Usage

```bash
python3 log_analyzer.py
```

Follow the interactive menu to:
1. Select a log file to analyze
2. Choose the log format (or auto-detect)
3. Apply filters (date range, severity, keyword)
4. View analysis results (top IPs, error trends, etc.)
5. Enter real-time tail mode for live monitoring
