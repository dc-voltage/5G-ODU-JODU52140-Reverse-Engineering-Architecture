# JODU52140 (`01_18_00_S`) Reverse Discovery Report

- **Source dump:** `mtd_dump_01_18_00_S/mtd31_system.bin` (UBI volume `img-1411344568_vol-rootfs.ubifs`, SquashFS `hsqs` at offset `0x80000` / `524288` bytes)
- **Unpacked read-only tree:** `mtd_dump_01_18_00_S/_extracted/rootfs/` (original `.bin` files untouched)
- **Scope:** `/www/`, `/WEBSERVER/www/`, `/usr/lib/lua/`, `/sbin/lux_*`, `/etc/config/*`, `luxslam`, `MCM_atcop_svc`, `libql_atcop.so.1.0.0`

---

## 1. Hidden Web UI Menus & Access Paths

### Angular Frontend (`www/main.b1f688b3d91616e04a9c.js`)
The stock Jio Angular SPA defines **36 routes**:
`about`, `administration`, `block`, `cellular`, `contacts`, `device`, `diagnostics`, `eSIM`, `eogre`, `error`, `firewall`, `groups`, `help`, `inbox`, `ip-address-filter`, `ipsec`, `lan`, `lan-ip-v4`, `lan-ip-v6`, `local-network`, `login`, `mac-address-filter`, `network`, `openvpn`, `pmip`, `port-forwarding`, `radvd`, `sent-messages`, `settings`, `sms`, `status`, `update-password`, `upgrade`, `url-filter`, `user-management`, `utilization`.

**Dynamic Menu Hiding (`isHidden` arrays):**
Menu items are conditionally hidden by LAN/WAN operating mode via three arrays inside `main.js`:
- `g = ["ipsec","openvpn","eogre"]`
- `m = ["lan-ip-v4","lanIPv6","pmip","alg","firewall","ipsec","openvpn","eogre","ip-address-filter","url-filter","mac-address-filter","port-forwarding"]`
- `h = ["lan-ip-v4","lanIPv6","pmip","alg","firewall","ipsec","openvpn","ip-address-filter","url-filter", ...]`

### Undocumented Backend REST Routes (`/usr/lib/lua/lux-route.lua`)
29 Lua controller modules exist under `/usr/lib/lua/` (including `lux-pmip-ctrl.lua`, `lux-url-filter-ctrl.lua`, `lux-ip-filter-ctrl.lua`, `lux-mac-address-ctrl.lua`, `lux-radvd-ctrl.lua`, `lux-upnp-ctrl.lua`, `lux-openvpn-ctrl.lua`, `lux-ipsec-ctrl.lua`, `lux-eogre-ctrl.lua`). Notable hidden/installer/app routes:

| Endpoint | Method | Purpose |
|---|---|---|
| `/cgi-bin/app/installer/cur_cell_id_list` | `GET` | Installer current cell ID list |
| `/cgi-bin/app/installer/cell_id_info` | `POST` | Installer cell ID telemetry query |
| `/cgi-bin/app/installer/noSimCellInfo` | `GET` | No-SIM 5G/LTE cell survey (also `/jiooscc/api/noSimCellInfo`) |
| `/cgi-bin/app/esim/euicc_info` | `GET` | eUICC metadata & free NV memory |
| `/cgi-bin/app/esim/profile_install_by_default_smdp` | `POST` | Install eSIM profile via default SM-DP+ |
| `/cgi-bin/app/esim/profile_install_state` | `GET` | Live eSIM download progress |
| `/cgi-bin/app/esim/pending_notification` | `POST` | Flush pending SM-DP+ notifications |
| `/cgi-bin/app/esim/memory_reset` | `POST` | Reset eUICC memory (destructive) |
| `/cgi-bin/app/esim/release_bt` | `POST` | Release BLE onboarding daemon after provisioning |
| `/jiooscc/api/firewall/urlFilter` (+ `/entries`) | `GET/PUT/POST/DELETE` | Domain/URL filtering |
| `/jiooscc/api/firewall/ipFilter` (+ `/entries`) | `GET/PUT/POST/DELETE` | IP filtering rules |
| `/jiooscc/api/firewall/macAddressFilter` (+ `/entries`) | `GET/PUT/POST/DELETE` | MAC whitelist/blacklist |
| `/jiooscc/api/ipsecInfo`, `/ipsecStatus`, `/ipsecRules` | `GET/PUT/POST/DELETE` | IPsec VPN tunnels |
| `/jiooscc/api/openVpnInfo`, `/openVpnStatus`, `/openVpnRules` | `GET/PUT/POST/DELETE` | OpenVPN client tunnels |
| `/jiooscc/api/eogre` (+ `/rules`) | `GET/PUT/POST/DELETE` | EoGRE VLAN tunneling (`960,1015,1022`) |

### Secondary WebUI (`/WEBSERVER/www/`)
Full Qualcomm QCMAP WebUI is present on the rootfs (`QCMAP.html`, `QCMAP_WWAN.html`, `QCMAP_IPV4.html`, `QCMAP_IPV6.html`, `QCMAP_NAT.html`, `QCMAP_Firewall.html`, `QCMAP_UPNP_DLNA_MDNS.html`, `QCMAP_WLAN.html`, `QCMAP_Account.html`) backed by `/WEBSERVER/www/cgi-bin/qcmap_auth` and `qcmap_web_cgi`.

---

## 2. Hidden `uci` & `ubus` Controls

### Notable `/etc/config/` Files & Hidden Flags
- **`/etc/config/pmip`** — Proxy Mobile IPv6 (PMIPv6) tunnel config (`enable`, `gre_key`, `dmnp_prefix`, `dmnp_prefix_length`, `imsi`, `tunnel_ip_addr`, `tunnel_port`, `dhcpv4`).
- **`/etc/config/sys`** — Contains `autoreboot`, **`cwmp_autoreboot`**, `capture_packets` (`interface`, `file_size=20971520`), `device` (`network_monitor`, `monitor_duration=30`, `reboot_reason='8'`, `router_domain_name='jioodu.local.html'`), and `log` (`enable`, `log_level`).
- **`/etc/config/system`** — Contains `tcp_dump` (`cap_status`, `interface`, `size='20'`, `status`).
- **`/etc/config/eogre`** — Jio AirFiber EoGRE tunnel (`remote_ip_addr='2405:200::1'`, `vlan_id='960,1015,1022'`, `if_name='gretap2'`). *Disabled in live ODU during security audit.*
- **`/etc/config/alg`** — ALG toggles (`ftp_enable`, `h323_enable`, `ipsec_passthrough_enable`, `l2tp_passthrough_enable`, `pptp_passthrough_enable`).
- **`/etc/config/sms`** — Default `center_number '7021075009'`, `sms_report '0'`.
- **`/etc/config/cwmp`** — Jio ACS URL (`https://acs.oss.jio.com:8443/ftacs-digest/ACS`), `period_inform='86400'`, `enable` (blocked to `'0'`).
- **`/etc/config/ip_passthrough`** — Present (`config luxslam general`).

### `luxslam` Binary Internal `rpc_*` Methods & Hidden Tokens
Extracted from `/usr/bin/luxslam`:
- **RPC dispatchers:** `rpc_alg_method`, `rpc_bluetooth_method`, `rpc_cwmp_method`, `rpc_diagnostic_method`, `rpc_eogre_method`, `rpc_ip_passthrough_method`, `rpc_ipsec_method`, `rpc_openvpn_method`, `rpc_pmip_method`.
- **Notable internal fields:** `clat_ip` (464XLAT), `cdt_pairs` (Carrier Data Table), `nr5g_est_cause`, `nr5g_ncell_record`, `nr5g_pdu_info`, `nr5g_pdu_info_list`, `nr5g_reg_stat`, `nr5g_reg_type`, `nr5g_time_advance`, `reboot_counter_24h`, `reboot_reason`, `smdp_address_ini`, `trigger_log`, `online_fw_upgrade`.

---

## 3. Proprietary `AT+` Engineering Commands Found in Firmware

### From `/sbin/lux_*` & `/sbin/luxscripts/*` (38 invocations)
High-value undocumented `AT+QNWCFG` & modem engineering commands actively used by Jio/Quectel scripts:
- `AT+QNWCFG="nr5g_time_advance",1` — **5G NR Timing Advance** (cell tower distance estimate)
- `AT+QNWCFG="rrc_state",1` — **Live RRC state** (`IDLE` / `INACTIVE` / `CONNECTED`)
- `AT+QNWCFG="nr5g_attach_info",1` — 5G attach diagnostics
- `AT+QNWCFG="nr5g_cell_info",1` — Extended 5G cell info
- `AT+QNWCFG="nr5g_est_cause",1` — RRC establishment cause
- `AT+QNWCFG="nr5g_reg_type",1,0` — 5G registration type
- `AT+QNWCFG="nr5g_pdcp_info",0` — PDCP layer counters
- `AT+QNWCFG="nr_rachfailure",1,1` — 5G RACH failure reporting
- `AT+QNWCFG="mm_info",1` — Mobility Management info
- `AT+QNWCFG="apn_update",0/1` — Dynamic APN update toggle
- `AT+QPC1DOT5?` / `AT+QPC1DOT5=1` — **HPUE Power Class 1.5** (`29 dBm` Tx check/enable)
- `AT+QTHERMAL="thermal_level"` / `AT+QTHERMAL="thermal_sensor","pa"` — PA thermal throttling
- `AT+QURCCFGEX="urcport","smd11"` — Dedicated URC routing port
- `AT+QNETRC=4` — Network RC mode
- `AT+QCFG="PCIE/MODE"` / `AT+QCFG="ims",1` / `AT+QETH="eth_driver"`

### From `/usr/lib/libql_atcop.so.1.0.0` (50+ `+Q*` commands)
`+QABROLLBACK`, `+QADC`, `+QAGPIO`, `+QANTIROLLBACK`, `+QBLKERASE`, `+QCFG`, `+QCRMTOOL`, `+QDMSG`, `+QDMZ`, `+QESIM`, `+QETH`, `+QFASTBOOT`, `+QFCT`, `+QFOTADL`, `+QFOTAPID`, `+QFTCMD`, `+QFTEST`, `+QGPS`, `+QGPSCFG`, `+QGPSDEL`, `+QGPSEND`, `+QGPSGNMEA`, `+QGPSLOC`, `+QGPSSUPLCA`, `+QGPSSUPLURL`, `+QGPSXTRA`, `+QGPSXTRADATA`, `+QGPSXTRATIME`, `+QHWV`, `+QIP6CFG`, `+QLLM`, `+QMAP`, `+QMAPWAC`, `+QMBIM`, `+QMTPE`, `+QNAND`, `+QPCIE`, `+QPLATCFG`, `+QPOWD`, `+QPRFMOD`, `+QSCLK`, `+QSECBOOT`, `+QSLEEPOUT`, `+QTEMP`, `+QTEST`, `+QTHERMAL`, `+QUPTIME`, `+QWSETMAC`.

### From `/usr/bin/MCM_atcop_svc` (21 SMS/Serial commands)
`AT+CHUP`, `AT+CMGD`, `AT+CMGF`, `AT+CMGL`, `AT+CMGR`, `AT+CMGS`, `AT+CMGW`, `AT+CMMS`, `AT+CMSS`, `AT+CNMA`, `AT+CNMI`, `AT+CSCA`, `AT+CSCB`, `AT+CSDH`, `AT+CSMP`, `AT+CSMS`, `AT+ICF`, `AT+IFC`, `AT+IPR`, `AT+QCMGR`, `AT+QCMGS`.

---

## 4. Top Hidden Features Worth Adding to Power UI
1. **5G NR Timing Advance (`AT+QNWCFG="nr5g_time_advance",1`):** Display approximate distance to the serving gNB tower in meters during antenna alignment (Tab 2).
2. **Live RRC State Badge (`AT+QNWCFG="rrc_state",1`):** Show `RRC_CONNECTED` vs `RRC_IDLE` / `INACTIVE` in Tab 1.
3. **HPUE Power Class 1.5 Toggle (`AT+QPC1DOT5?` / `=1`):** Expose Class 1.5 Tx power status & control in Tab 3 (note: check PA thermals & `VBAT` rail).
4. **RACH Failure & Attach Diagnostics (`nr_rachfailure`, `nr5g_est_cause`, `nr5g_attach_info`):** Add a 1-click RF Diagnostics button in Tab 1/7 to spot weak-uplink tower attach failures.
5. **URL / IP / MAC Filter Panels:** Wire existing `luxslam` / `lux-url-filter-ctrl.lua` / `lux-ip-filter-ctrl.lua` APIs into Tab 5 (Firewall).
6. **Thermal Throttle Level (`AT+QTHERMAL="thermal_level"`):** Add PA throttle state indicator alongside the 13-sensor thermal matrix in Tab 7.
