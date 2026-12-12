#!/bin/sh
# JODU52140 Power UI v3.0 - Telegram Bot Alert Helper
CONF="/data/power_ui/telegram.conf"
[ -r "$CONF" ] || exit 0

BOT_TOKEN=""
CHAT_ID=""
. "$CONF"

[ -z "$BOT_TOKEN" ] || [ -z "$CHAT_ID" ] && exit 0
MSG="${1:-JODU52140 Alert}"
MSG_TXT=$(printf '[JODU52140] %s' "$MSG")

if command -v curl >/dev/null 2>&1; then
    curl -s -m 10 -X POST "https://api.telegram.org/bot${BOT_TOKEN}/sendMessage" \
        -d "chat_id=${CHAT_ID}" \
        --data-urlencode "text=${MSG_TXT}" >/dev/null 2>&1
    exit $?
fi
exit 1
