#!/bin/bash
# Send ESC/POS bytes through an existing macOS CUPS queue.
set -euo pipefail

queue="${PRINTER_QUEUE:-STMicroelectronics_POS58_Printer_USB}"
message='hi Taylor'
dry_run=false

usage() {
  echo "Usage: $0 [--queue NAME] [--text 'ASCII text'] [--dry-run]"
  echo 'Default: print hi Taylor followed by three line breaks.'
}

while (( $# )); do
  case "$1" in
    --queue|--text)
      if (( $# < 2 )); then usage >&2; exit 2; fi
      if [[ "$1" == --queue ]]; then queue="$2"; else message="$2"; fi
      shift 2 ;;
    --dry-run) dry_run=true; shift ;;
    -h|--help) usage; exit 0 ;;
    *) usage >&2; exit 2 ;;
  esac
done

# Reject control characters and non-ASCII text to avoid accidental printer
# commands or unsupported characters. ESC/POS code pages vary by printer.
export LC_ALL=C
if [[ -z "$queue" || "$message" == *[!\ -\~]* ]]; then
  echo 'Use a nonempty queue name and printable ASCII text only.' >&2
  exit 2
fi

payload() {
  # ESC @ initializes ESC/POS mode; LF advances paper. No cut command.
  printf '\033@%s\n\n\n' "$message"
}

if "$dry_run"; then
  payload | /usr/bin/od -An -tx1
else
  /usr/bin/lpstat -p "$queue"
  payload | /usr/bin/lp -d "$queue" -o raw -t 'ESC-POS receipt test'
  echo 'If output is unexpected, cancel the returned job ID with: cancel JOB_ID'
fi
