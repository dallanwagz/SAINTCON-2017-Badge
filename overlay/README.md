# Badge hardware layer for current Raspberry Pi OS

This puts the SAINTCON 2017 badge's display, buttons, LEDs, IMU and minibadge bus back
on a fresh Raspberry Pi OS. Everything here is **untested on hardware**. The smoke tests
below are how you prove each part works. Pin facts are in [../docs/HARDWARE.md](../docs/HARDWARE.md).

| Peripheral | Driver on current Pi OS | Where |
|---|---|---|
| 2.8" ILI9341 TFT, SPI0 | `panel-mipi-dbi` (DRM) via the stock `mipi-dbi-spi` overlay, plus an init file | `config-block.txt`, `ili9341-saintcon2017.txt`, `mipi-dbi-cmd` |
| 12 buttons | kernel `gpio-keys`, one input device, keyboard codes from the 2017 retrogame map | `saintcon2017-buttons.dts` |
| 2 WS2812-type LEDs, GPIO18 | `rpi_ws281x` (PWM0 + DMA), userspace | `leds.py` → `badge-leds` |
| MPU-9250 IMU (GY-9250), I2C 0x68, INT GPIO7 | kernel IIO `inv_mpu6050` via the stock `i2c-sensor` overlay, added once the chip is identified | `smoke.py imu` prints the line |
| 4 minibadge slots, I2C1 | `i2c-dev` + a read-only probe; optional minibadge v2 handshake | `smoke.py minibadge` |
| USB networking (no Wi-Fi on a Zero v1.1) | `rpi-usb-gadget` (Trixie) | `install.sh` |

## 1. Flash

Use Raspberry Pi Imager 2.x: device **Raspberry Pi Zero**, OS **Raspberry Pi OS Lite (32-bit)**
(Trixie at the time of writing; Bookworm 32-bit also works). In the customisation step set
a user and password, turn on SSH, and turn on **USB gadget mode** if Imager offers it.
That last switch is what lets a Zero v1.1 with no Wi-Fi be reached on first boot.

## 2. Connect over USB

Plug the host into the Zero's micro-USB **data** port, the one nearest the mini-HDMI.
That port powers the Pi and badge too. If the host port cannot carry the Pi plus the
backlight and LEDs, also connect a supply to the PWR port.

- `rpi-usb-gadget` serves DHCP and the Pi is at `10.12.194.1`: `ssh <user>@10.12.194.1`.
- `install.sh` needs internet for apt and pip. Share the host's connection to the gadget
  interface (macOS: System Settings > General > Sharing > Internet Sharing, to the
  "RNDIS/Ethernet Gadget" or "Raspberry Pi" interface). `rpi-usb-gadget` notices and
  switches the Pi to a DHCP client of the host. Then use `ssh <user>@<hostname>.local`.

### USB gadget on Bookworm

`rpi-usb-gadget` is a Trixie package. On Bookworm, edit the boot partition from the host
before first boot: add `dtoverlay=dwc2,dr_mode=peripheral` under `[all]` in `config.txt`
and add `modules-load=dwc2,g_ether` after `rootwait` in `cmdline.txt`. Then, on the Pi, give
`usb0` an address, e.g. `sudo nmcli con add type ethernet ifname usb0 con-name usb0
ipv4.method link-local ipv6.method link-local` and reach it as `<hostname>.local`.

## 3. Install

```sh
scp -r overlay <user>@10.12.194.1:badge-overlay
ssh <user>@10.12.194.1 'sudo badge-overlay/install.sh && sudo reboot'
```

`install.sh` is safe to re-run after editing anything in this directory. What it does:

1. apt-installs `device-tree-compiler i2c-tools python3-venv` if missing.
2. Compiles `saintcon2017-buttons.dts` to `/boot/firmware/overlays/saintcon2017-buttons.dtbo`.
3. Builds `/lib/firmware/saintcon2017-ili9341.bin` from `ili9341-saintcon2017.txt`.
4. Replaces the `# >>> saintcon2017-badge` … `# <<< saintcon2017-badge` block at the end of
   `config.txt` with `config-block.txt`. First run saves `config.txt.pre-saintcon2017`.
5. Removes `console=serial0,115200` from `cmdline.txt` (GPIO14/15 are buttons A/B).
   First run saves `cmdline.txt.pre-saintcon2017`.
6. Loads `i2c-dev` at boot.
7. Creates `/opt/saintcon2017/venv` with `rpi_ws281x` (from piwheels when it has an armv6
   wheel, otherwise built with gcc).
8. Installs `badge-leds` and `badge-smoke` in `/usr/local/bin`.
9. Turns on `rpi-usb-gadget` unless it is already on.

To undo: copy the two `.pre-saintcon2017` files back, then delete
`/boot/firmware/overlays/saintcon2017-buttons.dtbo`, `/lib/firmware/saintcon2017-ili9341.bin`,
`/etc/modules-load.d/saintcon2017.conf`, `/opt/saintcon2017` and `/usr/local/bin/badge-*`.

## 4. Smoke tests (after the reboot)

| Command | Passes when | Proves |
|---|---|---|
| `sudo badge-smoke display` | 8 colour bars (white, yellow, cyan, green, magenta, red, blue, black) with a red block top-left; backlight goes off for 1 s | SPI0 wiring, DC/RESET on GPIO24/25, init file and orientation, backlight on GPIO17 |
| `sudo badge-smoke buttons` | all 12 names print as you press them | every BTN-* net, internal pull-ups, uart0 kept off GPIO14/15 |
| `sudo badge-leds test` | each LED shows red, green, blue in turn, LED1 first | GPIO18 PWM/DMA path, the diode-dropped LED supply, the colour order |
| `sudo badge-smoke imu` | prints the chip from WHO_AM_I and the `config.txt` line to add; after adding it and rebooting, prints accel with \|a\| ≈ 9.8 m/s² | IMU fitted, its I2C address, IIO driver binding, MPU-INT on GPIO7 |
| `sudo badge-smoke minibadge` | lists every I2C address that answers | I2C1 bus and pull-ups; finds any I2C minibadge |
| `sudo badge-smoke minibadge --talk` | prints each minibadge's v2 reply (text/button/nothing) | minibadge v2 protocol. Writes `0x00 0x01` to each unknown address, so only use it with minibadges fitted |

## Calibration knobs

- **Orientation / colours of the TFT**: `command 0x36 0x38` in `ili9341-saintcon2017.txt`
  (0xE8 turns it 180°; clearing bit 0x08 swaps red/blue). Re-run `install.sh`, reboot.
- **SPI speed**: `speed=32000000` in `config-block.txt`. The 2017 guide ran 48 MHz.
- **LED colour order / brightness**: `BADGE_LED_ORDER=RGB` (default GRB),
  `BADGE_LED_BRIGHTNESS=0-255` (default 64), e.g. `sudo BADGE_LED_ORDER=RGB badge-leds test`.
- **Button debounce**: `debounce-interval` (ms) per key in `saintcon2017-buttons.dts`.
- **Text console on the TFT**: `badge-smoke display` prints the `fbcon=map:N` to add to
  `cmdline.txt`. The framebuffer number depends on probe order against the HDMI driver,
  so it is not set automatically.

## If something fails

- No panel: `dmesg | grep -iE 'panel|mipi|spi'`. "firmware ... failed" means
  `/lib/firmware/saintcon2017-ili9341.bin` is missing, or the driver loaded from an initramfs
  before the root filesystem was up. Pi OS Lite normally loads it later.
- No buttons: `dmesg | grep -i gpio-keys`, and check `pinctrl get 4,5,6,12-16,19,20,23,26`
  shows the pins as inputs with pull-up (`pu`).
- LEDs dark: `rpi_ws281x` needs root and a free PWM. `lsmod | grep snd_bcm2835` should print
  nothing; if it does, `dtparam=audio=off` is not taking effect.
- A Zero W or Zero 2 W instead of a Zero v1.1: delete `fragment@0` from
  `saintcon2017-buttons.dts` first, because uart0 is Bluetooth on those boards.
