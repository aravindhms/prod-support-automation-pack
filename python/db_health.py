"""
DB Health Check Script
Runs a quick connectivity + query test on SQLite.
"""

import sqlite3
import sys

try:
    from python.logger import setup_logger
    from python.utils import (
        EXIT_CRITICAL,
        EXIT_OK,
        build_arg_parser,
        emit_json,
        notify_if_needed,
    )
except ImportError:
    from logger import setup_logger
    from utils import (
        EXIT_CRITICAL,
        EXIT_OK,
        build_arg_parser,
        emit_json,
        notify_if_needed,
    )

logger = setup_logger("db_health")


def check_db_health(
    db_path: str = "sample.db",
    query: str = "SELECT datetime('now');",
    timeout: float = 5.0,
    notify: bool = False,
    json_output: bool = False,
) -> int:
    """Verify SQLite connectivity and execute a lightweight health query."""
    conn: sqlite3.Connection | None = None
    try:
        conn = sqlite3.connect(db_path, timeout=timeout)
        cursor = conn.cursor()
        cursor.execute(query)
        row = cursor.fetchone()
        logger.info("DB Connection OK (%s): %s", db_path, row)
        if json_output:
            emit_json({"status": "OK", "db": db_path, "result": row})
        else:
            print("DB Connection OK:", row)
        return EXIT_OK
    except Exception as exc:
        logger.error("DB Connection FAILED (%s): %s", db_path, exc)
        notify_if_needed(
            title="Database Health Check Failed",
            message=f"Database '{db_path}' failed health query: {exc}",
            notify=notify,
        )
        if json_output:
            emit_json({"status": "CRITICAL", "db": db_path, "error": str(exc)})
        else:
            print("DB Connection FAILED:", exc)
        return EXIT_CRITICAL
    finally:
        if conn is not None:
            conn.close()


def main(argv: list[str] | None = None) -> int:
    parser = build_arg_parser("Run SQLite database connectivity and health check")
    parser.add_argument(
        "--db",
        default="sample.db",
        help="Path to SQLite database file (default: sample.db)",
    )
    parser.add_argument(
        "--query",
        default="SELECT datetime('now');",
        help="Health check SQL query to run",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=5.0,
        help="SQLite lock timeout in seconds (default: 5.0)",
    )
    args = parser.parse_args(argv)
    return check_db_health(
        db_path=args.db,
        query=args.query,
        timeout=args.timeout,
        notify=args.notify,
        json_output=args.json,
    )


if __name__ == "__main__":
    sys.exit(main())
