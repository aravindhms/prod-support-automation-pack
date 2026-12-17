#!/bin/bash
set -euo pipefail

# Disk usage alert script (POSIX df output)
# Usage: ./disk_usage_alert.sh [path] [threshold_percent]

TARGET_PATH="${1:-/}"
THRESHOLD="${2:-80}"

if ! [[ "$THRESHOLD" =~ ^[0-9]+$ ]]; then
    echo "Error: threshold_percent must be an integer, got '$THRESHOLD'." >&2
    exit 3
fi

USE=$(df -P "$TARGET_PATH" | awk 'NR==2 {gsub(/%/, "", $5); print $5}')

if [ -z "$USE" ]; then
    echo "Error: Unable to determine disk usage for '$TARGET_PATH'." >&2
    exit 3
fi

if [ "$USE" -gt "$THRESHOLD" ]; then
    echo "[CRITICAL] Disk usage on '$TARGET_PATH': ${USE}% > ${THRESHOLD}%"
    exit 2
fi

echo "[OK] Disk usage on '$TARGET_PATH': ${USE}%"
exit 0
