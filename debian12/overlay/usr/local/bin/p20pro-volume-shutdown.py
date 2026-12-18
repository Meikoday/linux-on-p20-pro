#!/usr/bin/env python3
"""P20 Pro volume-up + volume-down 5s hold shutdown helper (V10)."""
from __future__ import annotations

import os
import select
import struct
import subprocess
import sys
import time
from pathlib import Path

EV_KEY = 1
EV_SYN = 0
KEY_VOLUMEDOWN = 114
KEY_VOLUMEUP = 115
EVENT_SIZE = 24

DEFAULT_EVENT = "/dev/input/event1"
HOLD_SECONDS = float(os.environ.get("P20PRO_VOLUME_SHUTDOWN_HOLD", "5"))
DRY_RUN = "--dry-run" in sys.argv[1:]

VIBRATOR_TRIGGER = Path("/sys/class/leds/vibrator/trigger")
VIBRATOR_BRIGHTNESS = Path("/sys/class/leds/vibrator/brightness")


def log(message: str) -> None:
    print("p20pro-volume: " + message, flush=True)


class HoldDetector:
    """Tracks a simultaneous volume-up + volume-down hold."""

    def __init__(self, hold_seconds: float) -> None:
        self.hold_seconds = hold_seconds
        self.down = {KEY_VOLUMEUP: False, KEY_VOLUMEDOWN: False}
        self.deadline: float | None = None
        self.triggered = False

    @property
    def both_down(self) -> bool:
        return all(self.down.values())

    def handle_event(self, event_type: int, code: int, value: int, now: float) -> None:
        if event_type != EV_KEY or code not in self.down:
            return
        if value == 1:
            if self.down[code]:
                return
            self.down[code] = True
            if self.both_down and not self.triggered and self.deadline is None:
                self.deadline = now + self.hold_seconds
                log(f"volume up+down held; shutdown armed for {self.hold_seconds:g}s")
            return
        if value == 0:
            self.down[code] = False
            if not self.triggered and self.deadline is not None:
                self.deadline = None
                log("volume up+down released; shutdown cancelled")
            if self.triggered and not any(self.down.values()):
                self.triggered = False
            return
        # value == 2 is kernel autorepeat; ignore it.

    def poll(self, now: float) -> bool:
        if self.triggered or self.deadline is None:
            return False
        if self.both_down and now >= self.deadline:
            self.triggered = True
            return True
        if not self.both_down:
            self.deadline = None
        return False

    def timeout(self, now: float) -> float:
        if self.deadline is None:
            return 1.0
        return max(0.0, min(1.0, self.deadline - now))


def vibrate_twice() -> None:
    try:
        VIBRATOR_TRIGGER.write_text("none\n", encoding="ascii")
    except OSError as exc:
        log(f"vibrator trigger unavailable: {exc}")
    for attempt in range(2):
        try:
            VIBRATOR_BRIGHTNESS.write_text("100\n", encoding="ascii")
        except OSError as exc:
            log(f"vibrator enable failed: {exc}")
            return
        time.sleep(0.30)
        try:
            VIBRATOR_BRIGHTNESS.write_text("0\n", encoding="ascii")
        except OSError:
            pass
        time.sleep(0.22 if attempt == 0 else 0.05)


def trigger_shutdown() -> None:
    log("volume up+down held for timeout; vibrating twice")
    vibrate_twice()
    if DRY_RUN:
        log("dry-run: skipping shutdown now")
        return
    log("executing: shutdown now")
    try:
        subprocess.Popen(["shutdown", "now"])
    except OSError as exc:
        log(f"shutdown command failed: {exc}")


def read_events(fd: int, pending: bytes) -> tuple[list[tuple[int, int, int]], bytes]:
    try:
        data = os.read(fd, EVENT_SIZE * 64)
    except BlockingIOError:
        return [], pending
    if not data:
        raise EOFError
    pending += data
    events: list[tuple[int, int, int]] = []
    while len(pending) >= EVENT_SIZE:
        _, _, event_type, code, value = struct.unpack_from("<qqHHi", pending, 0)
        events.append((event_type, code, value))
        pending = pending[EVENT_SIZE:]
    return events, pending


def main() -> None:
    event_path = os.environ.get("P20PRO_VOLUME_EVENT", DEFAULT_EVENT)
    detector = HoldDetector(HOLD_SECONDS)
    fd: int | None = None
    pending = b""
    last_open_log = 0.0

    while True:
        if fd is None:
            try:
                fd = os.open(event_path, os.O_RDONLY | os.O_NONBLOCK)
                pending = b""
                log(f"listening on {event_path} for volume up+down hold {HOLD_SECONDS:g}s")
            except OSError as exc:
                now = time.monotonic()
                if now - last_open_log >= 10.0:
                    log(f"waiting for {event_path}: {exc}")
                    last_open_log = now
                time.sleep(1.0)
                continue

        now = time.monotonic()
        try:
            ready, _, _ = select.select([fd], [], [], detector.timeout(now))
        except (InterruptedError, OSError):
            ready = []

        if ready:
            try:
                events, pending = read_events(fd, pending)
            except EOFError:
                try:
                    os.close(fd)
                except OSError:
                    pass
                fd = None
                pending = b""
                detector = HoldDetector(HOLD_SECONDS)
                time.sleep(0.5)
                continue
            event_time = time.monotonic()
            for event_type, code, value in events:
                detector.handle_event(event_type, code, value, event_time)

        if detector.poll(time.monotonic()):
            trigger_shutdown()


if __name__ == "__main__":
    main()
