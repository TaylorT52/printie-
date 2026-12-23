#!/bin/bash
# Run on the Pi after install.sh: sudo bash pi/install-display.sh
# Sets up the Adafruit Mini PiTFT 1.3" display service. Needs internet for pip.
set -euo pipefail
if [[ "$EUID" -ne 0 ]]; then echo 'Run with sudo on your Pi.' >&2; exit 1; fi
source_dir="$(cd "$(dirname "$0")" && pwd)"
config=/boot/firmware/config.txt

# SPI on, and let Blinka drive chip select (the kernel would otherwise hold CE0).
raspi-config nonint do_spi 0
grep -qx 'dtoverlay=spi0-0cs' "$config" || echo 'dtoverlay=spi0-0cs' >> "$config"

apt-get install -y python3-venv python3-pil python3-lgpio fonts-dejavu-core >/dev/null
if [[ ! -x /opt/printie/display-venv/bin/python ]]; then
  python3 -m venv --system-site-packages /opt/printie/display-venv
fi
/opt/printie/display-venv/bin/pip install -q adafruit-blinka adafruit-circuitpython-rgb-display 'gpiod>=2.2.2,<3'

usermod -a -G gpio,spi printie
install -d -m 755 /opt/printie/pi
install -m 644 "$source_dir/display.py" "$source_dir/sprite.py" /opt/printie/pi/
install -m 644 "$source_dir/printie-display.service" /etc/systemd/system/printie-display.service
systemctl daemon-reload
systemctl enable printie-display
echo 'Installed and enabled printie-display. Reboot if SPI was just turned on; otherwise: sudo systemctl restart printie-display'
