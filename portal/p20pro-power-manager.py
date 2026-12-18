#!/usr/bin/env python3
import fcntl
import mmap
import os
import select
import struct
import subprocess
import time
import urllib.request
import zlib
from pathlib import Path

FB_DEVICE = "/dev/fb0"
FBIOGET_VSCREENINFO = 0x4600
FBIOGET_FSCREENINFO = 0x4602
FBIOPAN_DISPLAY = 0x4606
FBIOBLANK = 0x4611
FB_BLANK_UNBLANK = 0
FB_BLANK_POWERDOWN = 4

SPLASH_PATH = Path("/usr/local/share/p20pro/splash.fb.z")
STATE_PATH = Path("/run/p20pro-power.state")
HEALTH_URL = "http://127.0.0.1:1111/healthz"
PORTAL_UNIT = "yizhi-portal.service"
KIOSK_UNIT = "yizhi-kiosk.service"
POWER_EVENT = Path("/dev/input/event2")
TOUCH_DEVICES = (Path("/dev/input/event5"), Path("/dev/input/mouse0"))
EVENT_SIZE = 24
KEY_EVENT = 1
KEY_POWER = 116
SCREEN_TIMEOUT = float(os.environ.get("P20PRO_SCREEN_TIMEOUT", "60"))
POWER_DEBOUNCE = 0.45
ENV = os.environ.copy()
ENV["LC_ALL"] = "C.UTF-8"
ENV["DISPLAY"] = ":0"


def log(message):
    print("p20pro-power: " + message, flush=True)


class Framebuffer:
    def __init__(self):
        self.fd = os.open(FB_DEVICE, os.O_RDWR)
        fix = bytearray(128)
        fcntl.ioctl(self.fd, FBIOGET_FSCREENINFO, fix, True)
        self.smem_len = struct.unpack_from("<I", fix, 24)[0]
        self.line_length = struct.unpack_from("<I", fix, 48)[0]
        self.var = bytearray(160)
        fcntl.ioctl(self.fd, FBIOGET_VSCREENINFO, self.var, True)
        self.xres, self.yres = struct.unpack_from("<II", self.var, 0)
        self.frame_bytes = self.line_length * self.yres
        self.black = bytes(self.frame_bytes)
        self.mm = mmap.mmap(
            self.fd,
            self.smem_len,
            mmap.MAP_SHARED,
            mmap.PROT_READ | mmap.PROT_WRITE,
        )

    def draw_black(self):
        self.mm[0:self.frame_bytes] = self.black

    def draw_splash(self):
        try:
            raw = zlib.decompress(SPLASH_PATH.read_bytes())
            if len(raw) < self.frame_bytes:
                raise ValueError("splash frame too small")
            self.mm[0:self.frame_bytes] = raw[:self.frame_bytes]
            return True
        except Exception as exc:
            log("splash load failed: " + str(exc))
            self.draw_black()
            return False

    def pan(self):
        var = bytearray(self.var)
        struct.pack_into("<I", var, 16, 0)
        struct.pack_into("<I", var, 20, 0)
        fcntl.ioctl(self.fd, FBIOPAN_DISPLAY, var, True)

    def set_blank(self, mode):
        fcntl.ioctl(self.fd, FBIOBLANK, mode)

    def unblank(self):
        try:
            self.pan()
        except OSError as exc:
            log("pan failed: " + str(exc))
        try:
            self.set_blank(FB_BLANK_UNBLANK)
        except OSError as exc:
            log("unblank failed: " + str(exc))

    def powerdown(self):
        try:
            self.pan()
        except OSError:
            pass
        try:
            self.set_blank(FB_BLANK_POWERDOWN)
        except OSError as exc:
            log("powerdown failed: " + str(exc))


def run_command(args, timeout=15):
    try:
        return subprocess.run(
            args,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            env=ENV,
            check=False,
        )
    except subprocess.TimeoutExpired:
        log("command timed out: " + " ".join(args[:3]))
    except OSError as exc:
        log("command error: " + str(exc))
    return None


def systemctl(action, unit, timeout=15):
    result = run_command(["systemctl", action, unit], timeout=timeout)
    if result is None or result.returncode != 0:
        detail = ""
        if result is not None:
            detail = " ".join((result.stderr or result.stdout).split())[:180]
        log(f"systemctl {action} {unit} failed" + (": " + detail if detail else ""))
        return False
    return True


def service_active(unit):
    result = run_command(["systemctl", "is-active", "--quiet", unit], timeout=5)
    return bool(result and result.returncode == 0)


def wait_for_xorg(timeout=15.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if Path("/tmp/.X11-unix/X0").exists():
            result = run_command(["xset", "q"], timeout=2)
            if result and result.returncode == 0:
                run_command(["xset", "s", "off"], timeout=2)
                return True
        time.sleep(0.2)
    log("Xorg display did not become ready")
    return False


def portal_healthy(timeout=10.0):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with opener.open(HEALTH_URL, timeout=1) as response:
                if response.status == 200:
                    return True
        except Exception:
            pass
        time.sleep(0.2)
    return False


def save_state(screen_on):
    try:
        STATE_PATH.write_text("on\n" if screen_on else "off\n", encoding="ascii")
    except OSError:
        pass


def read_initial_state():
    try:
        return STATE_PATH.read_text(encoding="ascii").strip() != "off"
    except OSError:
        return True


def turn_off(fb, reason):
    log("screen off: " + reason)
    systemctl("stop", KIOSK_UNIT, timeout=15)
    systemctl("stop", PORTAL_UNIT, timeout=15)
    fb.draw_black()
    fb.powerdown()
    log("screen off complete; kiosk and portal stopped")


def turn_on(fb):
    log("screen on: showing startup splash")
    wait_for_xorg(15.0)
    fb.draw_splash()
    fb.unblank()
    systemctl("start", PORTAL_UNIT, timeout=15)
    if not portal_healthy(10.0):
        log("portal health check timed out; continuing startup")
    systemctl("start", KIOSK_UNIT, timeout=15)
    deadline = time.monotonic() + 10.0
    while time.monotonic() < deadline and not service_active(KIOSK_UNIT):
        time.sleep(0.2)
    time.sleep(3.0)
    fb.unblank()
    log("status panel started")


def open_input(path, retry_state):
    if path in retry_state:
        return retry_state[path]
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
        retry_state[path] = fd
        return fd
    except OSError as exc:
        now = time.monotonic()
        last_log = retry_state.get(("log", path), 0.0)
        if now - last_log > 10.0:
            log(f"input not available: {path}: {exc}")
            retry_state[("log", path)] = now
        return None


def read_events(fd):
    try:
        data = os.read(fd, EVENT_SIZE * 64)
    except (BlockingIOError, OSError):
        return []
    events = []
    for offset in range(0, len(data) - EVENT_SIZE + 1, EVENT_SIZE):
        _, _, event_type, code, value = struct.unpack_from("<qqHHi", data, offset)
        events.append((event_type, code, value))
    return events


def drain(fds):
    for fd in fds:
        if fd is None:
            continue
        while True:
            try:
                if not os.read(fd, 4096):
                    break
            except (BlockingIOError, OSError):
                break


def main():
    fb = Framebuffer()
    screen_on = read_initial_state()
    if screen_on:
        turn_on(fb)
    else:
        systemctl("stop", KIOSK_UNIT, timeout=15)
        systemctl("stop", PORTAL_UNIT, timeout=15)
        fb.draw_black()
        fb.powerdown()
    save_state(screen_on)
    last_activity = time.monotonic()
    last_key = 0.0
    handles = {}
    last_open_try = 0.0

    while True:
        now = time.monotonic()
        if now - last_open_try >= 2.0:
            last_open_try = now
            open_input(POWER_EVENT, handles)
            for path in TOUCH_DEVICES:
                open_input(path, handles)
        power_fd = handles.get(POWER_EVENT)
        touch_fds = [handles.get(path) for path in TOUCH_DEVICES if handles.get(path) is not None]
        fds = ([power_fd] if power_fd is not None else []) + touch_fds

        if screen_on:
            remaining = SCREEN_TIMEOUT - (time.monotonic() - last_activity)
            if remaining <= 0:
                turn_off(fb, "timeout")
                screen_on = False
                save_state(False)
                drain(fds)
                continue
            wait_time = min(1.0, remaining)
        else:
            wait_time = 1.0

        if not fds:
            time.sleep(wait_time)
            continue

        try:
            ready, _, _ = select.select(fds, [], [], wait_time)
        except InterruptedError:
            continue

        now = time.monotonic()
        for fd in ready:
            events = read_events(fd)
            if fd == power_fd:
                for event_type, code, value in events:
                    if event_type == KEY_EVENT and code == KEY_POWER and value == 1:
                        if now - last_key < POWER_DEBOUNCE:
                            continue
                        last_key = now
                        if screen_on:
                            turn_off(fb, "power key")
                            screen_on = False
                            save_state(False)
                        else:
                            turn_on(fb)
                            screen_on = True
                            save_state(True)
                            last_activity = time.monotonic()
                        drain(fds)
                        break
            elif screen_on and events:
                last_activity = now


if __name__ == "__main__":
    main()