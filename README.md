<div align="center">

# Prod Support Automation Pack
### Python + Bash Automation Toolkit for L2 Support & SRE

A curated collection of **production-ready automation scripts** used in  
Application Support, Site Reliability Engineering (SRE), and DevOps environments.

---

### Built for:
**Application Support (L1/L2)** • **Production Support** • **SRE Beginners**  
**Unix Engineers** • **Ops Teams** • **Automation Engineers**

---

![Status](https://img.shields.io/badge/Project-Active-success?style=flat-square)
![Python](https://img.shields.io/badge/Python-3.10+-blue?style=flat-square)
![Shell](https://img.shields.io/badge/Shell-Scripts-green?style=flat-square)
![License](https://img.shields.io/badge/License-MIT-yellow?style=flat-square)

</div>

---

# Project Structure

```
prod-support-automation-pack/
├── python/        → Python automation scripts & shared alerting/logging utilities
├── shell/         → Bash scripts for quick Linux ops & cron tasks
├── config/        → YAML configuration files
├── tests/         → Automated pytest suite
├── dashboard.sh   → Terminal system vitals dashboard for Linux
└── README.md
```

---

# Features

### Log Monitoring
- Detects ORA errors, SQLSTATE, timeouts, and custom regex patterns
- Log-rotation aware real-time tailing (`log_monitor.py`) and batch scanning (`log_error_analyzer.py`)
- Ticket handoff log summarization (`ticket_summary.py`)

### Disk & System Monitoring
- Auto alerts on CPU, RAM, and disk threshold breaches (Python + Shell)
- Live Linux terminal vitals dashboard (`dashboard.sh`)
- Cron-friendly standard exit codes (`0` OK, `1` Warning, `2` Critical, `3` Error)

### Service & Database Health Checks
- `systemctl`-based service monitoring (`service_checker.py`, `service_health.sh`)
- SQLite connectivity and query health check (`db_health.py`) and SQL formatter (`sql_validator.py`)
- JSON output (`--json`) for dashboards and monitoring wrappers

### API Status & SSL Monitoring
- Tracks HTTP uptime, expected status codes, and response latency (`api_status_checker.py`)
- Checks TLS/SSL certificate expiration dates with configurable warning/critical thresholds (`ssl_expiry_checker.py`)

### File & SFTP Tools
- Streaming duplicate file detection using size pre-filtering + SHA-256/MD5 (`duplicate_finder.py`)
- Directory & SFTP arrival watcher with file-settle check (`file_watcher.py`, `sftp_file_monitor.sh`)
- Log archival and safe dry-run cleanup (`log_archiver.sh`, `cleanup_logs.sh`)

### Connectivity, Scheduling & Alerting
- IPv4/IPv6 TCP reachability checker (`connectivity_checker.py`)
- Crontab generator with quoted paths and optional log redirection (`cron_generator.py`)
- Unified Slack, Microsoft Teams, and SMTP Email alerting (`alert_notifier.py`, enabled via `--notify` or `ALERT_NOTIFY=1`)

---

# Included Scripts

### Python Tools
| Script | Purpose |
|--------|---------|
| `python/log_monitor.py` | Tail logs for regex patterns (handles log rotation) |
| `python/log_error_analyzer.py` | Scan logs for specific keywords |
| `python/disk_alert.py` | Lightweight standalone disk usage alert |
| `python/disk_space_monitor.py` | Configurable multi-path disk usage monitor |
| `python/duplicate_finder.py` | Detect duplicate files via size + streaming hash |
| `python/service_checker.py` | `systemctl` service health checker |
| `python/api_status_checker.py` | API uptime, status code, and latency monitor |
| `python/db_health.py` | SQLite connectivity and query health check |
| `python/sql_validator.py` | Format and validate SQL statements |
| `python/file_watcher.py` | Monitor directories for newly settled files |
| `python/ssl_expiry_checker.py` | Check SSL certificate expiration |
| `python/system_monitor.py` | Monitor CPU and RAM usage |
| `python/connectivity_checker.py` | Check TCP connectivity to hosts/ports |
| `python/cron_generator.py` | Generate crontab entries from YAML config |
| `python/ticket_summary.py` | Summarize error/warning log lines for incident handoff |
| `python/alert_notifier.py` | Shared Slack, Teams, and Email notification module |

---

### Shell Tools
| Script | Purpose |
|--------|---------|
| `dashboard.sh` | Live Linux terminal system vitals dashboard (`--once`, `--interval`, `--ping`) |
| `shell/tail_pattern.sh` | Follow logs with regex `grep` pattern |
| `shell/cleanup_logs.sh` | Clean up old `*.log` files (supports `--dry-run`) |
| `shell/disk_usage_alert.sh` | POSIX `df` disk usage alert script |
| `shell/service_health.sh` | Quick `systemctl` service status checker |
| `shell/sftp_file_monitor.sh` | Watch SFTP folder via `inotifywait` |
| `shell/process_restarter.sh` | Auto-restart crashed processes |
| `shell/log_archiver.sh` | Archive and compress old logs (supports `--dry-run`) |
| `shell/system_health.sh` | Quick CPU, memory, disk, and network snapshot |

---

# Quick Start

### Clone the repo
```bash
git clone https://github.com/aravindhms/prod-support-automation-pack.git
cd prod-support-automation-pack
```

---

## Run Python Scripts

### Install requirements
```bash
pip install -r requirements.txt
```

### Examples
```bash
# Tail logs with rotation support
python3 python/log_monitor.py --config config/log_patterns.yaml

# Check API endpoints with JSON output and alerting
python3 python/api_status_checker.py --config config/monitor_urls.yaml --json --notify

# Check SSL expiration
python3 python/ssl_expiry_checker.py --config config/ssl_domains.yaml --warn-days 30 --crit-days 7

# Summarize recent incidents from automation.log
python3 python/ticket_summary.py --log-file automation.log
```

### Common CLI Flags & Exit Codes
Most monitoring scripts accept:
- `--config <path>`: YAML configuration file (resolved from CWD or repo root)
- `--notify`: Dispatch alerts to Slack, Teams, or Email on warning/critical
- `--json`: Emit machine-readable JSON output

Standard exit codes:
- `0` — OK
- `1` — Warning
- `2` — Critical / Failure
- `3` — Configuration or execution error

### Alerting Environment Variables
When `--notify` (or `ALERT_NOTIFY=1`) is set, `alert_notifier.py` reads:
- `SLACK_WEBHOOK_URL`
- `TEAMS_WEBHOOK_URL`
- `SMTP_SERVER`, `SMTP_PORT` (default `587`), `SMTP_SENDER`, `SMTP_RECIPIENTS` (comma-separated), `SMTP_PASSWORD`, `SMTP_USE_SSL`
- `LOG_FILE` (default `automation.log`), `LOG_LEVEL` (default `INFO`)

---

## Run Shell Scripts

Make executable:
```bash
chmod +x dashboard.sh shell/*.sh
```

Examples:
```bash
./dashboard.sh --interval 5 --ping 8.8.8.8
./shell/disk_usage_alert.sh / 80
./shell/log_archiver.sh --dry-run /var/log/myapp 30
```

---

## Running Tests

```bash
pip install -r requirements.txt pytest ruff
ruff check python tests
pytest -v
```

---

# License
**MIT License** — see [LICENSE](LICENSE).
