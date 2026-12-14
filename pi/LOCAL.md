# Local Wi-Fi printing

The working hardware is a Raspberry Pi Zero 2 W with a POS58 USB printer
(`0416:5011`, `/dev/usb/lp0`). A physical `hi Taylor` test succeeded using a
blocking write. The original nonblocking test could cancel the transfer on
close; keep the completion wait in `test-print.py`.

`local_server.py` serves `local.html` and invokes `test-print.py --stdin` for
validated ASCII messages. There are no external Python dependencies and no
login. This is for a trusted local network only, not an internet endpoint.
GitHub Pages and Supabase remain the separate plan for remote printing.

The installed instance uses http://192.168.86.227:8080 (or
http://plane-pi.local:8080). Its service is `printie-local`, files live in
`/opt/printie-local`, and it runs as user `printie` in the `lp` group.

```sh
sudo systemctl status printie-local
sudo journalctl -u printie-local -f
sudo systemctl stop printie-local
```

The service accepts one request at a time. It remembers the last 100 results
in memory to avoid repeating a request after a lost HTTP response. This is
not a durable queue: after a service restart or page reload, check the paper
before resending an uncertain message. No job is retried automatically.
Stop this service before enabling the cloud print worker.

If the Pi's address changes, use its hostname or update `--allow-host` in the
service file and restart the service. No port forwarding is needed or intended.

For manual testing on the Pi:

```sh
sudo python3 ~/printie-test.py
```

The default message stays tiny. `--dry-run` shows bytes without printing.
