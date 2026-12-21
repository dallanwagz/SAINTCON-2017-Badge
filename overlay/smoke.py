#!/usr/bin/env python3
"""Per-peripheral smoke tests for the SAINTCON 2017 badge. Stdlib only.
Verified on a Zero W v1.1 (2026-12-20): display, buttons, IMU. Run as root.
Output is line-buffered, so it survives a plain `ssh host badge-smoke ...` timeout.

usage: badge-smoke display      colour bars + backlight blink on the TFT
       badge-smoke buttons      press all 12 buttons, see each keycode
       badge-smoke imu          IMU chip ID, accel reading, overlay line to add
       badge-smoke minibadge    scan I2C1 for minibadges (read-only probe)
       badge-smoke minibadge --talk   also run the minibadge v2 I2C handshake
       badge-smoke selftest     offline checks of this script's parsing
LEDs:  badge-leds test
"""
import errno
import fcntl
import glob
import os
import struct
import sys
import time

BUTTONS_NAME = "SAINTCON 2017 badge buttons"   # label in saintcon2017-buttons.dts
KEYS = {103: "UP", 108: "DOWN", 105: "LEFT", 106: "RIGHT", 30: "A", 48: "B",
        45: "X", 21: "Y", 38: "L", 19: "R", 1: "SELECT (Esc)", 28: "START (Enter)"}
I2C_BUS = "/dev/i2c-1"
I2C_SLAVE = 0x0703
# MPU WHO_AM_I (reg 0x75) -> (chip, i2c-sensor option). GY-9250 boards often carry clones.
WHOAMI = {0x71: ("MPU-9250", "mpu9250"), 0x73: ("MPU-9255", "mpu9250"),
          0x70: ("MPU-6500 (no magnetometer)", "mpu6050"),
          0x68: ("MPU-6050 (no magnetometer)", "mpu6050")}
ON_BADGE = {0x68: "MPU IMU", 0x69: "MPU IMU (AD0 high)",
            0x0C: "AK8963 magnetometer (MPU bypass mode)"}


def read(path):
    with open(path) as f:
        return f.read().strip()


# --- display ---------------------------------------------------------------
def rgb565(r, g, b):
    return struct.pack("<H", ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3))


def find_panel_fb():
    for d in sorted(glob.glob("/sys/class/graphics/fb[0-9]*")):
        name = read(d + "/name")
        if "mipi" in name or "ili9341" in name:   # panel-mipi-dbi or fbtft
            return d, name
    return None, None


def display():
    d, name = find_panel_fb()
    if not d:
        names = [read(p + "/name") for p in glob.glob("/sys/class/graphics/fb[0-9]*")]
        print(f"FAIL: no panel framebuffer (found: {names or 'none'}).\n"
              "Check: dmesg | grep -iE 'mipi|panel|spi'  and  ls /lib/firmware/saintcon2017*")
        return 1
    fb = "/dev/" + os.path.basename(d)
    try:                          # panel-mipi-dbi blanks the panel when nothing holds it
        with open(d + "/blank", "w") as f:
            f.write("0")
    except OSError as e:
        print(f"WARN: could not unblank {d}: {e.strerror}")
    w, h = map(int, read(d + "/virtual_size").split(","))
    bpp, stride = int(read(d + "/bits_per_pixel")), int(read(d + "/stride"))
    print(f"panel: {fb} '{name}' {w}x{h} {bpp}bpp")
    if bpp != 16:
        print("FAIL: expected 16 bpp RGB565")
        return 1
    bars = [(255, 255, 255), (255, 255, 0), (0, 255, 255), (0, 255, 0),
            (255, 0, 255), (255, 0, 0), (0, 0, 255), (0, 0, 0)]
    row = b"".join(rgb565(*bars[x * len(bars) // w]) for x in range(w))
    marked = rgb565(255, 0, 0) * 24 + row[48:]        # red block in the top-left
    pad = b"\0" * (stride - len(row))
    with open(fb, "wb") as f:
        for y in range(h):
            f.write((marked if y < 24 else row) + pad)
    print("Expect 8 vertical bars, left to right: white yellow cyan green magenta red blue black,\n"
          "and a red block in the top-left corner.\n"
          "  bars upside down / red block bottom-right -> MADCTL 0x38 -> 0xE8 in ili9341-saintcon2017.txt\n"
          "  red and blue swapped                      -> clear bit 0x08 of MADCTL\n"
          "  noise or shifted image                     -> lower speed= in config-block.txt")
    for bl in glob.glob("/sys/class/backlight/*"):
        mx = read(bl + "/max_brightness")
        print(f"backlight {os.path.basename(bl)}: off for 1 s, then on (GPIO17)")
        for v in ("0", mx):
            with open(bl + "/brightness", "w") as f:
                f.write(v)
            time.sleep(1)
        break
    else:
        print("WARN: no /sys/class/backlight device (backlight-gpio=17 not applied?)")
    print("Note: panel-mipi-dbi blanks the panel and backlight (bl_power=4) when no DRM/fbdev\n"
          "client holds it, so without a console on the TFT the bars go white or dark after this exits.")
    n = fb[len("/dev/fb"):]
    if f"fbcon=map:{n}" not in read("/proc/cmdline"):
        print(f"No console on the TFT: put  fbcon=map:{n}  in cmdline.txt "
              "(install.sh adds fbcon=map:1) and reboot.")
    return 0


# --- buttons ---------------------------------------------------------------
def find_event_device(name, devices_text):
    """Return /dev/input/eventN for the input device called `name`."""
    for block in devices_text.split("\n\n"):
        if f'N: Name="{name}"' in block:
            for line in block.splitlines():
                if line.startswith("H: Handlers="):
                    ev = [h for h in line.split("=", 1)[1].split() if h.startswith("event")]
                    if ev:
                        return "/dev/input/" + ev[0]
    return None


def buttons():
    dev = find_event_device(BUTTONS_NAME, read("/proc/bus/input/devices") + "\n")
    if not dev:
        print(f"FAIL: no input device '{BUTTONS_NAME}'. Check: dtoverlay=saintcon2017-buttons "
              "in config.txt, /boot/firmware/overlays/saintcon2017-buttons.dtbo, dmesg | grep gpio-keys")
        return 1
    print(f"{dev}: press every button (Ctrl-C to stop).")
    fmt = "llHHi"                 # struct input_event; matches the kernel on armhf and arm64
    size, seen = struct.calcsize(fmt), set()
    try:
        with open(dev, "rb") as f:
            while seen != set(KEYS):
                _, _, etype, code, value = struct.unpack(fmt, f.read(size))
                if etype == 1 and value == 1:          # EV_KEY press
                    seen.add(code)
                    print(f"  {KEYS.get(code, f'unexpected code {code}')}"
                          f"   ({len(seen & set(KEYS))}/12)")
    except KeyboardInterrupt:
        pass
    missing = [KEYS[c] for c in KEYS if c not in seen]
    print("PASS: all 12 buttons" if not missing else f"not seen: {', '.join(missing)}")
    return 0 if not missing else 1


# --- I2C: IMU + minibadges -------------------------------------------------
def i2c_open():
    if not os.path.exists(I2C_BUS):
        sys.exit(f"FAIL: {I2C_BUS} missing. Needs dtparam=i2c_arm=on and the i2c-dev module.")
    return os.open(I2C_BUS, os.O_RDWR)


def imu():
    for d in glob.glob("/sys/bus/iio/devices/iio:device*"):
        name = read(d + "/name")
        if name.startswith(("mpu", "icm")):
            scale = float(read(d + "/in_accel_scale"))
            a = [int(read(f"{d}/in_accel_{ax}_raw")) * scale for ax in "xyz"]
            mag = sum(v * v for v in a) ** 0.5
            print(f"kernel IIO driver: {name}  accel m/s^2 x={a[0]:.2f} y={a[1]:.2f} z={a[2]:.2f}"
                  f"  |a|={mag:.2f}")
            print("PASS: |a| is about 9.8 at rest" if 8.5 < mag < 11 else
                  "WARN: |a| not ~9.8 at rest: accel offset. Knob: in_accel_{x,y,z}_calibbias "
                  "(overlay/README.md, Calibration knobs)")
            return 0
    fd = i2c_open()
    for addr in (0x68, 0x69):
        try:
            fcntl.ioctl(fd, I2C_SLAVE, addr)
            os.write(fd, b"\x75")                     # WHO_AM_I
            who = os.read(fd, 1)[0]
        except OSError:
            continue
        chip, opt = WHOAMI.get(who, (f"unknown (WHO_AM_I=0x{who:02x})", None))
        print(f"0x{addr:02x}: {chip}, no kernel driver bound")
        if opt:
            extra = ",addr=0x69" if addr == 0x69 else ""
            print(f"config-block.txt should carry  dtoverlay=i2c-sensor,{opt},int_pin=7{extra}\n"
                  "Edit it if it differs, re-run install.sh, reboot. Check: dmesg | grep inv-mpu")
        return 0
    print("FAIL: nothing at 0x68/0x69. Is the GY-9250 module fitted (chip side up)?")
    return 1


def minibadge(talk):
    fd = i2c_open()
    found = {}
    for addr in range(0x08, 0x78):
        try:
            fcntl.ioctl(fd, I2C_SLAVE, addr)
            os.read(fd, 1)                            # read-byte probe, like i2cdetect -r
            found[addr] = ON_BADGE.get(addr, "minibadge?")
        except OSError as e:
            if e.errno == errno.EBUSY:
                found[addr] = ON_BADGE.get(addr, "?") + " [kernel driver bound]"
    if not found:
        print("No I2C devices. Most 2017 minibadges are power-only (LEDs) and never show here.")
    for addr, what in found.items():
        print(f"  0x{addr:02x}  {what}")
    if talk:
        for addr in (a for a in found if a not in ON_BADGE):
            print(f"0x{addr:02x}: {minibadge_talk(fd, addr)}")
    elif any(a not in ON_BADGE for a in found):
        print("Re-run with --talk to try the minibadge v2 handshake (writes 0x00 0x01).")
    return 0


def minibadge_talk(fd, addr):
    """Minibadge spec v2 read: write [0x00 0x01], read 1 status byte, then the payload."""
    try:
        fcntl.ioctl(fd, I2C_SLAVE, addr)
        os.write(fd, b"\x00\x01")
        status = os.read(fd, 1)[0]
        if status == 0x02:
            n = os.read(fd, 1)[0]
            return "text: " + os.read(fd, n).decode("ascii", "replace") if n else "text: (empty)"
        return {0x00: "nothing to report", 0x01: "button pressed"}.get(status, f"status 0x{status:02x}")
    except OSError as e:
        return f"no reply ({e.strerror})"


# --- offline self-check ------------------------------------------------------
def selftest():
    sample = ('I: Bus=0019 Vendor=0001 Product=0001 Version=0100\n'
              'N: Name="vc4-hdmi"\nH: Handlers=kbd event0\n\n'
              f'I: Bus=0019 Vendor=0001 Product=0001 Version=0100\n'
              f'N: Name="{BUTTONS_NAME}"\nP: Phys=gpio-keys/input0\n'
              'H: Handlers=kbd event1 \nB: EV=100003\n\n')
    assert find_event_device(BUTTONS_NAME, sample) == "/dev/input/event1"
    assert find_event_device("nope", sample) is None
    assert rgb565(255, 0, 0) == b"\x00\xf8" and rgb565(0, 0, 255) == b"\x1f\x00"
    assert rgb565(255, 255, 255) == b"\xff\xff"
    assert len(KEYS) == 12 and set(ON_BADGE) >= {0x68, 0x69}
    print("selftest OK")
    return 0


def main(argv):
    cmds = {"display": display, "buttons": buttons, "imu": imu, "selftest": selftest,
            "minibadge": lambda: minibadge("--talk" in argv)}
    if argv and argv[0] in cmds:
        return cmds[argv[0]]()
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.stdout.reconfigure(line_buffering=True)   # keep output when run over ssh without a tty
    sys.exit(main(sys.argv[1:]))
