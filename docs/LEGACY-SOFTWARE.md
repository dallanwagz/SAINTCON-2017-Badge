# What the 2017 software did, and what is obsolete now

## Sources, and what is missing

- **The conference image is gone.** badge2017.saintcon.org linked "Latest SAINTCON Badge Code:
  latest.img.xz". The Wayback Machine has that landing page (Oct 2017) and shows the link
  redirecting to `/images/Raspbian-stretch-rpix_2017-10-14T23:19:29.img.xz`, a Raspbian
  Stretch image. The image itself is not archived (404 at every snapshot tried), and the
  gitlab.com/saintcon group has no public badge-software repo (only SaintCon2016Badge).
  So nothing below describes the conference image's own `config.txt`, overlays or daemons.
  That part is unknown.
- **Official "After The Con" guide** (saintcon.gitlab.io/Badge2017/RetroPiConversion/): how
  to turn the badge into RetroPie 4.3 (Raspbian Stretch, Pi Zero image). This is the only
  published, badge-specific driver configuration. It covers the display and buttons.
- **saintconagotchi** (github.com/scottymuse/saintconagotchi): a community Pwnagotchi front
  end for this badge. It shows how the LEDs and buttons were used later.
- **Minibadges from 2017** (DC801, HITB, 208, TFHT repos linked from the badge site): all
  are standalone (LEDs or an ATtiny running on the slot's power). None talks to the badge.

## Per peripheral

### Display: 2.8" ILI9341 on SPI0

**2017 (RetroPie guide):**

- `raspi-config`: overscan off, SPI on (`dtparam=spi=on`).
- `/etc/modules-load.d/fbtft.conf`: `spi-bcm2835`, `fbtft_device`.
- `/etc/modprobe.d/fbtft.conf`:
  `options fbtft_device custom name=fb_ili9341 gpios=reset:25,dc:24,led:17 speed=48000000 rotate=270 bgr=1`
- `con2fbmap 1 1` to move the console to the TFT (`/dev/fb1`).
- Adafruit `pitft-fbcp.sh`, option "PiGRRL Zero": installs `fbcp` (rpi-fbcp), a daemon that
  copies the GPU's HDMI framebuffer (DispmanX) to `/dev/fb1` so games render at HDMI size and
  get scaled onto the TFT. saintconagotchi draws a 640×480 pygame window for the same reason.

**Obsolete on current Pi OS (Bookworm/Trixie):**

| 2017 piece | Status now | Replacement |
|---|---|---|
| `fbtft_device` module and its `custom name=... gpios=...` options | Removed from the kernel (the RPi overlay README says so) | `dtoverlay=fbtft,spi0-0,ili9341,...` still exists as a stopgap, but fbtft is staging/deprecated |
| fbtft `fb_ili9341` driver | Still built, deprecated | DRM `panel-mipi-dbi` via the stock `mipi-dbi-spi` overlay. The same init sequence moves into a firmware file (`overlay/ili9341-saintcon2017.txt`) |
| `rotate=270 bgr=1` | fbtft-only parameters | MADCTL byte `0x38` in the init file (copied from fb_ili9341's `set_var()` for rotate=270 with BGR). Verified on hardware: upright, colours right |
| `fbcp` / `pitft-fbcp.sh` | Dead: needs DispmanX, which does not exist under the KMS driver (`vc4-kms-v3d`, the default since Bullseye) | Draw to the panel directly: DRM/KMS (`/dev/dri/cardN`, SDL2 kmsdrm) or its fbdev emulation (`/dev/fbN`) |
| `con2fbmap 1 1` | Works but needs the right fb number | `fbcon=map:N` in `cmdline.txt`; `install.sh` sets `fbcon=map:1`. Under `panel-mipi-dbi` the console also keeps the panel lit, since the driver blanks it when nothing holds it |
| `dtparam=spi=on` | Still valid, but claims GPIO7 (the IMU interrupt) as SPI0 CE1 | `dtoverlay=spi0-1cs,no_miso` |

### Buttons: 12 tact switches

**2017 (RetroPie guide):** Adafruit **retrogame** (`retrogame.sh`, preset "Pocket PiGRRL"), a
userspace daemon that polls GPIO and injects key events through uinput. Config
`/boot/retrogame.cfg`:

```
LEFT 4   RIGHT 19   UP 16   DOWN 26   A 14   B 15
ESC 5 (Select)   ENTER 6 (Start)   X 20   Y 23   L 12   R 13
```

saintconagotchi consumes these as pygame keyboard events (`K_ESCAPE`, `K_RETURN`, `K_r`, `K_l`),
so later projects kept the same key map.

**Obsolete:** retrogame (an extra daemon, raw GPIO access). Replaced by the kernel
`gpio-keys` driver from a device-tree overlay. No daemon, a normal `/dev/input/eventN`
keyboard, internal pull-ups set in the overlay. `overlay/saintcon2017-buttons.dts` keeps the
retrogame key map, so the console and old pygame code see the same keys. The stock
`dtoverlay=gpio-key,gpio=N,keycode=K` also works, but creates one input device per button.

The guide did not touch the serial console on GPIO14/15 (buttons A/B). On a Zero W that
console is the mini UART, which is off by default (`enable_uart=0` is the default when the
mini UART is the primary UART), so the clash only happened if someone turned the UART on.
The new config pins `enable_uart=0` and removes `console=serial0` from `cmdline.txt`. The
PL011 stays with Bluetooth; nothing disables it.

### LEDs: 2 × WS2812-type on GPIO18

**2017:** No published config from the conference image. saintconagotchi uses Adafruit
CircuitPython `neopixel` through Blinka (`neopixel.NeoPixel(pin=board.D18, n=2)`), which
runs the `rpi_ws281x` library underneath (PWM0 + DMA on GPIO18).

**Still current on a Pi Zero.** `rpi_ws281x` works on BCM2835 to BCM2711 boards and needs
root plus `dtparam=audio=off`, because onboard analog audio uses the same PWM block.
There is no kernel LED driver for WS2812 on these SoCs. The `ws2812-pio` overlay is for
the Pi 5's RP1 only. `overlay/leds.py` calls `rpi_ws281x` directly (no Blinka). Blinka still
works if you want the CircuitPython API.

### IMU: GY-9250 (MPU-9250 family) on I2C1, INT on GPIO7

**2017:** No published software uses it. Whether the conference image did is unknown.

**Now:** the kernel IIO driver `inv_mpu6050` (supports MPU-6050/6500/9250/9255) through the
stock overlay `dtoverlay=i2c-sensor,mpu9250,int_pin=7` (or `mpu6050` for a 6500/6050 clone).
The old standalone `mpu6050` overlay is deprecated in favour of `i2c-sensor`. Readings
appear under `/sys/bus/iio/devices/iio:deviceN/`. The owner's module carries an MPU-9255
(WHO_AM_I `0x73`) at 0x68; `i2c-sensor` has no `mpu9255` option, so the badge uses `mpu9250`
and the driver logs a harmless WHO_AM_I mismatch warning.

### Minibadge slots (×4, I2C1)

**2017:** Slots supplied power. Every published 2017 minibadge is standalone. The badge
footprint is minibadge spec v1 (SPI pads, never wired). The I2C read/write protocol now in
github.com/lukejenkins/minibadge (spec v2.0: `0x00 0x01` handshake, status byte, text or
button payload) was written later.

**Now:** `dtparam=i2c_arm=on` + `i2c-dev`. `badge-smoke minibadge` scans read-only and can run
the v2 handshake on request.

### Access, networking, misc.

| 2017 | Now |
|---|---|
| Wi-Fi by editing `/etc/wpa_supplicant/wpa_supplicant.conf` (Zero W, 2.4 GHz) | Still the primary headless path, but NetworkManager owns Wi-Fi since Bookworm and ignores that file. Set the network in Raspberry Pi Imager, or `sudo nmcli dev wifi connect <SSID> password <pw>` |
| USB gadget per Adafruit's guide (`dtoverlay=dwc2`, `modules-load=dwc2,g_ether`), for people without HDMI/OTG adapters | The fallback when Wi-Fi is not available: `rpi-usb-gadget` package on Trixie (configfs gadget, NetworkManager profiles, DHCP at 10.12.194.1). The manual dwc2/g_ether route still works on Bookworm |
| `dpkg-reconfigure keyboard-configuration`, manual `raspi-config` steps | Raspberry Pi Imager customisation |
| sysfs GPIO (`/sys/class/gpio`, used by older Pi scripts) | Deprecated, and GPIO numbers are offset on 6.x kernels. Use libgpiod (`gpioget`/`gpioset`), `gpiozero` (lgpio backend) or `pinctrl` |
| Raspbian Stretch, ARMv6 | Raspberry Pi OS 32-bit (Raspbian armhf) still builds for ARMv6. Debian's own armhf port is ARMv7+, so the Zero W needs the Raspberry Pi image, not plain Debian |

## The resulting config

`overlay/config-block.txt` is the full replacement. `overlay/README.md` explains each file.
