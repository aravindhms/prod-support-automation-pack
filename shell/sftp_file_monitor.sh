#!/bin/bash
set -euo pipefail

# Watch an SFTP drop folder for newly created files using inotifywait
# Usage: ./sftp_file_monitor.sh <directory>

DIR="${1:-}"

if [ -z "$DIR" ]; then
    echo "Usage: $0 <directory>" >&2
    exit 1
fi

if [ ! -d "$DIR" ]; then
    echo "Error: Directory '$DIR' does not exist." >&2
    exit 1
fi

if ! command -v inotifywait >/dev/null 2>&1; then
    echo "Error: 'inotifywait' (inotify-tools) is not installed." >&2
    exit 1
fi

while inotifywait -q -e create,moved_to --format '%w%f' "$DIR"; do
    echo "$(date): New file arrived in $DIR"
done
