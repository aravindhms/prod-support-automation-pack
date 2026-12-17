import subprocess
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

logger = setup_logger("service_checker")
DEFAULT_SERVICES = ["nginx", "sshd"]


def check_services(
    services: list[str],
    notify: bool = False,
    json_output: bool = False,
    alert_config: dict[str, Any] | None = None,
) -> int:
    """Check systemd service statuses and return EXIT_CRITICAL if any are down."""
    results: list[dict[str, str]] = []
    down_services: list[str] = []

    for svc in services:
        try:
            proc = subprocess.run(
                ["systemctl", "is-active", svc],
                capture_output=True,
                text=True,
                timeout=5,
            )
            status = proc.stdout.strip() or proc.stderr.strip() or "unknown"
            is_active = proc.returncode == 0 and status == "active"
            results.append({"service": svc, "status": status, "active": str(is_active)})

            if is_active:
                logger.info("%s: %s", svc, status)
            else:
                logger.error("%s: %s", svc, status)
                down_services.append(f"{svc}: {status}")
        except FileNotFoundError:
            logger.error("systemctl not found on this system.")
            if json_output:
                emit_json({"exit_code": EXIT_ERROR, "error": "systemctl not found"})
            return EXIT_ERROR
        except subprocess.SubprocessError as exc:
            logger.error("Failed checking service %s: %s", svc, exc)
            down_services.append(f"{svc}: error ({exc})")
            results.append({"service": svc, "status": "error", "error": str(exc)})

    if down_services:
        notify_if_needed(
            title="Systemd Service Alert",
            message="\n".join(down_services),
            notify=notify,
            config=alert_config,
        )

    exit_code = EXIT_CRITICAL if down_services else EXIT_OK
    if json_output:
        emit_json({"exit_code": exit_code, "results": results})
    return exit_code


def main(argv: list[str] | None = None) -> int:
    parser = build_arg_parser("Check systemd service health")
    parser.add_argument(
        "--services",
        nargs="+",
        help="List of systemd service names to check (default: nginx sshd)",
    )
    parser.add_argument(
        "--config",
        help="Optional YAML file containing a 'services' list",
    )
    args = parser.parse_args(argv)

    alert_cfg = None
    services = args.services
    if args.config:
        try:
            cfg = load_yaml_config(args.config)
            services = services or cfg.get("services", DEFAULT_SERVICES)
            alert_cfg = cfg.get("alerts")
        except Exception as exc:
            logger.error("Failed to load config: %s", exc)
            return EXIT_ERROR

    return check_services(
        services=services or DEFAULT_SERVICES,
        notify=args.notify,
        json_output=args.json,
        alert_config=alert_cfg,
    )


if __name__ == "__main__":
    sys.exit(main())
