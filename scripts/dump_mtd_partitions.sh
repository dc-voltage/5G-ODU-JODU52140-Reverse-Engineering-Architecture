#!/usr/bin/env bash
# Dump signed MTD partitions (01_18_00_S) from a live JODU52140 ODU over ADB.
# Uses `nanddump --bb=skipbad` directly to the host PC (no ODU flash space needed).
#
# Usage:
#   ./scripts/dump_mtd_partitions.sh [OUTPUT_DIR] [--include-efs]
#
# Notes for recovering EDL-bricked JODU52140 boards via external NAND programmer:
#   - NAND geometry: 4 KiB page, 256 KiB (0x40000) eraseblock.
#   - Do NOT overwrite the target board's `mtd2` (efs2 / IMEI & RF calibration)
#     or `mtd32` (mfg_data) unless you have backed them up first.
#   - `mtd33` (usrdata) is excluded by default (large UBIFS user partition).

set -euo pipefail

OUT_DIR="${1:-./mtd_dump_$(date +%Y%m%d_%H%M%S)}"
INCLUDE_EFS=false
if [[ "${2:-}" == "--include-efs" ]] || [[ "${1:-}" == "--include-efs" ]]; then
    INCLUDE_EFS=true
    if [[ "${1:-}" == "--include-efs" ]]; then
        OUT_DIR="./mtd_dump_$(date +%Y%m%d_%H%M%S)"
    fi
fi

if ! command -v adb >/dev/null 2>&1; then
    echo "Error: adb not found in PATH." >&2
    exit 1
fi

echo "[*] Checking ADB connection..."
adb wait-for-device
echo "[+] Connected: $(adb get-serialno)"

mkdir -p "$OUT_DIR"

echo "[*] Saving /proc/mtd and /lux_version..."
adb shell "cat /proc/mtd" | tr -d '\r' > "$OUT_DIR/mtd_layout.txt"
adb shell "cat /lux_version" | tr -d '\r' > "$OUT_DIR/lux_version.txt"

# Parse /proc/mtd lines: mtdX: <size> <erasesize> "<name>"
while IFS= read -r line; do
    if [[ "$line" =~ ^(mtd[0-9]+):[[:space:]]+([0-9a-fA-F]+)[[:space:]]+([0-9a-fA-F]+)[[:space:]]+\"([^\"]+)\" ]]; then
        dev="${BASH_REMATCH[1]}"
        name="${BASH_REMATCH[4]}"

        if [[ "$dev" == "mtd33" ]]; then
            echo "[-] Skipping $dev ($name) - usrdata"
            continue
        fi
        if [[ "$dev" == "mtd2" ]] && [[ "$INCLUDE_EFS" == false ]]; then
            echo "[-] Skipping $dev ($name) - per-device calibration/IMEI (use --include-efs to dump)"
            continue
        fi

        out_file="$OUT_DIR/${dev}_${name}.bin"
        echo "[*] Dumping /dev/${dev} ($name) -> $out_file ..."
        adb shell "nanddump -q --bb=skipbad -f /data/_tmp_mtd.bin /dev/${dev}" </dev/null
        adb pull /data/_tmp_mtd.bin "$out_file" </dev/null >/dev/null
        adb shell "rm -f /data/_tmp_mtd.bin" </dev/null
        size=$(stat -c%s "$out_file")
        if [[ "$size" -eq 0 ]]; then
            echo "Error: $out_file is 0 bytes (check ADB status / nanddump)." >&2
            exit 1
        fi
        echo "    Done ($size bytes)"
    fi
done < "$OUT_DIR/mtd_layout.txt"

echo "[*] Generating SHA256SUMS.txt..."
(cd "$OUT_DIR" && sha256sum *.bin > SHA256SUMS.txt)

echo "[+] Dump complete in: $OUT_DIR"
