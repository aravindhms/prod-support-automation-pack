import argparse
import sys
from pathlib import Path

import sqlparse

try:
    from python.utils import EXIT_ERROR, EXIT_OK
except ImportError:
    from utils import EXIT_ERROR, EXIT_OK


def format_sql(sql: str, keyword_case: str = "upper", indent_width: int = 2) -> str:
    """Format SQL query text consistently."""
    return sqlparse.format(
        sql,
        reindent=True,
        keyword_case=keyword_case,
        indent_width=indent_width,
    ).strip()


def validate_sql_nonempty(sql: str) -> bool:
    """Return True if input parses into at least one non-whitespace SQL statement."""
    statements = [stmt for stmt in sqlparse.parse(sql) if str(stmt).strip()]
    return len(statements) > 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Format and validate SQL statements")
    parser.add_argument("sql", nargs="?", help="Inline SQL string (reads stdin if omitted)")
    parser.add_argument("--file", help="Path to a .sql file to format")
    parser.add_argument(
        "--keyword-case",
        choices=["upper", "lower", "capitalize"],
        default="upper",
        help="SQL keyword casing (default: upper)",
    )
    parser.add_argument(
        "--indent-width",
        type=int,
        default=2,
        help="Indentation width in spaces (default: 2)",
    )
    args = parser.parse_args(argv)

    if args.file:
        sql_path = Path(args.file)
        if not sql_path.exists():
            print(f"Error: SQL file not found: {sql_path}", file=sys.stderr)
            return EXIT_ERROR
        raw_sql = sql_path.read_text(encoding="utf-8")
    elif args.sql is not None:
        raw_sql = args.sql
    elif not sys.stdin.isatty():
        raw_sql = sys.stdin.read()
    else:
        raw_sql = input("Enter SQL: ")

    if not validate_sql_nonempty(raw_sql):
        print("Error: Empty or invalid SQL input.", file=sys.stderr)
        return EXIT_ERROR

    print(format_sql(raw_sql, keyword_case=args.keyword_case, indent_width=args.indent_width))
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
