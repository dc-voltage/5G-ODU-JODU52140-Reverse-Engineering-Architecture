#!/bin/sh
# Start JODU52140 Power UI v4.1 Pro+ Edition

# 1. Re-apply persistent TTL mangle
if [ -f /data/power_ui/ttl.conf ]; then
    TTL=$(cat /data/power_ui/ttl.conf 2>/dev/null | tr -cd '0-9')
    if [ "$TTL" = "64" ] || [ "$TTL" = "65" ] || [ "$TTL" = "128" ]; then
        iptables -t mangle -C POSTROUTING -o rmnet_data+ -j TTL --ttl-set "$TTL" 2>/dev/null || \
            iptables -t mangle -A POSTROUTING -o rmnet_data+ -j TTL --ttl-set "$TTL" 2>/dev/null || true
        ip6tables -t mangle -C POSTROUTING -o rmnet_data+ -j HL --hl-set "$TTL" 2>/dev/null || \
            ip6tables -t mangle -A POSTROUTING -o rmnet_data+ -j HL --hl-set "$TTL" 2>/dev/null || true
    fi
fi

# 1b. Harden WAN (rmnet_data+) INPUT chain against unsolicited access
iptables -C INPUT -i rmnet_data+ -m conntrack --ctstate ESTABLISHED,RELATED -j ACCEPT 2>/dev/null || \
    iptables -A INPUT -i rmnet_data+ -m conntrack --ctstate ESTABLISHED,RELATED -j ACCEPT 2>/dev/null || true
iptables -C INPUT -i rmnet_data+ -j DROP 2>/dev/null || \
    iptables -A INPUT -i rmnet_data+ -j DROP 2>/dev/null || true
ip6tables -C INPUT -i rmnet_data+ -m conntrack --ctstate ESTABLISHED,RELATED -j ACCEPT 2>/dev/null || \
    ip6tables -A INPUT -i rmnet_data+ -m conntrack --ctstate ESTABLISHED,RELATED -j ACCEPT 2>/dev/null || true
ip6tables -C INPUT -i rmnet_data+ -p icmpv6 -j ACCEPT 2>/dev/null || \
    ip6tables -A INPUT -i rmnet_data+ -p icmpv6 -j ACCEPT 2>/dev/null || true
ip6tables -C INPUT -i rmnet_data+ -j DROP 2>/dev/null || \
    ip6tables -A INPUT -i rmnet_data+ -j DROP 2>/dev/null || true

# 2. Default configs
if [ ! -f /data/power_ui/auth.conf ]; then
    DEF_HASH=$(printf '%s' "Admin@1234" | sha256sum | awk '{print $1}')
    echo "admin:${DEF_HASH}" > /data/power_ui/auth.conf
    chmod 600 /data/power_ui/auth.conf
fi
[ -f /data/power_ui/watchdog.conf ] || echo "ENABLED=0" > /data/power_ui/watchdog.conf

# 3. Start daemons
if ! ps | grep -v grep | grep -q "/data/power_ui/telemetryd.sh"; then
    /data/power_ui/telemetryd.sh >/dev/null 2>&1 &
fi
if ! ps | grep -v grep | grep -q "/data/power_ui/watchdog.sh"; then
    /data/power_ui/watchdog.sh >/dev/null 2>&1 &
fi

# 4. Bind-mount /data/power_ui/www over /www
if ! grep -q " /www " /proc/mounts; then
    mount --bind /data/power_ui/www /www
fi

# 5. HTTP port 80 listener
if ! ps | grep -v grep | grep -q "0.0.0.0:80 "; then
    /usr/sbin/uhttpd -h /data/power_ui/www -p 0.0.0.0:80 -x /cgi-bin -I index.html -t 60
fi

# 6. Boot notification (async)
/data/power_ui/tg_notify.sh "ODU booted (Power UI v4.1 Pro+ active)" &
