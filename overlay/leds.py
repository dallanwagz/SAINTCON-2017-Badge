#!/usr/bin/env python3
"""Drive the badge's two WS2812-type LEDs. Verified on a Zero W v1.1 (2026-12-20):
default GRB order is right; LED1 is the bottom-right LED.

Wiring (schematic): GPIO18 -> R1 330R -> LED1 DIN, LED1 DOUT -> LED2 DIN.
LED supply is 5V minus a 1N4001 drop (~4.3V) so 3.3V data is a valid high.
Driver: rpi_ws281x (PWM0 + DMA). Needs root and dtparam=audio=off.

usage: badge-leds R G B           both LEDs, 0-255 each
       badge-leds R G B R G B     LED1 then LED2
       badge-leds off
       badge-leds test            light each colour on each LED in turn

Calibration knobs (environment):
  BADGE_LED_ORDER       GRB (WS2812B default) or RGB, BRG, ... (default GRB)
  BADGE_LED_BRIGHTNESS  0-255 (default 64; WS2812B datasheet ~20 mA per colour,
                        so both LEDs full white is ~120 mA from the 5V rail)
"""
import os
import sys
import time

from rpi_ws281x import Color, PixelStrip, ws

LED_PIN = 18      # PWM0
LED_DMA = 10      # DMA channel 10 is the rpi_ws281x recommendation on Pi OS
LED_COUNT = 2


def open_strip():
    order = os.environ.get("BADGE_LED_ORDER", "GRB").upper()
    strip = PixelStrip(LED_COUNT, LED_PIN, 800000, LED_DMA, False,
                       int(os.environ.get("BADGE_LED_BRIGHTNESS", "64")), 0,
                       getattr(ws, "WS2811_STRIP_" + order))
    strip.begin()
    return strip


def show(strip, *rgb):
    for i in range(LED_COUNT):
        strip.setPixelColor(i, Color(*rgb[i]))
    strip.show()


def test(strip):
    print("Watch the LEDs. LED1 is first on the data chain (fed by R1).")
    for i in range(LED_COUNT):
        for name, rgb in (("RED", (255, 0, 0)), ("GREEN", (0, 255, 0)),
                          ("BLUE", (0, 0, 255))):
            colours = [(0, 0, 0)] * LED_COUNT
            colours[i] = rgb
            show(strip, *colours)
            print(f"  LED{i + 1} should be {name}")
            time.sleep(1.5)
    show(strip, (0, 0, 0), (0, 0, 0))
    print("Red and green swapped? Re-run with BADGE_LED_ORDER=RGB.\n"
          "Wrong LED lit first? LED1 is the one fed by R1; note which is which.\n"
          "Nothing lit? Check dtparam=audio=off is active and run as root.")


def main(argv):
    if argv in (["off"], ["test"]) or len(argv) in (3, 6):
        strip = open_strip()
        if argv == ["test"]:
            test(strip)
        elif argv == ["off"]:
            show(strip, (0, 0, 0), (0, 0, 0))
        else:
            vals = [max(0, min(255, int(v))) for v in argv]
            first, second = tuple(vals[:3]), tuple(vals[-3:])
            show(strip, first, second)
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.stdout.reconfigure(line_buffering=True)   # keep output when run over ssh without a tty
    sys.exit(main(sys.argv[1:]))
