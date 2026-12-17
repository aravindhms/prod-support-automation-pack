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
        resolve_path,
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
        resolve_path,
    )

logger = setup_logger("log_error_analyzer")


def analyze_logs(
    config_path: str = "config/log_config.yaml",
    log_file_override: str | None = None,
    keywords_override: list[str] | None = None,
    ignore_case: bool = False,
    notify: bool = False,
    json_output: bool = False,
) -> int:
    """Scan a log file for configured keywords without mutating missing files."""
    try:
        config = load_yaml_config(config_path)
    except FileNotFoundError:
        if log_file_override is None:
            logger.error("Config file not found: %s", config_path)
            return EXIT_ERROR
        config = {}
    except Exception as exc:
        logger.error("Error loading configuration: %s", exc)
        return EXIT_ERROR

    log_file_raw = log_file_override or config.get("log_file")
    keywords = keywords_override if keywords_override is not None else config.get("keywords", [])

    if not log_file_raw:
        logger.error("No log file specified in config or CLI.")
        return EXIT_ERROR

    log_path = resolve_path(log_file_raw)
    if not log_path.exists():
        logger.error("Log file not found: %s", log_path)
        return EXIT_ERROR

    prepared_keywords = [k.lower() if ignore_case else k for k in keywords]
    matches: list[dict[str, Any]] = []

    try:
        with log_path.open("r", encoding="utf-8", errors="replace") as handle:
            for line_num, line in enumerate(handle, 1):
                haystack = line.lower() if ignore_case else line
                for orig_kw, cmp_kw in zip(keywords, prepared_keywords):
                    if cmp_kw in haystack:
                        stripped = line.strip()
                        matches.append(
                            {"line_number": line_num, "keyword": orig_kw, "text": stripped}
                        )
                        if not json_output:
                            print(f"Line {line_num} [{orig_kw}]: {stripped}")
                        break
    except Exception as exc:
        logger.error("Error reading log file %s: %s", log_path, exc)
        return EXIT_ERROR

    if matches:
        logger.warning("Found %d matching log line(s) in %s", len(matches), log_path)
        notify_if_needed(
            title=f"Log Error Analyzer Alert ({len(matches)} matches)",
            message="\n".join(
                f"Line {m['line_number']} [{m['keyword']}]: {m['text']}" for m in matches[:20]
            ),
            notify=notify,
            config=config.get("alerts"),
        )
        exit_code = EXIT_CRITICAL
    else:
        logger.info("No matching keywords found in %s", log_path)
        exit_code = EXIT_OK

    if json_output:
        emit_json(
            {
                "exit_code": exit_code,
                "log_file": str(log_path),
                "match_count": len(matches),
                "matches": matches,
            }
        )
    return exit_code


def main(argv: list[str] | None = None) -> int:
    parser = build_arg_parser(
        "Scan a log file for error keywords",
        default_config="config/log_config.yaml",
    )
    parser.add_argument("--log-file", help="Override log file path from config")
    parser.add_argument("--keywords", nargs="+", help="Override keywords list")
    parser.add_argument(
        "-i",
        "--ignore-case",
        action="store_true",
        help="Perform case-insensitive keyword matching",
    )
    args = parser.parse_args(argv)
    return analyze_logs(
        config_path=args.config,
        log_file_override=args.log_file,
        keywords_override=args.keywords,
        ignore_case=args.ignore_case,
        notify=args.notify,
        json_output=args.json,
    )


if __name__ == "__main__":
    sys.exit(main())
