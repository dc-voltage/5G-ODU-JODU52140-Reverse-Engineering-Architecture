# JODU52140 Power UI v5.0 — 3D WebGL Command Center

Offline, self-hosted **3D WebGL Command Center** for Qualcomm SDX65 / Quectel RG520F-JO (`JODU52140_REL_01_18_00_S`).

> All screenshots have personal IMEI redacted. No private firmware dumps, factory calibration keys, or credentials are included in this repository.

## Screenshots

| 3D WebGL Command Center (Live NR5G-SA `n78`) | Bands, PCI Lock & HPUE Panel |
|---|---|
| ![Power UI v5.0 3D Command Center](screenshots/power_ui_v5_3d.png) | ![Bands, PCI & HPUE](screenshots/power_ui_v5_bands_pci.png) |

| Login Gate | `01_18_00_S` MTD Partition Dump Overview |
|---|---|
| ![Power UI v5.0 Login](screenshots/power_ui_v5_login.png) | ![MTD Dump](screenshots/mtd_dump_01_18_00_S.png) |

## Included Files (`power_ui/`)
- `www/index.html` — Full-viewport (`100vw × 100vh`) Three.js 3D WebGL scene + Glassmorphism HUD + Floating Bottom Control Dock (all 7 drawers).
- `www/js/three.min.js` — Local offline Three.js r128 UMD bundle (zero CDN dependency).
- `www/cgi-bin/api.cgi` — Session-authenticated CGI API wrapping `lux_atc`, `ubus`, `uci`, `iptables`, eSIM LPA, SMS, PCAP, Speedtest, and backup endpoints.
- `telemetryd.sh` — Lightweight `4s`-interval telemetry cache daemon (`flock -x /tmp/atc.lock`, zero collision).
- `start_power_ui.sh` — Boot persistence, `mount --bind /data/power_ui/www /www`, HTTP `:80`, TTL mangle, and WAN `rmnet_data+` INPUT firewall hardening.
- `watchdog.sh` / `tg_notify.sh` — Optional 5G auto-heal watchdog and Telegram push alerts.

## Key Features
- **Live 3D RF Scene:** JODU52140 ODU model (emissive live LEDs), 5G gNodeB tower scaled by `nr_ta` Timing Advance, volumetric wavefront rings, 240 bezier photon particles, 360° orbit + **3D Full View** toggle.
- **4x4 MIMO Matrix:** Exact RG520F pin labels (`ANT0 P130`, `ANT1 P157`, `ANT2 P166`, `ANT3 P184`).
- **RF & Modem Controls:** 5G/LTE band locking, 5G/4G PCI/EARFCN cell lock, HPUE Power Class 1.5 (`AT+QPC1DOT5`), MBN carrier selector (`AT+QMBNCFG`), RRC state (`nr_rrc_state`), Timing Advance (`nr5g_time_advance`), PA thermal & RACH diagnostics, and searchable 60-command AT library.
- **Security & Hardening:** Jio TR-069/ACS block (`cwmp=0`, `/etc/hosts` blackhole, TCP `7547/8443/9443` DROP), EoGRE disabled, unsolicited `rmnet_data+` inbound traffic dropped (IPv4 & IPv6), TTL/HL mangle switcher (`64/65/128`).
- **Reports:**
  - [Reverse Discovery Report](reports/REVERSE_DISCOVERY_REPORT.md)
  - [Deep Partition Report](reports/DEEP_PARTITION_REPORT.md)
  - [Complete Hidden Secrets Report](reports/COMPLETE_HIDDEN_SECRETS_REPORT.md)

## Quick Deploy
1. Copy `power_ui/` to `/data/power_ui/` on the ODU (`chmod +x /data/power_ui/*.sh /data/power_ui/www/cgi-bin/api.cgi`).
2. Run `/data/power_ui/start_power_ui.sh`.
3. Open `http://192.168.225.1/` or `https://192.168.225.1/` (default login: `admin` / `Admin@1234` — change immediately in **Lab → Set Pwd**).
