import argparse
import hashlib
import os
import sys
from collections import defaultdict
from pathlib import Path

try:
    from python.logger import setup_logger
    from python.utils import EXIT_ERROR, EXIT_OK, emit_json
except ImportError:
    from logger import setup_logger
    from utils import EXIT_ERROR, EXIT_OK, emit_json

logger = setup_logger("duplicate_finder")

CHUNK_SIZE = 65536


def file_hash(path: Path, algorithm: str = "sha256") -> str:
    """Compute a streaming hash of a file without loading it all into memory."""
    hasher = hashlib.new(algorithm)
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(CHUNK_SIZE), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def find_duplicates(
    root: Path,
    algorithm: str = "sha256",
    min_size: int = 0,
) -> list[list[str]]:
    """Find duplicate files under root by grouping by byte size before hashing."""
    size_groups: dict[int, list[Path]] = defaultdict(list)

    for dirpath, _, filenames in os.walk(root, followlinks=False):
        for filename in filenames:
            candidate = Path(dirpath) / filename
            if candidate.is_symlink():
                continue
            try:
                size = candidate.stat().st_size
            except OSError as exc:
                logger.warning("Skipping %s: %s", candidate, exc)
                continue
            if size >= min_size:
                size_groups[size].append(candidate)

    duplicate_groups: list[list[str]] = []
    for candidates in size_groups.values():
        if len(candidates) < 2:
            continue
        hash_groups: dict[str, list[str]] = defaultdict(list)
        for path in candidates:
            try:
                digest = file_hash(path, algorithm=algorithm)
                hash_groups[digest].append(str(path))
            except OSError as exc:
                logger.warning("Could not hash %s: %s", path, exc)
        for paths in hash_groups.values():
            if len(paths) > 1:
                duplicate_groups.append(sorted(paths))

    return duplicate_groups


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Find duplicate files by size and content hash")
    parser.add_argument("path", help="Root directory to scan for duplicate files")
    parser.add_argument(
        "--algo",
        choices=["sha256", "md5", "sha1"],
        default="sha256",
        help="Hash algorithm (default: sha256)",
    )
    parser.add_argument(
        "--min-size",
        type=int,
        default=0,
        help="Minimum file size in bytes to consider (default: 0)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON output",
    )
    args = parser.parse_args(argv)

    root = Path(args.path)
    if not root.exists() or not root.is_dir():
        logger.error("Directory does not exist: %s", root)
        return EXIT_ERROR

    groups = find_duplicates(root, algorithm=args.algo, min_size=args.min_size)
    if args.json:
        emit_json({"root": str(root), "duplicate_groups": groups})
    elif not groups:
        print("No duplicate files found.")
    else:
        for group in groups:
            print("Duplicate group:")
            for item in group:
                print(f"  - {item}")
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
