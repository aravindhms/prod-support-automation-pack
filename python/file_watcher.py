import json
import sys
import time
from pathlib import Path
from typing import Any

try:
    from python.logger import setup_logger
    from python.utils import (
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
        EXIT_ERROR,
        EXIT_OK,
        build_arg_parser,
        emit_json,
        load_yaml_config,
        notify_if_needed,
        resolve_path,
    )

logger = setup_logger("file_watcher")


def _wait_for_settle(file_path: Path, settle_seconds: float) -> bool:
    """Wait until a newly detected file's size stops changing."""
    if settle_seconds <= 0:
        return file_path.exists()
    try:
        prev_size = file_path.stat().st_size
        time.sleep(settle_seconds)
        return file_path.exists() and file_path.stat().st_size == prev_size
    except OSError:
        return False


def _load_seen_state(state_file: Path | None) -> set[str]:
    if not state_file or not state_file.exists():
        return set()
    try:
        data = json.loads(state_file.read_text(encoding="utf-8"))
        return set(data) if isinstance(data, list) else set()
    except Exception:
        return set()


def _save_seen_state(state_file: Path | None, seen: set[str]) -> None:
    if not state_file:
        return
    state_file.parent.mkdir(parents=True, exist_ok=True)
    state_file.write_text(json.dumps(sorted(seen)), encoding="utf-8")


def watch_directory(
    watch_path: Path,
    interval: float = 5.0,
    settle_seconds: float = 0.0,
    once: bool = False,
    state_file: Path | None = None,
    notify: bool = False,
    json_output: bool = False,
    alert_config: dict[str, Any] | None = None,
) -> int:
    """Watch a directory for newly arrived files."""
    if not watch_path.exists() or not watch_path.is_dir():
        logger.error("Watch path does not exist or is not a directory: %s", watch_path)
        return EXIT_ERROR

    if once and state_file is not None:
        seen = _load_seen_state(state_file)
    elif once:
        seen = set()
    else:
        seen = {p.name for p in watch_path.iterdir() if p.is_file()}

    try:
        while True:
            current = {p.name for p in watch_path.iterdir() if p.is_file()}
            new_files = sorted(current - seen)
            settled: list[str] = []

            for name in new_files:
                candidate = watch_path / name
                if _wait_for_settle(candidate, settle_seconds):
                    settled.append(name)

            if settled:
                logger.info("New files detected in %s: %s", watch_path, settled)
                notify_if_needed(
                    title="SFTP File Watcher Alert",
                    message=f"New files in {watch_path}: {', '.join(settled)}",
                    notify=notify,
                    config=alert_config,
                )
                if json_output:
                    emit_json({"watch_path": str(watch_path), "new_files": settled})

            seen.update(settled)
            seen.intersection_update(current)
            _save_seen_state(state_file, seen)

            if once:
                if json_output and not settled:
                    emit_json({"watch_path": str(watch_path), "new_files": []})
                return EXIT_OK

            time.sleep(interval)
    except KeyboardInterrupt:
        logger.info("File watcher stopped.")
        return EXIT_OK


def main(argv: list[str] | None = None) -> int:
    parser = build_arg_parser(
        "Watch an incoming/SFTP directory for newly dropped files",
        default_config="config/sftp_watch.yaml",
    )
    parser.add_argument("--path", help="Override watch_path from config")
    parser.add_argument(
        "--interval",
        type=float,
        help="Polling interval in seconds",
    )
    parser.add_argument(
        "--settle-seconds",
        type=float,
        default=0.0,
        help="Seconds to wait to confirm file size stopped changing (default: 0)",
    )
    parser.add_argument(
        "--state-file",
        help="Optional JSON file to persist seen filenames across --once runs",
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Perform a single scan and exit",
    )
    args = parser.parse_args(argv)

    try:
        cfg = load_yaml_config(args.config)
    except FileNotFoundError:
        if args.path is None:
            logger.error("Config file not found: %s", args.config)
            return EXIT_ERROR
        cfg = {}
    except Exception as exc:
        logger.error("Failed to load config: %s", exc)
        return EXIT_ERROR

    raw_path = args.path or cfg.get("watch_path")
    if not raw_path:
        logger.error("No watch_path specified.")
        return EXIT_ERROR

    interval = float(args.interval if args.interval is not None else cfg.get("interval", 5))
    state_path = Path(args.state_file) if args.state_file else None

    return watch_directory(
        watch_path=resolve_path(raw_path),
        interval=interval,
        settle_seconds=args.settle_seconds,
        once=args.once,
        state_file=state_path,
        notify=args.notify,
        json_output=args.json,
        alert_config=cfg.get("alerts"),
    )


if __name__ == "__main__":
    sys.exit(main())
