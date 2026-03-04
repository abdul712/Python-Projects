#!/usr/bin/env python3
"""
Advanced Network Port Scanner
A fully-featured, interactive network port scanner with service detection,
banner grabbing, vulnerability hints, and comprehensive reporting.

WARNING: Only scan networks you own or have explicit written authorization to test.
Unauthorized port scanning may be illegal in your jurisdiction.

Author: AI-Generated
License: MIT
"""

import socket
import ipaddress
import json
import csv
import time
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Tuple, Optional, Set
from dataclasses import dataclass, asdict
import sys

try:
    import questionary
    from rich.console import Console
    from rich.table import Table
    from rich.progress import Progress, SpinnerColumn, BarColumn, TextColumn, TimeRemainingColumn
    from rich.panel import Panel
    from rich.live import Live
    from rich.layout import Layout
    from rich import box
except ImportError:
    print("Error: Required packages not found. Install with: pip install questionary rich")
    sys.exit(1)


# ============================================================================
# CONSTANTS AND CONFIGURATION
# ============================================================================

console = Console()

# Comprehensive port database with service information and security notes
PORT_DB: Dict[int, Tuple[str, str, str, str]] = {
    # Format: port: (service_name, protocol, description, security_note)
    20: ("FTP-DATA", "TCP", "File Transfer Protocol (Data)", "Check for anonymous access"),
    21: ("FTP", "TCP", "File Transfer Protocol (Control)", "Insecure plaintext protocol"),
    22: ("SSH", "TCP", "Secure Shell", "Ensure strong authentication"),
    23: ("Telnet", "TCP", "Telnet remote login", "CRITICAL: Unencrypted, use SSH instead"),
    25: ("SMTP", "TCP", "Simple Mail Transfer Protocol", "Check for open relay"),
    53: ("DNS", "TCP/UDP", "Domain Name System", "Ensure proper access controls"),
    67: ("DHCP-Server", "UDP", "Dynamic Host Configuration Protocol", "Internal use only"),
    68: ("DHCP-Client", "UDP", "DHCP Client", "Internal use only"),
    69: ("TFTP", "UDP", "Trivial File Transfer Protocol", "No authentication, restrict access"),
    80: ("HTTP", "TCP", "Hypertext Transfer Protocol", "Use HTTPS when possible"),
    110: ("POP3", "TCP", "Post Office Protocol v3", "Insecure plaintext, prefer POP3S"),
    119: ("NNTP", "TCP", "Network News Transfer Protocol", "Check authentication"),
    123: ("NTP", "UDP", "Network Time Protocol", "Prevent amplification attacks"),
    135: ("MSRPC", "TCP", "Microsoft RPC", "Common attack vector, firewall if unused"),
    137: ("NetBIOS-NS", "UDP", "NetBIOS Name Service", "Legacy protocol, disable if possible"),
    138: ("NetBIOS-DGM", "UDP", "NetBIOS Datagram Service", "Legacy protocol, disable if possible"),
    139: ("NetBIOS-SSN", "TCP", "NetBIOS Session Service", "Prefer SMB over port 445"),
    143: ("IMAP", "TCP", "Internet Message Access Protocol", "Use IMAPS instead"),
    161: ("SNMP", "UDP", "Simple Network Management Protocol", "Change default community strings"),
    162: ("SNMP-Trap", "UDP", "SNMP Trap", "Secure with SNMPv3"),
    389: ("LDAP", "TCP", "Lightweight Directory Access Protocol", "Use LDAPS (636) for encryption"),
    443: ("HTTPS", "TCP", "HTTP over TLS/SSL", "Ensure valid certificates"),
    445: ("SMB", "TCP", "Server Message Block", "Patch for EternalBlue, restrict access"),
    465: ("SMTPS", "TCP", "SMTP over SSL", "Preferred over port 25"),
    514: ("Syslog", "UDP", "System Logging Protocol", "Sensitive data, encrypt if possible"),
    515: ("LPD", "TCP", "Line Printer Daemon", "Legacy, rarely needed"),
    587: ("SMTP-Submission", "TCP", "SMTP Message Submission", "Modern SMTP port with auth"),
    636: ("LDAPS", "TCP", "LDAP over SSL", "Preferred over plain LDAP"),
    873: ("rsync", "TCP", "rsync file synchronization", "Ensure authentication required"),
    993: ("IMAPS", "TCP", "IMAP over SSL", "Secure alternative to IMAP"),
    995: ("POP3S", "TCP", "POP3 over SSL", "Secure alternative to POP3"),
    1080: ("SOCKS", "TCP", "SOCKS Proxy", "Can be abused for anonymity"),
    1194: ("OpenVPN", "TCP/UDP", "OpenVPN", "Ensure strong encryption"),
    1433: ("MSSQL", "TCP", "Microsoft SQL Server", "Strong passwords required"),
    1521: ("Oracle", "TCP", "Oracle Database", "Harden default installation"),
    1723: ("PPTP", "TCP", "Point-to-Point Tunneling Protocol", "Deprecated, use modern VPN"),
    2049: ("NFS", "TCP/UDP", "Network File System", "Restrict to trusted networks"),
    2082: ("cPanel", "TCP", "cPanel default", "Restrict admin access"),
    2083: ("cPanel-SSL", "TCP", "cPanel over SSL", "Restrict admin access"),
    2181: ("ZooKeeper", "TCP", "Apache ZooKeeper", "Secure cluster communications"),
    2375: ("Docker", "TCP", "Docker REST API (unsecured)", "CRITICAL: Enables remote code execution"),
    2376: ("Docker-SSL", "TCP", "Docker REST API (SSL)", "Require client certificates"),
    3000: ("Node.js", "TCP", "Common Node.js dev server", "Not for production exposure"),
    3128: ("Squid", "TCP", "Squid HTTP Proxy", "Prevent open proxy abuse"),
    3268: ("LDAP-GC", "TCP", "LDAP Global Catalog", "Active Directory service"),
    3269: ("LDAP-GC-SSL", "TCP", "LDAP GC over SSL", "Secure AD service"),
    3306: ("MySQL", "TCP", "MySQL Database", "Never expose to internet"),
    3389: ("RDP", "TCP", "Remote Desktop Protocol", "Enable NLA, use VPN for access"),
    4369: ("Erlang", "TCP", "Erlang Port Mapper Daemon", "Used by RabbitMQ, restrict access"),
    4444: ("Metasploit", "TCP", "Common Metasploit payload port", "Indicator of compromise"),
    5000: ("Flask/Docker", "TCP", "Flask dev server / Docker registry", "Dev only, not for production"),
    5432: ("PostgreSQL", "TCP", "PostgreSQL Database", "Never expose to internet"),
    5439: ("Redshift", "TCP", "Amazon Redshift", "Restrict to VPC"),
    5601: ("Kibana", "TCP", "Kibana web interface", "Require authentication"),
    5672: ("AMQP", "TCP", "Advanced Message Queuing Protocol", "RabbitMQ default port"),
    5900: ("VNC", "TCP", "Virtual Network Computing", "Weak encryption, use SSH tunnel"),
    5984: ("CouchDB", "TCP", "Apache CouchDB", "Enable authentication"),
    6379: ("Redis", "TCP", "Redis key-value store", "CRITICAL: No auth by default, bind to localhost"),
    6443: ("Kubernetes", "TCP", "Kubernetes API server", "Secure with RBAC and certificates"),
    7001: ("WebLogic", "TCP", "Oracle WebLogic", "Known vulnerabilities, patch regularly"),
    8000: ("HTTP-Alt", "TCP", "Alternative HTTP port", "Common for dev servers"),
    8008: ("HTTP-Alt", "TCP", "Alternative HTTP port", "Common for web services"),
    8080: ("HTTP-Proxy", "TCP", "HTTP Proxy / Alternative", "Common for application servers"),
    8081: ("HTTP-Alt", "TCP", "Alternative HTTP port", "Common for management interfaces"),
    8088: ("HTTP-Alt", "TCP", "Alternative HTTP port", "Common for web services"),
    8443: ("HTTPS-Alt", "TCP", "HTTPS Alternative", "Common for admin panels"),
    8888: ("HTTP-Alt", "TCP", "Alternative HTTP port", "Jupyter, HTTP servers"),
    9000: ("SonarQube", "TCP", "SonarQube / PHP-FPM", "Restrict admin access"),
    9042: ("Cassandra", "TCP", "Apache Cassandra CQL", "Use authentication"),
    9090: ("Prometheus", "TCP", "Prometheus monitoring", "Restrict access, contains metrics"),
    9092: ("Kafka", "TCP", "Apache Kafka", "Enable SSL and SASL"),
    9200: ("Elasticsearch", "TCP", "Elasticsearch REST API", "CRITICAL: Enable auth, common ransomware target"),
    9300: ("Elasticsearch", "TCP", "Elasticsearch transport", "Cluster-only, restrict access"),
    9418: ("Git", "TCP", "Git protocol", "Read-only, use SSH for writes"),
    10000: ("Webmin", "TCP", "Webmin admin panel", "Change default port, use HTTPS"),
    11211: ("Memcached", "TCP/UDP", "Memcached", "Bind to localhost, DDoS amplification risk"),
    15672: ("RabbitMQ", "TCP", "RabbitMQ Management", "Require strong passwords"),
    27017: ("MongoDB", "TCP", "MongoDB Database", "CRITICAL: Enable auth, many breaches from open instances"),
    27018: ("MongoDB", "TCP", "MongoDB shard server", "Secure like 27017"),
    28017: ("MongoDB", "TCP", "MongoDB web interface", "Deprecated, disable"),
    50000: ("SAP", "TCP", "SAP default", "Secure SAP installations"),
    50070: ("Hadoop", "TCP", "Hadoop NameNode web UI", "Restrict to internal network"),
}

# Top 100 most commonly used ports for quick scanning
COMMON_PORTS: List[int] = [
    20, 21, 22, 23, 25, 53, 67, 68, 69, 80, 110, 119, 123, 135, 137, 138, 139,
    143, 161, 162, 389, 443, 445, 465, 514, 515, 587, 636, 873, 993, 995, 1080,
    1194, 1433, 1521, 1723, 2049, 2082, 2083, 3306, 3389, 5000, 5432, 5900, 6379,
    8000, 8008, 8080, 8081, 8443, 8888, 9000, 9090, 9200, 9300, 10000, 11211,
    27017, 3000, 5601, 9092, 6443, 2375, 2376, 5672, 15672, 4444, 7001, 50000
]

# Predefined scan speed profiles
SCAN_PROFILES: Dict[str, Dict[str, int]] = {
    "stealth": {"threads": 1, "timeout_ms": 500, "description": "Slow, stealthy scan (less detectable)"},
    "normal": {"threads": 50, "timeout_ms": 1000, "description": "Balanced speed and reliability"},
    "fast": {"threads": 200, "timeout_ms": 500, "description": "Maximum speed scan"},
}

# Service-specific probes for banner grabbing
SERVICE_PROBES: Dict[str, bytes] = {
    "HTTP": b"GET / HTTP/1.0\r\n\r\n",
    "FTP": b"",  # FTP sends banner immediately
    "SMTP": b"",  # SMTP sends banner immediately
    "SSH": b"",  # SSH sends banner immediately
}


# ============================================================================
# DATA STRUCTURES
# ============================================================================

@dataclass
class PortResult:
    """Represents the result of scanning a single port."""
    port: int
    state: str  # 'open', 'closed', 'filtered'
    service: str
    banner: str
    security_note: str

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON export."""
        return asdict(self)


@dataclass
class HostResult:
    """Represents the scan results for a single host."""
    host: str
    is_up: bool
    ports: List[PortResult]
    scan_time: float
    timestamp: str

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON export."""
        return {
            "host": self.host,
            "is_up": self.is_up,
            "ports": [p.to_dict() for p in self.ports],
            "scan_time": self.scan_time,
            "timestamp": self.timestamp
        }


@dataclass
class ScanConfig:
    """Configuration for a port scan."""
    targets: List[str]
    ports: List[int]
    threads: int
    timeout_ms: int
    banner_grab: bool
    scan_type: str

    def to_dict(self) -> dict:
        """Convert to dictionary for saving profiles."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> 'ScanConfig':
        """Load configuration from dictionary."""
        return cls(**data)


# ============================================================================
# NETWORK UTILITIES
# ============================================================================

def parse_port_range(port_input: str) -> List[int]:
    """
    Parse port range input into a list of port numbers.

    Supports formats:
    - Single port: "80"
    - Range: "1-1024"
    - Comma-separated: "80,443,8080"
    - Mixed: "20-25,80,443,8000-8100"

    Args:
        port_input: String representing ports to scan

    Returns:
        List of unique port numbers sorted in ascending order

    Raises:
        ValueError: If port input format is invalid or ports are out of range
    """
    ports: Set[int] = set()

    for part in port_input.split(','):
        part = part.strip()
        if '-' in part:
            # Handle range (e.g., "1-1024")
            try:
                start, end = part.split('-')
                start_port = int(start.strip())
                end_port = int(end.strip())

                if not (0 <= start_port <= 65535 and 0 <= end_port <= 65535):
                    raise ValueError("Ports must be between 0 and 65535")
                if start_port > end_port:
                    raise ValueError(f"Invalid range: {start_port}-{end_port}")

                ports.update(range(start_port, end_port + 1))
            except ValueError as e:
                raise ValueError(f"Invalid port range '{part}': {e}")
        else:
            # Handle single port
            try:
                port = int(part)
                if not (0 <= port <= 65535):
                    raise ValueError("Ports must be between 0 and 65535")
                ports.add(port)
            except ValueError:
                raise ValueError(f"Invalid port number: {part}")

    return sorted(list(ports))


def parse_network_range(network_input: str) -> List[str]:
    """
    Parse network range input into a list of IP addresses.

    Supports formats:
    - Single IP: "192.168.1.1"
    - CIDR notation: "192.168.1.0/24"
    - Range notation: "192.168.1.1-254"
    - Comma-separated: "192.168.1.1,192.168.1.2,192.168.1.5"
    - Hostname: "example.com"

    Args:
        network_input: String representing network/hosts to scan

    Returns:
        List of IP addresses as strings

    Raises:
        ValueError: If network input format is invalid
    """
    hosts: List[str] = []

    for part in network_input.split(','):
        part = part.strip()

        # Check for CIDR notation
        if '/' in part:
            try:
                network = ipaddress.ip_network(part, strict=False)
                hosts.extend([str(ip) for ip in network.hosts()])
            except ValueError as e:
                raise ValueError(f"Invalid CIDR notation '{part}': {e}")

        # Check for range notation (e.g., "192.168.1.1-254")
        elif '-' in part and part.count('.') == 3:
            try:
                base_ip, range_part = part.rsplit('.', 1)
                if '-' in range_part:
                    start, end = range_part.split('-')
                    start_octet = int(start)
                    end_octet = int(end)

                    if not (0 <= start_octet <= 255 and 0 <= end_octet <= 255):
                        raise ValueError("Octets must be between 0 and 255")
                    if start_octet > end_octet:
                        raise ValueError(f"Invalid range: {start_octet}-{end_octet}")

                    for i in range(start_octet, end_octet + 1):
                        hosts.append(f"{base_ip}.{i}")
            except ValueError as e:
                raise ValueError(f"Invalid IP range '{part}': {e}")

        # Single IP or hostname
        else:
            hosts.append(part)

    return hosts


def resolve_hostname(hostname: str) -> Optional[str]:
    """
    Resolve hostname to IP address.

    Args:
        hostname: Hostname or IP address to resolve

    Returns:
        IP address as string, or None if resolution fails
    """
    try:
        return socket.gethostbyname(hostname)
    except socket.gaierror:
        return None


def is_host_up(host: str, timeout: float = 1.0) -> bool:
    """
    Check if a host is reachable by attempting a connection.

    Uses TCP connection to common ports (80, 443, 22) to determine if host is up.
    This is more reliable than ICMP ping which may be blocked.

    Args:
        host: IP address or hostname
        timeout: Connection timeout in seconds

    Returns:
        True if host responds on any common port, False otherwise
    """
    common_check_ports = [80, 443, 22, 21, 25]

    for port in common_check_ports:
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(timeout)
            result = sock.connect_ex((host, port))
            sock.close()
            if result == 0:
                return True
        except (socket.error, socket.timeout):
            continue

    return False


def get_service_info(port: int) -> Tuple[str, str, str]:
    """
    Get service information for a given port.

    Args:
        port: Port number

    Returns:
        Tuple of (service_name, description, security_note)
    """
    if port in PORT_DB:
        service_name, protocol, description, security_note = PORT_DB[port]
        return service_name, description, security_note
    else:
        return "unknown", f"Port {port}", "No known security issues"


def detect_os_hint(open_ports: List[int], ttl: Optional[int] = None) -> str:
    """
    Provide basic OS fingerprinting hints based on open ports and TTL values.

    This is a simplified heuristic approach:
    - TTL ~64: Linux/Unix
    - TTL ~128: Windows
    - TTL ~255: Cisco/Network devices
    - Common port combinations also provide hints

    Args:
        open_ports: List of open port numbers
        ttl: Time-to-live value from network response (if available)

    Returns:
        String describing likely OS
    """
    hints = []

    # TTL-based detection
    if ttl:
        if 60 <= ttl <= 64:
            hints.append("Linux/Unix (TTL~64)")
        elif 120 <= ttl <= 128:
            hints.append("Windows (TTL~128)")
        elif 250 <= ttl <= 255:
            hints.append("Network Device (TTL~255)")

    # Port combination heuristics
    if 3389 in open_ports:  # RDP
        hints.append("Windows (RDP detected)")
    if 445 in open_ports or 139 in open_ports:  # SMB
        hints.append("Windows/Samba")
    if 22 in open_ports and 80 in open_ports:
        hints.append("Linux web server")
    if 1433 in open_ports:  # MSSQL
        hints.append("Windows (MSSQL)")
    if 3306 in open_ports or 5432 in open_ports:  # MySQL/PostgreSQL
        hints.append("Linux database server")

    return " | ".join(hints) if hints else "Unknown"


# ============================================================================
# PORT SCANNING ENGINE
# ============================================================================

def scan_port(host: str, port: int, timeout: float, banner_grab: bool = False) -> PortResult:
    """
    Scan a single port on a target host.

    Performs TCP connect scan (full three-way handshake) and optionally
    attempts banner grabbing to identify the service.

    Args:
        host: Target IP address or hostname
        port: Port number to scan
        timeout: Connection timeout in seconds
        banner_grab: Whether to attempt banner grabbing

    Returns:
        PortResult object with scan results
    """
    service_name, description, security_note = get_service_info(port)
    banner = ""
    state = "closed"

    try:
        # Create TCP socket
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(timeout)

        # Attempt connection
        result = sock.connect_ex((host, port))

        if result == 0:
            state = "open"

            # Attempt banner grabbing for open ports
            if banner_grab:
                banner = grab_banner(sock, port)
        else:
            state = "closed"

        sock.close()

    except socket.timeout:
        state = "filtered"  # Timeout suggests firewall/filtering
    except socket.error as e:
        # Connection refused = closed, other errors = filtered
        if "refused" in str(e).lower():
            state = "closed"
        else:
            state = "filtered"
    except Exception:
        state = "filtered"

    return PortResult(
        port=port,
        state=state,
        service=service_name,
        banner=banner,
        security_note=security_note if state == "open" else ""
    )


def grab_banner(sock: socket.socket, port: int) -> str:
    """
    Attempt to grab service banner from an open port.

    Sends protocol-specific probes and reads the response to identify
    the service and version.

    Args:
        sock: Connected socket object
        port: Port number (used to select appropriate probe)

    Returns:
        Banner string or empty string if banner grab fails
    """
    try:
        # Set a short timeout for banner grabbing
        sock.settimeout(2.0)

        # Determine appropriate probe based on port
        if port == 80 or port == 8080 or port == 8000:
            sock.sendall(SERVICE_PROBES["HTTP"])
        elif port == 21:
            pass  # FTP sends banner immediately
        elif port == 25:
            pass  # SMTP sends banner immediately
        elif port == 22:
            pass  # SSH sends banner immediately

        # Receive banner
        banner = sock.recv(1024).decode('utf-8', errors='ignore').strip()

        # Clean up banner (remove excessive whitespace, limit length)
        banner = ' '.join(banner.split())
        if len(banner) > 100:
            banner = banner[:97] + "..."

        return banner

    except (socket.timeout, socket.error, UnicodeDecodeError):
        return ""


def scan_host(host: str, ports: List[int], threads: int, timeout_ms: int,
              banner_grab: bool, progress_callback=None) -> HostResult:
    """
    Scan multiple ports on a single host using thread pool.

    Args:
        host: Target IP address or hostname
        ports: List of port numbers to scan
        threads: Number of concurrent threads
        timeout_ms: Connection timeout in milliseconds
        banner_grab: Whether to attempt banner grabbing
        progress_callback: Optional callback function for progress updates

    Returns:
        HostResult object with all scan results
    """
    start_time = time.time()
    timeout_sec = timeout_ms / 1000.0
    results: List[PortResult] = []

    # Check if host is up first
    is_up = is_host_up(host, timeout=timeout_sec)

    if is_up:
        # Scan ports using thread pool
        with ThreadPoolExecutor(max_workers=threads) as executor:
            future_to_port = {
                executor.submit(scan_port, host, port, timeout_sec, banner_grab): port
                for port in ports
            }

            for future in as_completed(future_to_port):
                port = future_to_port[future]
                try:
                    result = future.result()
                    results.append(result)

                    # Call progress callback if provided
                    if progress_callback:
                        progress_callback(port, result)

                except Exception as e:
                    # On error, mark port as filtered
                    service_name, description, security_note = get_service_info(port)
                    results.append(PortResult(
                        port=port,
                        state="filtered",
                        service=service_name,
                        banner="",
                        security_note=""
                    ))

    # Sort results by port number
    results.sort(key=lambda x: x.port)

    scan_time = time.time() - start_time
    timestamp = datetime.now().isoformat()

    return HostResult(
        host=host,
        is_up=is_up,
        ports=results,
        scan_time=scan_time,
        timestamp=timestamp
    )


# ============================================================================
# DISPLAY AND REPORTING
# ============================================================================

def display_welcome():
    """Display welcome banner and legal disclaimer."""
    banner = """
╔═══════════════════════════════════════════════════════════════╗
║                  ADVANCED PORT SCANNER v2.0                   ║
║           Professional Network Reconnaissance Tool            ║
╚═══════════════════════════════════════════════════════════════╝
    """
    console.print(banner, style="bold cyan")

    disclaimer = Panel(
        "[bold yellow]LEGAL DISCLAIMER[/bold yellow]\n\n"
        "Only scan networks you own or have explicit written authorization to test.\n"
        "Unauthorized port scanning may be illegal in your jurisdiction and could\n"
        "result in criminal charges, civil liability, or network access termination.\n\n"
        "[bold red]You are responsible for ensuring you have permission to scan target systems.[/bold red]",
        box=box.DOUBLE,
        border_style="red"
    )
    console.print(disclaimer)
    console.print()


def create_results_table(results: List[HostResult], show_closed: bool = False) -> Table:
    """
    Create a rich table displaying scan results.

    Args:
        results: List of HostResult objects
        show_closed: Whether to display closed/filtered ports

    Returns:
        Rich Table object
    """
    table = Table(title="Port Scan Results", box=box.DOUBLE_EDGE, show_header=True, header_style="bold magenta")

    table.add_column("Host", style="cyan", no_wrap=True)
    table.add_column("Port", style="white", justify="right")
    table.add_column("State", style="bold")
    table.add_column("Service", style="yellow")
    table.add_column("Banner", style="green", max_width=40)
    table.add_column("Security Note", style="red", max_width=40)

    for host_result in results:
        if not host_result.is_up:
            table.add_row(host_result.host, "-", "[red]DOWN[/red]", "-", "-", "-")
            continue

        for port_result in host_result.ports:
            # Skip closed/filtered ports if not requested
            if not show_closed and port_result.state != "open":
                continue

            # Color-code state
            state_colored = {
                "open": "[green]OPEN[/green]",
                "closed": "[red]CLOSED[/red]",
                "filtered": "[yellow]FILTERED[/yellow]"
            }.get(port_result.state, port_result.state)

            table.add_row(
                host_result.host,
                str(port_result.port),
                state_colored,
                port_result.service,
                port_result.banner or "-",
                port_result.security_note or "-"
            )

    return table


def display_scan_summary(results: List[HostResult]):
    """
    Display summary statistics for scan results.

    Args:
        results: List of HostResult objects
    """
    total_hosts = len(results)
    hosts_up = sum(1 for r in results if r.is_up)
    total_ports = sum(len(r.ports) for r in results)
    open_ports = sum(1 for r in results for p in r.ports if p.state == "open")
    closed_ports = sum(1 for r in results for p in r.ports if p.state == "closed")
    filtered_ports = sum(1 for r in results for p in r.ports if p.state == "filtered")
    total_time = sum(r.scan_time for r in results)

    # Collect open ports for OS detection
    for host_result in results:
        if host_result.is_up:
            open_port_nums = [p.port for p in host_result.ports if p.state == "open"]
            if open_port_nums:
                os_hint = detect_os_hint(open_port_nums)
                if os_hint != "Unknown":
                    console.print(f"\n[bold cyan]OS Detection Hint for {host_result.host}:[/bold cyan] {os_hint}")

    summary = f"""
[bold cyan]Scan Summary[/bold cyan]
{'='*60}
Total Hosts Scanned:    {total_hosts}
Hosts Up:               {hosts_up}
Total Ports Scanned:    {total_ports}
Open Ports:             [green]{open_ports}[/green]
Closed Ports:           [red]{closed_ports}[/red]
Filtered Ports:         [yellow]{filtered_ports}[/yellow]
Total Scan Time:        {total_time:.2f} seconds
{'='*60}
    """
    console.print(summary)


def export_results_json(results: List[HostResult], filename: str):
    """Export scan results to JSON file."""
    output = {
        "scan_timestamp": datetime.now().isoformat(),
        "results": [r.to_dict() for r in results]
    }

    with open(filename, 'w') as f:
        json.dump(output, f, indent=2)

    console.print(f"\n[green]Results exported to {filename}[/green]")


def export_results_csv(results: List[HostResult], filename: str):
    """Export scan results to CSV file."""
    with open(filename, 'w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['Host', 'Port', 'State', 'Service', 'Banner', 'Security Note', 'Timestamp'])

        for host_result in results:
            for port_result in host_result.ports:
                writer.writerow([
                    host_result.host,
                    port_result.port,
                    port_result.state,
                    port_result.service,
                    port_result.banner,
                    port_result.security_note,
                    host_result.timestamp
                ])

    console.print(f"\n[green]Results exported to {filename}[/green]")


def export_results_text(results: List[HostResult], filename: str):
    """Export scan results to formatted text file."""
    with open(filename, 'w') as f:
        f.write("PORT SCAN RESULTS\n")
        f.write("=" * 80 + "\n\n")

        for host_result in results:
            f.write(f"Host: {host_result.host}\n")
            f.write(f"Status: {'UP' if host_result.is_up else 'DOWN'}\n")
            f.write(f"Scan Time: {host_result.scan_time:.2f}s\n")
            f.write(f"Timestamp: {host_result.timestamp}\n")
            f.write("-" * 80 + "\n")

            if host_result.is_up:
                for port_result in host_result.ports:
                    if port_result.state == "open":
                        f.write(f"  Port {port_result.port:5d} | {port_result.state:10s} | "
                               f"{port_result.service:20s} | {port_result.banner[:40]}\n")
                        if port_result.security_note:
                            f.write(f"    [!] Security: {port_result.security_note}\n")

            f.write("\n")

    console.print(f"\n[green]Results exported to {filename}[/green]")


# ============================================================================
# SCAN PROFILES AND CONFIGURATION
# ============================================================================

def save_scan_profile(config: ScanConfig, profile_name: str):
    """Save scan configuration as a reusable profile."""
    profiles_dir = Path.home() / ".port_scanner_profiles"
    profiles_dir.mkdir(exist_ok=True)

    profile_path = profiles_dir / f"{profile_name}.json"

    with open(profile_path, 'w') as f:
        json.dump(config.to_dict(), f, indent=2)

    console.print(f"\n[green]Profile '{profile_name}' saved to {profile_path}[/green]")


def load_scan_profile(profile_name: str) -> Optional[ScanConfig]:
    """Load a saved scan profile."""
    profiles_dir = Path.home() / ".port_scanner_profiles"
    profile_path = profiles_dir / f"{profile_name}.json"

    if not profile_path.exists():
        console.print(f"[red]Profile '{profile_name}' not found[/red]")
        return None

    try:
        with open(profile_path, 'r') as f:
            data = json.load(f)

        return ScanConfig.from_dict(data)
    except Exception as e:
        console.print(f"[red]Error loading profile: {e}[/red]")
        return None


def list_saved_profiles() -> List[str]:
    """List all saved scan profiles."""
    profiles_dir = Path.home() / ".port_scanner_profiles"

    if not profiles_dir.exists():
        return []

    return [p.stem for p in profiles_dir.glob("*.json")]


def compare_scan_results(results1: List[HostResult], results2: List[HostResult]):
    """Compare two scan results to find differences (newly opened/closed ports)."""
    console.print("\n[bold cyan]Scan Comparison[/bold cyan]")
    console.print("=" * 60)

    # Create port state maps
    def create_port_map(results):
        port_map = {}
        for host in results:
            port_map[host.host] = {p.port: p.state for p in host.ports}
        return port_map

    map1 = create_port_map(results1)
    map2 = create_port_map(results2)

    # Find differences
    for host in set(list(map1.keys()) + list(map2.keys())):
        ports1 = map1.get(host, {})
        ports2 = map2.get(host, {})

        all_ports = set(list(ports1.keys()) + list(ports2.keys()))

        newly_open = []
        newly_closed = []

        for port in all_ports:
            state1 = ports1.get(port, "not_scanned")
            state2 = ports2.get(port, "not_scanned")

            if state1 != "open" and state2 == "open":
                newly_open.append(port)
            elif state1 == "open" and state2 != "open":
                newly_closed.append(port)

        if newly_open or newly_closed:
            console.print(f"\n[bold]Host: {host}[/bold]")
            if newly_open:
                console.print(f"  [green]Newly opened ports: {', '.join(map(str, newly_open))}[/green]")
            if newly_closed:
                console.print(f"  [red]Newly closed ports: {', '.join(map(str, newly_closed))}[/red]")


# ============================================================================
# INTERACTIVE INTERFACE
# ============================================================================

def get_scan_configuration() -> Optional[ScanConfig]:
    """Interactive menu to configure a port scan."""

    # Ask if user wants to load a saved profile
    saved_profiles = list_saved_profiles()
    if saved_profiles:
        load_profile = questionary.confirm(
            "Load a saved scan profile?",
            default=False
        ).ask()

        if load_profile:
            profile_name = questionary.select(
                "Select profile:",
                choices=saved_profiles
            ).ask()

            if profile_name:
                return load_scan_profile(profile_name)

    # Scan type selection
    scan_type = questionary.select(
        "Select scan type:",
        choices=[
            "Single Host Scan",
            "Port Range Scan",
            "Common Ports Scan",
            "Network Range Scan",
            "Full Network Discovery"
        ]
    ).ask()

    if not scan_type:
        return None

    # Target configuration
    if "Network" in scan_type:
        targets_input = questionary.text(
            "Enter network range (CIDR, range, or comma-separated):",
            instruction="Examples: 192.168.1.0/24, 192.168.1.1-50, 10.0.0.1,10.0.0.5"
        ).ask()

        if not targets_input:
            return None

        try:
            targets = parse_network_range(targets_input)
        except ValueError as e:
            console.print(f"[red]Error: {e}[/red]")
            return None
    else:
        target = questionary.text(
            "Enter target host (IP or hostname):",
            instruction="Example: 192.168.1.1 or example.com"
        ).ask()

        if not target:
            return None

        targets = [target]

    # Port configuration
    if "Common Ports" in scan_type:
        ports = COMMON_PORTS
        console.print(f"[cyan]Scanning {len(ports)} common ports[/cyan]")
    else:
        port_input = questionary.text(
            "Enter port range:",
            instruction="Examples: 1-1024, 80,443,8080, 1-65535",
            default="1-1024"
        ).ask()

        if not port_input:
            return None

        try:
            ports = parse_port_range(port_input)
        except ValueError as e:
            console.print(f"[red]Error: {e}[/red]")
            return None

    # Speed profile selection
    speed_profile = questionary.select(
        "Select scan speed profile:",
        choices=[
            f"Stealth ({SCAN_PROFILES['stealth']['description']})",
            f"Normal ({SCAN_PROFILES['normal']['description']})",
            f"Fast ({SCAN_PROFILES['fast']['description']})",
            "Custom"
        ]
    ).ask()

    if not speed_profile:
        return None

    if "Stealth" in speed_profile:
        threads = SCAN_PROFILES['stealth']['threads']
        timeout_ms = SCAN_PROFILES['stealth']['timeout_ms']
    elif "Normal" in speed_profile:
        threads = SCAN_PROFILES['normal']['threads']
        timeout_ms = SCAN_PROFILES['normal']['timeout_ms']
    elif "Fast" in speed_profile:
        threads = SCAN_PROFILES['fast']['threads']
        timeout_ms = SCAN_PROFILES['fast']['timeout_ms']
    else:
        threads = int(questionary.text(
            "Enter number of threads:",
            default="50",
            instruction="More threads = faster scan (but higher resource usage)"
        ).ask())

        timeout_ms = int(questionary.text(
            "Enter timeout (milliseconds):",
            default="1000",
            instruction="Lower timeout = faster scan (but may miss slow responses)"
        ).ask())

    # Banner grabbing option
    banner_grab = questionary.confirm(
        "Enable banner grabbing (service detection)?",
        default=True
    ).ask()

    config = ScanConfig(
        targets=targets,
        ports=ports,
        threads=threads,
        timeout_ms=timeout_ms,
        banner_grab=banner_grab,
        scan_type=scan_type
    )

    # Ask if user wants to save this configuration
    save_profile = questionary.confirm(
        "Save this scan configuration as a profile?",
        default=False
    ).ask()

    if save_profile:
        profile_name = questionary.text(
            "Enter profile name:"
        ).ask()

        if profile_name:
            save_scan_profile(config, profile_name)

    return config


def run_scan(config: ScanConfig) -> List[HostResult]:
    """Execute the port scan with progress display."""
    results: List[HostResult] = []
    total_scans = len(config.targets) * len(config.ports)

    console.print(f"\n[bold cyan]Starting scan...[/bold cyan]")
    console.print(f"Targets: {len(config.targets)}")
    console.print(f"Ports per target: {len(config.ports)}")
    console.print(f"Total port scans: {total_scans}")
    console.print(f"Threads: {config.threads}")
    console.print(f"Timeout: {config.timeout_ms}ms\n")

    # Create results table for live display
    results_table = Table(title="Live Scan Results", box=box.ROUNDED)
    results_table.add_column("Host", style="cyan")
    results_table.add_column("Port", justify="right")
    results_table.add_column("State", style="bold")
    results_table.add_column("Service", style="yellow")

    open_ports_found = []
    table_lock = threading.Lock()

    def progress_callback(port, result):
        """Callback to update live display when port is found open."""
        if result.state == "open":
            with table_lock:
                open_ports_found.append((result.port, result.service, result.state))

    try:
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
            TimeRemainingColumn(),
        ) as progress:

            for target in config.targets:
                # Resolve hostname
                ip = resolve_hostname(target)
                if not ip:
                    console.print(f"[red]Failed to resolve {target}[/red]")
                    continue

                task = progress.add_task(f"Scanning {target}...", total=len(config.ports))

                # Scan the host
                host_result = scan_host(
                    host=ip,
                    ports=config.ports,
                    threads=config.threads,
                    timeout_ms=config.timeout_ms,
                    banner_grab=config.banner_grab,
                    progress_callback=lambda p, r: (progress.update(task, advance=1), progress_callback(p, r))
                )

                results.append(host_result)
                progress.update(task, completed=len(config.ports))

        console.print(f"\n[green]Scan completed successfully![/green]")

    except KeyboardInterrupt:
        console.print("\n\n[yellow]Scan interrupted by user[/yellow]")

    return results


def post_scan_menu(results: List[HostResult]) -> bool:
    """Display post-scan options menu."""

    action = questionary.select(
        "What would you like to do?",
        choices=[
            "View Results Summary",
            "Export Results (JSON)",
            "Export Results (CSV)",
            "Export Results (Text)",
            "Compare with Previous Scan",
            "Start New Scan",
            "Exit"
        ]
    ).ask()

    if not action:
        return False

    if "Summary" in action:
        display_scan_summary(results)
        console.print("\n")
        table = create_results_table(results, show_closed=False)
        console.print(table)
        return True

    elif "JSON" in action:
        filename = questionary.text(
            "Enter filename:",
            default=f"scan_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        ).ask()
        if filename:
            export_results_json(results, filename)
        return True

    elif "CSV" in action:
        filename = questionary.text(
            "Enter filename:",
            default=f"scan_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        ).ask()
        if filename:
            export_results_csv(results, filename)
        return True

    elif "Text" in action:
        filename = questionary.text(
            "Enter filename:",
            default=f"scan_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        ).ask()
        if filename:
            export_results_text(results, filename)
        return True

    elif "Compare" in action:
        console.print("[yellow]Comparison feature requires two scan result files[/yellow]")
        # This would load two JSON files and compare them
        return True

    elif "New Scan" in action:
        return True

    else:  # Exit
        return False


# ============================================================================
# MAIN APPLICATION
# ============================================================================

def main():
    """Main application entry point."""
    try:
        display_welcome()

        while True:
            # Get scan configuration
            config = get_scan_configuration()

            if not config:
                console.print("[yellow]Scan cancelled[/yellow]")
                break

            # Run the scan
            results = run_scan(config)

            if not results:
                console.print("[red]No results to display[/red]")
                continue

            # Display initial results
            console.print("\n")
            table = create_results_table(results, show_closed=False)
            console.print(table)
            display_scan_summary(results)

            # Post-scan menu loop
            while True:
                if not post_scan_menu(results):
                    console.print("\n[cyan]Thank you for using Advanced Port Scanner![/cyan]")
                    return

                # Ask if user wants to continue with menu or start new scan
                continue_menu = questionary.confirm(
                    "Continue with this scan?",
                    default=True
                ).ask()

                if not continue_menu:
                    break

    except KeyboardInterrupt:
        console.print("\n\n[yellow]Application terminated by user[/yellow]")
        sys.exit(0)
    except Exception as e:
        console.print(f"\n[red]Unexpected error: {e}[/red]")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
