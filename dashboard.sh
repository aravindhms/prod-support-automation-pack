#!/bin/bash
#
# System Vitals Dashboard
# A dependency-free terminal dashboard for Linux
#

# --- CLI Options ---
PING_TARGET="${PING_TARGET:-8.8.8.8}"
REFRESH_INTERVAL="${REFRESH_INTERVAL:-10}"
RUN_ONCE=0
SERVICES_STR="${SERVICES_LIST:-sshd systemd-journald systemd-resolved systemd-logind docker cron}"

usage() {
    echo "Usage: $0 [options] [ping_target]"
    echo "  --interval <sec>     Refresh interval in seconds (default: 10)"
    echo "  --ping <host>        Ping target for latency check (default: 8.8.8.8)"
    echo "  --services \"a b\"     Space-separated systemd services to monitor"
    echo "  --once               Render one frame and exit"
    echo "  -h, --help           Show this help message"
}

while [ $# -gt 0 ]; do
    case "$1" in
        --interval)
            REFRESH_INTERVAL="${2:-10}"
            shift 2
            ;;
        --ping)
            PING_TARGET="${2:-8.8.8.8}"
            shift 2
            ;;
        --services)
            SERVICES_STR="${2:-$SERVICES_STR}"
            shift 2
            ;;
        --once)
            RUN_ONCE=1
            shift
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            PING_TARGET="$1"
            shift
            ;;
    esac
done

read -r -a SERVICES <<< "$SERVICES_STR"

if [ ! -r /proc/stat ] || [ ! -r /proc/net/dev ]; then
    echo "Error: /proc filesystem not available. dashboard.sh requires Linux." >&2
    exit 1
fi

# --- Safe tput helpers ---
safe_tput() {
    if [ -n "${TERM:-}" ] && [ "$TERM" != "dumb" ]; then
        tput "$@" 2>/dev/null || true
    fi
}

# Hide Cursor
safe_tput civis

cleanup() {
    safe_tput cnorm
    safe_tput sgr0
    if [ "$RUN_ONCE" -eq 0 ]; then
        clear 2>/dev/null || true
    fi
    exit 0
}
trap cleanup SIGINT SIGTERM

# --- Colors & Styles ---
BOLD=$(safe_tput bold)
RESET=$(safe_tput sgr0)
GREEN=$(safe_tput setaf 2)
RED=$(safe_tput setaf 1)
YELLOW=$(safe_tput setaf 3)
BLUE=$(safe_tput setaf 4)
CYAN=$(safe_tput setaf 6)
WHITE=$(safe_tput setaf 7)
ORANGE=$(safe_tput setaf 208)
if [ -z "$ORANGE" ]; then ORANGE="$YELLOW"; fi
BG_GREY=$(safe_tput setab 0)

# --- Helper Functions ---

# Draw a bar chart
# Usage: draw_bar <percentage> <width> [color_override]
draw_bar() {
    local percent=${1:-0}
    local width=${2:-20}
    local override_color=${3:-}

    if [ "$percent" -lt 0 ]; then percent=0; fi
    if [ "$percent" -gt 100 ]; then percent=100; fi

    local filled_len=$(( (percent * width) / 100 ))
    if [ "$filled_len" -gt "$width" ]; then filled_len=$width; fi
    if [ "$filled_len" -lt 0 ]; then filled_len=0; fi
    local empty_len=$(( width - filled_len ))

    local bar_color="$override_color"
    if [ -z "$bar_color" ]; then
        bar_color="$GREEN"
        if [ "$percent" -ge 50 ]; then bar_color="$YELLOW"; fi
        if [ "$percent" -ge 75 ]; then bar_color="$ORANGE"; fi
        if [ "$percent" -ge 90 ]; then bar_color="$RED"; fi
    fi

    printf "%s" "$bar_color"
    local i
    for ((i=0; i<filled_len; i++)); do printf "█"; done
    printf "%s" "${RESET}${BG_GREY}"
    for ((i=0; i<empty_len; i++)); do printf "░"; done
    printf "%s" "$RESET"
}

move_cursor() {
    safe_tput cup "$1" "$2"
}

human_readable_speed() {
    local bytes=${1:-0}
    if [ "$bytes" -lt 0 ]; then bytes=0; fi
    if [ "$bytes" -ge 1048576 ]; then
        echo "$((bytes / 1048576)) MB/s"
    else
        echo "$((bytes / 1024)) KB/s"
    fi
}

# --- Data Collection ---

# Updates CPU_USAGE, PREV_IDLE, and PREV_TOTAL in the current shell (no subshell)
update_cpu_usage() {
    local _cpu user nice system idle iowait irq softirq steal _guest _guest_nice
    read -r _cpu user nice system idle iowait irq softirq steal _guest _guest_nice < /proc/stat

    local total_idle=$((idle + iowait))
    local total_non_idle=$((user + nice + system + irq + softirq + steal))
    local total=$((total_idle + total_non_idle))

    local diff_idle=$((total_idle - PREV_IDLE))
    local diff_total=$((total - PREV_TOTAL))

    if [ "$diff_total" -le 0 ]; then
        CPU_USAGE=0
    else
        CPU_USAGE=$(( (1000 * (diff_total - diff_idle) / diff_total + 5) / 10 ))
    fi

    PREV_IDLE=$total_idle
    PREV_TOTAL=$total
}

get_mem_usage() {
    local free_out total used percent
    free_out=$(free -m 2>/dev/null | awk '/^Mem:/ {print $2, $3}')
    read -r total used <<< "$free_out"
    total=${total:-0}
    used=${used:-0}

    if [ "$total" -le 0 ]; then
        echo "0 0M 0M"
        return
    fi

    percent=$(( (used * 100) / total ))
    echo "$percent ${used}M ${total}M"
}

get_load_avg() {
    awk '{print $1, $2, $3}' /proc/loadavg
}

get_disk_io() {
    if [ -r /proc/diskstats ]; then
        awk '{r+=$6; w+=$10} END {printf "%d %d\n", r, w}' /proc/diskstats
    else
        echo "0 0"
    fi
}

get_net_totals() {
    awk -F'[: ]+' '/:/ {rx+=$3; tx+=$11} END {printf "%d %d\n", rx, tx}' /proc/net/dev
}

get_ip() {
    local ip=""
    if command -v hostname >/dev/null 2>&1; then
        ip=$(hostname -I 2>/dev/null | awk '{print $1}')
    fi
    if [ -z "$ip" ] && command -v ip >/dev/null 2>&1; then
        ip=$(ip -4 addr show 2>/dev/null | awk '/inet / && $2 !~ /^127\./ {sub(/\/.*/, "", $2); print $2; exit}')
    fi
    echo "${ip:-Unknown}"
}

# --- State Initialization ---
PREV_TOTAL=0
PREV_IDLE=0
CPU_USAGE=0
PREV_TIME=$(date +%s)
PREV_DISK_IO=$(get_disk_io)
read -r PREV_RX PREV_TX <<< "$(get_net_totals)"

# Seed CPU baseline, then wait briefly if running --once so delta is meaningful
read -r _ user nice system idle iowait irq softirq steal _ _ < /proc/stat
PREV_IDLE=$((idle + iowait))
PREV_TOTAL=$((user + nice + system + idle + iowait + irq + softirq + steal))
if [ "$RUN_ONCE" -eq 1 ]; then
    sleep 0.2
fi

MY_IP=$(get_ip)

get_layout() {
    local cols=$1
    if [ "$cols" -lt 100 ]; then
        echo "single"
    else
        echo "double"
    fi
}

# --- Main Loop ---
while true; do
    ROWS=$(safe_tput lines)
    COLS=$(safe_tput cols)
    ROWS=${ROWS:-24}
    COLS=${COLS:-100}
    HALF_COLS=$((COLS / 2))

    TIMESTAMP=$(date "+%H:%M:%S")
    HOSTNAME_VAL=$(hostname 2>/dev/null || echo "unknown")
    OS=$(uname -sr)
    UPTIME=$(uptime -p 2>/dev/null | sed 's/^up //' || uptime | awk -F'up ' '{print $2}' | awk -F',' '{print $1}')
    LOAD=$(get_load_avg)
    if command -v systemctl >/dev/null 2>&1; then
        SYS_STATE=$(systemctl is-system-running 2>/dev/null || echo "unknown")
    else
        SYS_STATE="n/a"
    fi

    update_cpu_usage

    MEM_DATA=$(get_mem_usage)
    read -r MEM_PCT MEM_USED MEM_TOTAL <<< "$MEM_DATA"

    CURR_TIME=$(date +%s)
    TIME_DIFF=$((CURR_TIME - PREV_TIME))
    if [ "$TIME_DIFF" -le 0 ]; then TIME_DIFF=1; fi

    read -r CURR_RX CURR_TX <<< "$(get_net_totals)"
    RX_DIFF=$((CURR_RX - PREV_RX))
    TX_DIFF=$((CURR_TX - PREV_TX))
    if [ "$RX_DIFF" -lt 0 ]; then RX_DIFF=0; fi
    if [ "$TX_DIFF" -lt 0 ]; then TX_DIFF=0; fi

    RX_SPEED=$(human_readable_speed $((RX_DIFF / TIME_DIFF)))
    TX_SPEED=$(human_readable_speed $((TX_DIFF / TIME_DIFF)))

    read -r CURR_R CURR_W <<< "$(get_disk_io)"
    read -r PREV_R PREV_W <<< "$PREV_DISK_IO"
    R_SECTORS=$((CURR_R - PREV_R))
    W_SECTORS=$((CURR_W - PREV_W))
    if [ "$R_SECTORS" -lt 0 ]; then R_SECTORS=0; fi
    if [ "$W_SECTORS" -lt 0 ]; then W_SECTORS=0; fi

    R_SPEED=$(human_readable_speed $((R_SECTORS * 512 / TIME_DIFF)))
    W_SPEED=$(human_readable_speed $((W_SECTORS * 512 / TIME_DIFF)))

    PREV_DISK_IO="$CURR_R $CURR_W"
    PREV_RX=$CURR_RX
    PREV_TX=$CURR_TX
    PREV_TIME=$CURR_TIME

    LAYOUT=$(get_layout "$COLS")

    if [ "$RUN_ONCE" -eq 0 ]; then
        clear 2>/dev/null || true
    fi

    # Header
    move_cursor 1 2
    echo "${BOLD}${CYAN} SERVER PERFORMANCE MONITOR ${RESET}"
    move_cursor 1 $((COLS - 20))
    echo "${WHITE}$TIMESTAMP${RESET}"

    move_cursor 3 2
    echo "Host: ${BOLD}$HOSTNAME_VAL${RESET} ($MY_IP)"
    move_cursor 3 $((HALF_COLS + 2))
    echo "OS: $OS"
    move_cursor 4 2
    echo "Uptime: $UPTIME"
    move_cursor 4 $((HALF_COLS + 2))
    echo "Load Avg: $LOAD | State: ${CYAN}$SYS_STATE${RESET}"

    move_cursor 5 0
    for ((i=0; i<COLS; i++)); do printf "─"; done
    printf "\n"

    read -r total_kb used_kb <<< "$(df -Pk | awk '!/^(Filesystem|tmpfs|cdrom|loop|udev|overlay)/ {t+=$2; u+=$3} END {printf "%d %d\n", t, u}')"
    total_kb=${total_kb:-0}
    used_kb=${used_kb:-0}
    disk_pct=$(( (used_kb * 100) / (total_kb + 1) ))

    if [ "$LAYOUT" = "double" ]; then
        move_cursor 7 2
        echo "${BOLD}CPU USAGE${RESET}"
        move_cursor 8 2
        printf "%3s%% " "$CPU_USAGE"
        draw_bar "$CPU_USAGE" 30
        printf "\n"

        move_cursor 10 2
        echo "${BOLD}MEMORY USAGE${RESET}"
        move_cursor 11 2
        printf "%3s%% " "$MEM_PCT"
        draw_bar "$MEM_PCT" 30
        echo " ($MEM_USED / $MEM_TOTAL)"

        move_cursor 13 2
        echo "${BOLD}SERVICE STATUS${RESET}"
        svc_row=14
        for svc in "${SERVICES[@]}"; do
            if command -v systemctl >/dev/null 2>&1 && systemctl is-active --quiet "$svc" 2>/dev/null; then
                status="${GREEN}● Active${RESET}"
            else
                status="${RED}● Inactive${RESET}"
            fi
            move_cursor "$svc_row" 2
            printf "%-15s %s\n" "$svc" "$status"
            svc_row=$((svc_row + 1))
        done

        move_cursor 7 $((HALF_COLS + 2))
        echo "${BOLD}NETWORK & STORAGE${RESET}"
        move_cursor 8 $((HALF_COLS + 2))
        echo "Net ↓: ${GREEN}$RX_SPEED${RESET} ↑: ${BLUE}$TX_SPEED${RESET}"
        move_cursor 9 $((HALF_COLS + 2))
        echo "Disk R: ${GREEN}$R_SPEED${RESET} W: ${BLUE}$W_SPEED${RESET}"

        move_cursor 10 $((HALF_COLS + 2))
        if ping_out=$(ping -c 1 -W 1 "$PING_TARGET" 2>/dev/null); then
            latency=$(echo "$ping_out" | awk -F'time=' 'NF>1 {split($2, a, " "); print a[1]; exit}')
            echo "Ping ($PING_TARGET): ${CYAN}${latency:-?} ms${RESET}"
        else
            echo "Ping ($PING_TARGET): ${RED}Offline${RESET}"
        fi

        move_cursor 11 $((HALF_COLS + 2))
        echo "${BOLD}DISK UTILIZATION${RESET}"
        move_cursor 12 $((HALF_COLS + 2))
        draw_bar "$disk_pct" 20
        echo " $disk_pct% ($((used_kb/1048576))G/$((total_kb/1048576))G)"

        PROCESS_ROW=22
        move_cursor $((PROCESS_ROW - 1)) 0
        for ((i=0; i<COLS; i++)); do printf "─"; done
        printf "\n"

        move_cursor $PROCESS_ROW 2
        echo "${BOLD}TOP CPU PROCESSES${RESET}"
        move_cursor $((PROCESS_ROW + 1)) 2
        printf "%-8s %-15s %-6s\n" "PID" "CMD" "%CPU"

        row=$((PROCESS_ROW + 2))
        while read -r pid comm pcpu; do
            move_cursor "$row" 2
            printf "%-8s %-15s %-6s\n" "$pid" "${comm:0:15}" "$pcpu"
            row=$((row + 1))
        done < <(ps -eo pid,comm,pcpu --sort=-pcpu | awk 'NR>1 && NR<=6')

        move_cursor $PROCESS_ROW $((HALF_COLS + 2))
        echo "${BOLD}TOP MEM PROCESSES${RESET}"
        move_cursor $((PROCESS_ROW + 1)) $((HALF_COLS + 2))
        printf "%-8s %-15s %-6s\n" "PID" "CMD" "%MEM"

        row=$((PROCESS_ROW + 2))
        while read -r pid comm pmem; do
            move_cursor "$row" $((HALF_COLS + 2))
            printf "%-8s %-15s %-6s\n" "$pid" "${comm:0:15}" "$pmem"
            row=$((row + 1))
        done < <(ps -eo pid,comm,pmem --sort=-pmem | awk 'NR>1 && NR<=6')
    else
        curr_row=6
        move_cursor $curr_row 2 && echo "System State: ${CYAN}$SYS_STATE${RESET}" && curr_row=$((curr_row+2))
        move_cursor $curr_row 2 && echo "CPU:" && move_cursor $((curr_row+1)) 2 && draw_bar "$CPU_USAGE" 40 && echo " ${CPU_USAGE}%" && curr_row=$((curr_row+2))
        move_cursor $curr_row 2 && echo "MEM: ($MEM_USED/$MEM_TOTAL)" && move_cursor $((curr_row+1)) 2 && draw_bar "$MEM_PCT" 40 && echo " ${MEM_PCT}%" && curr_row=$((curr_row+3))
        move_cursor $curr_row 2 && echo "Net ↓$RX_SPEED ↑$TX_SPEED | Disk R$R_SPEED W$W_SPEED" && curr_row=$((curr_row+2))
        move_cursor $curr_row 2 && echo "DISK USAGE:" && move_cursor $((curr_row+1)) 2 && draw_bar "$disk_pct" 40 && echo " $disk_pct%" && curr_row=$((curr_row+3))

        move_cursor $curr_row 2 && echo "${BOLD}TOP PROCESSES (CPU)${RESET}" && curr_row=$((curr_row+1))
        while read -r pid comm pcpu; do
            move_cursor "$curr_row" 2 && printf "%-8s %-15s %-6s\n" "$pid" "${comm:0:15}" "$pcpu"
            curr_row=$((curr_row+1))
        done < <(ps -eo pid,comm,pcpu --sort=-pcpu | awk 'NR>1 && NR<=4')
    fi

    if [ "$RUN_ONCE" -eq 1 ]; then
        safe_tput cnorm
        safe_tput sgr0
        exit 0
    fi

    move_cursor $((ROWS - 1)) 2
    echo "${WHITE}Press Ctrl+C to exit${RESET}"

    sleep "$REFRESH_INTERVAL"
done
