import importlib.util
import json
from pathlib import Path
import subprocess
import threading
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

spec = importlib.util.spec_from_file_location('local_server', Path(__file__).parents[1] / 'pi/local_server.py')
server_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(server_module)


class LocalServerTests(unittest.TestCase):
    def test_validation(self):
        for text in [' ', '\x1b@', 'hello 👋', 'a' * 2001]:
            with self.assertRaises(ValueError):
                server_module.validate({'id': '11111111-1111-4111-8111-111111111111', 'message': text})

    def test_requests_and_duplicate_protection(self):
        server = server_module.HTTPServer(('127.0.0.1', 0), server_module.Handler)
        server.allowed_hosts = {'127.0.0.1'}
        server.results = {}
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base = 'http://127.0.0.1:%d' % server.server_port
        data = {'id': '11111111-1111-4111-8111-111111111111', 'message': 'hi Taylor'}

        def send(origin=base):
            request = Request(base + '/api/print', data=json.dumps(data).encode(), headers={
                'Content-Type': 'application/json', 'X-Printie': '1', 'Origin': origin})
            try:
                with urlopen(request) as response:
                    return response.status
            except HTTPError as error:
                return error.code
        try:
            with patch.object(server_module.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, '', '')) as run:
                self.assertEqual(send('https://unrelated.example'), 403)
                self.assertEqual(send(), 200)
                self.assertEqual(send(), 200)
                self.assertEqual(run.call_count, 1)
                data['message'] = 'changed'
                self.assertEqual(send(), 409)
        finally:
            server.shutdown()
            server.server_close()
            thread.join()
