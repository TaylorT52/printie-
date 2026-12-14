#!/usr/bin/env python3
"""Small LAN-only message form. Run one instance, without the cloud worker."""
import argparse
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import subprocess
import sys
from urllib.parse import urlsplit
import uuid

ROOT = Path(__file__).resolve().parent


def validate(data):
    request_id = str(uuid.UUID(data['id']))
    text = data['message']
    if not isinstance(text, str) or not text.strip() or len(text) > 2000:
        raise ValueError('Enter a message of 1–2,000 characters.')
    if any(c != '\n' and not 32 <= ord(c) <= 126 for c in text):
        raise ValueError('Use plain ASCII text and line breaks; emoji are not supported.')
    return request_id, text


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, data, content_type='application/json'):
        body = json.dumps(data).encode() if content_type == 'application/json' else data
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('X-Frame-Options', 'DENY')
        self.end_headers()
        self.wfile.write(body)

    def allowed(self):
        try:
            return urlsplit('http://' + self.headers.get('Host', '')).hostname in self.server.allowed_hosts
        except ValueError:
            return False

    def do_GET(self):
        if not self.allowed():
            return self.reply(403, {'error': 'Unrecognized host.'})
        if self.path == '/':
            return self.reply(200, (ROOT / 'local.html').read_bytes(), 'text/html; charset=utf-8')
        if self.path == '/api/status':
            return self.reply(200, {'usb_detected': Path('/dev/usb/lp0').exists()})
        self.reply(404, {'error': 'Not found.'})

    def do_POST(self):
        if not self.allowed():
            return self.reply(403, {'error': 'Unrecognized host.'})
        # Reject cross-origin browser requests; no wildcard CORS or public login.
        origin = self.headers.get('Origin')
        if origin and origin != 'http://' + self.headers.get('Host', ''):
            return self.reply(403, {'error': 'Open the page directly on the Pi.'})
        if self.path != '/api/print':
            return self.reply(404, {'error': 'Not found.'})
        if self.headers.get('X-Printie') != '1' or self.headers.get('Content-Type') != 'application/json':
            return self.reply(400, {'error': 'Expected a Printie JSON request.'})
        try:
            length = int(self.headers.get('Content-Length', '0'))
            if not 0 < length <= 16000:
                raise ValueError('Invalid request size.')
            request_id, text = validate(json.loads(self.rfile.read(length)))
        except (ValueError, KeyError, TypeError) as error:
            return self.reply(400, {'error': str(error)})
        previous = self.server.results.get(request_id)
        if previous:
            old_text, status, result = previous
            if old_text != text:
                return self.reply(409, {'error': 'Request ID already used.'})
            return self.reply(status, result)
        try:
            result = subprocess.run([sys.executable, str(ROOT / 'test-print.py'), '--stdin'],
                                    input=text, text=True, capture_output=True, timeout=12)
            status = 200 if result.returncode == 0 else 502
            response = {'message': 'Sent to USB. Check the paper.'} if status == 200 else {'error': result.stderr.strip() or 'Print failed. Check the paper before retrying.'}
        except (OSError, subprocess.TimeoutExpired):
            status, response = 502, {'error': 'Transfer interrupted. Check the paper before sending a new request.'}
        if len(self.server.results) >= 100:
            self.server.results.pop(next(iter(self.server.results)))
        self.server.results[request_id] = (text, status, response)
        self.reply(status, response)

    def handle(self):
        self.connection.settimeout(15)
        super().handle()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bind', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=8080)
    parser.add_argument('--allow-host', action='append', default=[])
    args = parser.parse_args()
    server = HTTPServer((args.bind, args.port), Handler)
    server.allowed_hosts = set(args.allow_host + ['localhost', '127.0.0.1'])
    server.results = {}
    print('Printie listening on %s:%s' % (args.bind, args.port), flush=True)
    server.serve_forever()


if __name__ == '__main__':
    main()
