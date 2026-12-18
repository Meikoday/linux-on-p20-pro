#!/usr/bin/env python3
import fcntl
import os
import struct
import time

FBIOGET_VSCREENINFO = 0x4600
FBIOPAN_DISPLAY = 0x4606
FBIOBLANK = 0x4611
FB_BLANK_UNBLANK = 0

for attempt in range(3):
    try:
        fd = os.open("/dev/fb0", os.O_RDWR)
        try:
            var = bytearray(160)
            fcntl.ioctl(fd, FBIOGET_VSCREENINFO, var, True)
            struct.pack_into("<I", var, 16, 0)
            struct.pack_into("<I", var, 20, 0)
            fcntl.ioctl(fd, FBIOPAN_DISPLAY, var, True)
            fcntl.ioctl(fd, FBIOBLANK, FB_BLANK_UNBLANK)
            print(f"display-on: pan/unblank ok (attempt {attempt + 1})", flush=True)
        finally:
            os.close(fd)
    except OSError as exc:
        print(f"display-on: attempt {attempt + 1} failed: {exc}", flush=True)
    time.sleep(1)