#!/bin/bash
set -euo pipefail

# Quick System Health Snapshot
# Usage: ./system_health.sh [ping_target]

PING_TARGET="${1:-8.8.8.8}"

echo "=== SYSTEM HEALTH CHECK ==="
echo "Timestamp: $(date)"

echo ""
echo "--- CPU Usage ---"
if command -v top >/dev/null 2>&1; then
    top -bn1 | grep -i "cpu(s)" || uptime
else
    uptime
fi

echo ""
echo "--- Memory Usage ---"
if command -v free >/dev/null 2>&1; then
    free -h
else
    echo "free command not available"
fi

echo ""
echo "--- Disk Usage ---"
df -h

echo ""
echo "--- Network Check ($PING_TARGET) ---"
if ping -c 2 -W 2 "$PING_TARGET" >/dev/null 2>&1; then
    echo "Internet: OK"
    exit 0
else
    echo "Internet: FAIL"
    exit 2
fi
