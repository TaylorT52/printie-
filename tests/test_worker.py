import importlib.util
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('worker', Path(__file__).parents[1] / 'pi' / 'worker.py')
worker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(worker)


class FakePrinter:
    def __init__(self, failure=None):
        self.failure = failure
        self.writes = []
        self.closed = False

    def open(self):
        if self.failure == 'open':
            raise OSError('disconnected')

    def write(self, data):
        self.writes.append(data)
        if self.failure == 'write':
            raise OSError('interrupted after possible partial transfer')

    def close(self):
        self.closed = True


class WorkerTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.path = Path(self.directory.name) / 'jobs.sqlite3'
        self.journal = worker.Journal(self.path)
        self.job = {'id': 'one', 'message': 'hi Taylor'}

    def tearDown(self):
        self.journal.db.close()
        self.directory.cleanup()

    def test_payload_and_rejects_injected_commands(self):
        self.assertEqual(worker.payload('hi Taylor'), b'\x1b@hi Taylor\n\n\n')
        for text in ['', ' \n', '\x1b@', '\x00', 'hello 👋', 'x' * 2001]:
            with self.assertRaises(ValueError):
                worker.payload(text)

    def test_duplicate_job_cannot_print_twice(self):
        printer = FakePrinter()
        worker.process_job(self.job, self.journal, printer)
        worker.process_job(self.job, self.journal, printer)
        self.assertEqual(len(printer.writes), 1)
        self.assertEqual(self.journal.status('one'), 'sent')
        self.assertTrue(printer.closed)

    def test_disconnected_printer_fails_before_transfer(self):
        printer = FakePrinter('open')
        worker.process_job(self.job, self.journal, printer)
        self.assertEqual(self.journal.status('one'), 'failed')
        self.assertEqual(printer.writes, [])

    def test_partial_transfer_is_uncertain_and_never_repeated(self):
        printer = FakePrinter('write')
        worker.process_job(self.job, self.journal, printer)
        worker.process_job(self.job, self.journal, printer)
        self.assertEqual(self.journal.status('one'), 'uncertain')
        self.assertEqual(len(printer.writes), 1)

    def test_restart_marks_inflight_job_uncertain(self):
        self.journal.begin('one')
        self.journal.db.close()
        self.journal = worker.Journal(self.path)
        printer = FakePrinter()
        worker.process_job(self.job, self.journal, printer)
        self.assertEqual(self.journal.status('one'), 'uncertain')
        self.assertEqual(printer.writes, [])

    def test_lost_acknowledgement_retries_only_result(self):
        printer = FakePrinter()
        worker.process_job(self.job, self.journal, printer)
        class API:
            calls = 0
            def rpc(self, name, data):
                self.calls += 1
                if self.calls == 1:
                    raise OSError('lost response')
        api = API()
        with self.assertRaises(OSError):
            self.journal.flush(api)
        self.journal.flush(api)
        self.journal.flush(api)
        self.assertEqual(api.calls, 2)
        self.assertEqual(len(printer.writes), 1)

    def test_requires_https_and_secret_key(self):
        good = {'SUPABASE_URL': 'https://x.supabase.co/', 'SUPABASE_SECRET_KEY': 'sb_secret_abc'}
        self.assertEqual(worker.API(good).url, 'https://x.supabase.co')
        for bad in [dict(good, SUPABASE_SECRET_KEY='sb_publishable_abc'), dict(good, SUPABASE_URL='http://x.supabase.co')]:
            with self.assertRaises(ValueError):
                worker.API(bad)

    def test_printer_writes_to_device_file(self):
        target = Path(self.directory.name) / 'not-a-device'
        target.write_bytes(b'')
        printer = worker.Printer({'PRINTER_DEVICE': str(target)})
        with self.assertRaises(RuntimeError):
            printer.open()  # Refuses a regular file; real path is /dev/usb/lp0.


if __name__ == '__main__':
    unittest.main()
