# Badge hardware layer for current Raspberry Pi OS

This puts the SAINTCON 2017 badge's display, buttons, LEDs, IMU and minibadge bus back
on a fresh Raspberry Pi OS. **Verified** on the owner's Zero W v1.1 with Pi OS Lite 32-bit
(Trixie), 2026-12-20: `install.sh` ran clean, and the display, buttons, LEDs, IMU and Wi-Fi
work. The minibadge bus, Bluetooth and the USB gadget fallback are untested. The smoke tests
below are how you prove each part works. Pin facts are in [../docs/HARDWARE.md](../docs/HARDWARE.md).

| Peripheral | Driver on current Pi OS | Where |
|---|---|---|
| 2.8" ILI9341 TFT, SPI0 | `panel-mipi-dbi` (DRM) via the stock `mipi-dbi-spi` overlay, plus an init file | `config-block.txt`, `ili9341-saintcon2017.txt`, `mipi-dbi-cmd` |
| 12 buttons | kernel `gpio-keys`, one input device, keyboard codes from the 2017 retrogame map | `saintcon2017-buttons.dts` |
| 2 WS2812-type LEDs, GPIO18 | `rpi_ws281x` (PWM0 + DMA), userspace | `leds.py` → `badge-leds` |
| MPU-9255 IMU (GY-9250 module), I2C 0x68, INT GPIO7 | kernel IIO `inv_mpu6050` via the stock `i2c-sensor` overlay (`mpu9250` option) | `config-block.txt` |
| 4 minibadge slots, I2C1 | `i2c-dev` + a read-only probe; optional minibadge v2 handshake | `smoke.py minibadge` |
| Serial port pins GPIO14/15 | Mini-UART console turned off (`enable_uart=0`, no `console=serial0`) so they work as buttons A/B. Bluetooth keeps the PL011 | `config-block.txt`, `install.sh` |
| Text console | On the TFT (`fbcon=map:1`), which also keeps the panel from blanking | `install.sh` |
| Networking | Onboard Wi-Fi (2.4 GHz only) first, power save off; `rpi-usb-gadget` as the fallback | Imager settings (below), `install.sh` |

Target board: **Raspberry Pi Zero W v1.1** (BCM2835, ARMv6, 512 MB, Wi-Fi + Bluetooth),
running 32-bit Raspberry Pi OS Lite.

## 1. Flash

Use Raspberry Pi Imager: device **Raspberry Pi Zero** (the entry that covers the Zero W),
OS **Raspberry Pi OS Lite (32-bit)** (Trixie at the time of writing; Bookworm 32-bit also
works). In the customisation step set the hostname, a user and password, turn on SSH, and
enter your **Wi-Fi** network and country. The Zero W radio is 2.4 GHz only, so a 5 GHz-only
network will not show up.

## 2. Connect

**Wi-Fi (primary).** After the first boot (a few minutes on a Zero): `ssh <user>@<hostname>.local`.
The Pi gets internet from the same network, which `install.sh` needs for apt and pip.

If `<hostname>.local` hangs, check what it resolves to: from a Mac it can come back as an
IPv6 ULA (`fd…`) that is not reachable. Use the IPv4 address instead (`ssh -4 <user>@<hostname>.local`,
or the address from your router's DHCP list or `hostname -I` on the Pi), and give the Pi a
DHCP reservation so the address stays put.

**USB gadget (fallback, when Wi-Fi is not available).** Turn on **USB gadget mode** in Imager
2.x when flashing, or on a running Pi: `sudo apt install rpi-usb-gadget && sudo rpi-usb-gadget on`,
then reboot. Plug the host into the micro-USB **data** port, the one nearest the mini-HDMI.
That port powers the Pi and badge too. If the host port cannot carry the Pi plus the
backlight and LEDs, also connect a supply to the PWR port. While gadget mode is on, the data
port is a USB device port, so a keyboard or hub cannot go there. `sudo rpi-usb-gadget off`
undoes it.

- `rpi-usb-gadget` serves DHCP and the Pi is at `10.12.194.1`: `ssh <user>@10.12.194.1`.
- Over the gadget link the Pi has no internet unless Wi-Fi is also up or the host shares its
  connection (macOS: System Settings > General > Sharing > Internet Sharing, to the gadget
  interface). `rpi-usb-gadget` notices host sharing and switches the Pi to a DHCP client of
  the host. Then use `ssh <user>@<hostname>.local`.

`rpi-usb-gadget` is a Trixie package. On Bookworm, edit the boot partition from the host
before first boot: add `dtoverlay=dwc2,dr_mode=peripheral` under `[all]` in `config.txt`
and add `modules-load=dwc2,g_ether` after `rootwait` in `cmdline.txt`. Then, on the Pi, give
`usb0` an address, e.g. `sudo nmcli con add type ethernet ifname usb0 con-name usb0
ipv4.method link-local ipv6.method link-local` and reach it as `<hostname>.local`.

## 3. Install

```sh
scp -r overlay <user>@<hostname>.local:badge-overlay
ssh -t <user>@<hostname>.local 'sudo badge-overlay/install.sh && sudo reboot'
```

`sudo` asks for a password for the user Imager creates on Trixie, and a plain `ssh host 'sudo …'`
has no terminal to ask on, so it fails. Either run it with a terminal (`ssh -t`, as above, or
from a console) and type the password, or for unattended runs add a drop-in first:
`echo "<user> ALL=(ALL) NOPASSWD: ALL" | sudo tee /etc/sudoers.d/010-<user>-nopasswd` then
`sudo chmod 440` it and check with `sudo visudo -c`. That gives the user passwordless root;
delete the file when you are done.

`install.sh` is safe to re-run after editing anything in this directory. What it does:

1. apt-installs `device-tree-compiler i2c-tools python3-venv` if missing.
2. Compiles `saintcon2017-buttons.dts` to `/boot/firmware/overlays/saintcon2017-buttons.dtbo`.
3. Builds `/lib/firmware/saintcon2017-ili9341.bin` from `ili9341-saintcon2017.txt`.
4. Replaces the `# >>> saintcon2017-badge` … `# <<< saintcon2017-badge` block at the end of
   `config.txt` with `config-block.txt`, which includes the IMU line. It also drops a
   standalone `dtoverlay=i2c-sensor,mpu9250…` line, which older versions of `badge-smoke imu`
   told you to append. First run saves `config.txt.pre-saintcon2017`.
5. Removes `console=serial0,115200` from `cmdline.txt`: on the Zero W that is the mini-UART
   console on GPIO14/15, which are buttons A/B. Bluetooth is not touched.
   First run saves `cmdline.txt.pre-saintcon2017`.
6. Appends `fbcon=map:1` to `cmdline.txt` unless an `fbcon=map:` is already there: the text
   console moves to the TFT (40×30) and HDMI loses it. `panel-mipi-dbi` blanks the panel and
   backlight whenever no DRM/fbdev client holds it; the console is that client.
   `/sys/module/kernel/parameters/consoleblank` reads 0 on Trixie, so the console never
   blanks; if it is not 0, add `consoleblank=0` to `cmdline.txt`.
7. Sets `802-11-wireless.powersave 2` (off) on every NetworkManager Wi-Fi connection.
   brcmfmac power save dropped ssh under load. Imager names its connection
   `netplan-wlan0-<SSID>`.
8. Loads `i2c-dev` at boot.
9. Creates `/opt/saintcon2017/venv` with `rpi_ws281x` (from piwheels when it has an armv6
   wheel, otherwise built with gcc).
10. Installs `badge-leds` and `badge-smoke` in `/usr/local/bin`.

Apart from Wi-Fi power save it does not change networking: Wi-Fi stays as Imager set it,
and USB gadget mode is only on if you turned it on.

To undo: copy the two `.pre-saintcon2017` files back (Wi-Fi power save stays off:
`nmcli con modify <conn> 802-11-wireless.powersave 0` restores the default), then delete
`/boot/firmware/overlays/saintcon2017-buttons.dtbo`, `/lib/firmware/saintcon2017-ili9341.bin`,
`/etc/modules-load.d/saintcon2017.conf`, `/opt/saintcon2017` and `/usr/local/bin/badge-*`.

## 4. Smoke tests (after the reboot)

Results are from the owner's Zero W v1.1 on 2026-12-20. The tools flush every line, so
`ssh <host> sudo badge-smoke …` without `-t` keeps its output (no `PYTHONUNBUFFERED=1` needed),
but `sudo` still needs a terminal or the drop-in from section 3.

| Command | Passes when | Proves | Result |
|---|---|---|---|
| `sudo badge-smoke display` | 8 colour bars (white, yellow, cyan, green, magenta, red, blue, black) with a red block top-left; backlight goes off for 1 s | SPI0 wiring, DC/RESET on GPIO24/25, init file and orientation, backlight on GPIO17 | **PASS** with MADCTL `0x38` |
| `sudo badge-smoke buttons` | all 12 names print as you press them | every BTN-* net, internal pull-ups, mini UART kept off GPIO14/15 | **PASS**, 12/12 |
| `bluetoothctl show` | lists a controller (and `Powered: yes` after `bluetoothctl power on`) | Bluetooth still works on the PL011 with the mini-UART console off | not run |
| `sudo badge-leds test` | each LED shows red, green, blue in turn, LED1 first | GPIO18 PWM/DMA path, the diode-dropped LED supply, the colour order | **PASS** with the default GRB; LED1 is bottom right |
| `sudo badge-smoke imu` | prints `inv_mpu6050`'s accel with \|a\| ≈ 9.8 m/s² at rest. With no driver bound it reads WHO_AM_I and prints the overlay line the chip needs | IMU fitted, its I2C address, IIO driver binding | **PASS**: MPU-9255 at 0x68, \|a\| ≈ 11.95 (offset, see knobs) |
| `sudo badge-smoke minibadge` | lists every I2C address that answers | I2C1 bus and pull-ups; finds any I2C minibadge | not run |
| `sudo badge-smoke minibadge --talk` | prints each minibadge's v2 reply (text/button/nothing) | minibadge v2 protocol. Writes `0x00 0x01` to each unknown address, so only use it with minibadges fitted | not run |

The display test draws the bars, then the panel may go white or dark a moment later. That is
`panel-mipi-dbi` blanking the panel and backlight (`bl_power=4`) once no DRM/fbdev client
holds it, not a dead screen. The test unblanks `fb1` before drawing, and the console that
`install.sh` maps to the TFT keeps it lit afterwards.

## Calibration knobs

- **Orientation / colours of the TFT**: `command 0x36 0x38` in `ili9341-saintcon2017.txt`
  (0xE8 turns it 180°; clearing bit 0x08 swaps red/blue). Re-run `install.sh`, reboot.
- **SPI speed**: `speed=32000000` in `config-block.txt`. The 2017 guide ran 48 MHz.
- **LED colour order / brightness**: `BADGE_LED_ORDER=RGB` (default GRB),
  `BADGE_LED_BRIGHTNESS=0-255` (default 64), e.g. `sudo BADGE_LED_ORDER=RGB badge-leds test`.
- **Button debounce**: `debounce-interval` (ms) per key in `saintcon2017-buttons.dts`.
- **Text console on the TFT**: `install.sh` adds `fbcon=map:1` (fb0 is HDMI, fb1 the panel
  on the owner's unit). The number depends on probe order against the HDMI driver: if
  `badge-smoke display` reports another fb, change the value in `cmdline.txt`; re-runs leave an
  existing `fbcon=map:` alone. Delete it to get the console back on HDMI.
- **IMU chip**: `dtoverlay=i2c-sensor,mpu9250,int_pin=7` in `config-block.txt`. The stock
  overlay has no `mpu9255` option, so on this chip `dmesg` shows
  `whoami mismatch got 0x73 (MPU9255) expected 0x71 (MPU9250)`; harmless. An MPU-6500/6050
  clone needs `mpu6050`; a module strapped to 0x69 needs `,addr=0x69`.
- **IMU accel offset**: the owner's unit reads \|a\| ≈ 11.95 m/s² at rest instead of 9.81.
  Nothing corrects it in this repo, since each module differs. Read the per-axis error from
  `in_accel_{x,y,z}_raw` × `in_accel_scale` with the badge flat and still, then either subtract
  it in your app or write raw counts to `/sys/bus/iio/devices/iio:device0/in_accel_{x,y,z}_calibbias`
  (the chip's offset registers; lost at power-off, so set it from a boot script).

## If something fails

- Panel lights, shows the bars, then goes white or dark: the blanking described in section 4.
  Check `fbcon=map:` is in `/proc/cmdline` and matches the panel's fb number.
- ssh over Wi-Fi drops under load: power save is still on. `iw dev wlan0 get power_save`
  should say `off`; re-run `install.sh` or run the `nmcli` line from step 7, then reconnect.
- `sudo` fails with "a terminal is required": see the note in section 3.

- No panel: `dmesg | grep -iE 'panel|mipi|spi'`. "firmware ... failed" means
  `/lib/firmware/saintcon2017-ili9341.bin` is missing, or the driver loaded from an initramfs
  before the root filesystem was up. Pi OS Lite normally loads it later.
- No buttons: `dmesg | grep -i gpio-keys`, and check `pinctrl get 4,5,6,12-16,19,20,23,26`
  shows the pins as inputs with pull-up (`pu`).
- LEDs dark: `rpi_ws281x` needs root and a free PWM. `lsmod | grep snd_bcm2835` should print
  nothing; if it does, `dtparam=audio=off` is not taking effect.
- A and B dead but the other buttons work: `pinctrl get 14,15` should show input with
  pull-up. If it shows an alt function, a UART took the pins: check `enable_uart=0` is the
  last `enable_uart` in `config.txt` and `console=serial0` is gone from `cmdline.txt`.
- Bluetooth: `bluetoothctl show` should list a controller. Turning it off is optional
  (`#dtoverlay=disable-bt` in `config-block.txt`); keep `enable_uart=0` if you do.
- On a Zero v1.1 (no radio) the PL011 is the main UART and may still claim GPIO14/15 with
  `enable_uart=0`. If A/B are dead there, add a fragment setting `&uart0` to
  `status = "disabled"` to `saintcon2017-buttons.dts`.
