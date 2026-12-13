# Thermal receipt test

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
