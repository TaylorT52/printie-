#!/bin/bash
# Run on the Pi: sudo bash pi/install.sh
# Installs files only; does not enable the worker or print anything.
set -euo pipefail
if [[ "$EUID" -ne 0 ]]; then echo 'Run with sudo on your Pi.' >&2; exit 1; fi
source_dir="$(cd "$(dirname "$0")" && pwd)"
if ! id printie >/dev/null 2>&1; then
  useradd --system --user-group --home-dir /var/lib/printie --shell /usr/sbin/nologin printie
fi
usermod -a -G lp printie
install -d -m 755 /opt/printie/pi
install -d -m 700 /etc/printie
install -m 644 "$source_dir/worker.py" /opt/printie/pi/
if [[ ! -e /etc/printie/worker.env ]]; then
  install -m 600 "$source_dir/worker.env.example" /etc/printie/worker.env
fi
install -m 644 "$source_dir/printie.service" /etc/systemd/system/printie.service
systemctl daemon-reload
echo 'Installed. Next: put SUPABASE_URL and SUPABASE_SECRET_KEY in /etc/printie/worker.env.'
echo 'The worker has NOT been started. See SETUP.md.'
