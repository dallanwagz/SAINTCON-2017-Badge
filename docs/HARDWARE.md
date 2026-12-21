# SAINTCON 2017 badge: hardware reference

Ground truth is the Eagle 7.5 schematic `SaintCon2017Badge.sch`, read as XML (net to pin
connections and the RPI-ZERO library's pin-to-header-pad map). The board file
`SaintCon2017Badge.brd` has the same nets and connections; no net differs between the two.
Every net in the schematic was readable. Net names are quoted as `NET`.

The badge is a carrier board. A Raspberry Pi Zero mounts **face down** on a 2x20 header
(library device `RPI-ZERO` / `FACEDOWN`). Everything else is passive wiring to the Pi's
header: no MCU, no level shifters, no button pull-ups, no battery, no audio, no power
management. Owner's unit: Raspberry Pi Zero W v1.1 (BCM2835, ARMv6, 512 MB, 2.4 GHz
802.11n Wi-Fi and Bluetooth 4.1 from a CYW43438), as listed in the BOM.
The radio sits on SoC-internal GPIOs (Wi-Fi SDIO on GPIO34–39, Bluetooth UART on
GPIO30–33, clock on GPIO43; from `bcm2708-rpi-zero-w.dts`), none of which reach the 40-pin
header, so it shares no pins with the badge.

## Verified on hardware

Owner's unit, Zero W v1.1, Raspberry Pi OS Lite 32-bit (Trixie), `overlay/install.sh` from
this repo, 2026-12-20:

| Peripheral | Result | Detail |
|---|---|---|
| Buttons | **Verified**, 12/12 | Every key gives the expected keycode (`badge-smoke buttons`), A/B included |
| Display | **Verified** | Colour bars correct with MADCTL `0x38`: upright, RGB order right. Text console on the TFT, 40×30 |
| LEDs | **Verified** | Both light red, green, blue in order with the default GRB order. LED1 (first on the chain, fed by R1) is the **bottom-right** LED |
| IMU | **Verified** | GY-9250 module carrying an **MPU-9255** (WHO_AM_I `0x73`) at **0x68**. `inv_mpu6050` binds; \|a\| reads about 11.95 m/s² at rest (offset, see the calibration knobs in `overlay/README.md`) |
| Wi-Fi | **Verified** | ssh over Wi-Fi, once brcmfmac power save is off |
| Minibadge bus | Untested | |
| Bluetooth | Untested | |

## Pinout

"Header" is the Pi's physical 40-pin header pin. "Pull" is what the badge provides; "none"
means the SoC's internal pull must be used.

| Function | Schematic net | BCM GPIO | Header | Active level | Pull on badge | Part (ref) |
|---|---|---|---|---|---|---|
| **Display** SPI MOSI | `DISP-MOSI` | 10 (SPI0 MOSI) | 19 | data | none | 2.8" TFT, ILI9341, 240x320, SPI, no touch (U$3, library `TFT28-14`) |
| Display SPI clock | `DISP-SCK` | 11 (SPI0 SCLK) | 23 | clock | none | U$3 |
| Display chip select | `DISP-CS` | 8 (SPI0 CE0) | 24 | low | none | U$3 |
| Display data/command | `DISP-DC/RS` | 24 | 18 | low = command, high = data | none | U$3 |
| Display reset | `DISP-RESET` | 25 | 22 | low | none | U$3 |
| Display backlight | `DISP-LED` | 17 | 11 | high (backlight on) [1] | none | U$3 `LED` pin, driven straight from the GPIO |
| Display power | `5V` | n/a | via F2 | n/a | n/a | U$3 `VCC` on the fused 5V rail |
| **Button** UP | `BTN-UP` | 16 | 36 | low | none | 6x6 mm tact switch, SPST-NO (UP) |
| Button DOWN | `BTN-DOWN` | 26 | 37 | low | none | DOWN |
| Button LEFT | `BTN-LEFT` | 4 | 7 | low | none | LEFT |
| Button RIGHT | `BTN-RIGHT` | 19 | 35 | low | none | RIGHT |
| Button A | `BTN-A` | 14 (UART TXD) | 8 | low | none | A [2] |
| Button B | `BTN-B` | 15 (UART RXD) | 10 | low | none | B [2] |
| Button X | `BTN-X` | 20 | 38 | low | none | X |
| Button Y | `BTN-Y` | 23 | 16 | low | none | Y |
| Button L (shoulder) | `BTN-L` | 12 | 32 | low | none | L |
| Button R (shoulder) | `BTN-R` | 13 | 33 | low | none | R |
| Button SELECT | `BTN-SELECT` | 5 | 29 | low | none | SELECT |
| Button START | `BTN-START` | 6 | 31 | low | none | START |
| **LED** data in | `LED-D` → R1 → `R1-LED1` | 18 (PWM0) | 12 | WS2812 serial data, 800 kHz | none; R1 = 330 Ω in series | 2 × WS2812-type RGB LED (LED1, LED2) [3] |
| LED chain | `LED1-LED2` | n/a | n/a | LED1 DOUT → LED2 DIN | n/a | LED1 (bottom right) is index 0, LED2 (bottom left) is index 1 |
| LED supply | `VDD` | n/a | n/a | n/a | n/a | 5V through D1 (1N4001), labelled "~4V"; C1, C2 = 0.1 µF [4] |
| **I2C** data | `SDA1` | 2 (I2C1 SDA) | 3 | open drain | Pi Zero's own 1.8 kΩ to 3V3, plus any on the IMU module | IMU + 4 minibadge slots |
| I2C clock | `SCL1` | 3 (I2C1 SCL) | 5 | open drain | as SDA | IMU + 4 minibadge slots |
| **IMU** interrupt | `MPU-INT` | 7 (SPI0 CE1) | 26 | set by the driver (chip default active high) [5] | none | "MPU-92.65" breakout = GY-9250 module (U$7); owner's carries an MPU-9255 |
| IMU power | `5V` | n/a | n/a | n/a | n/a | U$7 `VCC` on the 5V rail (module has its own 3.3 V regulator) |
| IMU address select | (none) | n/a | n/a | n/a | n/a | U$7 `ADD` (AD0) not connected on the badge; module default decides 0x68/0x69 (owner's unit: 0x68) |
| IMU unused pins | (none) | n/a | n/a | n/a | n/a | U$7 `NCS`, `FSYNC`, `EDA`, `ECL` not connected |
| **Minibadge** ×4 | `SDA1`, `SCL1`, `5V`, `3V3`, `GND` | 2, 3 | 3, 5 | n/a | n/a | U$8, U$9, U$10, U$11, library `MiniBadge` / `BADGE64` `FOOTPRINT-SHINY` (spec v1) [6] |
| **Power** 5 V in | `5V0@1` → F2 → `5V` | n/a | 2 | n/a | n/a | F2 = 1 A PTC. Rail feeds TFT, IMU, minibadge +5V, D1 |
| 5 V (second pin) | `5V0@2` | n/a | 4 | n/a | n/a | not connected on the badge |
| 3.3 V | `3V3@1` → F1 → `3V3` | n/a | 1 | n/a | n/a | F1 = 500 mA PTC. Rail feeds only the minibadge +3V3 pins |
| 3.3 V (second pin) | `3V3@2` | n/a | 17 | n/a | n/a | not connected on the badge |
| Ground | `GND` | n/a | 6, 9, 14, 20, 25, 30, 34, 39 | n/a | n/a | all eight connected |
| **Free** | `GPIO9` | 9 (SPI0 MISO) | 21 | n/a | n/a | named net, no load. Free once `spi0-1cs,no_miso` is used |
| Free | `GPIO21` | 21 | 40 | n/a | n/a | named net, no load |
| Free | `GPIO22` | 22 | 15 | n/a | n/a | named net, no load |
| Free | `GPIO27` | 27 | 13 | n/a | n/a | named net, no load |
| HAT EEPROM bus | `ID_SD`, `ID_SC` | 0, 1 | 27, 28 | n/a | n/a | named nets, no load (firmware probes them at boot) |

Every button is a 4-pin tact switch (Omron 10-XX symbol, footprint B3F-10XX): pin S goes to
the GPIO, pin P1 to GND. There is no resistor or capacitor, so each GPIO needs its internal
pull-up and software debounce. Pressed reads 0.

The free GPIOs have no pad or connector on the badge. You reach them only at the Pi's header.

### Notes

1. Backlight polarity comes from the 2017 guide (`fbtft_device ... gpios=...,led:17`, which
   fbtft drives high for on). The module's `LED` pin goes straight to GPIO17. Most of these
   red ILI9341 modules switch the backlight with an onboard transistor, but the current
   drawn from GPIO17 has not been measured. Measure it if you swap the screen.
2. GPIO14/15 are the header's UART TX/RX pins. On the Zero W the serial console there is
   the mini UART (uart1), which takes the pins only when `enable_uart=1`; the PL011 (uart0)
   is wired to Bluetooth on GPIO30–33. With the console on, the Pi drives TXD (GPIO14) high
   and pressing A shorts it to ground. The config sets `enable_uart=0` and drops
   `console=serial0` from `cmdline.txt`; Bluetooth is left alone. `dtoverlay=disable-bt`
   is optional (Bluetooth off); it moves the PL011 to GPIO14/15 if the UART is enabled, so
   keep `enable_uart=0` with it.
3. The schematic part is `WS2812`, package `WS2812-F8-FLIPPED-POWER` (8 mm through-hole).
4. A 1N4001 drop (about 0.7 V) puts the LED supply near 4.3 V, which lowers the WS2812 input
   high threshold (0.7 × VDD) to about 3 V, so the Pi's 3.3 V data line is a valid high.
5. GPIO7 is SPI0's second chip select. If SPI0 claims both chip selects (the default with
   `dtparam=spi=on`), the SPI controller drives GPIO7 and fights the IMU interrupt line.
   The overlay restricts SPI0 to CE0.
6. Minibadge footprint pin numbers, read from the pad names and positions: 1 +5V, 2 GND,
   3 MISO, 4 SCK, 5 MOSI, 6 CS, 7 +3V3, 8 GND, 9–12 NC, 13 SCL, 14 SDA, 15 +3V3, 16 GND.
   Pins 3–6 and 9–12 are not connected on this badge. Numbers 1, 3–6, 13 and 14 are
   inferred from position because those pads carry signal names instead of numbers. The
   upstream spec (github.com/lukejenkins/minibadge, now v2.0) later dropped the SPI pins as
   "never supported" and renamed +5V to +VBATT; on this badge that pin is a true fused 5 V.

### Physical placement (from the .brd, viewed from the front)

The board is 144.8 × 127.0 mm. The button name labels on the silkscreen are unrotated in
this view and UP sits above DOWN, so this is the upright orientation. The display (U$3)
and the face-down Pi (U$6) are in the upper half. The D-pad is lower left, A/B/X/Y lower
right, SELECT/START bottom centre, L and R on the left and right edges. Both LEDs sit on
the **bottom** edge: LED1 at x = 106.7 mm (right), LED2 at x = 29.2 mm (left). Confirmed on
the hardware: LED1 is the bottom-right LED (the owner first recalled them as "up top").

## Where the schematic and the published software disagree

Published software means the official "After The Con" RetroPie conversion guide
(saintcon.gitlab.io/Badge2017/RetroPiConversion/), its Bill of Materials page, and the
community saintconagotchi project (github.com/scottymuse/saintconagotchi). The original
badge image is not available, so it could not be compared (see LEGACY-SOFTWARE.md).

| # | Topic | Schematic says | Published software / docs say | Effect |
|---|---|---|---|---|
| 1 | Display pins | RESET=GPIO25, DC=GPIO24, LED=GPIO17, SPI0 CE0 | guide: `gpios=reset:25,dc:24,led:17` on spi0.0 | **Agree**; verified on hardware |
| 2 | Button pins | 16/26/4/19 D-pad, 14/15 A/B, 20/23 X/Y, 12/13 L/R, 5/6 SELECT/START | guide's retrogame.cfg: UP 16, DOWN 26, LEFT 4, RIGHT 19, A 14, B 15, X 20, Y 23, L 12, R 13, ESC 5, ENTER 6 | **Agree**, all 12; verified on hardware |
| 3 | LED pin and count | GPIO18, 2 LEDs | saintconagotchi: `neopixel.NeoPixel(pin=board.D18, n=2)` | **Agree** |
| 4 | LED part / colour order | `WS2812` (WS2812B is GRB) | BOM text says "WS2812b" but links a 5/8 mm "WS2811 chipset inside" diffused LED; saintconagotchi's colour comments don't match its own RGB tuples | **GRB, verified**: `badge-leds test` with the default order lights red, green, blue correctly. Knob `BADGE_LED_ORDER` stays |
| 5 | IMU part | `MPU-92.65` | BOM: "MPU-9265", linking a "MPU-9250 GY-9250" module. No MPU-9265 part exists | GY-9250 module. Owner's chip is an **MPU-9255** (WHO_AM_I `0x73`) at 0x68; other badges may carry a 9250 or 6500 clone. `badge-smoke imu` reads WHO_AM_I |
| 6 | Pi model | generic `RPI-ZERO` footprint | BOM and assembly page list "Raspberry Pi Zero W" in the bag | **Agree**: owner confirms a Zero W v1.1. Wi-Fi is the main way in; Bluetooth stays on the PL011 |
| 7 | GPIO7 | `MPU-INT` | guide enables SPI with raspi-config (`dtparam=spi=on`), which makes GPIO7 SPI0 CE1 | Legacy config fought the IMU interrupt. New config uses `spi0-1cs` |
| 8 | GPIO14/15 | `BTN-A`, `BTN-B` | guide never disables the serial console; it relied on retrogame re-muxing the pins | Legacy setup could drive TXD into button A if the console was on. New config: `enable_uart=0` and `console=serial0` removed; uart0/Bluetooth untouched |
| 9 | Touch | no `T_*` or `MISO` nets | BOM: "2.8 inch TFT LCD Module without Touch Panel ILI9341" | **Agree**: no touch, display is write-only |
| 10 | Minibadge bus | v1 footprint, SPI pads unconnected, I2C wired | no 2017 software found that talks to minibadges; the I2C protocol in the minibadge repo came later | Probe is read-only by default |
