import shutil
import sys
from typing import Any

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

logger = setup_logger("disk_space_monitor")


def check_disk_space(
    config_path: str = "config/disk_config.yaml",
    path_override: str | None = None,
    threshold_override: float | None = None,
    notify: bool = False,
    json_output: bool = False,
) -> int:
    """Check disk space utilization against configured threshold."""
    try:
        config = load_yaml_config(config_path)
    except FileNotFoundError:
        if path_override is None:
            logger.error("Config file not found: %s", config_path)
            return EXIT_ERROR
        config = {}
    except Exception as exc:
        logger.error("Error loading configuration: %s", exc)
        return EXIT_ERROR

    threshold = float(
        threshold_override
        if threshold_override is not None
        else config.get("threshold_percent", 80)
    )
    if path_override is not None:
        paths = [path_override]
    elif "paths" in config and isinstance(config["paths"], list):
        paths = config["paths"]
    else:
        paths = [config.get("path", "/")]

    results: list[dict[str, Any]] = []
    alerts: list[str] = []
    had_error = False

    for target_path in paths:
        try:
            total, used, free = shutil.disk_usage(target_path)
            total_gb = round(total / (2**30), 2)
            used_gb = round(used / (2**30), 2)
            free_gb = round(free / (2**30), 2)
            percent_used = round((used / total) * 100, 1) if total else 0.0

            logger.info("Disk Usage for %s:", target_path)
            logger.info("Total: %.2f GB | Used: %.2f GB (%.1f%%) | Free: %.2f GB", total_gb, used_gb, percent_used, free_gb)

            breached = percent_used > threshold
            if breached:
                msg = f"ALERT: Disk usage for {target_path} is {percent_used:.1f}% (threshold {threshold}%)"
                logger.warning(msg)
                alerts.append(msg)
            else:
                logger.info("Status: OK")

            results.append(
                {
                    "path": target_path,
                    "total_gb": total_gb,
                    "used_gb": used_gb,
                    "free_gb": free_gb,
                    "percent_used": percent_used,
                    "threshold_percent": threshold,
                    "status": "CRITICAL" if breached else "OK",
                }
            )
        except Exception as exc:
            logger.error("Error checking disk space for %s: %s", target_path, exc)
            had_error = True
            results.append({"path": target_path, "status": "ERROR", "error": str(exc)})

    if alerts:
        notify_if_needed(
            title="Disk Space Alert",
            message="\n".join(alerts),
            notify=notify,
            config=config.get("alerts"),
        )

    exit_code = EXIT_CRITICAL if alerts else (EXIT_ERROR if had_error else EXIT_OK)
    if json_output:
        emit_json({"exit_code": exit_code, "results": results})
    return exit_code


def main(argv: list[str] | None = None) -> int:
    parser = build_arg_parser(
        "Check disk space usage against configured thresholds",
        default_config="config/disk_config.yaml",
    )
    parser.add_argument("--path", help="Override filesystem path to inspect")
    parser.add_argument(
        "--threshold",
        type=float,
        help="Override usage threshold percentage",
    )
    args = parser.parse_args(argv)
    return check_disk_space(
        config_path=args.config,
        path_override=args.path,
        threshold_override=args.threshold,
        notify=args.notify,
        json_output=args.json,
    )


if __name__ == "__main__":
    sys.exit(main())
