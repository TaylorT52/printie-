#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p '.build/ModuleCache' 'Receipt Printer.app/Contents/MacOS'
if [[ ! -x 'Receipt Printer.app/Contents/MacOS/ReceiptPrinter' || ReceiptPrinter.swift -nt 'Receipt Printer.app/Contents/MacOS/ReceiptPrinter' ]]; then
  /usr/bin/xcrun swiftc -module-cache-path .build/ModuleCache ReceiptPrinter.swift -o 'Receipt Printer.app/Contents/MacOS/ReceiptPrinter'
fi
/usr/bin/open 'Receipt Printer.app'
