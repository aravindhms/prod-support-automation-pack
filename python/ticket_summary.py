"""
Ticket Summary Generator
Summarizes ERROR/WARNING/CRITICAL lines from automation or application logs into
a clean incident handoff report for L1/L2 support tickets.
"""

import argparse
import re
import sys
from collections import Counter
from pathlib import Path

try:
    from python.logger import setup_logger
    from python.utils import EXIT_ERROR, EXIT_OK, emit_json, resolve_path
except ImportError:
    from logger import setup_logger
    from utils import EXIT_ERROR, EXIT_OK, emit_json, resolve_path

logger = setup_logger("ticket_summary")

SEVERITY_RE = re.compile(r"\b(CRITICAL|ERROR|WARNING|ALERT|FAIL(?:ED)?)\b", re.IGNORECASE)


def summarize_log(
    log_path: Path,
    tail_lines: int = 500,
) -> dict:
    """Parse recent log lines and group recurring issues by severity and message."""
    lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
    recent = lines[-tail_lines:] if tail_lines > 0 else lines

    severity_counts: Counter[str] = Counter()
    message_counts: Counter[str] = Counter()

    for line in recent:
        match = SEVERITY_RE.search(line)
        if not match:
            continue
        severity = match.group(1).upper()
        if severity.startswith("FAIL"):
            severity = "FAILED"
        severity_counts[severity] += 1
        # Normalize leading timestamp/module prefix when possible for deduplication
        parts = line.split(" - ", 2)
        summary_msg = parts[-1].strip() if len(parts) >= 2 else line.strip()
        message_counts[summary_msg] += 1

    return {
        "log_file": str(log_path),
        "lines_scanned": len(recent),
        "total_incidents": sum(severity_counts.values()),
        "by_severity": dict(severity_counts),
        "top_messages": [
            {"message": msg, "count": count}
            for msg, count in message_counts.most_common(10)
        ],
    }


def format_summary_markdown(summary: dict) -> str:
    """Format a log summary dictionary as Markdown for ticket notes."""
    lines = [
        "# Incident & Support Ticket Summary",
        f"- **Source Log:** `{summary['log_file']}`",
        f"- **Lines Scanned:** {summary['lines_scanned']}",
        f"- **Total Incident Lines:** {summary['total_incidents']}",
        "",
        "## Severity Breakdown",
    ]
    if summary["by_severity"]:
        for sev, count in sorted(summary["by_severity"].items()):
            lines.append(f"- **{sev}:** {count}")
    else:
        lines.append("- No errors or warnings detected.")

    lines.extend(["", "## Top Recurring Messages"])
    if summary["top_messages"]:
        for item in summary["top_messages"]:
            lines.append(f"- ({item['count']}x) `{item['message']}`")
    else:
        lines.append("- None")

    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Generate a support ticket summary from log files"
    )
    parser.add_argument(
        "--log-file",
        default="automation.log",
        help="Log file to summarize (default: automation.log)",
    )
    parser.add_argument(
        "--tail",
        type=int,
        default=500,
        help="Number of trailing lines to inspect (default: 500, 0 for all)",
    )
    parser.add_argument(
        "--output",
        help="Optional output file path for the generated report",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON output",
    )
    args = parser.parse_args(argv)

    log_path = resolve_path(args.log_file)
    if not log_path.exists():
        logger.error("Log file not found: %s", log_path)
        return EXIT_ERROR

    summary = summarize_log(log_path, tail_lines=args.tail)
    if args.json:
        if args.output:
            import json

            Path(args.output).write_text(json.dumps(summary, indent=2), encoding="utf-8")
        else:
            emit_json(summary)
    else:
        report = format_summary_markdown(summary)
        if args.output:
            Path(args.output).write_text(report + "\n", encoding="utf-8")
        else:
            print(report)
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
