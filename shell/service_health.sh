#!/bin/bash
set -euo pipefail

# Quick systemd service health check
# Usage: ./service_health.sh [service1 service2 ...]

if [ $# -gt 0 ]; then
    SERVICES=("$@")
else
    SERVICES=(nginx sshd)
fi

if ! command -v systemctl >/dev/null 2>&1; then
    echo "Error: systemctl not found on this host." >&2
    exit 3
fi

FAILED=0
for S in "${SERVICES[@]}"; do
    if systemctl is-active --quiet "$S"; then
        echo "$S OK"
    else
        echo "$S DOWN"
        FAILED=1
    fi
done

exit "$FAILED"
