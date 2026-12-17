"""
System Monitor Script
Checks CPU and RAM usage and alerts if thresholds are exceeded.
Usage: python python/system_monitor.py --config config/system_config.yaml
"""

import sys
import time
from typing import Any

import psutil

try:
    from python.logger import setup_logger
    from python.utils import (
        EXIT_CRITICAL,
        EXIT_ERROR,
        EXIT_OK,
        build_arg_parser,
        emit_json,
        load_yaml_config,
        notify_if_needed,
    )
except ImportError:
    from logger import setup_logger
    from utils import (
        EXIT_CRITICAL,
        EXIT_ERROR,
        EXIT_OK,
        build_arg_parser,
        emit_json,
        load_yaml_config,
        notify_if_needed,
    )

logger = setup_logger("system_monitor")


def check_system_stats(
    config: dict[str, Any],
    notify: bool = False,
    json_output: bool = False,
) -> int:
    """Check CPU and RAM statistics against configured thresholds."""
    cpu_threshold = float(config.get("cpu_threshold", 80))
    ram_threshold = float(config.get("ram_threshold", 85))

    cpu_usage = psutil.cpu_percent(interval=1)
    ram_usage = psutil.virtual_memory().percent

    alerts: list[str] = []

    logger.info("Current Status: CPU: %s%% | RAM: %s%%", cpu_usage, ram_usage)

    if cpu_usage > cpu_threshold:
        msg = f"ALERT: High CPU Usage detected! Current: {cpu_usage}% (Threshold: {cpu_threshold}%)"
        logger.warning(msg)
        alerts.append(msg)

    if ram_usage > ram_threshold:
        msg = f"ALERT: High RAM Usage detected! Current: {ram_usage}% (Threshold: {ram_threshold}%)"
        logger.warning(msg)
        alerts.append(msg)

    if not alerts:
        logger.info("System health is within normal limits.")
    else:
        notify_if_needed(
            title="System Resource Alert",
            message="\n".join(alerts),
            notify=notify,
            config=config.get("alerts"),
        )

    exit_code = EXIT_CRITICAL if alerts else EXIT_OK
    if json_output:
        emit_json(
            {
                "exit_code": exit_code,
                "cpu_percent": cpu_usage,
                "cpu_threshold": cpu_threshold,
                "ram_percent": ram_usage,
                "ram_threshold": ram_threshold,
                "alerts": alerts,
            }
        )
    return exit_code


def main(argv: list[str] | None = None) -> int:
    parser = build_arg_parser(
        "System Resource Monitor",
        default_config="config/system_config.yaml",
    )
    parser.add_argument(
        "--loop",
        action="store_true",
        help="Run continuously using check_interval from config",
    )
    args = parser.parse_args(argv)

    try:
        config = load_yaml_config(args.config)
    except Exception as exc:
        logger.error("Error loading config: %s", exc)
        return EXIT_ERROR

    if not args.loop:
        return check_system_stats(config, notify=args.notify, json_output=args.json)

    interval = int(config.get("check_interval", 60))
    try:
        while True:
            check_system_stats(config, notify=args.notify, json_output=args.json)
            time.sleep(interval)
    except KeyboardInterrupt:
        logger.info("System monitor stopped.")
        return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
