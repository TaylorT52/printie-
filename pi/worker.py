#!/usr/bin/env python3
"""Small remote print worker for the Pi; standard library only."""
import argparse
import fcntl
import json
import logging
import os
import signal
import stat
from pathlib import Path
import sqlite3
import time
import urllib.error
import urllib.request

LOG = logging.getLogger("printie")


def payload(message):
    if not isinstance(message, str) or not message.strip() or len(message) > 2000:
        raise ValueError("Message must contain 1–2,000 characters")
    if any(ch != "\n" and not 32 <= ord(ch) <= 126 for ch in message):
        raise ValueError("Only printable ASCII and line breaks are supported")
    return b"\x1b@" + message.encode("ascii") + b"\n\n\n"


class API:
    """Uses the Supabase secret key, which stays in /etc/printie/worker.env."""
    def __init__(self, env):
        self.url = env["SUPABASE_URL"].rstrip("/")
        if not self.url.startswith("https://"):
            raise ValueError("SUPABASE_URL must use HTTPS")
        self.key = env["SUPABASE_SECRET_KEY"]
        if not self.key.startswith("sb_secret_"):
            raise ValueError("SUPABASE_SECRET_KEY must be a secret key (sb_secret_...)")

    def rpc(self, name, data):
        headers = {"apikey": self.key, "Content-Type": "application/json"}
        request = urllib.request.Request(self.url + "/rest/v1/rpc/" + name, data=json.dumps(data).encode(), headers=headers, method="POST")
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                content = response.read()
                return json.loads(content) if content else None
        except urllib.error.HTTPError as error:
            # Do not put keys or messages in service logs.
            raise RuntimeError("Cloud request failed (HTTP %s). Check SUPABASE_URL and SUPABASE_SECRET_KEY." % error.code) from None


def _timed_out(signum, frame):
    raise TimeoutError("USB transfer did not finish within 10 seconds")


class Printer:
    """Writes to Linux's usblp device, the path verified with test-print.py."""
    def __init__(self, env):
        self.device = env.get("PRINTER_DEVICE", "/dev/usb/lp0")
        self.fd = None

    def open(self):
        if not stat.S_ISCHR(os.stat(self.device).st_mode):
            raise RuntimeError("Expected a USB printer character device at " + self.device)
        self.fd = os.open(self.device, os.O_WRONLY)

    def write(self, data):
        # usblp cancels pending transfers on close, so use a blocking write
        # bounded by an alarm. Partial or interrupted transfers are uncertain.
        previous = signal.signal(signal.SIGALRM, _timed_out)
        signal.alarm(10)
        try:
            count = os.write(self.fd, data)
        finally:
            signal.alarm(0)
            signal.signal(signal.SIGALRM, previous)
        if count != len(data):
            raise RuntimeError("Printer accepted only part of the message")

    def close(self):
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None


class Journal:
    """Persist before USB I/O; restart never repeats an uncertain transfer."""
    def __init__(self, path):
        self.db = sqlite3.connect(str(path))
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY, status TEXT NOT NULL, error TEXT, reported INTEGER NOT NULL DEFAULT 0)")
        with self.db:
            self.db.execute("UPDATE jobs SET status='uncertain', error='Worker restarted during a print. Check the paper before resending.' WHERE status='started'")

    def status(self, job_id):
        row = self.db.execute("SELECT status FROM jobs WHERE id=?", (job_id,)).fetchone()
        return row[0] if row else None

    def begin(self, job_id):
        with self.db:
            self.db.execute("INSERT INTO jobs(id,status) VALUES (?, 'started')", (job_id,))

    def finish(self, job_id, status, error=None):
        with self.db:
            self.db.execute("UPDATE jobs SET status=?, error=? WHERE id=?", (status, error, job_id))

    def flush(self, api):
        for job_id, status, error in self.db.execute("SELECT id,status,error FROM jobs WHERE reported=0 AND status<>'started'").fetchall():
            api.rpc("finish_job", {"p_job_id": job_id, "p_status": status, "p_error": error})
            with self.db:
                self.db.execute("UPDATE jobs SET reported=1 WHERE id=?", (job_id,))


def process_job(job, journal, printer):
    job_id = job["id"]
    if journal.status(job_id) is not None:
        return  # Even a repeated cloud response cannot repeat USB output.
    journal.begin(job_id)
    writing = False
    try:
        data = payload(job["message"])
        printer.open()
        writing = True
        printer.write(data)
    except Exception as error:
        status = "uncertain" if writing else "failed"
        detail = "USB transfer interrupted; check the paper before resending." if writing else "Printer unavailable or message invalid. Check the USB connection and printer power."
        journal.finish(job_id, status, detail)
        LOG.warning("Job %s: %s (%s)", job_id, status, type(error).__name__)
    else:
        journal.finish(job_id, "sent")
        LOG.info("Job %s: sent to USB", job_id)
    finally:
        try:
            printer.close()
        except Exception:
            LOG.warning("USB cleanup failed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", metavar="TEXT", help="show ESC/POS hex bytes without contacting cloud or USB")
    parser.add_argument("--test-print", action="store_true", help="send only hi Taylor to the printer, without contacting the cloud")
    args = parser.parse_args()
    if args.dry_run is not None:
        print(payload(args.dry_run).hex(" "))
        return
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if args.test_print:
        printer = Printer(os.environ)
        try:
            printer.open()
            printer.write(payload("hi Taylor"))
            print("Sent a short test to USB. Check the paper before continuing.")
        finally:
            printer.close()
        return
    state = Path(os.environ.get("STATE_DIRECTORY", "/var/lib/printie"))
    state.mkdir(parents=True, exist_ok=True)
    lock = open(state / "worker.lock", "a")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    api = API(os.environ)
    journal = Journal(state / "jobs.sqlite3")
    interval = max(3, int(os.environ.get("POLL_SECONDS", "5")))
    delay = interval
    while True:
        try:
            # A lost acknowledgement is retried, USB output is never retried.
            journal.flush(api)
            jobs = api.rpc("claim_job", {})
            if jobs:
                process_job(jobs[0], journal, Printer(os.environ))
                journal.flush(api)
            delay = interval
        except Exception as error:
            LOG.warning("Worker paused: %s", error)
            delay = min(max(delay * 2, 5), 60)
        time.sleep(delay)


if __name__ == "__main__":
    main()
