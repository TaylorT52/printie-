#!/usr/bin/env python3
"""Pixel-art mail carrier on the Adafruit Mini PiTFT 1.3" (240x240); says "You've got mail!"
when the print worker receives a note. Either button clears the mail screen.

Reads the worker's journal read-only and never touches the printer or the cloud.
"""
import argparse
import logging
import os
import random
import sqlite3
import time

import board
import digitalio
from adafruit_rgb_display import st7789

import sprite

LOG = logging.getLogger("printie-display")
SIZE = sprite.SIZE


class Screen:
    def __init__(self):
        self.disp = st7789.ST7789(
            board.SPI(), cs=digitalio.DigitalInOut(board.CE0), dc=digitalio.DigitalInOut(board.D25),
            rst=None, baudrate=64000000, width=SIZE, height=SIZE, x_offset=0, y_offset=80, rotation=180)
        self.backlight = digitalio.DigitalInOut(board.D22)
        self.backlight.switch_to_output(value=True)
        self.buttons = []
        for pin in (board.D23, board.D24):
            button = digitalio.DigitalInOut(pin)
            button.switch_to_input(pull=digitalio.Pull.UP)
            self.buttons.append(button)

    def pressed(self):
        return any(not button.value for button in self.buttons)

    def show(self, image):
        self.disp.image(image.rotate(180))  # the screen is mounted the other way up


class Inbox:
    """Watches the worker's job journal for new rows."""
    def __init__(self, path):
        self.uri = "file:%s?mode=ro" % path
        self.last_error = None
        self.seen = self.latest()

    def latest(self):
        try:
            db = sqlite3.connect(self.uri, uri=True, timeout=2)
            try:
                value = db.execute("SELECT COALESCE(MAX(rowid), 0) FROM jobs").fetchone()[0]
            finally:
                db.close()
        except sqlite3.Error as error:
            if str(error) != self.last_error:
                LOG.warning("Could not read journal: %s", error)
                self.last_error = str(error)
            return None
        if self.last_error is not None:
            LOG.info("Journal readable again")
            self.last_error = None
        return value

    def new_mail(self):
        latest = self.latest()
        if latest is None:
            return False
        if self.seen is None or latest < self.seen:
            self.seen = latest  # journal created or replaced; take it as the new baseline
            return False
        if latest > self.seen:
            self.seen = latest
            return True
        return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo", action="store_true", help="show the mail screen once at start, for testing")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    state = os.environ.get("STATE_DIRECTORY", "/var/lib/printie")
    inbox = Inbox(os.path.join(state, "jobs.sqlite3"))
    screen = Screen()

    has_mail = args.demo
    frame = 0
    next_blink = time.monotonic() + random.uniform(3, 6)
    next_check = 0.0
    shown = None
    while True:
        now = time.monotonic()
        if now >= next_check:
            next_check = now + 1
            if inbox.new_mail():
                LOG.info("New note: showing mail screen")
                has_mail = True
        if has_mail and screen.pressed():
            LOG.info("Mail cleared by button")
            has_mail = False
            while screen.pressed():
                time.sleep(0.05)

        if has_mail:
            screen.show(sprite.mail(frame))
            frame += 1
            shown = "mail"
            time.sleep(0.4)
            continue

        if now >= next_blink:
            screen.show(sprite.idle(blink=True))
            time.sleep(0.15)
            next_blink = time.monotonic() + random.uniform(3, 6)
            shown = None
        if shown != "idle":
            screen.show(sprite.idle())
            shown = "idle"
        time.sleep(0.05)


if __name__ == "__main__":
    main()
