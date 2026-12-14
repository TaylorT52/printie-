#!/usr/bin/env python3
"""One tiny ESC/POS test through Linux's existing USB printer device."""
import argparse
import os
import signal
import stat
import sys

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--dry-run', action='store_true', help='show bytes without printing')
parser.add_argument('--stdin', action='store_true', help='print an ASCII message read from standard input')
args = parser.parse_args()

message = sys.stdin.read(2001) if args.stdin else 'hi Taylor'
if not message.strip() or len(message) > 2000 or any(c != '\n' and not 32 <= ord(c) <= 126 for c in message):
    parser.error('Use 1–2,000 printable ASCII characters and line breaks.')
data = b'\x1b@' + message.encode('ascii') + b'\n\n\n'
device = '/dev/usb/lp0'

if args.dry_run:
    print(data.hex(' '))
    sys.exit(0)

def timed_out(signum, frame):
    raise TimeoutError('USB transfer did not finish within 10 seconds')


signal.signal(signal.SIGALRM, timed_out)
try:
    if not stat.S_ISCHR(os.stat(device).st_mode):
        raise RuntimeError('Expected a USB printer character device at ' + device)
    # usblp cancels pending transfers on close. A blocking write waits for
    # completion; O_NONBLOCK followed by immediate close can discard the test.
    signal.alarm(10)
    fd = os.open(device, os.O_WRONLY)
    try:
        written = os.write(fd, data)
        if written != len(data):
            raise RuntimeError('Only part of the test was accepted')
    finally:
        os.close(fd)
except (OSError, RuntimeError) as error:
    print('Print test failed: ' + str(error), file=sys.stderr)
    print('Check the paper before trying again; some bytes may have been sent.', file=sys.stderr)
    sys.exit(1)
finally:
    signal.alarm(0)

print('USB transfer completed. Check the paper to confirm printing.')
