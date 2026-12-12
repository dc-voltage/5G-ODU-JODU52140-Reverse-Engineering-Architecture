#!/bin/sh
# JODU52140 Power UI v3.0 - 5G Self-Healing Auto-Watchdog
CONF="/data/power_ui/watchdog.conf"
LOG="/tmp/watchdog.log"
LOCK="/tmp/atc.lock"
FAILS=0

log_evt() {
    echo "$(date '+%Y-%m-%d %H:%M:%S') $1" >> "$LOG"
    tail -n 60 "$LOG" > "${LOG}.tmp" 2>/dev/null && mv "${LOG}.tmp" "$LOG"
}

while true; do
    ENABLED=0
    [ -r "$CONF" ] && . "$CONF"
    if [ "$ENABLED" != "1" ]; then
        FAILS=0
        sleep 30
        continue
    fi

    # Only attempt recovery if SIM/service is actually registered (CONNECT) or WAN IP exists
    QENG=$(flock -x "$LOCK" lux_atc 'AT+QENG="servingcell"' 2>/dev/null | grep '+QENG: "servingcell"' | head -n 1)
    STATE=$(echo "$QENG" | sed 's/"//g' | cut -d',' -f2)

    if [ "$STATE" != "CONNECT" ]; then
        log_evt "WARN: RF state=$STATE (not registered)"
        FAILS=$((FAILS + 1))
    elif ping -c 1 -W 2 1.1.1.1 >/dev/null 2>&1 || ping -c 1 -W 2 8.8.8.8 >/dev/null 2>&1; then
        [ "$FAILS" -gt 0 ] && log_evt "OK: connectivity restored"
        FAILS=0
    else
        FAILS=$((FAILS + 1))
        log_evt "FAIL ($FAILS/3): ping stall while state=$STATE"
    fi

    if [ "$FAILS" -ge 3 ]; then
        log_evt "RECOVERY: triggering WAN reconnect"
        /sbin/lux_qmap_api wan_backhaul_set 1 >/dev/null 2>&1 || true
        /data/power_ui/tg_notify.sh "Watchdog recovery: WAN reconnect triggered (state=$STATE)" &
        sleep 10
        if ! ping -c 1 -W 2 1.1.1.1 >/dev/null 2>&1; then
            log_evt "RECOVERY: triggering RF reset (AT+CFUN=1,1)"
            flock -x "$LOCK" lux_atc 'AT+CFUN=1,1' >/dev/null 2>&1 || true
            /data/power_ui/tg_notify.sh "Watchdog recovery: RF reset AT+CFUN=1,1 executed" &
        fi
        FAILS=0
        sleep 30
    fi

    sleep 30
done
