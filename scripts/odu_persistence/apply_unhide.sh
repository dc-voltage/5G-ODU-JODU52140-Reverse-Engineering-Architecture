#!/bin/sh
# JODU52140 Persistent Boot Script (/usrdata/custom_unhide/apply_unhide.sh)
# Triggered via /etc/cron/root on every boot (after /usrdata/etc bind-mount)

# 1. Bind-mount unlocked & extended Lua controllers
mount | grep -q lux-device-ctrl.lua || mount --bind /usrdata/custom_unhide/lux-device-ctrl.lua /usr/lib/lua/lux-device-ctrl.lua
mount | grep -q lux-sms-ctrl.lua || mount --bind /usrdata/custom_unhide/lux-sms-ctrl.lua /usr/lib/lua/lux-sms-ctrl.lua
mount | grep -q lux-route.lua || mount --bind /usrdata/custom_unhide/lux-route.lua /usr/lib/lua/lux-route.lua
mount | grep -q lux-system-ctrl.lua || mount --bind /usrdata/custom_unhide/lux-system-ctrl.lua /usr/lib/lua/lux-system-ctrl.lua
chmod 666 /dev/at_mdm0 2>/dev/null
killall uhttpd 2>/dev/null || true

# 2. Enforce Standalone Router Mode (disable EoGRE)
uci set lan.general.mode=1 2>/dev/null
uci set eogre.general.enable=0 2>/dev/null
uci commit lan 2>/dev/null
uci commit eogre 2>/dev/null
sed -i 's|<EoGREEnabled>1</EoGREEnabled>|<EoGREEnabled>0</EoGREEnabled>|g' /etc/data/mobileap_cfg.xml 2>/dev/null

# 3. Open all 6 USB ports (DIAG, NMEA, AT, Modem, RMNET, ADB) & bind UDC
echo ENG > /etc/config/com_port
lux_atc 'AT+QCFG="usbcfg",0x2C7C,0x0801,1,1,1,1,1,1,0' >/dev/null 2>&1 || true
lux_atc "AT+QUIMSLOT?" | grep -q "1" || lux_atc "AT+QUIMSLOT=1" >/dev/null 2>&1
/sbin/start_usb stop; sleep 0.5; /sbin/usb_composition Quectel

# 4. Permanent Jio ACS / TR-069 & Telemetry Block (IPv4 + IPv6)
uci set cwmp.general.enable=0 2>/dev/null
uci commit cwmp 2>/dev/null
killall -9 cwmpc jio_cwmp_watchdog.sh jio_hb_service jio_heartbeat_watchdog.sh jio_dc_app_watchdog.sh 2>/dev/null || true

for hf in /etc/hosts /etc/data/hosts; do
    grep -q acs.oss.jio.com "$hf" 2>/dev/null || \
        printf "127.0.0.1 acs.oss.jio.com\n127.0.0.1 cr.acs.oss.jio.com\n127.0.0.1 prod.acs.oss.jio.com\n" >> "$hf"
done

iptables -C OUTPUT -p tcp --dport 9443 -j DROP 2>/dev/null || iptables -I OUTPUT -p tcp --dport 9443 -j DROP
iptables -C OUTPUT -p tcp --dport 7547 -j DROP 2>/dev/null || iptables -I OUTPUT -p tcp --dport 7547 -j DROP
iptables -C INPUT  -p tcp --dport 7547 -j DROP 2>/dev/null || iptables -I INPUT  -p tcp --dport 7547 -j DROP

ip6tables -C OUTPUT -p tcp --dport 9443 -j DROP 2>/dev/null || ip6tables -I OUTPUT -p tcp --dport 9443 -j DROP
ip6tables -C OUTPUT -p tcp --dport 7547 -j DROP 2>/dev/null || ip6tables -I OUTPUT -p tcp --dport 7547 -j DROP
ip6tables -C INPUT  -p tcp --dport 7547 -j DROP 2>/dev/null || ip6tables -I INPUT  -p tcp --dport 7547 -j DROP

exit 0
