#!/bin/bash
# Put the SAINTCON 2017 badge hardware back on a fresh Raspberry Pi OS
# (Bookworm or Trixie, 32-bit armhf for the Pi Zero W). Idempotent: re-run
# after editing any file in this directory. Ran clean on a Zero W v1.1 with
# Pi OS Lite 32-bit Trixie (2026-12-20); results in overlay/README.md.
#
#   sudo ./install.sh        then reboot, then: sudo badge-smoke display|buttons|imu|minibadge
#                                               sudo badge-leds test
set -euo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
BOOT=/boot/firmware                     # Bookworm and later
PREFIX=/opt/saintcon2017
FW=/lib/firmware/saintcon2017-ili9341.bin

[ "$(id -u)" -eq 0 ] || exec sudo "$0" "$@"
[ -f "$BOOT/config.txt" ] || { echo "no $BOOT/config.txt: needs Raspberry Pi OS Bookworm or later" >&2; exit 1; }

say() { printf '\n== %s\n' "$*"; }
backup_once() { [ -e "$1.pre-saintcon2017" ] || cp "$1" "$1.pre-saintcon2017"; }
updated=
apt_install() {                         # apt-get update only when something is missing
    [ -n "$updated" ] || { apt-get update && updated=1; } || return 1
    apt-get install -y --no-install-recommends "$@"
}

say "packages"
need=()
for p in device-tree-compiler i2c-tools python3-venv; do
    dpkg -s "$p" >/dev/null 2>&1 || need+=("$p")
done
if [ ${#need[@]} -gt 0 ] && ! apt_install "${need[@]}"; then
    echo "apt failed: the Pi needs internet (Wi-Fi, or the USB gadget fallback in overlay/README.md)." >&2
    exit 1
fi

say "buttons overlay -> $BOOT/overlays/saintcon2017-buttons.dtbo"
dtc -@ -q -I dts -O dtb -o "$BOOT/overlays/saintcon2017-buttons.dtbo" "$HERE/saintcon2017-buttons.dts"

say "display init commands -> $FW"
python3 "$HERE/mipi-dbi-cmd" "$FW" "$HERE/ili9341-saintcon2017.txt"

say "config.txt block (backup: config.txt.pre-saintcon2017)"
backup_once "$BOOT/config.txt"
tmp="$BOOT/config.txt.saintcon2017-tmp"
# Also drops the IMU line older badge-smoke versions told you to append: the block has it now.
awk '/^# >>> saintcon2017-badge/{skip=1} !skip && !/^dtoverlay=i2c-sensor,mpu9250/{print}
     /^# <<< saintcon2017-badge/{skip=0}' "$BOOT/config.txt" >"$tmp"
cat "$HERE/config-block.txt" >>"$tmp"
sync "$tmp" && mv "$tmp" "$BOOT/config.txt"     # FAT has no journal: write, sync, rename

say "cmdline.txt: drop the mini-UART console on GPIO14/15, keep Bluetooth (backup: cmdline.txt.pre-saintcon2017)"
backup_once "$BOOT/cmdline.txt"
sed -i -E 's/console=(serial0|ttyAMA0|ttyS0),[0-9]+ ?//g' "$BOOT/cmdline.txt"

# panel-mipi-dbi blanks the panel and backlight whenever no DRM/fbdev client holds it, so
# the text console on the TFT keeps it lit. fb1 = panel when HDMI (vc4) probes first.
# An fbcon=map already in cmdline.txt is left alone: edit it there if your fb number differs.
say "cmdline.txt: text console on the TFT (fbcon=map:1)"
grep -q 'fbcon=map:' "$BOOT/cmdline.txt" || sed -i -E '1s/[[:space:]]*$/ fbcon=map:1/' "$BOOT/cmdline.txt"

say "i2c-dev at boot (gives /dev/i2c-1)"
echo i2c-dev >/etc/modules-load.d/saintcon2017.conf

say "Wi-Fi power save off (brcmfmac power save drops ssh under load)"
if command -v nmcli >/dev/null; then
    for uuid in $(nmcli -g UUID,TYPE con show | awk -F: '$2 == "802-11-wireless" {print $1}'); do
        nmcli con modify "$uuid" 802-11-wireless.powersave 2    # 2 = disable; applies on reconnect
    done
fi

say "LED driver: rpi_ws281x in $PREFIX/venv"
mkdir -p "$PREFIX"
[ -x "$PREFIX/venv/bin/python" ] || python3 -m venv "$PREFIX/venv"
if ! "$PREFIX/venv/bin/pip" install -q rpi_ws281x; then
    # No prebuilt wheel for this Python: build it from source.
    apt_install gcc python3-dev
    "$PREFIX/venv/bin/pip" install -q rpi_ws281x
fi

say "tools: badge-leds, badge-smoke"
install -m 755 "$HERE/leds.py" "$HERE/smoke.py" "$PREFIX/"
printf '#!/bin/sh\nexec %s/venv/bin/python %s/leds.py "$@"\n' "$PREFIX" "$PREFIX" >/usr/local/bin/badge-leds
printf '#!/bin/sh\nexec python3 %s/smoke.py "$@"\n' "$PREFIX" >/usr/local/bin/badge-smoke
chmod 755 /usr/local/bin/badge-leds /usr/local/bin/badge-smoke

say "done: reboot, then run the smoke tests (overlay/README.md)"
