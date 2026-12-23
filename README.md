# Printie

Send a message from anywhere to a USB receipt printer (POS58) attached to a
Raspberry Pi Zero 2 W. The website runs on GitHub Pages, Supabase holds a
passcode-protected queue of notes, and a small Python service on the Pi writes
ESC/POS to `/dev/usb/lp0`. Printing from the Pi has been verified on paper.

**Start with [SETUP.md](SETUP.md).** There is no login: the website can only
add notes (with a shared passcode); only the Pi's secret key can pick them up.

For printing on your home Wi-Fi without the cloud, see [pi/LOCAL.md](pi/LOCAL.md).

| Location | Purpose |
| --- | --- |
| `web/` | Website: message box, receipt preview, passcode |
| `supabase/migrations/` | Queue tables and the submit/claim/finish functions |
| `pi/worker.py`, `pi/install.sh`, `pi/printie.service` | Cloud print worker |
| `pi/local_server.py`, `pi/test-print.py` | Local Wi-Fi page and printer test |
| `pi/display.py`, `pi/sprite.py`, `pi/install-display.sh`, `pi/printie-display.service` | Mini PiTFT 1.3" screen: pixel-art Clawd in a mail carrier outfit, "You've got mail!" on a new note (a button clears it) |
| `docs/` | Built website served by GitHub Pages (`npm run build:pages`) |
| `tests/` | Database, worker, message and browser tests |

## Existing Mac tools

Open `Receipt Printer.app` for the native Mac window, or double-click
`Open Receipt Printer.command` to rebuild it with Apple's developer tools.
The existing command-line test remains available below.

### Thermal receipt test

Send a small raw ESC/POS job to the existing Mac receipt-printer queue:

```sh
./print-receipt.sh
```

The default queue is `STMicroelectronics_POS58_Printer_USB`. The payload is
ESC/POS initialization (`1b 40`), `hi Taylor`, and three line feeds. It does
not send a PDF, feed a full page, or request a cut.

```sh
./print-receipt.sh --dry-run
./print-receipt.sh --queue QUEUE_NAME --text 'Hello Taylor'
```

Only printable ASCII text is supported. Raw mode requests that CUPS bypass
document conversion; physical output must still confirm that the queue and
printer support these ESC/POS bytes.

At setup, the queue reported `Unable to send data to printer.` No test job
was submitted. Check printer power and USB connectivity before running.
If a submitted job errors or prints unexpectedly, cancel it using the job ID
returned by `lp`:

```sh
cancel JOB_ID
```

Inspect existing queues with `lpstat -p` and pending jobs with `lpstat -o`.
This script does not create or change queues.
