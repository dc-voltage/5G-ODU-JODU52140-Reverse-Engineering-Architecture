# JODU52140 (`01_18_00_S`) Complete Hidden Secrets & Partition Master Report

- **Integrity:** Strictly read-only inspection across `mtd0_sbl.bin`–`mtd32_mfg_data.bin` and `_extracted/`. Zero original `.bin` files or `SHA256SUMS.txt` modified.
- **Related reports:** [REVERSE_DISCOVERY_REPORT.md](./REVERSE_DISCOVERY_REPORT.md), [DEEP_PARTITION_REPORT.md](./DEEP_PARTITION_REPORT.md)

---

## 1. Bootloader / Fastboot / EDL & Security Fuse Secrets (`mtd0`–`mtd19`)

Every active boot/firmware ELF is signed by **`JODU52140 Attest CA` → `RIL Root CA 1` (Bangalore, Karnataka)** with **`anti_rollback_version=0x00000001`** and **`anti_rollback_oemsw_version=0x00000412`** (`01_18_00_S`):

| Partition | Size | `sign_id` | Build / Contents |
|---|---|---|---|
| `mtd0_sbl.bin` | 2.50 MiB | `sbl1_nand` | `BOOT.MXF.1.1.1-00217-Olympic-2`, `TZ.FU.5.15-00072-1` |
| `mtd1_mibib.bin` | 1.00 MiB | — | Qualcomm NAND partition table (`369` non-00/FF bytes) |
| `mtd3_rawdata.bin` | 2.50 MiB | — | `RG520F-JO`, `RG520FJO_VA`, `V1.00`, `Quectel`, `<REDACTED_MAC>` |
| `mtd4_sys_rev.bin` | 3.50 MiB | — | MPSS policy/rollback state (`MPSS.DE.4.0.c1`, `mmcp.mpss/10.0`) |
| `mtd6_tz.bin` | 2.00 MiB | `tz` | `TZ.FU.5.15-00100-2` |
| `mtd7_tz_devcfg.bin` | 1.25 MiB | `devcfglowddr` | TrustZone low-DDR device config |
| `mtd8_ddr.bin` | 1.25 MiB | — | DDR training data (`1,790` non-00/FF bytes) |
| `mtd9_apdp.bin` | 1.25 MiB | `dbgp_ap` | AP debug policy cert (valid `2024-11-01` to `2038-07-11`, `dbgp_ap`) |
| `mtd10_xbl_config.bin` | 1.25 MiB | `xbl_config` | XBL hardware config |
| `mtd14_aop.bin` | 1.25 MiB | `aop` | Always-On Processor firmware |
| `mtd15_qhee.bin` | 1.25 MiB | `hyp` | Qualcomm Hypervisor |
| `mtd16_abl.bin` | 1.25 MiB | `abl` | Android Bootloader (compressed EFI FV; locked by `devinfo`) |
| `mtd17_uefi.bin` | 3.25 MiB | `uefi` | UEFI firmware volume (references `EDL`) |
| `mtd18_toolsfv.bin` | 1.25 MiB | — | Minimal FAT12 image (`507` non-00/FF bytes) |
| `mtd19_loader_sti.bin` | 1.25 MiB | — | Erased (`0xFF`) |

- **EDL (9008) & Secure Boot:** Hardware `USB_BOOT` pin (Pin 81 → 10kΩ → `VDD_EXT` Pin 66) forces Qualcomm EDL; unsigned `A03`/`A04` bootloaders cannot pass Jio's `JODU52140 Root CA` check.

---

## 2. Hardware Accelerators & USB/Log Partitions (`mtd20`, `mtd25`, `mtd26`)
- **`mtd20_logfs.bin` (1.00 MiB):** Minimal `FAT12` volume (`LOGFS`).
- **`mtd25_ipa_fw.bin` (1.25 MiB):** Signed Qualcomm IPA (`ipa_fw`) hardware NAT/packet-offload microcode (`anti_rollback_oemsw_version=0x00000412`, built `2024-11-01 12:57:54`).
- **`mtd26_usb_qti.bin` (1.25 MiB):** High-entropy compressed/encrypted blob (`1,300,659` non-00/FF bytes).

---

## 3. Hardware GPIO, LED, Button & Multi-Gig Ethernet Map (Decompiled DTB from `mtd27_boot.bin`)

Extracted **4 DTBs** from `mtd27_boot.bin` (`0x833c18`, `0x85c128`, `0x8846e3`, `0x8ad202`) and decompiled the primary DTB (`8,573` lines of DTS):

| Component | DTS Node / Compatible | Exact GPIO / Bus / Details |
|---|---|---|
| **Reset Button** | `gpio_keys / reset_button` | GPIO `0x3e` (**GPIO 62**), active-low (`0x01`), `linux,code=0x67` (`KEY_UP`), debounce `10ms` |
| **Signal Green LED** | `gpio-leds / led_green_signal` | GPIO `0x56` (**GPIO 86**), `default-state=off`, pattern `250ms` |
| **Signal Red LED** | `gpio-leds / led_red_signal` | GPIO `0x0c` (**GPIO 12**), `default-state=off`, pattern `250ms` |
| **Signal Yellow LED** | `gpio-leds / led_yello_signal` | GPIO `0x0f` (**GPIO 15**), `default-state=off`, pattern `250ms` |
| **Power Green LED** | `gpio-leds / led_green_power` | GPIO `0x20` (**GPIO 32**), `default-state=on`, pattern `250ms` |
| **Power Red LED** | `gpio-leds / led_red_power` | Present directly below `led_green_power` |
| **Multi-Gig Ethernet** | `aquantia,aqc@pcie0_rp` (`qcom,ioss-v2-device`) | PCIe0 (`1c00000`), IOSS v2 HW offload (`eth0`), supports `1d6a:*` AQC PHYs (`d107`, `07b1`, `87b1`, `08b1`, `11b1`, `12b1`, `00c0`, `04c0`, `12c0`, `14c0`, `93c0`, `94c0`) |
| **UART / SPI / I2C** | `serial@831000`, `spi@835000–838000`, `i2c@835000–838000` | Primary console `ttyMSM0` @ `115200 8N1` |

### All 19 `/sbin/lux_led.sh` Modes
`Attached`, `Detached`, `Searching`, `ETH_NOT_CONNECTED`, `DEVICE_CRASH`, `off`, `Signal_off`, `Power_off`, `error`, `reset`, `upgrade`, `bt_connected`, `eth_not_connected`, `device_crash`, `HW_Reset`, `HW_Reboot`, `JIO_CELL`, `Booting`, `Debug`.

---

## 4. Hidden `luxslam` RPCs, Bluetooth Provisioning & Factory Scripts

### `/usr/bin/quec_jio_bt` (`262,808` B)
- **58 embedded BLE GATT UUIDs**, including standard GAP/GATT (`1800`, `1801`), Nordic UART Service (`6e400001–6e400003-b5a3-f393-e0a9-e50e24dcca9e`), and Jio custom provisioning UUIDs (`0000ca77`–`0000ca7e-0000-1000-a435-311b63657f1f`, `15c0a148-c273-11ea-b3de-0242ac130004`, `330859bc-7506-492d-9370-9a6f0614037f`, `671b10b5-42c0-4696-9227-eb28d1b049d6`).
- Uses BlueZ D-Bus GATT interfaces (`GattManager1`, `GattService1`, `GattCharacteristic1`, `GattDescriptor1`, `GattProfile1`) for `jio_bt` eSIM/onboarding provisioning (`passkey`, `pair`, `esim`).

### `/sbin/luxscripts/` (All 9 Boot Hooks)
1. `002-uci_rework.sh` — UCI migration & defaults
2. `020-start_lux_watchdog.sh` — Launches `/sbin/lux_watchdog.sh`
3. `030-start_jio_cwmp.sh` — Starts Jio TR-069 CWMP agent (blocked by our `cwmp.general.enable=0` + `jio-acs-block.service`)
4. `030-start_jio_dc_app.sh` — Starts Jio data-collection/telemetry app
5. `030-start_jio_heartbeat.sh` — Starts Jio heartbeat logger
6. `040-luxslam-apply-settings.sh` — Applies `luxslam` UCI configs on boot
7. `041-luxslam-wan-linkup.sh` — WAN link-up hook
8. `042-lux_dynamic_apn_name.sh` — Dynamic carrier APN detection
9. `099-Record_device_info.sh` — Logs device/HW/SW summary

### `/usr/bin/luxslam` Hidden RPC Dispatchers
`rpc_alg_method`, `rpc_bluetooth_method`, `rpc_cwmp_method`, `rpc_diagnostic_method`, `rpc_eogre_method`, `rpc_ip_passthrough_method`, `rpc_ipsec_method`, `rpc_openvpn_method`, `rpc_pmip_method` (plus `clat_ip` 464XLAT, `cdt_pairs`, `nr5g_pdu_info`, `nr5g_time_advance`, `nr5g_est_cause`, `reboot_counter_24h`).

---

## 5. Best Safe Hacks / Tweaks Available on Live ODU
1. **Direct GPIO LED control** via `/sys/class/leds/` (`SIGNAL-GREEN/RED/YELLOW-LED`, `POWER-GREEN/RED-LED`) or `/sbin/lux_led.sh` (all 19 modes, already wired into Power UI Tab 7).
2. **Power UI v4.2 engineering controls** (`nr5g_time_advance`, `rrc_state`, `AT+QPC1DOT5`, PA thermal throttle levels, `nr5g_attach_info`, `nr_rachfailure`) — all live and verified.
3. **Disable Jio telemetry scripts permanently** via `/data` / `cwmp.general.enable=0` + `jio-acs-block.service` (already active) and `eogre` disabled (already applied).
4. **Full Multi-Gig Ethernet offload** (`qcom,ioss-v2-device` + `atlantic_fwd` on `eth0`) already enabled in kernel cmdline for 2.5G throughput without CPU bottlenecks.
