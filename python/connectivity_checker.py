import socket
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

logger = setup_logger("connectivity_checker")


def check_connectivity(
    config_path: str = "config/connectivity.yaml",
    timeout: float = 3.0,
    notify: bool = False,
    json_output: bool = False,
) -> int:
    """Validate TCP connectivity to configured host/port targets."""
    try:
        config = load_yaml_config(config_path)
    except Exception as exc:
        logger.error("Failed to load configuration: %s", exc)
        return EXIT_ERROR

    targets = config.get("targets", [])
    if not isinstance(targets, list):
        logger.error("Invalid 'targets' configuration: expected a list.")
        return EXIT_ERROR

    results: list[dict[str, Any]] = []
    failures: list[str] = []

    for item in targets:
        host = item.get("host")
        port = item.get("port")
        name = item.get("name", f"{host}:{port}")

        if not host or port is None:
            logger.warning("Skipping invalid target: %s", item)
            continue

        try:
            port_num = int(port)
            with socket.create_connection((host, port_num), timeout=timeout):
                logger.info("%s - Connection Successful (%s:%s)", name, host, port_num)
                results.append(
                    {"name": name, "host": host, "port": port_num, "status": "OK"}
                )
        except Exception as exc:
            msg = f"{name} - Connection FAILED ({host}:{port}) - Error: {exc}"
            logger.error(msg)
            failures.append(msg)
            results.append(
                {
                    "name": name,
                    "host": host,
                    "port": port,
                    "status": "CRITICAL",
                    "error": str(exc),
                }
            )

    if failures:
        notify_if_needed(
            title="TCP Connectivity Alert",
            message="\n".join(failures),
            notify=notify,
            config=config.get("alerts"),
        )

    exit_code = EXIT_CRITICAL if failures else EXIT_OK
    if json_output:
        emit_json({"exit_code": exit_code, "results": results})
    return exit_code


def main(argv: list[str] | None = None) -> int:
    parser = build_arg_parser(
        "Check TCP connectivity to configured hosts and ports",
        default_config="config/connectivity.yaml",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=3.0,
        help="TCP connection timeout in seconds (default: 3.0)",
    )
    args = parser.parse_args(argv)
    return check_connectivity(
        config_path=args.config,
        timeout=args.timeout,
        notify=args.notify,
        json_output=args.json,
    )


if __name__ == "__main__":
    sys.exit(main())
