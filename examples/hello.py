#!/usr/bin/env python3
"""Hello world for the SAINTCON 2017 badge TFT (/dev/fb1, RGB565).

D-pad moves the ball (hold to keep moving), A/B change its colour, START exits and
gives the screen back to the text console (so do Ctrl-C and SIGTERM).
Run as root:  sudo python3 hello.py      Needs: sudo apt install python3-pil
"""
import fcntl
import glob
import select
import signal
import struct
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFont

FB = "fb1"                                   # panel fb; matches fbcon=map:1 from install.sh
BUTTONS = "SAINTCON 2017 badge buttons"      # gpio-keys label in overlay/saintcon2017-buttons.dts
KEY_ENTER, KEY_A, KEY_B = 28, 30, 48         # START, A, B
DIRS = {103: (0, -1), 108: (0, 1), 105: (-1, 0), 106: (1, 0)}   # UP DOWN LEFT RIGHT
BG = (0, 0, 40)
COLOURS = [(220, 0, 60), (0, 200, 80), (40, 120, 255), (255, 160, 0), (200, 0, 220)]
SIZE, STEP, TICK = 40, 4, 0.03               # ball px, px per step, seconds per step while held
KDSETMODE, KD_TEXT, KD_GRAPHICS = 0x4B3A, 0, 1
EVIOCGRAB = 0x40044590
EVENT = "llHHi"                              # struct input_event on 32-bit Pi OS (as smoke.py)


def rgb565(img):
    """RGB image -> little-endian RGB565 bytes, done in C by Pillow band ops."""
    r, g, b = img.split()
    hi = ImageChops.add(r.point(lambda v: v & 0xF8), g.point(lambda v: v >> 5))
    lo = ImageChops.add(g.point(lambda v: v << 3 & 0xE0), b.point(lambda v: v >> 3))
    return Image.merge("LA", (lo, hi)).tobytes()   # LA packs L then A: low byte, high byte


def find_buttons():
    for p in glob.glob("/sys/class/input/event*/device/name"):
        if open(p).read().strip() == BUTTONS:
            return "/dev/input/" + p.split("/")[4]
    sys.exit(f"no input device '{BUTTONS}': run overlay/install.sh and reboot")


def main():
    sysfs = f"/sys/class/graphics/{FB}/"
    w, h = map(int, open(sysfs + "virtual_size").read().split(","))
    stride = int(open(sysfs + "stride").read())
    # Text costs ~20 ms per draw on a Zero, so draw it once and paste it over each dirty box.
    text, mask = Image.new("RGB", (w, h), BG), Image.new("L", (w, h))
    for img, c1, c2 in ((text, (255, 220, 0), (150, 150, 200)), (mask, 255, 255)):
        d = ImageDraw.Draw(img)
        d.text((w // 2, 36), "Hello, SAINTCON!", c1, ImageFont.load_default(size=30), "mm")
        d.text((w // 2, h - 12), "D-pad move   A/B colour   START exit", c2,
               ImageFont.load_default(size=14), "mm")

    def blit(x, y, colour, x0, y0, x1, y1):
        """Draw the ball at x,y and the text over it, send only the box x0,y0-x1,y1."""
        img = Image.new("RGB", (x1 - x0, y1 - y0), BG)
        ImageDraw.Draw(img).ellipse((x - x0, y - y0, x - x0 + SIZE - 1, y - y0 + SIZE - 1), colour)
        img.paste(text.crop((x0, y0, x1, y1)), mask=mask.crop((x0, y0, x1, y1)))
        data, n = rgb565(img), (x1 - x0) * 2
        for i in range(y1 - y0):
            fb.seek((y0 + i) * stride + x0 * 2)
            fb.write(data[i * n:(i + 1) * n])

    for s in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(s, lambda *_: sys.exit(0))   # run the finally below
    tty = open("/dev/tty0", "wb")
    fcntl.ioctl(tty, KDSETMODE, KD_GRAPHICS)       # fbcon stops drawing: no cursor, getty, printk
    try:
        open(sysfs + "blank", "w").write("0")      # panel-mipi-dbi blanks when idle
        fb = open("/dev/" + FB, "wb", buffering=0)
        ev = open(find_buttons(), "rb", buffering=0)
        fcntl.ioctl(ev, EVIOCGRAB, 1)              # keep START's Enter out of the tty1 login
        x, y, ci, held = (w - SIZE) // 2, (h - SIZE) // 2 + 10, 0, set()
        blit(x, y, COLOURS[ci], 0, 0, w, h)
        while True:
            if select.select([ev], [], [], TICK if held else None)[0]:
                _, _, typ, code, val = struct.unpack(EVENT, ev.read(struct.calcsize(EVENT)))
                if typ != 1 or val == 2:           # EV_KEY press/release only
                    continue
                if val == 0:
                    held.discard(code)
                    continue
                if code == KEY_ENTER:
                    break
                if code in (KEY_A, KEY_B):
                    ci = (ci + (1 if code == KEY_A else -1)) % len(COLOURS)
                elif code in DIRS:
                    held.add(code)                 # first step now, then one per TICK
                else:
                    continue
            nx = min(max(x + STEP * sum(DIRS[c][0] for c in held), 0), w - SIZE)
            ny = min(max(y + STEP * sum(DIRS[c][1] for c in held), 0), h - SIZE)
            blit(nx, ny, COLOURS[ci], min(x, nx), min(y, ny), max(x, nx) + SIZE, max(y, ny) + SIZE)
            x, y = nx, ny
    finally:
        fcntl.ioctl(tty, KDSETMODE, KD_TEXT)       # fbcon redraws the console


def selftest():
    px = [(255, 0, 0), (0, 255, 0), (0, 0, 255), (18, 52, 86), (255, 255, 255)]
    img = Image.new("RGB", (len(px), 1))
    img.putdata(px)
    want = b"".join(struct.pack("<H", (r & 0xF8) << 8 | (g & 0xFC) << 3 | b >> 3) for r, g, b in px)
    assert rgb565(img) == want, (rgb565(img).hex(), want.hex())
    print("selftest ok")


if __name__ == "__main__":
    selftest() if sys.argv[1:] == ["--selftest"] else main()
