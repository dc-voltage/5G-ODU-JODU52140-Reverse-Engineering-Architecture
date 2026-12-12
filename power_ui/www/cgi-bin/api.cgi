#!/bin/sh
# JODU52140 Power UI v4.0 Final Complete Edition CGI API

LOCK="/tmp/atc.lock"
AUTH_FILE="/data/power_ui/auth.conf"
SESS_FILE="/tmp/power_ui_sessions"
TTL_FILE="/data/power_ui/ttl.conf"
WD_CONF="/data/power_ui/watchdog.conf"
WD_LOG="/tmp/watchdog.log"
TG_CONF="/data/power_ui/telegram.conf"
PCAP_FILE="/tmp/capture.pcap"

esc_json() {
    printf '%s' "$1" | sed 's/\\/\\\\/g; s/"/\\"/g; s/\r//g' | tr '\n' ' '
}

urldecode() {
    printf '%b' "$(printf '%s' "$1" | sed 's/+/ /g; s/%\([0-9A-Fa-f][0-9A-Fa-f]\)/\\x\1/g')"
}

get_param() {
    printf '%s' "$1" | tr '&' '\n' | grep "^${2}=" | head -n 1 | cut -d'=' -f2-
}

atc() {
    flock -x "$LOCK" lux_atc "$1" 2>&1 | tr -d '\r'
}

json_hdr() {
    echo "Content-Type: application/json"
    echo "Cache-Control: no-store"
    echo ""
}

ensure_auth_file() {
    if [ ! -f "$AUTH_FILE" ]; then
        mkdir -p /data/power_ui
        DEF_HASH=$(printf '%s' "Admin@1234" | sha256sum | awk '{print $1}')
        echo "admin:${DEF_HASH}" > "$AUTH_FILE"
        chmod 600 "$AUTH_FILE"
    fi
}

check_token() {
    local tok="$1"
    [ -z "$tok" ] && [ -n "$HTTP_X_AUTH_TOKEN" ] && tok="$HTTP_X_AUTH_TOKEN"
    [ -z "$tok" ] && [ -n "$HTTP_COOKIE" ] && tok=$(echo "$HTTP_COOKIE" | tr ';' '\n' | sed 's/^[[:space:]]*//' | grep '^pui_token=' | head -n 1 | cut -d'=' -f2-)
    [ -z "$tok" ] && return 1
    [ -f "$SESS_FILE" ] || return 1
    grep -q "^${tok}:" "$SESS_FILE"
}

BODY=""
if [ "$REQUEST_METHOD" = "POST" ] && [ "${CONTENT_LENGTH:-0}" -gt 0 ] 2>/dev/null; then
    BODY=$(dd bs=1 count="$CONTENT_LENGTH" 2>/dev/null)
fi

PARAMS="${QUERY_STRING}"
[ -n "$BODY" ] && PARAMS="${PARAMS}&${BODY}"

ACTION=$(urldecode "$(get_param "$PARAMS" action)")
TOKEN=$(urldecode "$(get_param "$PARAMS" token)")

# Binary downloads
if [ "$ACTION" = "pcap_download" ]; then
    if ! check_token "$TOKEN"; then
        json_hdr; echo '{"ok":false,"error":"unauthorized"}'; exit 0
    fi
    if [ -f "$PCAP_FILE" ]; then
        echo "Content-Type: application/vnd.tcpdump.pcap"
        echo "Content-Disposition: attachment; filename=\"jodu52140_capture.pcap\""
        echo "Content-Length: $(wc -c < "$PCAP_FILE")"
        echo ""
        cat "$PCAP_FILE"
    else
        json_hdr; echo '{"ok":false,"error":"no capture.pcap"}'
    fi
    exit 0
fi

if [ "$ACTION" = "backup_tar" ]; then
    if ! check_token "$TOKEN"; then
        json_hdr; echo '{"ok":false,"error":"unauthorized"}'; exit 0
    fi
    TMP_EFS="/tmp/_efs2_backup.bin"
    rm -f "$TMP_EFS"
    nanddump -q --bb=skipbad -f "$TMP_EFS" /dev/mtd2 >/dev/null 2>&1 || true
    echo "Content-Type: application/gzip"
    echo "Content-Disposition: attachment; filename=\"jodu52140_backup.tar.gz\""
    echo ""
    tar -czf - /data/power_ui /etc/config /etc/systemd/system /etc/udev/rules.d "$TMP_EFS" 2>/dev/null
    rm -f "$TMP_EFS"
    exit 0
fi

json_hdr
ensure_auth_file

# Public endpoints
case "$ACTION" in
    login)
        USER=$(urldecode "$(get_param "$PARAMS" username)")
        PASS=$(urldecode "$(get_param "$PARAMS" password)")
        PHASH=$(printf '%s' "$PASS" | sha256sum | awk '{print $1}')
        EXPECTED=$(grep "^${USER}:" "$AUTH_FILE" | head -n 1 | cut -d':' -f2-)
        if [ -n "$EXPECTED" ] && [ "$PHASH" = "$EXPECTED" ]; then
            NEW_TOK=$(head -c 16 /dev/urandom | od -An -tx1 | tr -d ' \n')
            echo "${NEW_TOK}:${USER}:$(date +%s)" >> "$SESS_FILE"
            tail -n 20 "$SESS_FILE" > "${SESS_FILE}.tmp" && mv "${SESS_FILE}.tmp" "$SESS_FILE"
            echo "{\"ok\":true,\"token\":\"$NEW_TOK\",\"user\":\"$(esc_json "$USER")\"}"
        else
            echo '{"ok":false,"error":"Invalid credentials"}'
        fi
        exit 0
        ;;
    auth_check)
        if check_token "$TOKEN"; then
            echo '{"ok":true,"authenticated":true}'
        else
            echo '{"ok":false,"authenticated":false}'
        fi
        exit 0
        ;;
    logout)
        if [ -n "$TOKEN" ] && [ -f "$SESS_FILE" ]; then
            grep -v "^${TOKEN}:" "$SESS_FILE" > "${SESS_FILE}.tmp" && mv "${SESS_FILE}.tmp" "$SESS_FILE"
        fi
        echo '{"ok":true}'
        exit 0
        ;;
    telemetry)
        if [ -r /tmp/telemetry.json ]; then
            cat /tmp/telemetry.json
        else
            echo '{"error":"telemetry cache not ready"}'
        fi
        exit 0
        ;;
esac

if ! check_token "$TOKEN"; then
    echo '{"ok":false,"error":"unauthorized"}'
    exit 0
fi

case "$ACTION" in
    full_state)
        ETH_SPD=$(cat /sys/class/net/eth0/speed 2>/dev/null || echo "?")
        ETH_DUP=$(cat /sys/class/net/eth0/duplex 2>/dev/null || echo "?")
        ETH_CAR=$(cat /sys/class/net/eth0/carrier 2>/dev/null || echo "0")
        RT4=$(ip route 2>/dev/null)
        RT6=$(ip -6 route 2>/dev/null)
        FW_PF=$(uci show firewall 2>/dev/null | grep -iE "port_forward|redirect|dmz|alg" | head -n 30)
        UPNP=$(cat /etc/config/upnpd 2>/dev/null)
        ALG=$(cat /etc/config/alg 2>/dev/null)
        OVPN=$(ubus call luxslam openvpn '{"cmd":"get","class":"general"}' 2>&1)
        IPSEC=$(ubus call luxslam ipsec '{"cmd":"get","class":"general"}' 2>&1)
        BT_EN=$(uci get bluetooth.general.enable 2>/dev/null || echo "0")
        AR_SCH=$(uci get sys.autoreboot.schedule 2>/dev/null || echo "0")
        AR_DAY=$(uci get sys.autoreboot.reboot_day 2>/dev/null || echo "0")
        AR_TIME=$(uci get sys.autoreboot.reboot_time 2>/dev/null || echo "0")
        FW_DATE=$(uci get sys.firmware.last_fw_builddate 2>/dev/null || echo "")
        SMSC=$(uci get sms.@sms_settings[0].center_number 2>/dev/null || echo "")
        DHCP_START=$(uci get lan.dhcpv4.start_addr 2>/dev/null || echo "192.168.225.20")
        DHCP_END=$(uci get lan.dhcpv4.end_addr 2>/dev/null || echo "192.168.225.60")
        DHCP_LEASE=$(uci get lan.dhcpv4.lease_time 2>/dev/null || echo "86400")
        LAN_IP=$(uci get lan.ipv4.ip_addr 2>/dev/null || echo "192.168.225.1")
        GPIO_PID=$(pgrep -f lux_gpio_event 2>/dev/null | head -n 1 || echo "")
        USBCFG=$(atc 'AT+QCFG="usbcfg"')
        echo "{\"ok\":true,\"eth\":{\"speed\":\"$ETH_SPD\",\"duplex\":\"$ETH_DUP\",\"carrier\":\"$ETH_CAR\"},\"routes4\":\"$(esc_json "$RT4")\",\"routes6\":\"$(esc_json "$RT6")\",\"firewall\":\"$(esc_json "$FW_PF")\",\"upnp\":\"$(esc_json "$UPNP")\",\"alg\":\"$(esc_json "$ALG")\",\"openvpn\":\"$(esc_json "$OVPN")\",\"ipsec\":\"$(esc_json "$IPSEC")\",\"bt_enable\":\"$BT_EN\",\"autoreboot\":{\"schedule\":\"$AR_SCH\",\"day\":\"$AR_DAY\",\"time\":\"$AR_TIME\"},\"fw_build\":\"$(esc_json "$FW_DATE")\",\"smsc\":\"$(esc_json "$SMSC")\",\"dhcp\":{\"ip\":\"$LAN_IP\",\"start\":\"$DHCP_START\",\"end\":\"$DHCP_END\",\"lease\":\"$DHCP_LEASE\"},\"gpio_pid\":\"$GPIO_PID\",\"usbcfg\":\"$(esc_json "$USBCFG")\"}"
        ;;

    change_pwd)
        NEW_PWD=$(urldecode "$(get_param "$PARAMS" new_password)")
        if [ ${#NEW_PWD} -lt 6 ]; then
            echo '{"ok":false,"error":"Password must be >= 6 chars"}'
        else
            NHASH=$(printf '%s' "$NEW_PWD" | sha256sum | awk '{print $1}')
            echo "admin:${NHASH}" > "$AUTH_FILE"
            chmod 600 "$AUTH_FILE"
            sync
            echo '{"ok":true,"status":"Password updated"}'
        fi
        ;;

    clients)
        CLIENTS="["
        FIRST=1
        if [ -f /tmp/dhcp.leases ]; then
            while read -r exp mac ip host cid; do
                [ -z "$ip" ] && continue
                [ "$FIRST" -eq 0 ] && CLIENTS="$CLIENTS,"
                CLIENTS="${CLIENTS}{\"ip\":\"$(esc_json "$ip")\",\"mac\":\"$(esc_json "$mac")\",\"host\":\"$(esc_json "$host")\",\"exp\":\"$(esc_json "$exp")\",\"src\":\"dhcp\"}"
                FIRST=0
            done < /tmp/dhcp.leases
        fi
        if [ -f /proc/net/arp ]; then
            tail -n +2 /proc/net/arp | while read -r ip hwtype flags mac mask dev; do
                [ "$mac" = "00:00:00:00:00:00" ] && continue
                echo "${ip}|${mac}|${dev}"
            done > /tmp/_arp_list
            while IFS='|' read -r ip mac dev; do
                [ -z "$ip" ] && continue
                echo "$CLIENTS" | grep -q "\"$ip\"" && continue
                [ "$FIRST" -eq 0 ] && CLIENTS="$CLIENTS,"
                CLIENTS="${CLIENTS}{\"ip\":\"$(esc_json "$ip")\",\"mac\":\"$(esc_json "$mac")\",\"host\":\"$dev\",\"exp\":\"ARP\",\"src\":\"arp\"}"
                FIRST=0
            done < /tmp/_arp_list
            rm -f /tmp/_arp_list
        fi
        echo "{\"ok\":true,\"clients\":${CLIENTS}]}"
        ;;

    routing_table)
        RT4=$(ip route 2>/dev/null)
        RT6=$(ip -6 route 2>/dev/null)
        echo "{\"ok\":true,\"ipv4\":\"$(esc_json "$RT4")\",\"ipv6\":\"$(esc_json "$RT6")\"}"
        ;;

    scan_cells)
        RAW=$(atc 'AT+QENG="neighbourcell"')
        LINES=$(echo "$RAW" | grep '+QENG: "neighbourcell' || true)
        if [ -z "$LINES" ]; then
            RAW2=$(atc 'AT+QSCAN=3,1')
            RAW="${RAW} ${RAW2}"
        fi
        echo "{\"ok\":true,\"raw\":\"$(esc_json "$RAW")\"}"
        ;;

    set_mode)
        MODE=$(urldecode "$(get_param "$PARAMS" mode)")
        case "$MODE" in
            AUTO|NR5G|LTE|LTE:NR5G|NR5G:LTE)
                OUT=$(atc "AT+QNWPREFCFG=\"mode_pref\",$MODE")
                echo "{\"ok\":true,\"mode\":\"$MODE\",\"output\":\"$(esc_json "$OUT")\"}"
                ;;
            *) echo '{"ok":false,"error":"invalid mode"}' ;;
        esac
        ;;

    set_bands)
        NR=$(urldecode "$(get_param "$PARAMS" nr_bands)" | tr -cd '0-9:')
        LTE=$(urldecode "$(get_param "$PARAMS" lte_bands)" | tr -cd '0-9:')
        OUT=""
        [ -n "$NR" ] && OUT="$OUT $(atc "AT+QNWPREFCFG=\"nr5g_band\",$NR")"
        [ -n "$LTE" ] && OUT="$OUT $(atc "AT+QNWPREFCFG=\"lte_band\",$LTE")"
        echo "{\"ok\":true,\"nr\":\"$NR\",\"lte\":\"$LTE\",\"output\":\"$(esc_json "$OUT")\"}"
        ;;

    pci_lock)
        EN=$(urldecode "$(get_param "$PARAMS" enable)" | tr -cd '0-9')
        if [ "$EN" = "0" ]; then
            OUT=$(atc 'AT+QNWLOCK="common/5g",0')
            echo "{\"ok\":true,\"locked\":false,\"output\":\"$(esc_json "$OUT")\"}"
        else
            PCI=$(urldecode "$(get_param "$PARAMS" pci)" | tr -cd '0-9')
            ARFCN=$(urldecode "$(get_param "$PARAMS" arfcn)" | tr -cd '0-9')
            SCS=$(urldecode "$(get_param "$PARAMS" scs)" | tr -cd '0-9')
            BAND=$(urldecode "$(get_param "$PARAMS" band)" | tr -cd '0-9')
            [ -z "$SCS" ] && SCS="30"
            if [ -n "$PCI" ] && [ -n "$ARFCN" ] && [ -n "$BAND" ]; then
                OUT=$(atc "AT+QNWLOCK=\"common/5g\",$PCI,$ARFCN,$SCS,$BAND")
                echo "{\"ok\":true,\"locked\":true,\"output\":\"$(esc_json "$OUT")\"}"
            else
                echo '{"ok":false,"error":"pci, arfcn, band required"}'
            fi
        fi
        ;;

    sim_slot)
        SLOT=$(urldecode "$(get_param "$PARAMS" slot)" | tr -cd '12')
        if [ "$SLOT" = "1" ] || [ "$SLOT" = "2" ]; then
            touch /etc/config/lux_sim_slot
            OUT=$(atc "AT+QUIMSLOT=$SLOT")
            echo "{\"ok\":true,\"slot\":$SLOT,\"output\":\"$(esc_json "$OUT")\"}"
        else
            echo '{"ok":false,"error":"slot must be 1 or 2"}'
        fi
        ;;

    set_apn)
        APN=$(urldecode "$(get_param "$PARAMS" apn)" | tr -cd 'A-Za-z0-9._-')
        PDP=$(urldecode "$(get_param "$PARAMS" pdp)" | tr -cd 'A-Z0-9')
        [ -z "$PDP" ] && PDP="IPV4V6"
        if [ -n "$APN" ]; then
            OUT=$(atc "AT+CGDCONT=1,\"$PDP\",\"$APN\"")
            uci set 5g.sim.default_apn="$APN" 2>/dev/null
            uci commit 5g 2>/dev/null
            echo "{\"ok\":true,\"apn\":\"$APN\",\"pdp\":\"$PDP\",\"output\":\"$(esc_json "$OUT")\"}"
        else
            echo '{"ok":false,"error":"empty apn"}'
        fi
        ;;

    apn_repair)
        OP=$(urldecode "$(get_param "$PARAMS" op)")
        if [ "$OP" = "ims" ] && [ -x /sbin/lux_add_ims_apn.sh ]; then
            OUT=$(/sbin/lux_add_ims_apn.sh 2>&1)
            echo "{\"ok\":true,\"op\":\"ims\",\"output\":\"$(esc_json "$OUT")\"}"
        elif [ "$OP" = "mismatch" ] && [ -x /sbin/lux_detect_and_fix_apn_mismatch.sh ]; then
            OUT=$(timeout 5 /sbin/lux_detect_and_fix_apn_mismatch.sh 2>&1)
            echo "{\"ok\":true,\"op\":\"mismatch\",\"output\":\"$(esc_json "$OUT")\"}"
        else
            echo '{"ok":false,"error":"script unavailable"}'
        fi
        ;;

    wan_ctrl)
        OP=$(urldecode "$(get_param "$PARAMS" op)")
        case "$OP" in
            connect) OUT=$(/sbin/lux_qmap_api wan_backhaul_set 1 2>&1); echo "{\"ok\":true,\"op\":\"connect\",\"output\":\"$(esc_json "$OUT")\"}" ;;
            disconnect) OUT=$(/sbin/lux_qmap_api wan_backhaul_set 0 2>&1); echo "{\"ok\":true,\"op\":\"disconnect\",\"output\":\"$(esc_json "$OUT")\"}" ;;
            rf_reset) OUT=$(atc 'AT+CFUN=1,1'); echo "{\"ok\":true,\"op\":\"rf_reset\",\"output\":\"$(esc_json "$OUT")\"}" ;;
            *) echo '{"ok":false,"error":"invalid op"}' ;;
        esac
        ;;

    esim_cmd)
        OP=$(urldecode "$(get_param "$PARAMS" op)")
        case "$OP" in
            list|info)
                ESIM=$(ubus call luxslam 5g '{"cmd":"get","class":"esim"}' 2>&1)
                EUICC=$(ubus call luxslam 5g '{"cmd":"get","class":"esim_euicc"}' 2>&1)
                echo "{\"ok\":true,\"esim\":\"$(esc_json "$ESIM")\",\"euicc\":\"$(esc_json "$EUICC")\"}"
                ;;
            install)
                CODE=$(urldecode "$(get_param "$PARAMS" code)" | tr -cd 'A-Za-z0-9.$:_+-')
                OUT=$(ubus call luxslam 5g "{\"cmd\":\"set\",\"class\":\"esim\",\"paramtable\":{\"action\":\"install\",\"activation_code\":\"$CODE\"}}" 2>&1)
                echo "{\"ok\":true,\"output\":\"$(esc_json "$OUT")\"}"
                ;;
            enable|disable|delete)
                ICCID=$(urldecode "$(get_param "$PARAMS" iccid)" | tr -cd '0-9A-Fa-f')
                OUT=$(ubus call luxslam 5g "{\"cmd\":\"set\",\"class\":\"esim\",\"paramtable\":{\"action\":\"$OP\",\"iccid\":\"$ICCID\"}}" 2>&1)
                echo "{\"ok\":true,\"output\":\"$(esc_json "$OUT")\"}"
                ;;
            *) echo '{"ok":false,"error":"invalid esim op"}' ;;
        esac
        ;;

    dhcp_cfg)
        IP=$(urldecode "$(get_param "$PARAMS" ip)" | tr -cd '0-9.')
        START=$(urldecode "$(get_param "$PARAMS" start)" | tr -cd '0-9.')
        END=$(urldecode "$(get_param "$PARAMS" end)" | tr -cd '0-9.')
        LEASE=$(urldecode "$(get_param "$PARAMS" lease)" | tr -cd '0-9')
        [ -n "$IP" ] && uci set lan.ipv4.ip_addr="$IP"
        [ -n "$START" ] && uci set lan.dhcpv4.start_addr="$START"
        [ -n "$END" ] && uci set lan.dhcpv4.end_addr="$END"
        [ -n "$LEASE" ] && uci set lan.dhcpv4.lease_time="$LEASE"
        uci commit lan 2>/dev/null
        sync
        echo "{\"ok\":true,\"status\":\"DHCP config saved\"}"
        ;;

    firewall)
        OP=$(urldecode "$(get_param "$PARAMS" op)")
        if [ "$OP" = "dmz" ]; then
            DIP=$(urldecode "$(get_param "$PARAMS" ip)" | tr -cd '0-9.')
            OUT=$(ubus call luxslam firewall "{\"cmd\":\"set\",\"class\":\"dmz\",\"paramtable\":{\"ip\":\"$DIP\"}}" 2>&1)
            echo "{\"ok\":true,\"output\":\"$(esc_json "$OUT")\"}"
        elif [ "$OP" = "pf_add" ]; then
            PROTO=$(urldecode "$(get_param "$PARAMS" proto)" | tr -cd 'a-z')
            EXT=$(urldecode "$(get_param "$PARAMS" ext_port)" | tr -cd '0-9')
            TIP=$(urldecode "$(get_param "$PARAMS" target_ip)" | tr -cd '0-9.')
            INT=$(urldecode "$(get_param "$PARAMS" int_port)" | tr -cd '0-9')
            OUT=$(ubus call luxslam firewall "{\"cmd\":\"set\",\"class\":\"port_forward\",\"paramtable\":{\"proto\":\"$PROTO\",\"ext_port\":\"$EXT\",\"target_ip\":\"$TIP\",\"int_port\":\"$INT\"}}" 2>&1)
            echo "{\"ok\":true,\"output\":\"$(esc_json "$OUT")\"}"
        elif [ "$OP" = "upnp" ]; then
            EN=$(urldecode "$(get_param "$PARAMS" enable)" | tr -cd '01')
            uci set upnpd.config.enabled="$EN" 2>/dev/null; uci commit upnpd 2>/dev/null; sync
            echo "{\"ok\":true,\"upnp\":\"$EN\"}"
        elif [ "$OP" = "alg" ]; then
            OUT=$(ubus call luxslam alg '{"cmd":"get","class":"general"}' 2>&1)
            echo "{\"ok\":true,\"output\":\"$(esc_json "$OUT")\"}"
        else
            OUT=$(ubus call luxslam firewall '{"cmd":"get","class":"port_forward"}' 2>&1)
            echo "{\"ok\":true,\"output\":\"$(esc_json "$OUT")\"}"
        fi
        ;;

    vpn_ctrl)
        TYPE=$(urldecode "$(get_param "$PARAMS" type)")
        OP=$(urldecode "$(get_param "$PARAMS" op)")
        if [ "$TYPE" = "openvpn" ] || [ "$TYPE" = "ipsec" ]; then
            OUT=$(ubus call luxslam "$TYPE" "{\"cmd\":\"${OP:-get}\",\"class\":\"general\",\"paramtable\":{}}" 2>&1)
            echo "{\"ok\":true,\"type\":\"$TYPE\",\"output\":\"$(esc_json "$OUT")\"}"
        else
            echo '{"ok":false,"error":"invalid vpn type"}'
        fi
        ;;

    bt_ctrl)
        EN=$(urldecode "$(get_param "$PARAMS" enable)" | tr -cd '01')
        uci set bluetooth.general.enable="$EN" 2>/dev/null
        uci commit bluetooth 2>/dev/null
        [ "$EN" = "0" ] && killall quec_jio_bt 2>/dev/null || true
        sync
        echo "{\"ok\":true,\"bt_enable\":\"$EN\"}"
        ;;

    autoreboot)
        OP=$(urldecode "$(get_param "$PARAMS" op)")
        if [ "$OP" = "set" ]; then
            SCH=$(urldecode "$(get_param "$PARAMS" schedule)" | tr -cd '012')
            DAY=$(urldecode "$(get_param "$PARAMS" day)" | tr -cd '0-7')
            TIME=$(urldecode "$(get_param "$PARAMS" time)" | tr -cd '0-9:')
            uci set sys.autoreboot.schedule="${SCH:-0}" 2>/dev/null
            uci set sys.autoreboot.reboot_day="${DAY:-0}" 2>/dev/null
            uci set sys.autoreboot.reboot_time="${TIME:-0}" 2>/dev/null
            uci commit sys 2>/dev/null
            sync
        fi
        echo "{\"ok\":true,\"schedule\":\"$(uci get sys.autoreboot.schedule 2>/dev/null)\",\"day\":\"$(uci get sys.autoreboot.reboot_day 2>/dev/null)\",\"time\":\"$(uci get sys.autoreboot.reboot_time 2>/dev/null)\"}"
        ;;

    sms_list)
        OUT1=$(atc 'AT+CMGF=1')
        OUT2=$(atc 'AT+CMGL="ALL"')
        echo "{\"ok\":true,\"output\":\"$(esc_json "$OUT1 $OUT2")\"}"
        ;;

    sms_send)
        NUM=$(urldecode "$(get_param "$PARAMS" number)" | tr -cd '+0-9')
        MSG=$(urldecode "$(get_param "$PARAMS" message)")
        if [ -z "$NUM" ] || [ -z "$MSG" ]; then
            echo '{"ok":false,"error":"number and message required"}'
        else
            atc 'AT+CMGF=1' >/dev/null
            OUT=$(atc "AT+CMGS=\"$NUM\"")
            echo "{\"ok\":true,\"output\":\"$(esc_json "$OUT")\"}"
        fi
        ;;

    smsc_cfg)
        NUM=$(urldecode "$(get_param "$PARAMS" smsc)" | tr -cd '+0-9')
        if [ -n "$NUM" ]; then
            uci set sms.@sms_settings[0].center_number="$NUM" 2>/dev/null
            uci commit sms 2>/dev/null
            sync
        fi
        echo "{\"ok\":true,\"smsc\":\"$(uci get sms.@sms_settings[0].center_number 2>/dev/null)\"}"
        ;;

    set_dns)
        DNS=$(urldecode "$(get_param "$PARAMS" dns)" | tr -cd '0-9.,')
        [ -z "$DNS" ] && DNS="192.168.225.1,192.168.225.1"
        uci set lan.dhcpv4.dnslist="$DNS" 2>/dev/null
        uci commit lan 2>/dev/null
        sync
        echo "{\"ok\":true,\"dns\":\"$DNS\"}"
        ;;

    ip_passthrough)
        EN=$(urldecode "$(get_param "$PARAMS" enable)" | tr -cd '01')
        [ -z "$EN" ] && EN="0"
        OUT=$(ubus call luxslam ip_passthrough "{\"cmd\":\"set\",\"class\":\"general\",\"paramtable\":{\"enable\":$EN}}" 2>&1)
        echo "{\"ok\":true,\"enable\":$EN,\"output\":\"$(esc_json "$OUT")\"}"
        ;;

    wd_cfg)
        OP=$(urldecode "$(get_param "$PARAMS" op)")
        if [ "$OP" = "set" ]; then
            EN=$(urldecode "$(get_param "$PARAMS" enable)" | tr -cd '01')
            echo "ENABLED=${EN:-0}" > "$WD_CONF"
            sync
        fi
        ENABLED=0; [ -r "$WD_CONF" ] && . "$WD_CONF"
        LOG=$(tail -n 15 "$WD_LOG" 2>/dev/null || echo "No events")
        echo "{\"ok\":true,\"enabled\":\"$ENABLED\",\"log\":\"$(esc_json "$LOG")\"}"
        ;;

    tg_cfg)
        BT=$(urldecode "$(get_param "$PARAMS" bot_token)" | tr -cd 'A-Za-z0-9:_-')
        CI=$(urldecode "$(get_param "$PARAMS" chat_id)" | tr -cd '-0-9')
        printf 'BOT_TOKEN="%s"\nCHAT_ID="%s"\n' "$BT" "$CI" > "$TG_CONF"
        chmod 600 "$TG_CONF"
        sync
        echo '{"ok":true,"status":"Telegram config saved"}'
        ;;

    tg_test)
        if /data/power_ui/tg_notify.sh "Test alert from JODU52140 Power UI v3.5 Ultimate"; then
            echo '{"ok":true,"status":"Test alert sent"}'
        else
            echo '{"ok":false,"error":"Telegram send failed (check token/chat_id/WAN)"}'
        fi
        ;;

    speedtest)
        URL=$(urldecode "$(get_param "$PARAMS" url)")
        [ -z "$URL" ] && URL="https://speed.cloudflare.com/__down?bytes=25000000"
        if command -v curl >/dev/null 2>&1; then
            RES=$(curl -sk -m 25 -o /dev/null -w '%{speed_download}|%{time_starttransfer}|%{http_code}' "$URL" 2>&1)
            SPD=$(echo "$RES" | cut -d'|' -f1)
            TTFB=$(echo "$RES" | cut -d'|' -f2)
            CODE=$(echo "$RES" | cut -d'|' -f3)
            MBPS=$(awk -v s="${SPD:-0}" 'BEGIN{printf "%.2f", (s*8)/1000000}')
            echo "{\"ok\":true,\"mbps\":$MBPS,\"ttfb\":\"$TTFB\",\"http_code\":\"$CODE\"}"
        else
            echo '{"ok":false,"error":"curl not available"}'
        fi
        ;;

    set_ttl)
        TTL=$(urldecode "$(get_param "$PARAMS" ttl)" | tr -cd '0-9')
        [ -z "$TTL" ] && TTL="0"
        for t in 64 65 128; do
            iptables -t mangle -D POSTROUTING -o rmnet_data+ -j TTL --ttl-set $t 2>/dev/null || true
            ip6tables -t mangle -D POSTROUTING -o rmnet_data+ -j HL --hl-set $t 2>/dev/null || true
        done
        OUT="TTL cleared"
        if [ "$TTL" = "64" ] || [ "$TTL" = "65" ] || [ "$TTL" = "128" ]; then
            E4=$(iptables -t mangle -A POSTROUTING -o rmnet_data+ -j TTL --ttl-set "$TTL" 2>&1)
            E6=$(ip6tables -t mangle -A POSTROUTING -o rmnet_data+ -j HL --hl-set "$TTL" 2>&1)
            echo "$TTL" > "$TTL_FILE"
            OUT="TTL=$TTL applied ${E4} ${E6}"
        else
            echo "0" > "$TTL_FILE"
        fi
        sync
        echo "{\"ok\":true,\"ttl\":\"$TTL\",\"output\":\"$(esc_json "$OUT")\"}"
        ;;

    set_mac)
        MAC=$(urldecode "$(get_param "$PARAMS" mac)" | tr -cd '0-9A-Fa-f:')
        if [ ${#MAC} -eq 17 ]; then
            OUT=$(atc "AT+QETH=\"MAC_ADDRESS\",\"$MAC\"")
            uci set lan.general.manual_mac_addr=1 2>/dev/null
            uci set lan.general.mac_addr="$MAC" 2>/dev/null
            uci commit lan 2>/dev/null
            echo "{\"ok\":true,\"mac\":\"$MAC\",\"output\":\"$(esc_json "$OUT")\"}"
        else
            echo '{"ok":false,"error":"invalid MAC format"}'
        fi
        ;;

    usbcfg)
        PRESET=$(urldecode "$(get_param "$PARAMS" preset)")
        if [ "$PRESET" = "full" ]; then
            OUT=$(atc 'AT+QCFG="usbcfg",0x2C7C,0x0801,1,1,1,1,1,1,0')
            echo "{\"ok\":true,\"preset\":\"full\",\"output\":\"$(esc_json "$OUT")\"}"
        elif [ "$PRESET" = "standard" ]; then
            OUT=$(atc 'AT+QCFG="usbcfg",0x2C7C,0x0801,0,0,0,0,1,1,0')
            echo "{\"ok\":true,\"preset\":\"standard\",\"output\":\"$(esc_json "$OUT")\"}"
        elif [ "$PRESET" = "stealth" ]; then
            OUT=$(atc 'AT+QCFG="usbcfg",0x2C7C,0x0801,0,0,0,0,1,0,0')
            echo "{\"ok\":true,\"preset\":\"stealth\",\"output\":\"$(esc_json "$OUT")\"}"
        else
            OUT=$(atc 'AT+QCFG="usbcfg"')
            echo "{\"ok\":true,\"usbcfg\":\"$(esc_json "$OUT")\"}"
        fi
        ;;

    led_ctrl)
        MODE=$(urldecode "$(get_param "$PARAMS" mode)")
        case "$MODE" in
            off|Attached|Booting|bt_connected|Debug|Detached|device_crash|error|eth_not_connected|HW_Reboot|HW_Reset|JIO_CELL|Power_off|reset|Searching|Signal_off|upgrade)
                /sbin/lux_led.sh "$MODE" >/dev/null 2>&1 &
                echo "{\"ok\":true,\"led\":\"$MODE\"}"
                ;;
            *) echo '{"ok":false,"error":"invalid led mode"}' ;;
        esac
        ;;

    lan_mode)
        MODE=$(urldecode "$(get_param "$PARAMS" mode)" | tr -cd '13')
        if [ "$MODE" = "1" ] || [ "$MODE" = "3" ]; then
            uci set lan.general.mode="$MODE" 2>/dev/null
            uci commit lan 2>/dev/null
            OUT=$(ubus call luxslam lan "{\"cmd\":\"set\",\"class\":\"operation_mode\",\"operation_mode\":\"$MODE\"}" 2>&1)
            echo "{\"ok\":true,\"mode\":\"$MODE\",\"output\":\"$(esc_json "$OUT")\"}"
        else
            echo '{"ok":false,"error":"mode must be 1 or 3"}'
        fi
        ;;

    acs_block)
        if [ -x /data/block_acs.sh ]; then
            /data/block_acs.sh >/dev/null 2>&1
            echo '{"ok":true,"cwmp_enable":"0","status":"ACS/TR-069 blocked"}'
        else
            echo '{"ok":false,"error":"/data/block_acs.sh missing"}'
        fi
        ;;

    pcap_start)
        IFACE=$(urldecode "$(get_param "$PARAMS" iface)" | tr -cd 'A-Za-z0-9_')
        [ -z "$IFACE" ] && IFACE="bridge0"
        killall -9 tcpdump 2>/dev/null || true
        rm -f "$PCAP_FILE"
        if command -v tcpdump >/dev/null 2>&1; then
            tcpdump -i "$IFACE" -w "$PCAP_FILE" -c 2000 >/dev/null 2>&1 &
            echo "{\"ok\":true,\"status\":\"Capturing on $IFACE\"}"
        else
            echo '{"ok":false,"error":"tcpdump not installed"}'
        fi
        ;;

    pcap_stop)
        killall tcpdump 2>/dev/null || true
        SZ=0; [ -f "$PCAP_FILE" ] && SZ=$(wc -c < "$PCAP_FILE")
        echo "{\"ok\":true,\"size_bytes\":$SZ}"
        ;;

    logs)
        SRC=$(urldecode "$(get_param "$PARAMS" src)")
        if [ "$SRC" = "dmesg" ]; then
            OUT=$(dmesg 2>/dev/null | tail -n 60)
        else
            OUT=$(tail -n 60 /var/log/messages 2>/dev/null || echo "No syslog")
        fi
        echo "{\"ok\":true,\"src\":\"${SRC:-syslog}\",\"output\":\"$(esc_json "$OUT")\"}"
        ;;

    at_exec)
        CMD=$(urldecode "$(get_param "$PARAMS" cmd)")
        case "$CMD" in
            AT*|at*)
                OUT=$(atc "$CMD")
                echo "{\"ok\":true,\"cmd\":\"$(esc_json "$CMD")\",\"output\":\"$(esc_json "$OUT")\"}"
                ;;
            *) echo '{"ok":false,"error":"command must start with AT"}' ;;
        esac
        ;;

    diag_ping)
        HOST=$(urldecode "$(get_param "$PARAMS" host)" | tr -cd 'A-Za-z0-9._:-')
        [ -z "$HOST" ] && HOST="1.1.1.1"
        OUT=$(ping -c 3 -W 2 "$HOST" 2>&1)
        echo "{\"ok\":true,\"host\":\"$HOST\",\"output\":\"$(esc_json "$OUT")\"}"
        ;;

    diag_trace)
        HOST=$(urldecode "$(get_param "$PARAMS" host)" | tr -cd 'A-Za-z0-9._:-')
        [ -z "$HOST" ] && HOST="1.1.1.1"
        OUT=$(traceroute -m 10 -w 2 "$HOST" 2>&1 || tracepath -m 10 "$HOST" 2>&1)
        echo "{\"ok\":true,\"host\":\"$HOST\",\"output\":\"$(esc_json "$OUT")\"}"
        ;;

    mimo_rf)
        RSRP=$(atc 'AT+QRSRP')
        SINR=$(atc 'AT+QSINR')
        RSRQ=$(atc 'AT+QRSRQ')
        echo "{\"ok\":true,\"rsrp\":\"$(esc_json "$RSRP")\",\"sinr\":\"$(esc_json "$SINR")\",\"rsrq\":\"$(esc_json "$RSRQ")\"}"
        ;;

    mbn_list)
        AUTO=$(atc 'AT+QMBNCFG="autosel"')
        LIST=$(atc 'AT+QMBNCFG="list"')
        echo "{\"ok\":true,\"autosel\":\"$(esc_json "$AUTO")\",\"list\":\"$(esc_json "$LIST")\"}"
        ;;

    mbn_select)
        AUTO=$(urldecode "$(get_param "$PARAMS" autosel)" | tr -cd '01')
        PROF=$(urldecode "$(get_param "$PARAMS" profile)" | tr -cd 'A-Za-z0-9._-')
        if [ -n "$PROF" ]; then
            OUT=$(atc "AT+QMBNCFG=\"select\",\"$PROF\"")
            echo "{\"ok\":true,\"profile\":\"$PROF\",\"output\":\"$(esc_json "$OUT")\"}"
        elif [ -n "$AUTO" ]; then
            OUT=$(atc "AT+QMBNCFG=\"autosel\",$AUTO")
            echo "{\"ok\":true,\"autosel\":\"$AUTO\",\"output\":\"$(esc_json "$OUT")\"}"
        else
            echo '{"ok":false,"error":"profile or autosel required"}'
        fi
        ;;

    lte_lock)
        EN=$(urldecode "$(get_param "$PARAMS" enable)" | tr -cd '0-9')
        if [ "$EN" = "0" ]; then
            OUT=$(atc 'AT+QNWLOCK="common/4g",0')
            echo "{\"ok\":true,\"locked\":false,\"output\":\"$(esc_json "$OUT")\"}"
        else
            EARFCN=$(urldecode "$(get_param "$PARAMS" earfcn)" | tr -cd '0-9')
            PCI=$(urldecode "$(get_param "$PARAMS" pci)" | tr -cd '0-9')
            if [ -n "$EARFCN" ] && [ -n "$PCI" ]; then
                OUT=$(atc "AT+QNWLOCK=\"common/4g\",1,$EARFCN,$PCI")
                echo "{\"ok\":true,\"locked\":true,\"output\":\"$(esc_json "$OUT")\"}"
            else
                OUT=$(atc 'AT+QNWLOCK="common/4g"')
                echo "{\"ok\":true,\"output\":\"$(esc_json "$OUT")\"}"
            fi
        fi
        ;;

    nr5g_mode)
        VAL=$(urldecode "$(get_param "$PARAMS" mode)" | tr -cd '012')
        if [ -n "$VAL" ]; then
            OUT=$(atc "AT+QNWPREFCFG=\"nr5g_disable_mode\",$VAL")
            echo "{\"ok\":true,\"mode\":\"$VAL\",\"output\":\"$(esc_json "$OUT")\"}"
        else
            OUT=$(atc 'AT+QNWPREFCFG="nr5g_disable_mode"')
            echo "{\"ok\":true,\"output\":\"$(esc_json "$OUT")\"}"
        fi
        ;;

    ims_cfg)
        VAL=$(urldecode "$(get_param "$PARAMS" mode)" | tr -cd '012')
        if [ -n "$VAL" ]; then
            OUT=$(atc "AT+QCFG=\"ims\",$VAL")
            echo "{\"ok\":true,\"mode\":\"$VAL\",\"output\":\"$(esc_json "$OUT")\"}"
        else
            OUT=$(atc 'AT+QCFG="ims"')
            echo "{\"ok\":true,\"output\":\"$(esc_json "$OUT")\"}"
        fi
        ;;

    cops_info)
        COPS=$(atc 'AT+COPS?')
        C5G=$(atc 'AT+C5GREG?')
        CLTE=$(atc 'AT+CEREG?')
        SDET=$(atc 'AT+QSIMDET?')
        SSTAT=$(atc 'AT+QSIMSTAT?')
        CFUN=$(atc 'AT+CFUN?')
        echo "{\"ok\":true,\"cops\":\"$(esc_json "$COPS")\",\"c5greg\":\"$(esc_json "$C5G")\",\"cereg\":\"$(esc_json "$CLTE")\",\"simdet\":\"$(esc_json "$SDET")\",\"simstat\":\"$(esc_json "$SSTAT")\",\"cfun\":\"$(esc_json "$CFUN")\"}"
        ;;

    hpue_pc15)
        VAL=$(urldecode "$(get_param "$PARAMS" mode)" | tr -cd '01')
        if [ -n "$VAL" ]; then
            OUT=$(atc "AT+QPC1DOT5=$VAL")
            echo "{\"ok\":true,\"mode\":\"$VAL\",\"output\":\"$(esc_json "$OUT")\"}"
        else
            OUT=$(atc 'AT+QPC1DOT5?')
            ST=$(echo "$OUT" | sed -n 's/.*+QPC1DOT5:[[:space:]]*\([01]\).*/\1/p' | head -n 1)
            echo "{\"ok\":true,\"enabled\":\"${ST:-}\",\"output\":\"$(esc_json "$OUT")\"}"
        fi
        ;;

    diag_5g)
        TL=$(atc 'AT+QTHERMAL="thermal_level"')
        PA=$(atc 'AT+QTHERMAL="thermal_sensor","pa"')
        ATT=$(atc 'AT+QNWCFG="nr5g_attach_info"')
        RACH=$(atc 'AT+QNWCFG="nr_rachfailure"')
        echo "{\"ok\":true,\"thermal_level\":\"$(esc_json "$TL")\",\"pa_temp\":\"$(esc_json "$PA")\",\"attach_info\":\"$(esc_json "$ATT")\",\"rach_failure\":\"$(esc_json "$RACH")\"}"
        ;;

    at_catalog)
        cat << 'CAT_EOF'
{"ok":true,"commands":[
  {"cat":"RF/5G","cmd":"AT+QENG=\"servingcell\"","desc":"Serving cell RSRP/RSRQ/SINR/PCI/ARFCN"},
  {"cat":"RF/5G","cmd":"AT+QENG=\"neighbourcell\"","desc":"Neighbour tower scan"},
  {"cat":"RF/5G","cmd":"AT+QCAINFO","desc":"Carrier aggregation PCC/SCC"},
  {"cat":"RF/5G","cmd":"AT+QRSRP","desc":"4x4 MIMO per-antenna RSRP"},
  {"cat":"RF/5G","cmd":"AT+QSINR","desc":"4x4 MIMO per-antenna SINR"},
  {"cat":"RF/5G","cmd":"AT+QRSRQ","desc":"4x4 MIMO per-antenna RSRQ"},
  {"cat":"RF/5G","cmd":"AT+QNWPREFCFG=\"mode_pref\"","desc":"5G/LTE mode preference"},
  {"cat":"RF/5G","cmd":"AT+QNWPREFCFG=\"nr5g_band\"","desc":"Enabled 5G NR bands"},
  {"cat":"RF/5G","cmd":"AT+QNWPREFCFG=\"lte_band\"","desc":"Enabled LTE bands"},
  {"cat":"RF/5G","cmd":"AT+QNWPREFCFG=\"nr5g_disable_mode\"","desc":"0=SA+NSA 1=NoSA 2=NoNSA"},
  {"cat":"RF/5G","cmd":"AT+QNWLOCK=\"common/5g\"","desc":"5G PCI/ARFCN cell lock status"},
  {"cat":"RF/5G","cmd":"AT+QNWLOCK=\"common/4g\"","desc":"4G LTE EARFCN/PCI lock status"},
  {"cat":"RF/5G","cmd":"AT+QNWCFG=\"nr5g_time_advance\"","desc":"5G NR timing advance / tower distance"},
  {"cat":"RF/5G","cmd":"AT+QNWCFG=\"rrc_state\"","desc":"Live 5G RRC state (IDLE/INACTIVE/CONNECTED)"},
  {"cat":"RF/5G","cmd":"AT+QPC1DOT5?","desc":"HPUE Power Class 1.5 status"},
  {"cat":"Carrier","cmd":"AT+QMBNCFG=\"autosel\"","desc":"MBN auto-select status"},
  {"cat":"Carrier","cmd":"AT+QMBNCFG=\"list\"","desc":"List carrier MBN profiles"},
  {"cat":"Carrier","cmd":"AT+QCFG=\"ims\"","desc":"IMS / VoNR state"},
  {"cat":"Carrier","cmd":"AT+COPS?","desc":"Current operator"},
  {"cat":"Carrier","cmd":"AT+C5GREG?","desc":"5G NR registration state"},
  {"cat":"Carrier","cmd":"AT+CEREG?","desc":"4G LTE registration state"},
  {"cat":"SIM","cmd":"AT+QUIMSLOT?","desc":"Active SIM slot (1/2)"},
  {"cat":"SIM","cmd":"AT+CPIN?","desc":"SIM PIN status"},
  {"cat":"SIM","cmd":"AT+QSIMDET?","desc":"SIM hot-swap detect config"},
  {"cat":"SIM","cmd":"AT+QSIMSTAT?","desc":"SIM insert status"},
  {"cat":"SIM","cmd":"AT+QESIM","desc":"eSIM LPA status"},
  {"cat":"Data","cmd":"AT+CGDCONT?","desc":"PDP contexts & APNs"},
  {"cat":"Data","cmd":"AT+CGACT?","desc":"PDP activation status"},
  {"cat":"Data","cmd":"AT+CGPADDR","desc":"Assigned IP addresses"},
  {"cat":"Data","cmd":"AT+QMAP","desc":"QMAP multiplex config"},
  {"cat":"Data","cmd":"AT+QMAPWAC","desc":"QMAP WAN auto-connect"},
  {"cat":"Data","cmd":"AT+QMBIM","desc":"MBIM interface config"},
  {"cat":"Data","cmd":"AT+QDMZ","desc":"Modem DMZ config"},
  {"cat":"Data","cmd":"AT+QIP6CFG","desc":"IPv6 configuration"},
  {"cat":"USB/Eth","cmd":"AT+QCFG=\"usbcfg\"","desc":"USB gadget port flags"},
  {"cat":"USB/Eth","cmd":"AT+QETH=\"eth_driver\"","desc":"Ethernet PHY driver status"},
  {"cat":"USB/Eth","cmd":"AT+QETH=\"mac_address\"","desc":"Ethernet MAC address"},
  {"cat":"USB/Eth","cmd":"AT+QPCIE","desc":"PCIe status"},
  {"cat":"GNSS","cmd":"AT+QGPS?","desc":"GNSS / GPS engine status"},
  {"cat":"GNSS","cmd":"AT+QGPSLOC?","desc":"Current GPS fix"},
  {"cat":"GNSS","cmd":"AT+QGPSCFG=\"nmeasrc\"","desc":"GPS NMEA config"},
  {"cat":"Thermal","cmd":"AT+QTEMP","desc":"All modem thermal sensors"},
  {"cat":"Thermal","cmd":"AT+QTHERMAL=\"thermal_level\"","desc":"Thermal throttle levels"},
  {"cat":"System","cmd":"ATI","desc":"Module & firmware version"},
  {"cat":"System","cmd":"AT+GSN","desc":"IMEI"},
  {"cat":"System","cmd":"AT+CFUN?","desc":"Radio functionality state"},
  {"cat":"System","cmd":"AT+QUPTIME","desc":"Modem uptime"},
  {"cat":"System","cmd":"AT+QHWVERSION","desc":"Hardware revision"},
  {"cat":"System","cmd":"AT+QSECBOOT","desc":"Secure Boot status"},
  {"cat":"System","cmd":"AT+QANTIROLLBACK","desc":"Anti-rollback version"},
  {"cat":"System","cmd":"AT+QABROLLBACK","desc":"A/B rollback status"},
  {"cat":"System","cmd":"AT+CBC","desc":"Module VBAT_BB supply voltage (mV)"},
  {"cat":"System","cmd":"AT+QADC=0","desc":"ADC0 Pin 241 voltage reading (uV)"},
  {"cat":"System","cmd":"AT+QAGPIO","desc":"GPIO control"},
  {"cat":"System","cmd":"AT+QIIC","desc":"I2C interface"},
  {"cat":"System","cmd":"AT+QDMSG","desc":"Modem debug log"},
  {"cat":"System","cmd":"AT+QXDM","desc":"QXDM diagnostic mode"},
  {"cat":"System","cmd":"AT+QCRMTOOL","desc":"QCRM diagnostic tool"},
  {"cat":"System","cmd":"AT+QFASTBOOT","desc":"Reboot to fastboot"},
  {"cat":"System","cmd":"AT+QPOWD","desc":"Power down / reboot modem"}
]}
CAT_EOF
        ;;

    diag_dns)
        HOST=$(urldecode "$(get_param "$PARAMS" host)" | tr -cd 'A-Za-z0-9._:-')
        [ -z "$HOST" ] && HOST="google.com"
        OUT=$(nslookup "$HOST" 2>&1)
        echo "{\"ok\":true,\"host\":\"$HOST\",\"output\":\"$(esc_json "$OUT")\"}"
        ;;

    reboot)
        echo '{"ok":true,"status":"rebooting"}'
        (sleep 1; reboot) >/dev/null 2>&1 &
        ;;

    *)
        echo '{"ok":false,"error":"unknown action"}'
        ;;
esac
