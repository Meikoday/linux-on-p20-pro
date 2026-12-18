#!/usr/bin/env python3
"""Persist and preserve the P20 Pro wlan0 MAC address across reboots."""
import os
import re
import subprocess
import sys
import time
from pathlib import Path

INTERFACE = "wlan0"
ADDRESS_FILE = Path("/sys/class/net") / INTERFACE / "address"
STATE_FILE = Path("/etc/p20pro/wifi-mac")
MAC_RE = re.compile(r"^[0-9a-f]{2}(?::[0-9a-f]{2}){5}$")


def log(message):
    print("p20pro-wifi-mac: " + message, flush=True)


def read_mac():
    try:
        mac = ADDRESS_FILE.read_text(encoding="ascii").strip().lower()
    except OSError:
        return None
    return mac if MAC_RE.match(mac) else None


def valid_unicast(mac):
    if not mac or not MAC_RE.match(mac) or mac == "00:00:00:00:00:00":
        return False
    return (int(mac[:2], 16) & 1) == 0


def run(args, timeout=10):
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=timeout, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        log("command failed: " + str(exc))
        return None


def interface_is_up():
    result = run(["ip", "-o", "link", "show", "dev", INTERFACE], timeout=3)
    if result is None or result.returncode != 0:
        return False
    return "state UP" in result.stdout or "state UNKNOWN" in result.stdout


def main():
    current = None
    for _ in range(30):
        current = read_mac()
        if current:
            break
        time.sleep(1)
    if not current:
        log("wlan0 not found; skipping")
        return 0
    if not valid_unicast(current):
        log("invalid current MAC " + current + "; skipping")
        return 0

    saved = None
    if STATE_FILE.exists():
        try:
            saved = STATE_FILE.read_text(encoding="ascii").strip().lower()
        except OSError:
            saved = None

    if saved and MAC_RE.match(saved) and valid_unicast(saved):
        if current == saved:
            log("MAC unchanged: " + current)
            return 0
        was_up = interface_is_up()
        if was_up:
            run(["ip", "link", "set", "dev", INTERFACE, "down"])
        result = run(["ip", "link", "set", "dev", INTERFACE, "address", saved])
        if was_up:
            run(["ip", "link", "set", "dev", INTERFACE, "up"])
        if result is not None and result.returncode == 0:
            log("restored persisted MAC " + saved)
        else:
            log("failed to restore persisted MAC")
        return 0

    try:
        STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
        STATE_FILE.write_text(current + "\n", encoding="ascii")
        os.chmod(STATE_FILE, 0o600)
        log("persisted MAC " + current)
    except OSError as exc:
        log("failed to persist MAC: " + str(exc))
    return 0


if __name__ == "__main__":
    sys.exit(main())
