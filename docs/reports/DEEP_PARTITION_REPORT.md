# JODU52140 (`01_18_00_S`) Deep Partition Analysis Report

- **Integrity:** Strictly read-only inspection. No original `.bin` files or `SHA256SUMS.txt` were modified.
- **Extracted working trees:**
  - `mtd30_modem.bin` → UBI volume `img-1203102670_vol-modem.ubifs` (SquashFS 4.0, zlib, `565` inodes, built `2024-11-01 13:09:50`) unpacked to `_extracted/modemfs/`
  - `mtd29_recoveryfs.bin` → UBI volume `img-822434433_vol-recoveryfs.ubifs` (SquashFS 4.0, xz, `3,181` inodes, built `2024-06-25 09:46:37`) unpacked to `_extracted/recoveryfs_sq/`

---

## 1. Modem Firmware & Carrier Profiles (`mtd30_modem.bin` — 72 MiB)

- **Format:** UBI-wrapped SquashFS 4.0 (`zlib`), `58 MiB` volume containing Qualcomm subsystem images (`modem.mdt`/`b00–b08`, `ipa_fws.mbn`, `cmnlib.mdt`, `keymaster.mbn`, `keymasterapp32.mbn`, `clade_meta.bin`).
- **Carrier MBN Profiles (`mcfg_sw.mbn`):** **`147` total** profiles under `/image/modem_pr/mcfg/configs/mcfg_sw/generic/`.
  - **India / Reliance Jio:** `/APAC/Reliance/Commercial/mcfg_sw.mbn`
  - **Generic Fallback (currently active on ODU):** `/common/ROW/Commercial/mcfg_sw.mbn`
  - **Other regions:** Multiple `Vodafone` profiles (`AUNZ`, `EU/*`, `SAfrica`, `Turkey`), `China` (`CMCC`, `CT`, `CU`, `CBN`), `APAC` (`DCM`, `KDDI`, `Rakuten`, `SBM`), `EU` (`DT`, `EE`, `Orange`, `H3G`, `SFR`, `Swisscom`, `Tele2`, `TDC`, `Elisa`, `Bouygues`).
  - **No dedicated Airtel / Idea / BSNL MBN** is bundled (those SIMs fall back to `ROW_Commercial`).
- **Carrier Lock / NV Protection:** No `simlock`, `carrier_lock`, or `oem_lock` strings found in the raw modem container; modem runs `ROW_Commercial` with `AutoSel=1` and accepts manual `AT+QMBNCFG="select",...`.

---

## 2. Factory Calibration & Boot / Security Flags

### `mtd32_mfg_data.bin` (1.0 MiB — `133` non-00/FF bytes)
UBI-wrapped factory calibration record (`UBI#` headers at `0x000000`, `0x040000`, `0x080000`):

| Offset | Value | Meaning |
|---|---|---|
| `0x000021` | `<REDACTED_MAC>` | Factory LAN / `bridge0` MAC |
| `0x000033` | `<REDACTED_SERIAL>` | Device Serial Number |
| `0x000043` | `<REDACTED_MAC>` | Secondary / BLE MAC |
| `0x000055` | `HW_V1.3` | Hardware Revision |
| `0x00005e` | `<REDACTED_TOKEN>` | 32-hex factory key/token |

### `mtd21_devinfo.bin` (1.25 MiB — `14` non-00/FF bytes)
- `0x000000`: `ANDROID-BOOT!` magic header; all remaining unlock/boot flags are `0x00` (locked default state).

### `mtd22_sec.bin` (1.25 MiB — `3,576` non-00/FF bytes)
- Signed Qualcomm `secelf` ELF (`7f454c46`).
- **Certificate chain:** `Jio` / `JODU52140 Attest CA` → `RIL Root CA 1` (`RIL`, Bangalore, Karnataka), validity `2024-07-04` to `2038-03-13`.
- **Embedded attributes:** `sign_id=####secelf####`, `anti_rollback_version=####0x00000000####`, `anti_rollback_oemsw_version=####0x00000000####`.

### `mtd23_multi_fota.bin` (7.25 MiB — `3,532,447` non-00/FF bytes)
- Quectel `multi_fota` package (`magic: Quec`, references `RG500QEAR01A01M4` & `JODU52140`).
- Contains OTA engine markers: `fota_block_copy`, `fota_item_bin`, `fota_process`, `fota_end`, `rollback_version`, `rollback_oemsw_version`.

### `mtd24_misc.bin` (1.25 MiB — `0` non-00/FF bytes)
- Completely erased (`0xFF`). No pending bootloader control block (BCB) or forced recovery command.

---

## 3. Kernel & Recovery RootFS (`mtd27_boot.bin`, `mtd28_recovery.bin`, `mtd29_recoveryfs.bin`)

| Partition | Size | Kernel Size | Anti-Rollback OEM SW Version | Key Notes |
|---|---|---|---|---|
| `mtd27_boot.bin` | 13.0 MiB | `9,260,154` B | **`0x00000412`** (`01_18_00_S`) | Active boot kernel |
| `mtd28_recovery.bin` | 13.0 MiB | `9,259,354` B | **`0x0000040F`** (`01_15_00_S`) | Recovery kernel was **not** bumped during `01_18_00_S` OTA |

- **Kernel cmdline (both):** `verity=enabled noinitrd ro rootwait console=ttyMSM0,115200,n8 androidboot.hardware=qcom msm_rtb.filter=0x237 androidboot.console=ttyMSM0 lpm_levels.sleep_disabled=1 firmware_class.path=/lib/firmware/updates service_locator.enable=1 net.ifnames=0 atlantic_fwd.rx_ring_size=512 atlantic_fwd.rx_linear=1 pcie_ports=compat pci=pcie_bus_perf`
- **DTB compatibles:** `qcom,sdxlemur`, `qcom,sdxlemur-mtp`, `qcom,sdxlemur-pdc`, `qcom,sdxlemur-gcc`, `qcom,sdxlemur-apsscc`, `qcom,sdxlemur-apcs-gcc`, `qcom,sdxlemur-debugcc`, `qcom,sdxlemur-llcc`, `qcom,sdxlemur-mc_virt`, `qcom,sdxlemur-mem_noc`.
- **Ethernet driver note:** `atlantic_fwd.rx_ring_size=512 atlantic_fwd.rx_linear=1` confirms the Aquantia/Marvell AQC Multi-Gig Ethernet forwarding path (`eth0`).
- **Recovery RootFS (`mtd29_recoveryfs.bin`):** Standard QTI/Linux recovery SquashFS (`xz`, built `2024-06-25`, `3,181` inodes) with `/etc/init.d/find_recovery_partitions.sh`, `/etc/init.d/recovery`, and `/usr/bin/recovery`.

---

## Key Takeaways
1. **147 carrier MBNs** exist inside `mtd30_modem.bin`, including `APAC/Reliance/Commercial` and `common/ROW/Commercial` (no Airtel/BSNL-specific MBN).
2. **Exact factory identity** is preserved in `mtd32_mfg_data.bin` (`<REDACTED_SERIAL>`, `HW_V1.3`, `<REDACTED_MAC>` / `:38`).
3. **Recovery ARB skew:** `mtd28_recovery.bin` still carries `0x40F` (`01_15_00_S`) while `mtd27_boot.bin` is `0x412` (`01_18_00_S`), matching the earlier silent OTA finding.
4. **No pending recovery/OTA flags:** `mtd24_misc.bin` is all `0xFF` and `mtd21_devinfo.bin` has default locked flags.
