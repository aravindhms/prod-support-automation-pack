#!/bin/bash
set -euo pipefail

# Log Archiver Script
# Archives logs older than N days into a tar.gz file and deletes the originals.
# Usage: ./log_archiver.sh [--dry-run] <log_directory> <retention_days>

DRY_RUN=0
if [ "${1:-}" = "--dry-run" ]; then
    DRY_RUN=1
    shift
fi

LOG_DIR="${1:-}"
DAYS="${2:-}"

if [ -z "$LOG_DIR" ] || [ -z "$DAYS" ]; then
    echo "Usage: $0 [--dry-run] <log_directory> <retention_days>" >&2
    exit 1
fi

if ! [[ "$DAYS" =~ ^[0-9]+$ ]]; then
    echo "Error: retention_days must be a non-negative integer, got '$DAYS'." >&2
    exit 1
fi

if [ ! -d "$LOG_DIR" ]; then
    echo "Error: Directory '$LOG_DIR' does not exist." >&2
    exit 1
fi

ARCHIVE_DIR="$LOG_DIR/archive"
TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
LOG_FILE="${LOG_FILE:-$ARCHIVE_DIR/archiver.log}"

mkdir -p "$ARCHIVE_DIR"

log_msg() {
    echo "$(date): $1" | tee -a "$LOG_FILE"
}

log_msg "Starting archival for logs older than $DAYS days in $LOG_DIR"

mapfile -d '' FILES < <(find "$LOG_DIR" -maxdepth 1 -type f -mtime +"$DAYS" -print0)

if [ ${#FILES[@]} -eq 0 ]; then
    log_msg "No files found older than $DAYS days."
    exit 0
fi

ARCHIVE_NAME="logs_archive_${TIMESTAMP}.tar.gz"
ARCHIVE_PATH="$ARCHIVE_DIR/$ARCHIVE_NAME"

if [ "$DRY_RUN" -eq 1 ]; then
    log_msg "[DRY-RUN] Would archive ${#FILES[@]} file(s) to $ARCHIVE_PATH:"
    printf '  %s\n' "${FILES[@]}"
    exit 0
fi

if tar -czf "$ARCHIVE_PATH" -- "${FILES[@]}"; then
    log_msg "Successfully archived ${#FILES[@]} file(s) to $ARCHIVE_PATH"
    rm -f -- "${FILES[@]}"
    log_msg "Deleted original files."
else
    log_msg "Failed to create archive."
    exit 1
fi
