#!/bin/bash
set -euo pipefail

# Cleanup old logs safely with optional --dry-run preview.
# Usage: ./cleanup_logs.sh [--dry-run] [log_dir] [retention_days]

DRY_RUN=0
if [ "${1:-}" = "--dry-run" ]; then
    DRY_RUN=1
    shift
fi

LOG_DIR="${1:-/var/log}"
DAYS="${2:-7}"

if ! [[ "$DAYS" =~ ^[0-9]+$ ]]; then
    echo "Error: retention_days must be a non-negative integer, got '$DAYS'." >&2
    exit 1
fi

if [ ! -d "$LOG_DIR" ]; then
    echo "Error: Directory '$LOG_DIR' does not exist." >&2
    exit 1
fi

if [ "$DRY_RUN" -eq 1 ]; then
    echo "[DRY-RUN] Would delete *.log files in '$LOG_DIR' older than $DAYS days:"
    find "$LOG_DIR" -maxdepth 2 -type f -name "*.log" -mtime +"$DAYS" -print
else
    find "$LOG_DIR" -maxdepth 2 -type f -name "*.log" -mtime +"$DAYS" -delete
    echo "Old logs older than $DAYS days cleaned in '$LOG_DIR'."
fi
