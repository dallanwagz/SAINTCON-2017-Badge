# Examples

Needs the hardware layer from [../overlay/README.md](../overlay/README.md) installed (TFT on
`/dev/fb1`, buttons as the `SAINTCON 2017 badge buttons` input device).

## hello.py

Draws "Hello, SAINTCON!" and a ball on the TFT. The D-pad moves the ball (hold a direction to
keep it moving), A and B change its colour, and START exits and gives the screen back to the
text console. Plain framebuffer and evdev reads, plus Pillow from apt for the text.

```sh
scp examples/hello.py <user>@<host>:
ssh <user>@<host> 'sudo apt install -y python3-pil'
ssh -t <user>@<host> 'sudo python3 hello.py'          # Ctrl-C also exits
```

To leave it running after you log out: `sudo systemd-run --unit=badge-hello python3 ~/hello.py`.
START ends it, and so does `sudo systemctl stop badge-hello`.
`python3 hello.py --selftest` checks the RGB565 packing and needs no badge.

While it runs it switches the console to graphics mode (`KDSETMODE`), so the cursor, the login
prompt and kernel messages do not draw over it. It also grabs the buttons, so START's Enter does
not reach the login prompt. If it is killed with `kill -9`, the console stays in graphics mode
until you reboot. If your panel is not `fb1`, change `FB` at the top of the file.
