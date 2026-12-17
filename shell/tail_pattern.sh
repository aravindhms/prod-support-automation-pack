#!/bin/bash
set -euo pipefail

# Follow a log file and highlight matching regex lines
# Usage: ./tail_pattern.sh <log_file> <regex_pattern>

LOG_FILE="${1:-}"
PATTERN="${2:-}"

if [ -z "$LOG_FILE" ] || [ -z "$PATTERN" ]; then
    echo "Usage: $0 <log_file> <regex_pattern>" >&2
    exit 1
fi

if [ ! -f "$LOG_FILE" ]; then
    echo "Error: Log file '$LOG_FILE' does not exist." >&2
    exit 1
fi

tail -fn0 "$LOG_FILE" | grep --line-buffered -E "$PATTERN"
