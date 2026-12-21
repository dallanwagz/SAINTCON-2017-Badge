# Reusable pieces, by component

One line per driver or pattern: what it is here, and how far it carries to other badges.
Status for every row: **untested on hardware** (written against the schematic and current
Raspberry Pi kernel sources, Dec 2026).

| Component | What this repo uses | Portability |
|---|---|---|
| ILI9341 SPI TFT (240×320) | Stock `mipi-dbi-spi` overlay + `panel-mipi-dbi` DRM driver + init file `overlay/ili9341-saintcon2017.txt` | High on any Raspberry Pi (Zero to 5) running a 6.1+ kernel: change pins, width/height and MADCTL. Init sequence is fb_ili9341's, so it carries to any ILI9341 board |
| Other MIPI DBI SPI panels (ST7735, ST7789, ILI9163, ILI9488 in 16-bit) | Same overlay, different init file (`mipi-dbi-cmd` builds it) | High: one generic driver for most small SPI TFTs on Pi. Not for e-paper or SSD1306 (they have their own drivers) |
| fbtft fallback | `dtoverlay=fbtft,spi0-0,ili9341,bgr,rotate=270,dc_pin=24,reset_pin=25,led_pin=17` | Works today, deprecated staging driver. Use only if panel-mipi-dbi misbehaves |
| `mipi-dbi-cmd` (vendored, CC0) | Text init file → `/lib/firmware/<name>.bin` | Any Linux box using panel-mipi-dbi |
| gpio-keys button set | `overlay/saintcon2017-buttons.dts`: one `gpio-keys` node, 12 keys, one input device, BCM pinctrl pull-ups | Node is generic Linux DT. The `brcm,pins/function/pull` fragment is BCM2835–BCM2711 only; Pi 5 (RP1) and other SoCs need their own pinctrl syntax or `bias-pull-up` |
| gpio-keys, no custom overlay | Stock `dtoverlay=gpio-key,gpio=N,keycode=K,label=...` per button | Any Pi including Pi 5. Cost: one input device per button |
| Retrogame key map (arrows, A/B/X/Y/L/R letters, Esc=Select, Enter=Start) | Keycodes in the buttons overlay | Convention only; keeps console and old pygame code working. Switch to `BTN_*` gamepad codes for SDL/RetroArch auto-config |
| Free GPIO14/15 (UART pins) for buttons, keep Bluetooth | `enable_uart=0` and drop `console=serial0` from `cmdline.txt`; no UART node touched | Any Pi with Bluetooth (Zero W, Zero 2 W, 3, 4): the mini UART only takes 14/15 when enabled and the PL011 stays on Bluetooth. `dtoverlay=disable-bt` is optional and needs `enable_uart=0` kept. On Pis without Bluetooth (Zero v1.1, 1, 2) the PL011 is the main UART and may also need `&uart0` disabled |
| Free SPI0 CE1 for another use | `dtoverlay=spi0-1cs,no_miso` | Any Pi 0–4 |
| WS2812 / WS2811-inside LEDs on GPIO18 | `rpi_ws281x` (PWM0 + DMA) in a venv; `overlay/leds.py` | Pi Zero to Pi 4 only, needs root and `dtparam=audio=off`. Pi 5: `ws2812-pio` overlay instead. MCU badges: FastLED / Adafruit NeoPixel |
| APA102 / SK9822 (clocked LEDs) | Not on this badge | Would go on SPI (spidev or the `leds` stack) instead of PWM. Listed because the 2017 HITB minibadge used APA102 |
| Diode-dropped LED supply (5 V → 1N4001 → ~4.3 V VDD) | Hardware on this badge | Any 3.3 V host driving 5 V-class WS2812s without a level shifter |
| MPU-9250 family IMU | Stock `dtoverlay=i2c-sensor,mpu9250,int_pin=7` → IIO `inv_mpu6050` | Any Pi. The WHO_AM_I table in `overlay/smoke.py` covers clones (9255, 6500, 6050) |
| Minibadge slot (I2C + 5 V + 3V3) | `dtparam=i2c_arm=on` + `i2c-dev`; `smoke.py minibadge` scans read-only, `--talk` runs the v2 handshake | Any Linux host with minibadge slots. The v2 handshake code (`minibadge_talk`) is 15 lines of stdlib Python, easy to port |
| Minibadge v1 footprint pin map | Documented in `docs/HARDWARE.md` | Matches the lukejenkins/minibadge Eagle library (`BADGE64`) |
| Headless access | Wi-Fi set in Raspberry Pi Imager (NetworkManager) first; USB gadget as the fallback: `rpi-usb-gadget` (Trixie), manual dwc2 + g_ether on Bookworm | Wi-Fi: any Pi with a radio (2.4 GHz only on the Zero W). Gadget: Pi Zero, Zero W, Zero 2 W, 4, 5 (OTG port); not Pi 1–3 B |
| Managed `config.txt` block + idempotent installer | `overlay/install.sh` replaces the text between marker lines, backs up once, starts the block with `[all]` and `dtoverlay=` | Pattern carries to any Pi badge HAL |
| Stdlib smoke tests | `overlay/smoke.py`: fb colour bars via sysfs, evdev reader, raw I2C via `/dev/i2c-N` ioctl | Any Linux; no pip packages |
