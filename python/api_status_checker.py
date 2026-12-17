import sys
from typing import Any

import requests

try:
    from python.logger import setup_logger
    from python.utils import (
        EXIT_CRITICAL,
        EXIT_ERROR,
        EXIT_OK,
        EXIT_WARNING,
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
        EXIT_WARNING,
        build_arg_parser,
        emit_json,
        load_yaml_config,
        notify_if_needed,
    )

logger = setup_logger("api_status_checker")


def check_api_status(
    config_path: str = "config/monitor_urls.yaml",
    timeout: float = 5.0,
    notify: bool = False,
    json_output: bool = False,
) -> int:
    """Check HTTP status and latency for configured endpoints."""
    try:
        cfg = load_yaml_config(config_path)
    except Exception as exc:
        logger.error("Failed to load configuration: %s", exc)
        return EXIT_ERROR

    urls = cfg.get("urls", [])
    if not isinstance(urls, list):
        logger.error("Invalid 'urls' configuration: expected a list.")
        return EXIT_ERROR

    results: list[dict[str, Any]] = []
    failures: list[str] = []
    warnings: list[str] = []

    for item in urls:
        name = item.get("name", "Unknown")
        url = item.get("url")
        expected_status = item.get("expected_status")
        max_latency_ms = item.get("max_latency_ms")

        if not url:
            logger.warning("Skipping item with no URL: %s", item)
            continue

        try:
            response = requests.get(url, timeout=timeout)
            latency_ms = round(response.elapsed.total_seconds() * 1000, 2)
            status_ok = (
                response.status_code == expected_status
                if expected_status is not None
                else response.status_code < 400
            )
            slow = max_latency_ms is not None and latency_ms > float(max_latency_ms)

            entry = {
                "name": name,
                "url": url,
                "status_code": response.status_code,
                "latency_ms": latency_ms,
                "status": "OK" if status_ok and not slow else ("WARNING" if status_ok else "CRITICAL"),
            }
            results.append(entry)

            if not status_ok:
                msg = f"{name} ({url}) returned unexpected status {response.status_code}"
                logger.error("%s - Latency: %sms", msg, latency_ms)
                failures.append(msg)
            elif slow:
                msg = f"{name} ({url}) slow response: {latency_ms}ms > {max_latency_ms}ms"
                logger.warning(msg)
                warnings.append(msg)
            else:
                logger.info(
                    "%s - Status: %s - Latency: %sms",
                    name,
                    response.status_code,
                    latency_ms,
                )
        except requests.exceptions.RequestException as exc:
            msg = f"{name} ({url}) - DOWN - Error: {exc}"
            logger.error(msg)
            failures.append(msg)
            results.append(
                {
                    "name": name,
                    "url": url,
                    "status_code": None,
                    "latency_ms": None,
                    "status": "CRITICAL",
                    "error": str(exc),
                }
            )

    if failures or warnings:
        alert_lines = failures + warnings
        notify_if_needed(
            title="API Status Alert",
            message="\n".join(alert_lines),
            notify=notify,
            config=cfg.get("alerts"),
        )

    exit_code = EXIT_CRITICAL if failures else (EXIT_WARNING if warnings else EXIT_OK)
    if json_output:
        emit_json({"exit_code": exit_code, "results": results})
    return exit_code


def main(argv: list[str] | None = None) -> int:
    parser = build_arg_parser(
        "Check API endpoint uptime and response latency",
        default_config="config/monitor_urls.yaml",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=5.0,
        help="HTTP request timeout in seconds (default: 5.0)",
    )
    args = parser.parse_args(argv)
    return check_api_status(
        config_path=args.config,
        timeout=args.timeout,
        notify=args.notify,
        json_output=args.json,
    )


if __name__ == "__main__":
    sys.exit(main())
