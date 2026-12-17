#!/bin/bash
set -euo pipefail

# Process Restarter Script
# Checks if a process is running. If not, attempts to restart it.
# Usage: ./process_restarter.sh <process_name> "<start_command>"

PROCESS_NAME="${1:-}"
START_CMD="${2:-}"
LOG_FILE="${LOG_FILE:-/tmp/process_restarter.log}"

if [ -z "$PROCESS_NAME" ] || [ -z "$START_CMD" ]; then
    echo "Usage: $0 <process_name> \"<start_command>\"" >&2
    exit 1
fi

is_running() {
    if [ "${#PROCESS_NAME}" -gt 15 ]; then
        pgrep -f "$PROCESS_NAME" >/dev/null 2>&1
    else
        pgrep -x "$PROCESS_NAME" >/dev/null 2>&1
    fi
}

log_msg() {
    echo "$(date): $1" | tee -a "$LOG_FILE"
}

if is_running; then
    echo "$(date): Process '$PROCESS_NAME' is running."
    exit 0
fi

log_msg "Process '$PROCESS_NAME' is NOT running. Attempting to restart..."
bash -c "$START_CMD"

sleep 2
if is_running; then
    log_msg "Successfully restarted '$PROCESS_NAME'."
    exit 0
else
    log_msg "FAILED to restart '$PROCESS_NAME'."
    exit 1
fi
