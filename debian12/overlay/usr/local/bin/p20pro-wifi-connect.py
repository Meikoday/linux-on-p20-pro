#!/usr/bin/env python3
"""P20 Pro WiFi auto-connect service (V10).

Every service start (normally every boot) reads /etc/p20pro/config.ini and
applies it, even if NetworkManager already auto-connected to a stale profile.
While running, the file is re-read every poll interval; a changed SSID or
password is applied immediately. Secrets are never written to logs.
"""
import hashlib
import os
import re
import subprocess
import time
from pathlib import Path

CONFIG_PATH = Path(os.environ.get("P20PRO_CONFIG", "/etc/p20pro/config.ini"))
INTERFACE = "wlan0"
POLL_SECONDS = 10
RETRY_SECONDS = 15
NTP_SYNC_FLAG = Path("/run/p20pro-ntp-sync.done")


def log(message):
    print("p20pro-wifi: " + message, flush=True)


def parse_config(path):
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    values = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line[0] in "#;[" or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip().lower()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        values[key] = value
    ssid = values.get("wifissid", "").strip()
    password = values.get("wifipassword", "")
    if not ssid:
        return None
    fingerprint = hashlib.sha256((ssid + "\0" + password).encode("utf-8")).hexdigest()
    return ssid, password, fingerprint


def run(args, timeout=30):
    env = os.environ.copy()
    env["LC_ALL"] = "C.UTF-8"
    try:
        return subprocess.run(
            args,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            env=env,
            check=False,
        )
    except FileNotFoundError:
        log("required command not found: " + args[0])
    except subprocess.TimeoutExpired:
        log("command timed out: " + args[0])
    except OSError as exc:
        log("command error: " + str(exc))
    return None


def sanitize(text, password):
    value = text or ""
    if password:
        value = value.replace(password, "***")
    return " ".join(value.split())[:220]


def has_ipv4():
    result = run(["ip", "-4", "-o", "addr", "show", INTERFACE], timeout=3)
    return bool(result and result.returncode == 0 and re.search(r"\binet\s+\d", result.stdout))


def trigger_ntp_sync():
    if NTP_SYNC_FLAG.exists():
        return
    run(["timedatectl", "set-ntp", "true"], timeout=8)
    result = run(["systemctl", "restart", "systemd-timesyncd.service"], timeout=12)
    if result is not None and result.returncode == 0:
        try:
            NTP_SYNC_FLAG.touch()
        except OSError:
            pass
        log("triggered NTP time synchronization")


def radio_enabled():
    result = run(["nmcli", "radio", "wifi"], timeout=5)
    if result and result.returncode == 0:
        return result.stdout.strip().lower() == "enabled"
    return False


def ensure_radio():
    if radio_enabled():
        return True
    result = run(["nmcli", "radio", "wifi", "on"], timeout=8)
    if result is None or result.returncode != 0:
        log("failed to enable WiFi radio")
        return False
    time.sleep(2)
    return True


def active_connection_name():
    result = run(["nmcli", "-g", "GENERAL.CONNECTION", "device", "show", INTERFACE], timeout=5)
    if result is None or result.returncode != 0:
        return None
    name = result.stdout.strip()
    if not name or name == "--":
        return None
    return name


def current_active_ssid():
    name = active_connection_name()
    if not name:
        return None
    result = run(["nmcli", "-g", "802-11-wireless.ssid", "connection", "show", name], timeout=5)
    if result is not None and result.returncode == 0:
        value = result.stdout.strip()
        if value:
            return value
    return name


def disconnect_active():
    name = active_connection_name()
    if name:
        result = run(["nmcli", "connection", "down", name], timeout=10)
        if result is not None and result.returncode == 0:
            return True
    result = run(["nmcli", "device", "disconnect", INTERFACE], timeout=10)
    return result is not None and result.returncode == 0


def connect(ssid, password):
    if not ensure_radio():
        return False
    args = ["nmcli", "--wait", "30", "device", "wifi", "connect", ssid]
    if password:
        args.extend(["password", password])
    args.extend(["ifname", INTERFACE])
    result = run(args, timeout=40)
    if result is None:
        return False
    if result.returncode != 0:
        detail = sanitize(result.stderr or result.stdout, password)
        log("connection failed" + (": " + detail if detail else ""))
        return False
    return True


def preserve_connection_mac():
    name = active_connection_name()
    if not name:
        return
    mod = run(["nmcli", "connection", "modify", name,
               "802-11-wireless.cloned-mac-address", "preserve",
               "connection.autoconnect", "yes"], timeout=8)
    if mod is not None and mod.returncode == 0:
        log("configured NetworkManager to preserve WiFi MAC")


def main():
    log("starting; loading configuration from " + str(CONFIG_PATH))
    applied_fingerprint = None
    seen_fingerprint = None
    last_attempt = 0.0
    last_attempt_fingerprint = None
    last_state = None

    while True:
        config = parse_config(CONFIG_PATH)
        if config is None:
            if last_state != "missing":
                log("waiting for valid WiFi config at " + str(CONFIG_PATH))
                last_state = "missing"
            time.sleep(POLL_SECONDS)
            continue

        ssid, password, fingerprint = config
        if seen_fingerprint != fingerprint:
            log("loaded WiFi configuration from " + str(CONFIG_PATH))
            seen_fingerprint = fingerprint

        active_ssid = current_active_ssid()
        online = has_ipv4()
        needs_apply = (applied_fingerprint != fingerprint) or (active_ssid != ssid)

        if not needs_apply:
            if online:
                trigger_ntp_sync()
                if last_state != "online":
                    preserve_connection_mac()
                    log("IPv4 acquired on " + INTERFACE)
                    last_state = "online"
            else:
                if last_state != "waiting_ipv4":
                    log("connected to configured SSID; waiting for IPv4")
                    last_state = "waiting_ipv4"
            time.sleep(POLL_SECONDS)
            continue

        now = time.monotonic()
        if last_attempt_fingerprint == fingerprint and now - last_attempt < RETRY_SECONDS:
            time.sleep(2)
            continue

        if applied_fingerprint != fingerprint:
            log("applying WiFi configuration")
        else:
            log("switching back to configured WiFi")

        if active_ssid is not None:
            disconnect_active()
            time.sleep(1)

        last_attempt = time.monotonic()
        last_attempt_fingerprint = fingerprint
        last_state = "connecting"
        if connect(ssid, password):
            applied_fingerprint = fingerprint
            preserve_connection_mac()
            if has_ipv4():
                trigger_ntp_sync()
                log("connection activated; IPv4 acquired")
                last_state = "online"
            else:
                log("connection activated; waiting for IPv4")
                last_state = "waiting_ipv4"
            time.sleep(2)
        else:
            log("connection failed; will retry")
            time.sleep(RETRY_SECONDS)


if __name__ == "__main__":
    main()
