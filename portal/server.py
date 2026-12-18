#!/usr/bin/env python3
import json
import os
import platform
import re
import socket
import subprocess
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

BASE = Path(__file__).resolve().parent
HOST = "127.0.0.1"
PORT = 1111
VERSION = "3.0"
WIFI_INTERFACE = "wlan0"
CONFIG_PATH = Path(os.environ.get("P20PRO_CONFIG", "/etc/p20pro/config.ini"))


def read_text(path, default=""):
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return default


def read_int(path):
    value = read_text(path)
    if not value:
        return None
    try:
        return int(value)
    except ValueError:
        return None


def run_command(args, timeout=3):
    env = os.environ.copy()
    env["LC_ALL"] = "C.UTF-8"
    try:
        result = subprocess.run(
            args,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            env=env,
            check=False,
        )
        return result.returncode, result.stdout.strip(), result.stderr.strip()
    except FileNotFoundError:
        return 127, "", f"{args[0]} 未安装"
    except subprocess.TimeoutExpired:
        return 124, "", "操作超时"
    except OSError as exc:
        return 126, "", str(exc)


def parse_ini(text):
    values = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line[0] in "#;[" or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip().lower()
        if not key:
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        values[key] = value
    return values


def load_wifi_config(path=None):
    config_path = Path(path) if path is not None else CONFIG_PATH
    try:
        text = config_path.read_text(encoding="utf-8", errors="replace")
        present = True
    except OSError:
        text = ""
        present = False
    values = parse_ini(text)
    ssid = values.get("wifissid", "").strip()
    password = values.get("wifipassword", "")
    return {
        "path": str(config_path),
        "present": present,
        "ssid": ssid,
        "credentials_configured": bool(ssid and password),
    }


def compact_uptime():
    raw = read_text("/proc/uptime", "0").split()
    seconds = int(float(raw[0])) if raw else 0
    days, rem = divmod(seconds, 86400)
    hours, rem = divmod(rem, 3600)
    minutes, secs = divmod(rem, 60)
    if days:
        return f"{days}天 {hours:02d}:{minutes:02d}:{secs:02d}"
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"


def get_battery():
    base = Path("/sys/class/power_supply/Battery")
    voltage = read_int(base / "voltage_now")
    current = read_int(base / "current_now")
    temp = read_int(base / "temp")
    capacity = read_int(base / "capacity")
    return {
        "present": base.exists(),
        "status": read_text(base / "status", "未知"),
        "capacity": capacity,
        "voltage_v": round(voltage / 1_000_000, 2) if voltage is not None else None,
        "current_ma": round(current / 1000, 1) if current is not None else None,
        "temp_c": round(temp / 10, 1) if temp is not None else None,
    }


def get_memory():
    values = {}
    for line in read_text("/proc/meminfo").splitlines():
        if ":" not in line:
            continue
        key, rest = line.split(":", 1)
        parts = rest.split()
        if parts:
            try:
                values[key] = int(parts[0])
            except ValueError:
                pass
    total_kb = values.get("MemTotal", 0)
    available_kb = values.get("MemAvailable", values.get("MemFree", 0))
    used_kb = max(total_kb - available_kb, 0)
    percent = round(used_kb * 100 / total_kb) if total_kb else 0
    return {
        "total_mb": round(total_kb / 1024),
        "available_mb": round(available_kb / 1024),
        "used_percent": percent,
    }


def get_load():
    parts = read_text("/proc/loadavg", "0 0 0").split()
    loads = []
    for item in parts[:3]:
        try:
            loads.append(float(item))
        except ValueError:
            loads.append(0.0)
    return loads


def get_storage():
    try:
        st = os.statvfs("/")
        total = st.f_frsize * st.f_blocks
        free = st.f_frsize * st.f_bavail
        used = total - free
        return {
            "total_gb": round(total / (1024 ** 3), 1),
            "used_gb": round(used / (1024 ** 3), 1),
            "used_percent": round(used * 100 / total) if total else 0,
        }
    except OSError:
        return {"total_gb": 0, "used_gb": 0, "used_percent": 0}


def get_ipv4(interface=WIFI_INTERFACE):
    returncode, out, _ = run_command(
        ["ip", "-4", "-o", "addr", "show", interface],
        timeout=2,
    )
    if returncode == 0:
        match = re.search(r"inet\s+(\S+)", out)
        if match:
            return match.group(1)
    return ""


def get_network(interface=WIFI_INTERFACE, config_path=None):
    config = load_wifi_config(config_path)
    interface_path = Path(f"/sys/class/net/{interface}")
    exists = interface_path.exists()
    state = read_text(interface_path / "operstate", "unknown")
    ipv4 = get_ipv4(interface) if exists else ""
    connected = bool(exists and state == "up" and ipv4)
    connected_ssid = ""
    signal = None

    if exists and state == "up":
        returncode, out, _ = run_command(
            ["iw", "dev", interface, "link"],
            timeout=2,
        )
        if returncode == 0:
            ssid_match = re.search(r"^\s*SSID:\s*(.+)$", out, re.MULTILINE)
            signal_match = re.search(r"^\s*signal:\s*(-?\d+)\s*dBm$", out, re.MULTILINE)
            if ssid_match:
                connected_ssid = ssid_match.group(1).strip()
            if signal_match:
                dbm = int(signal_match.group(1))
                signal = max(0, min(100, round((dbm + 90) * 100 / 60)))

    display_ssid = connected_ssid or config["ssid"]
    return {
        "interface": interface,
        "exists": exists,
        "state": state,
        "connected": connected,
        "ssid": display_ssid,
        "configured_ssid": config["ssid"],
        "connected_ssid": connected_ssid,
        "ipv4": ipv4,
        "signal": signal,
        "config_present": config["present"],
        "config_loaded": bool(config["present"] and config["ssid"]),
        "credentials_configured": config["credentials_configured"],
    }



def collect_status():
    return {
        "ok": True,
        "time": time.strftime("%Y-%m-%d %H:%M:%S"),
        "version": VERSION,
        "hostname": socket.gethostname(),
        "uptime": compact_uptime(),
        "battery": get_battery(),
        "network": get_network(),
        "memory": get_memory(),
        "load": get_load(),
        "storage": get_storage(),
    }


class Handler(BaseHTTPRequestHandler):
    server_version = "YizhiPortal/3.0"

    def send_bytes(self, body, content_type, status=200, cache=False, api=False):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "public, max-age=60" if cache else "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        if not api:
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; style-src 'self' 'unsafe-inline'; "
                "script-src 'self' 'unsafe-inline'; connect-src 'self'",
            )
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, payload, status=200):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_bytes(body, "application/json; charset=utf-8", status=status, api=True)

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path in ("/", "/index.html"):
            body = (BASE / "index.html").read_bytes()
            self.send_bytes(body, "text/html; charset=utf-8")
            return
        if path == "/api/status":
            self.send_json(collect_status())
            return
        if path == "/healthz":
            self.send_bytes(b"ok\n", "text/plain; charset=utf-8")
            return
        if path == "/favicon.ico":
            self.send_response(204)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        self.send_json({"ok": False, "error": "接口不存在"}, status=404)

    def do_POST(self):
        self.send_json({"ok": False, "error": "只读状态服务，不支持写操作"}, status=405)

    def log_message(self, fmt, *args):
        print("%s %s" % (self.address_string(), fmt % args), flush=True)


def notify_ready():
    addr = os.environ.get("NOTIFY_SOCKET")
    if not addr:
        return
    if addr.startswith("@"):
        addr = "\0" + addr[1:]
    sock = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
    sock.sendto(b"READY=1", addr)
    sock.close()


def main():
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"yizhi portal listening on http://{HOST}:{PORT}", flush=True)
    notify_ready()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()