# JODU52140 Engineering Access, Physical SIM Mod & ACS Bypass Guide

Complete hardware & software guide for the **Jio AirFiber Outdoor Unit (JODU52140 / Quectel RG520F-JO)**: enabling UART access, root shell, Engineering Mode, ACS/TR-069 bypass, USB/ADB configuration, Router/Bridge mode, Bluetooth tethering, eSIM installation, and the **Physical Nano-SIM (`CN3`) hardware modification**.

> [!WARNING]
> These steps involve physical PCB rework, modifying system firmware files, and disabling the carrier's remote management (ACS/TR-069) connection. Proceed only on hardware you own, work carefully, and keep backups of any files you edit.

---

## 1. Enable the UART Port
On the JODU52140 PCB, the UART port is physically disconnected on the board.
* Bridge **`R43`** and **`R44`** with solder on the underside of the board to restore UART TX/RX.

---

## 2. Log Into the UART Shell
Once UART is bridged, connect via serial adapter using the default shell credentials:
* **Username:** `root`
* **Password:** `oelinux123`

---

## 3. Enable Engineering Mode (`ENG`)
In stock Release (`REL`) firmware, `device_ctrl.can_access()` in `/usr/lib/lua/lux-device-ctrl.lua` restricts advanced Web UI options. Binding `/lux_version` to `ENG` unlocks Engineering Mode across the system and Web UI.

Edit `/etc/init.post_boot.sh` and append (replace `01_23_00` with your firmware version if different):
```sh
cp /lux_version /tmp/lux_version 2>/dev/null
sed -i 's/LUXVER_FW="JODU52140_REL_01_23_00_S"/LUXVER_FW="JODU52140_ENG_01_23_00_S"/' /tmp/lux_version
mount --bind /tmp/lux_version /lux_version
```
Save and reboot. Verify with:
```sh
cat /lux_version
# Expected: LUXVER_FW="JODU52140_ENG_01_23_00_S"
```

---

## 4. Disable the ACS / TR-069 Connection
To stop carrier remote provisioning/management, back up and update both configuration files:
1. `/etc/config/cwmp`: set `option enable '0'` and `option acs_url 'http://0.0.0.0'`
2. `/data/apps/jioapps/tr069/.configs/dm/cpestate.xml`: set `<acsState>0</acsState>`, `<informEnabled>0</informEnabled>`, and `<acshost>http://0.0.0.0</acshost>`

Apply & verify via `ubus`:
```sh
uci set cwmp.general.enable='0'
uci set cwmp.general.acs_url='http://0.0.0.0'
uci commit cwmp
ubus call luxslam cwmp '{"cmd":"set","class":"general","paramtable":{"enable":0,"acs_url":"http://0.0.0.0"}}'
ubus call luxslam cwmp '{"cmd":"get","class":"general"}'
```

---

## 5. Configure USB Composition (Enable ADB / Telnet)
From the root shell, run `lux_atc`:
```sh
lux_atc 'AT+QCFG="usbnet",0'
lux_atc 'AT+QCFG="usbcfg",0x2C7C,0x0801,2,1,1,1,1,1,0'
lux_atc 'AT+CFUN=1,1'
```
On older firmware versions where `telnetd` does not start automatically, add to `/etc/init.post_boot.sh`:
```sh
busybox telnetd -l /bin/login &
```

---

## 6. Switch Router / Bridge Mode
* **Router mode:**
  ```sh
  ubus call luxslam lan '{"cmd":"set","class":"general","paramtable":{"mode":"Router"}}'
  ```
* **Bridge mode:**
  ```sh
  ubus call luxslam lan '{"cmd":"set","class":"general","paramtable":{"mode":"Bridge"}}'
  ```
Reboot after switching modes.

---

## 7. Bluetooth Tethering for Internet Access (eSIM Download)
Turn on Bluetooth tethering + mobile data on your phone, then pair/connect from the ODU shell (replace `XX:XX:XX:XX:XX:XX` with your phone's Bluetooth MAC).

---

## 8. Install an eSIM Profile
```sh
ubus call luxslam 5g '{
  "cmd": "action",
  "class": "esim",
  "paramtable": {
    "action": "Install With Activation Code",
    "activation_code": "<YOUR_ACTIVATION_CODE>"
  }
}'
```

---

## 9. Physical Nano-SIM (`CN3`) Hardware Mod & Verification
If you prefer a physical SIM over eSIM, solder a **Nano SIM Card Socket — 7 Pin (`MUP-C7801-2`)** onto footprint `CN3` and bridge the 4 solder-bridge points on the PCB.

### Hardware Photos
| Nano-SIM Socket (`CN3`) Soldered | PCB, Metal Shield & Grand-Tek Antenna (`R-PCB-723`) |
| :---: | :---: |
| ![Nano SIM CN3 Solder](images/psim_cn3_solder.jpg) | ![PCB & Antenna](images/pcb_antenna_psim.jpg) |

### Verification via ADB
```sh
adb shell 'lux_atc "AT+QUIMSLOT?" && lux_atc "AT+CPIN?" && lux_atc "AT+COPS?"'
# +QUIMSLOT: 1
# +CPIN: READY
# +COPS: 0,0,"Jio True5G",11
```
If the modem is still on Slot 2 (eSIM), switch to physical SIM Slot 1 with:
```sh
adb shell 'lux_atc "AT+QUIMSLOT=1"'
```

### Live 5G Speedtest Result (Physical SIM on NR5G-SA Band n78)
![Speedtest 284.88 Mbps](images/speedtest_284mbps.jpg)

---

## Related Artifacts
* Interactive System & Network Workflow: [`jodu52140_workflow.html`](jodu52140_workflow.html)
* Chip Architecture & AT Reference: [`QUECTEL_RG520F_JO_CHIP_UNHIDE.md`](QUECTEL_RG520F_JO_CHIP_UNHIDE.md)
* Telegram Channel: [t.me/dc_voltage_network](https://t.me/dc_voltage_network)
