import argparse
import shutil
import sys

try:
    from python.utils import EXIT_CRITICAL, EXIT_ERROR, EXIT_OK
except ImportError:
    from utils import EXIT_CRITICAL, EXIT_ERROR, EXIT_OK


def check_disk_alert(path: str = "/", threshold: float = 80.0) -> int:
    """Lightweight standalone disk usage check with proper exit code."""
    try:
        total, used, _ = shutil.disk_usage(path)
    except OSError as exc:
        print(f"[ERROR] Could not inspect '{path}': {exc}", file=sys.stderr)
        return EXIT_ERROR

    percent = (used / total * 100) if total else 0.0
    if percent > threshold:
        print(f"[CRITICAL] Disk usage on {path}: {percent:.2f}% > {threshold:.1f}%")
        return EXIT_CRITICAL

    print(f"[OK] Disk usage on {path}: {percent:.2f}%")
    return EXIT_OK


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lightweight disk usage alert")
    parser.add_argument("path", nargs="?", default="/", help="Path to check (default: /)")
    parser.add_argument(
        "--threshold",
        type=float,
        default=80.0,
        help="Threshold percentage (default: 80)",
    )
    args = parser.parse_args(argv)
    return check_disk_alert(path=args.path, threshold=args.threshold)


if __name__ == "__main__":
    sys.exit(main())
