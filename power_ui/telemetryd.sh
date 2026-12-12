#!/bin/sh
# JODU52140 Power UI v4.2 Telemetry Cache Daemon

OUT="/tmp/telemetry.json"
TMP="/tmp/telemetry.json.tmp"
LOCK="/tmp/atc.lock"
HIST="/tmp/telemetry_hist.csv"
CELL_HIST="/tmp/cell_hist.csv"

esc_json() {
    printf '%s' "$1" | sed 's/\\/\\\\/g; s/"/\\"/g; s/\r//g' | tr '\n' ' '
}

atc() {
    flock -x "$LOCK" lux_atc "$1" 2>/dev/null | tr -d '\r' | sed 's/^Result:[[:space:]]*//; /^$/d; /^OK$/d'
}

pick_wan_if() {
    for iface in rmnet_data0 rmnet_data1 rmnet_data2 rmnet_data3 rmnet_data4 rmnet_data5; do
        if [ -d "/sys/class/net/$iface" ] && ip -4 -o addr show dev "$iface" 2>/dev/null | grep -q 'inet '; then
            echo "$iface"
            return
        fi
    done
    echo "rmnet_data0"
}

read_bytes() {
    cat "/sys/class/net/$1/statistics/$2" 2>/dev/null || echo 0
}

TICK=0
IMEI=""; MODE_PREF=""; NR_BANDS=""; LTE_BANDS=""; PCI_LOCK=""; SIM_SLOT=""; APN_RAW=""
VBAT_MV="null"; ADC0_MV="null"
RRC_STATE="UNKNOWN"; RRC_CODE=""; NR_TA="null"
PREV_TS=0; PREV_BR_RX=0; PREV_BR_TX=0; PREV_WAN_RX=0; PREV_WAN_TX=0; PREV_WAN_IP=""
touch "$HIST" "$CELL_HIST"

while true; do
    NOW_MS=$(awk '{printf "%.0f", $1 * 1000}' /proc/uptime 2>/dev/null || echo 0)
    [ "$NOW_MS" -eq 0 ] && NOW_MS=$(date +%s)000
    NOW_S=$(date +%s 2>/dev/null || echo 0)

    QENG_RAW=$(atc 'AT+QENG="servingcell"')
    QENG_LINE=$(echo "$QENG_RAW" | grep '+QENG: "servingcell"' | head -n 1)
    CA_RAW=$(atc 'AT+QCAINFO')

    if [ "$TICK" -eq 0 ]; then
        IMEI=$(atc 'AT+GSN' | grep -oE '[0-9]{14,16}' | head -n 1)
        MODE_PREF=$(atc 'AT+QNWPREFCFG="mode_pref"' | sed -n 's/.*mode_pref",[[:space:]]*\([^[:space:]]*\).*/\1/p' | head -n 1)
        NR_BANDS=$(atc 'AT+QNWPREFCFG="nr5g_band"' | sed -n 's/.*nr5g_band",[[:space:]]*\([^[:space:]]*\).*/\1/p' | head -n 1)
        LTE_BANDS=$(atc 'AT+QNWPREFCFG="lte_band"' | sed -n 's/.*lte_band",[[:space:]]*\([^[:space:]]*\).*/\1/p' | head -n 1)
        PCI_LOCK=$(atc 'AT+QNWLOCK="common/5g"' | sed -n 's/.*common\/5g",[[:space:]]*\(.*\)/\1/p' | head -n 1)
        SIM_SLOT=$(atc 'AT+QUIMSLOT?' | sed -n 's/.*+QUIMSLOT:[[:space:]]*\([0-9]*\).*/\1/p' | head -n 1)
        APN_RAW=$(atc 'AT+CGDCONT?')
        CBC_RAW=$(atc 'AT+CBC' | grep '+CBC:' | head -n 1)
        VBAT_RAW=$(echo "$CBC_RAW" | awk -F',' '{print $3}' | tr -d ' \t\r')
        case "$VBAT_RAW" in ''|*[!0-9]*) VBAT_MV="null" ;; *) VBAT_MV="$VBAT_RAW" ;; esac
        ADC_RAW=$(atc 'AT+QADC=0' | grep '+QADC:' | head -n 1)
        ADC_UV=$(echo "$ADC_RAW" | awk -F',' '{print $2}' | tr -d ' \t\r')
        case "$ADC_UV" in ''|*[!0-9]*) ADC0_MV="null" ;; *) ADC0_MV=$(awk -v u="$ADC_UV" 'BEGIN{printf "%.1f", u/1000}') ;; esac
        TA_RAW=$(atc 'AT+QNWCFG="nr5g_time_advance"' | grep '"nr5g_time_advance"' | head -n 1)
        TA_VAL=$(echo "$TA_RAW" | awk -F',' '{print $3}' | tr -d ' \t\r')
        case "$TA_VAL" in ''|*[!0-9]*) NR_TA="null" ;; *) NR_TA="$TA_VAL" ;; esac
        RRC_RAW=$(atc 'AT+QNWCFG="rrc_state"' | grep '"rrc_state"' | head -n 1)
        RRC_CODE=$(echo "$RRC_RAW" | awk -F',' '{print $4}' | tr -d ' \t\r"')
        case "$RRC_CODE" in
            0) RRC_STATE="RRC_IDLE" ;;
            1) RRC_STATE="RRC_INACTIVE" ;;
            2) RRC_STATE="RRC_CONNECTED" ;;
            *) RRC_STATE="UNKNOWN" ;;
        esac
    fi
    TICK=$(( (TICK + 1) % 5 ))

    RF_STATE="UNKNOWN"; RF_TECH=""; RF_DUPLEX=""; RF_MCC=""; RF_MNC=""
    RF_CID=""; RF_PCI=""; RF_TAC=""; RF_ARFCN=""; RF_BAND=""; RF_BW=""
    RF_RSRP=""; RF_RSRQ=""; RF_SINR=""
    if [ -n "$QENG_LINE" ]; then
        CLEAN=$(echo "$QENG_LINE" | sed 's/^+QENG:[[:space:]]*//; s/"//g')
        RF_STATE=$(echo "$CLEAN" | cut -d',' -f2)
        RF_TECH=$(echo "$CLEAN" | cut -d',' -f3)
        RF_DUPLEX=$(echo "$CLEAN" | cut -d',' -f4)
        RF_MCC=$(echo "$CLEAN" | cut -d',' -f5)
        RF_MNC=$(echo "$CLEAN" | cut -d',' -f6)
        RF_CID=$(echo "$CLEAN" | cut -d',' -f7)
        RF_PCI=$(echo "$CLEAN" | cut -d',' -f8)
        RF_TAC=$(echo "$CLEAN" | cut -d',' -f9)
        RF_ARFCN=$(echo "$CLEAN" | cut -d',' -f10)
        RF_BAND=$(echo "$CLEAN" | cut -d',' -f11)
        RF_BW=$(echo "$CLEAN" | cut -d',' -f12)
        RF_RSRP=$(echo "$CLEAN" | cut -d',' -f13)
        RF_RSRQ=$(echo "$CLEAN" | cut -d',' -f14)
        RF_SINR=$(echo "$CLEAN" | cut -d',' -f15)
    fi

    # Record unique cell sightings
    if [ -n "$RF_CID" ] && [ -n "$RF_PCI" ]; then
        CKEY="${RF_CID},${RF_PCI},${RF_ARFCN},${RF_BAND}"
        if ! grep -q "^${CKEY}," "$CELL_HIST" 2>/dev/null; then
            echo "${CKEY},${RF_RSRP:-0},${NOW_S}" >> "$CELL_HIST"
            tail -n 15 "$CELL_HIST" > "${CELL_HIST}.tmp" && mv "${CELL_HIST}.tmp" "$CELL_HIST"
        fi
    fi
    CELLS_JSON=$(awk -F',' 'BEGIN{printf "["} NR>1{printf ","} {printf "{\"cid\":\"%s\",\"pci\":\"%s\",\"arfcn\":\"%s\",\"band\":\"%s\",\"rsrp\":\"%s\",\"t\":%s}", $1,$2,$3,$4,$5,$6} END{printf "]"}' "$CELL_HIST")

    WAN_IF=$(pick_wan_if)
    BR_RX=$(read_bytes bridge0 rx_bytes)
    BR_TX=$(read_bytes bridge0 tx_bytes)
    WAN_RX=$(read_bytes "$WAN_IF" rx_bytes)
    WAN_TX=$(read_bytes "$WAN_IF" tx_bytes)

    BR_RX_MBPS="0.00"; BR_TX_MBPS="0.00"
    WAN_RX_MBPS="0.00"; WAN_TX_MBPS="0.00"
    if [ "$PREV_TS" -gt 0 ] && [ "$NOW_MS" -gt "$PREV_TS" ]; then
        DT_MS=$((NOW_MS - PREV_TS))
        if [ "$BR_RX" -ge "$PREV_BR_RX" ] && [ "$BR_TX" -ge "$PREV_BR_TX" ]; then
            BR_RX_MBPS=$(awk -v d="$((BR_RX - PREV_BR_RX))" -v t="$DT_MS" 'BEGIN{printf "%.2f", (d*8)/(t*1000)}')
            BR_TX_MBPS=$(awk -v d="$((BR_TX - PREV_BR_TX))" -v t="$DT_MS" 'BEGIN{printf "%.2f", (d*8)/(t*1000)}')
        fi
        if [ "$WAN_RX" -ge "$PREV_WAN_RX" ] && [ "$WAN_TX" -ge "$PREV_WAN_TX" ]; then
            WAN_RX_MBPS=$(awk -v d="$((WAN_RX - PREV_WAN_RX))" -v t="$DT_MS" 'BEGIN{printf "%.2f", (d*8)/(t*1000)}')
            WAN_TX_MBPS=$(awk -v d="$((WAN_TX - PREV_WAN_TX))" -v t="$DT_MS" 'BEGIN{printf "%.2f", (d*8)/(t*1000)}')
        fi
    fi
    PREV_TS=$NOW_MS
    PREV_BR_RX=$BR_RX; PREV_BR_TX=$BR_TX
    PREV_WAN_RX=$WAN_RX; PREV_WAN_TX=$WAN_TX

    LAN_IP4=$(ip -4 -o addr show dev bridge0 2>/dev/null | awk '{print $4}' | head -n 1)
    WAN_IP4=$(ip -4 -o addr show dev "$WAN_IF" 2>/dev/null | awk '{print $4}' | head -n 1)
    WAN_IP6=$(ip -6 -o addr show dev "$WAN_IF" scope global 2>/dev/null | awk '{print $4}' | head -n 1)

    if [ -n "$WAN_IP4" ] && [ "$WAN_IP4" != "$PREV_WAN_IP" ]; then
        [ -n "$PREV_WAN_IP" ] && /data/power_ui/tg_notify.sh "WAN IP changed: $PREV_WAN_IP -> $WAN_IP4" &
        PREV_WAN_IP="$WAN_IP4"
    fi

    H_RSRP="${RF_RSRP:-null}"; H_RSRQ="${RF_RSRQ:-null}"; H_SINR="${RF_SINR:-null}"
    case "$H_RSRP" in ''|*[!0-9.-]*) H_RSRP="null" ;; esac
    case "$H_RSRQ" in ''|*[!0-9.-]*) H_RSRQ="null" ;; esac
    case "$H_SINR" in ''|*[!0-9.-]*) H_SINR="null" ;; esac
    echo "${NOW_S},${H_RSRP},${H_RSRQ},${H_SINR},${BR_RX_MBPS},${BR_TX_MBPS}" >> "$HIST"
    tail -n 30 "$HIST" > "${HIST}.tmp" && mv "${HIST}.tmp" "$HIST"
    HIST_JSON=$(awk -F',' 'BEGIN{printf "["} NR>1{printf ","} {printf "{\"t\":%s,\"rsrp\":%s,\"rsrq\":%s,\"sinr\":%s,\"rx\":%s,\"tx\":%s}", $1,$2,$3,$4,$5,$6} END{printf "]"}' "$HIST")

    THERM_JSON="["
    FIRST=1
    for z in /sys/class/thermal/thermal_zone*; do
        [ -r "$z/temp" ] && [ -r "$z/type" ] || continue
        TNAME=$(cat "$z/type" 2>/dev/null)
        case "$TNAME" in
            cpuss-0-usr|mdmq6-0-usr|mdmss-0-usr|mdmss-1-usr|mdmss-2-usr|mdmss-3-usr|aoss-0-usr|modem-lte-sub6|modem-lte-sub6-pa2|modem-sdr0|pmx65_tz|modem-skin-usr|modem-ambient-usr)
                RAW_T=$(cat "$z/temp" 2>/dev/null)
                case "$RAW_T" in ''|*[!0-9-]*) continue ;; esac
                if [ "$RAW_T" -gt -30000 ] && [ "$RAW_T" -lt 150000 ]; then
                    TC=$(awk -v r="$RAW_T" 'BEGIN{printf "%.1f", r/1000}')
                    [ "$FIRST" -eq 0 ] && THERM_JSON="$THERM_JSON,"
                    THERM_JSON="${THERM_JSON}{\"name\":\"$TNAME\",\"c\":$TC}"
                    FIRST=0
                fi
                ;;
        esac
    done
    THERM_JSON="${THERM_JSON}]"

    UPTIME_S=$(cut -d. -f1 /proc/uptime 2>/dev/null || echo 0)
    MEM_TOTAL=$(awk '/^MemTotal:/{print int($2/1024)}' /proc/meminfo 2>/dev/null || echo 0)
    MEM_AVAIL=$(awk '/^MemAvailable:/{print int($2/1024)}' /proc/meminfo 2>/dev/null || echo 0)
    CWMP_EN=$(uci get cwmp.general.enable 2>/dev/null || echo "?")
    LAN_MODE=$(uci get lan.general.mode 2>/dev/null || echo "1")
    LAN_MAC=$(cat /sys/class/net/bridge0/address 2>/dev/null || uci get lan.general.mac_addr 2>/dev/null || echo "")
    DNS_LIST=$(uci get lan.dhcpv4.dnslist 2>/dev/null || echo "")
    TTL_VAL=$(cat /data/power_ui/ttl.conf 2>/dev/null || echo "0")
    WD_EN="0"; [ -r /data/power_ui/watchdog.conf ] && . /data/power_ui/watchdog.conf && WD_EN="${ENABLED:-0}"
    TG_OK="0"; [ -s /data/power_ui/telegram.conf ] && TG_OK="1"
    DEFAULT_APN=$(uci get 5g.sim.default_apn 2>/dev/null || echo "")
    APN1=$(echo "$APN_RAW" | grep '+CGDCONT: 1,' | cut -d'"' -f4)
    PDP1=$(echo "$APN_RAW" | grep '+CGDCONT: 1,' | cut -d'"' -f2)

    cat << EOF > "$TMP"
{
  "ts": $NOW_MS,
  "rf": {
    "state": "$(esc_json "$RF_STATE")",
    "tech": "$(esc_json "$RF_TECH")",
    "duplex": "$(esc_json "$RF_DUPLEX")",
    "mcc": "$(esc_json "$RF_MCC")",
    "mnc": "$(esc_json "$RF_MNC")",
    "cid": "$(esc_json "$RF_CID")",
    "pci": "$(esc_json "$RF_PCI")",
    "tac": "$(esc_json "$RF_TAC")",
    "arfcn": "$(esc_json "$RF_ARFCN")",
    "band": "$(esc_json "$RF_BAND")",
    "bw": "$(esc_json "$RF_BW")",
    "rsrp": "$(esc_json "$RF_RSRP")",
    "rsrq": "$(esc_json "$RF_RSRQ")",
    "sinr": "$(esc_json "$RF_SINR")",
    "ca": "$(esc_json "$CA_RAW")",
    "rrc_state": "$(esc_json "$RRC_STATE")",
    "rrc_code": "$(esc_json "$RRC_CODE")",
    "nr_ta": $NR_TA
  },
  "modem": {
    "imei": "$(esc_json "$IMEI")",
    "mode_pref": "$(esc_json "$MODE_PREF")",
    "nr5g_band": "$(esc_json "$NR_BANDS")",
    "lte_band": "$(esc_json "$LTE_BANDS")",
    "pci_lock": "$(esc_json "$PCI_LOCK")",
    "sim_slot": "$(esc_json "$SIM_SLOT")",
    "apn": "$(esc_json "${APN1:-$DEFAULT_APN}")",
    "pdp": "$(esc_json "${PDP1:-IPV4V6}")"
  },
  "net": {
    "wan_if": "$WAN_IF",
    "lan_ip4": "$(esc_json "$LAN_IP4")",
    "lan_mac": "$(esc_json "$LAN_MAC")",
    "wan_ip4": "$(esc_json "$WAN_IP4")",
    "wan_ip6": "$(esc_json "$WAN_IP6")",
    "dns": "$(esc_json "$DNS_LIST")",
    "br_rx_mbps": $BR_RX_MBPS,
    "br_tx_mbps": $BR_TX_MBPS,
    "wan_rx_mbps": $WAN_RX_MBPS,
    "wan_tx_mbps": $WAN_TX_MBPS,
    "ttl": "$(esc_json "$TTL_VAL")"
  },
  "thermals": $THERM_JSON,
  "history": $HIST_JSON,
  "cells": $CELLS_JSON,
  "sys": {
    "uptime_s": $UPTIME_S,
    "mem_total_mb": $MEM_TOTAL,
    "mem_avail_mb": $MEM_AVAIL,
    "cwmp_enable": "$(esc_json "$CWMP_EN")",
    "lan_mode": "$(esc_json "$LAN_MODE")",
    "wd_enabled": "$WD_EN",
    "tg_configured": "$TG_OK",
    "vbat_mv": $VBAT_MV,
    "adc0_mv": $ADC0_MV
  }
}
EOF
    mv "$TMP" "$OUT"
    sleep 4
done
