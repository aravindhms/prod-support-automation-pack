import os
import re
import sys
import time
from pathlib import Path
from typing import Any

try:
    from python.logger import setup_logger
    from python.utils import (
        EXIT_CRITICAL,
        EXIT_ERROR,
        EXIT_OK,
        build_arg_parser,
        load_yaml_config,
        notify_if_needed,
        resolve_path,
    )
except ImportError:
    from logger import setup_logger
    from utils import (
        EXIT_CRITICAL,
        EXIT_ERROR,
        EXIT_OK,
        build_arg_parser,
        load_yaml_config,
        notify_if_needed,
        resolve_path,
    )

logger = setup_logger("log_monitor")


def compile_patterns(raw_patterns: list[dict[str, Any]]) -> list[tuple[str, re.Pattern[str]]]:
    """Compile YAML pattern entries into (name, compiled_regex) pairs."""
    compiled: list[tuple[str, re.Pattern[str]]] = []
    for entry in raw_patterns:
        name = entry.get("name", "unnamed")
        pattern = entry.get("pattern")
        if not pattern:
            logger.warning("Skipping empty pattern entry: %s", entry)
            continue
        compiled.append((name, re.compile(pattern)))
    return compiled


def scan_lines(
    lines: list[str],
    compiled_patterns: list[tuple[str, re.Pattern[str]]],
    notify: bool = False,
    alert_config: dict[str, Any] | None = None,
) -> list[dict[str, str]]:
    """Scan lines against compiled regex patterns and return match records."""
    matches: list[dict[str, str]] = []
    for line in lines:
        stripped = line.rstrip("\r\n")
        for name, regex in compiled_patterns:
            if regex.search(stripped):
                logger.warning("[ALERT] Pattern matched: %s | %s", name, stripped)
                matches.append({"pattern": name, "line": stripped})

    if matches:
        notify_if_needed(
            title="Log Monitor Alert",
            message="\n".join(f"{m['pattern']}: {m['line']}" for m in matches[:20]),
            notify=notify,
            config=alert_config,
        )
    return matches


def monitor_file(
    log_path: Path,
    compiled_patterns: list[tuple[str, re.Pattern[str]]],
    from_start: bool = False,
    once: bool = False,
    poll_interval: float = 0.5,
    notify: bool = False,
    alert_config: dict[str, Any] | None = None,
) -> int:
    """Tail a log file with log-rotation and truncation handling."""
    if not log_path.exists():
        logger.error("Log file not found: %s", log_path)
        return EXIT_ERROR

    matches_found = 0
    handle = log_path.open("r", encoding="utf-8", errors="replace")
    try:
        stat = os.fstat(handle.fileno())
        current_inode = (stat.st_dev, stat.st_ino)
        if not from_start:
            handle.seek(0, os.SEEK_END)

        while True:
            batch = handle.readlines()
            if batch:
                matched = scan_lines(
                    batch,
                    compiled_patterns,
                    notify=notify,
                    alert_config=alert_config,
                )
                matches_found += len(matched)

            if once:
                break

            time.sleep(poll_interval)

            try:
                disk_stat = log_path.stat()
                disk_inode = (disk_stat.st_dev, disk_stat.st_ino)
                if disk_inode != current_inode or disk_stat.st_size < handle.tell():
                    logger.info("Detected rotation or truncation of %s; reopening.", log_path)
                    handle.close()
                    handle = log_path.open("r", encoding="utf-8", errors="replace")
                    current_inode = disk_inode
            except FileNotFoundError:
                logger.warning("Log file temporarily missing during rotation: %s", log_path)
    except KeyboardInterrupt:
        logger.info("Log monitor stopped.")
    finally:
        handle.close()

    if once and matches_found > 0:
        return EXIT_CRITICAL
    return EXIT_OK


def main(argv: list[str] | None = None) -> int:
    parser = build_arg_parser(
        "Monitor log files for regex patterns (supports log rotation)",
        default_config="config/log_patterns.yaml",
    )
    parser.add_argument(
        "--from-start",
        action="store_true",
        help="Read from the beginning of the file instead of seeking to EOF",
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Scan available lines once and exit (useful for cron/tests)",
    )
    parser.add_argument(
        "--poll-interval",
        type=float,
        default=0.5,
        help="Polling interval in seconds (default: 0.5)",
    )
    args = parser.parse_args(argv)

    try:
        cfg = load_yaml_config(args.config)
    except Exception as exc:
        logger.error("Failed to load config: %s", exc)
        return EXIT_ERROR

    log_file = cfg.get("log_file")
    if not log_file:
        logger.error("No 'log_file' specified in config.")
        return EXIT_ERROR

    compiled = compile_patterns(cfg.get("patterns", []))
    return monitor_file(
        log_path=resolve_path(log_file),
        compiled_patterns=compiled,
        from_start=args.from_start,
        once=args.once,
        poll_interval=args.poll_interval,
        notify=args.notify,
        alert_config=cfg.get("alerts"),
    )


if __name__ == "__main__":
    sys.exit(main())
