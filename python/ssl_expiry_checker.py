import datetime
import socket
import ssl
import sys
from typing import Any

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

logger = setup_logger("ssl_expiry_checker")


def get_ssl_expiry_date(hostname: str, port: int = 443, timeout: float = 5.0) -> datetime.datetime:
    """Fetch and parse the TLS certificate expiration timestamp in UTC."""
    context = ssl.create_default_context()
    with socket.create_connection((hostname, port), timeout=timeout) as sock:
        with context.wrap_socket(sock, server_hostname=hostname) as ssock:
            ssl_info = ssock.getpeercert()
            expiry_date_str = ssl_info["notAfter"]
            parsed = datetime.datetime.strptime(expiry_date_str, "%b %d %H:%M:%S %Y %Z")
            return parsed.replace(tzinfo=datetime.timezone.utc)


def check_ssl_domains(
    config_path: str = "config/ssl_domains.yaml",
    warn_days: int = 30,
    crit_days: int = 7,
    timeout: float = 5.0,
    notify: bool = False,
    json_output: bool = False,
) -> int:
    """Check SSL certificate expiration for all configured domains."""
    try:
        config = load_yaml_config(config_path)
    except Exception as exc:
        logger.error("Failed to load configuration: %s", exc)
        return EXIT_ERROR

    domains = config.get("domains", [])
    if not isinstance(domains, list):
        logger.error("Invalid 'domains' configuration: expected a list.")
        return EXIT_ERROR

    now = datetime.datetime.now(datetime.timezone.utc)
    results: list[dict[str, Any]] = []
    warnings: list[str] = []
    criticals: list[str] = []

    if not json_output:
        print(f"{'Domain':<30} {'Days Left':<10} {'Status'}")
        print("-" * 55)

    for item in domains:
        host = item.get("host")
        port = int(item.get("port", 443))
        if not host:
            logger.warning("Skipping domain entry without host: %s", item)
            continue

        try:
            expiry_date = get_ssl_expiry_date(host, port, timeout=timeout)
            days_left = (expiry_date - now).days

            if days_left <= 0:
                status = "EXPIRED"
                criticals.append(f"{host}:{port} certificate EXPIRED ({days_left} days)")
            elif days_left <= crit_days:
                status = "CRITICAL"
                criticals.append(f"{host}:{port} expires in {days_left} days")
            elif days_left <= warn_days:
                status = "WARNING"
                warnings.append(f"{host}:{port} expires in {days_left} days")
            else:
                status = "OK"

            results.append(
                {
                    "host": host,
                    "port": port,
                    "days_left": days_left,
                    "expires_at": expiry_date.isoformat(),
                    "status": status,
                }
            )
            if not json_output:
                print(f"{host:<30} {days_left:<10} {status}")
        except Exception as exc:
            criticals.append(f"{host}:{port} check ERROR: {exc}")
            results.append(
                {
                    "host": host,
                    "port": port,
                    "days_left": None,
                    "status": "ERROR",
                    "error": str(exc),
                }
            )
            if not json_output:
                print(f"{host:<30} {'ERROR':<10} {exc}")

    if criticals or warnings:
        notify_if_needed(
            title="SSL Certificate Expiry Alert",
            message="\n".join(criticals + warnings),
            notify=notify,
            config=config.get("alerts"),
        )

    exit_code = EXIT_CRITICAL if criticals else (EXIT_WARNING if warnings else EXIT_OK)
    if json_output:
        emit_json({"exit_code": exit_code, "results": results})
    return exit_code


def main(argv: list[str] | None = None) -> int:
    parser = build_arg_parser(
        "Check SSL certificate expiration for configured domains",
        default_config="config/ssl_domains.yaml",
    )
    parser.add_argument(
        "--warn-days",
        type=int,
        default=30,
        help="Days remaining threshold for WARNING (default: 30)",
    )
    parser.add_argument(
        "--crit-days",
        type=int,
        default=7,
        help="Days remaining threshold for CRITICAL (default: 7)",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=5.0,
        help="TLS connection timeout in seconds (default: 5.0)",
    )
    args = parser.parse_args(argv)
    return check_ssl_domains(
        config_path=args.config,
        warn_days=args.warn_days,
        crit_days=args.crit_days,
        timeout=args.timeout,
        notify=args.notify,
        json_output=args.json,
    )


if __name__ == "__main__":
    sys.exit(main())
