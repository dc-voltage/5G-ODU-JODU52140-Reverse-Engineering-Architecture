# Beginner's Guide: JODU52140 Unlock, Persistence & OpenWrt IDU Dashboard

This step-by-step guide explains how to unlock the **Jio AirFiber 5G ODU (JODU52140)**, permanently block Jio TR-069/ACS & telemetry, open all 6 USB ports, switch to a soldered Physical SIM (`CN3`), enable SMS/RF controls, and display everything inside an **OpenWrt IDU Router** (`Status -> 5G ODU`).

---

## Live OpenWrt IDU Dashboard Preview

![OpenWrt 5G ODU Overview](images/idu_luci_odu_overview.png)
![OpenWrt 5G ODU RF & SMS](images/idu_luci_odu_rf_sms.png)
![OpenWrt 5G ODU Hidden Features](images/idu_luci_odu_hidden_features.png)

---

## Why We Use `/usrdata` + `crond` Instead of Flashing `.img` / `.ubi`
* The ODU `system` partition (`mtd31`) is a **read-only SquashFS** protected by **`dm-verity`** (`verity=enabled` in kernel cmdline), and the Qualcomm bootloader (`abl`, `xbl`, `NON-HLOS`) enforces **Secure Boot & Anti-Rollback (`anti_rollback_oemsw_version`)**.
* **Never flash modified `system` or `boot` images** unless your bootloader is explicitly unlocked — it will fail `dm-verity` or signature verification.
* Instead, the `/usrdata` partition (`mtd33`, UBIFS read-write) is bind-mounted over `/etc`, `/data`, `/cache`, `/systemrw`, and `/persist` during boot by `/etc/initscripts/firmware-ubi-mount.sh`.
* Because `systemd` PID 1 loads unit files *before* `/usrdata/etc` is bind-mounted, `/sbin/rcS` starts **`crond -c /etc/cron`** from `/usrdata/etc/cron`. Using `/etc/cron/root` + `/usrdata/custom_unhide/apply_unhide.sh` guarantees **100% persistence across reboots and power cycles**.

---

## Step 1: Connect via 1.8V UART & Back Up Stock Configs

1. Connect a **1.8V TTL USB-UART** adapter (`TX`, `RX`, `GND`, `115200 8N1`).
2. Log in with `root` / `oelinux123`.
3. Back up your stock UCI configs:
   ```sh
   mkdir -p /usrdata/stock_config_bak /usrdata/custom_unhide
   cp -a /etc/config/* /usrdata/stock_config_bak/
   ```

---

## Step 2: Enable All 6 USB Ports, Router Mode, Physical SIM & ACS Block

1. Copy the persistence scripts from [`scripts/odu_persistence/`](../scripts/odu_persistence/) to `/usrdata/custom_unhide/` on the ODU:
   * `apply_unhide.sh`
   * `lux-sms-ctrl.lua`
   * `lux-ext-ctrl.lua`
2. Patch `/usr/lib/lua/lux-device-ctrl.lua` to unlock WebUI permissions and enable the SMS tab:
   ```sh
   cp /usr/lib/lua/lux-device-ctrl.lua /usrdata/custom_unhide/lux-device-ctrl.lua
   sed -i 's/function device_ctrl.can_access(software_version)/function device_ctrl.can_access(software_version)\n  if true then return true end/' /usrdata/custom_unhide/lux-device-ctrl.lua
   sed -i 's/sms_enable = .*/sms_enable = true/' /usrdata/custom_unhide/lux-device-ctrl.lua
   ```
3. Prevent `lux_atc_boot-up.sh` from reverting to eSIM Slot 2:
   ```sh
   touch /etc/config/lux_sim_slot
   ```
4. Enable the boot hook in `/etc/cron/root`:
   ```sh
   echo '* * * * * [ -f /tmp/unhide_done ] || (/usrdata/custom_unhide/apply_unhide.sh && touch /tmp/unhide_done)' > /etc/cron/root
   chmod 600 /etc/cron/root
   chmod +x /usrdata/custom_unhide/apply_unhide.sh
   /usrdata/custom_unhide/apply_unhide.sh && touch /tmp/unhide_done
   sync
   ```

### What This Unlocks Immediately
* **Standalone Router Mode:** ODU serves `192.168.225.1/24` on `bridge0` (`lan.general.mode=1`, `eogre.general.enable=0`, `EoGREEnabled=0`).
* **All 6 USB Ports (`2c7c:0801`):** `DIAG`, `NMEA (GPS)`, `AT`, `Modem`, `QMI RMNET`, and **`ADB`** (`adb shell` works without UART).
* **Physical SIM (`Slot 1`):** `AT+QUIMSLOT=1` (if hot-swap `AT+QSIMDET` is `0,0`, run `lux_atc 'AT+CFUN=0'; sleep 1; lux_atc 'AT+CFUN=1'` after inserting a SIM).
* **Permanent Jio ACS / TR-069 Block:** Stops `cwmpc`, `jio_hb_service`, `jio_heartbeat_watchdog.sh`, `jio_dc_app_watchdog.sh`, blackholes `acs.oss.jio.com` / `cr.acs.oss.jio.com` / `prod.acs.oss.jio.com`, and drops TCP `7547` & `9443` in both `iptables` and `ip6tables`.

---

## Step 3: Add Extended ODU APIs (SMS, Thermals, GPS, Band/Cell Lock)

The ODU WebUI (`uhttpd`) routes `/jiooscc/api/*` through `/usr/lib/lua/lux-route.lua`. By bind-mounting:
* `lux-sms-ctrl.lua` -> talks directly to `/dev/at_mdm0` (`AT+CMGF=1`, `AT+CMGL="ALL"`, `AT+CMGS`)
* `lux-ext-ctrl.lua` -> exposes `GET /jiooscc/api/ext/telemetry` and `POST /jiooscc/api/ext/radio`

You gain **9-zone thermal telemetry**, **HPUE Class 1.5 (`+29 dBm`)**, **GPS toggle**, **4G/5G Band Unlock (`AUTO`)**, and **5G PCI/ARFCN Cell Lock** over HTTPS.

---

## Step 4: Integrate Everything into Your OpenWrt IDU Router (`192.168.5.1`)

Connect the ODU's PoE LAN cable to your OpenWrt IDU router's **WAN** port, then copy the files from [`scripts/idu_openwrt_luci/`](../scripts/idu_openwrt_luci/) onto the IDU:

1. Create `/etc/odu.conf` on the IDU:
   ```sh
   cat << 'EOF' > /etc/odu.conf
   ODU_URL="https://192.168.225.1"
   ODU_USER="Admin"
   ODU_PASS="<YOUR_ODU_WEBUI_PASSWORD>"
   EOF
   chmod 600 /etc/odu.conf
   ```
2. Install the LuCI files on the IDU:
   * `odu_json` -> `/usr/bin/odu_json` (`chmod +x`)
   * `odu.js` -> `/www/luci-static/resources/view/status/odu.js`
   * `luci-app-odu.json` -> `/usr/share/luci/menu.d/luci-app-odu.json`
   * `rpcd-acl-odu.json` -> `/usr/share/rpcd/acl.d/luci-app-odu.json`
3. Clear LuCI cache and restart `rpcd`:
   ```sh
   rm -rf /tmp/luci-indexcache* /tmp/luci-modulecache
   /etc/init.d/rpcd restart
   ```
4. Open **`http://192.168.5.1` -> Status -> 5G ODU** in your browser!
