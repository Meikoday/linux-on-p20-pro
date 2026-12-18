#!/usr/bin/env python3
"""Android boot v0/v1 packer/inspector for Huawei P20 Pro (charlotte).

This reproduces the validated headers of stock/Lineage charlotte images:
  kernel layout : boot v1; kernel 0x00080000, ramdisk 0x07c00000,
                  tags 0x07a00000, page size 2048 (EMUI 9.1 / Lineage 16)
  emui12 layout : kernel 0x00080000, ramdisk 0x37600000, tags 0x37e00000
                  (addresses observed in the stock EMUI 12 kernel header)
  ramdisk layout: base 0x10000000, kernel 0x10008000, ramdisk 0x11000000,
                  tags 0x10000100, page size 2048
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
from pathlib import Path

MAGIC = b"ANDROID!"
HEADER_FMT = "<8s10I16s512s32s1024s"
HEADER_SIZE = struct.calcsize(HEADER_FMT)
assert HEADER_SIZE == 1632

LAYOUTS = {
    "kernel": {
        "base": 0x00078000,
        "kernel_addr": 0x00080000,
        "ramdisk_addr": 0x07C00000,
        "second_addr": 0x00F00000,
        "tags_addr": 0x07A00000,
        "page_size": 2048,
        "header_version": 1,
        "os_version": 0x12000141,
    },
    "kernel_v0": {
        "base": 0x00078000,
        "kernel_addr": 0x00080000,
        "ramdisk_addr": 0x07C00000,
        "second_addr": 0x00F78000,
        "tags_addr": 0x07A00000,
        "page_size": 2048,
        "header_version": 0,
        "os_version": 0x1200019B,
    },
    "ramdisk": {
        "base": 0x10000000,
        "kernel_addr": 0x10008000,
        "ramdisk_addr": 0x11000000,
        "second_addr": 0x10F00000,
        "tags_addr": 0x10000100,
        "page_size": 2048,
        "header_version": 0,
        "os_version": 0x12000141,
    },
    "emui12": {
        "base": 0x00008000,
        "kernel_addr": 0x00080000,
        "ramdisk_addr": 0x37600000,
        "second_addr": 0x00F00000,
        "tags_addr": 0x37E00000,
        "page_size": 2048,
        "header_version": 1,
        "os_version": 0x1400014B,
    },
}


def align(value: int, page: int) -> int:
    return (value + page - 1) // page * page


def read_optional(path: str | None) -> bytes:
    return Path(path).read_bytes() if path else b""


def pack(args: argparse.Namespace) -> None:
    layout = dict(LAYOUTS[args.layout])
    page = layout["page_size"]
    kernel = read_optional(args.kernel)
    ramdisk = read_optional(args.ramdisk)
    second = read_optional(args.second)

    if args.layout == "kernel" and not kernel:
        raise SystemExit("kernel layout requires --kernel")
    if args.layout == "ramdisk" and not ramdisk:
        raise SystemExit("ramdisk layout requires --ramdisk")
    if len(kernel) > 0xFFFFFFFF or len(ramdisk) > 0xFFFFFFFF:
        raise SystemExit("component too large")

    cmdline = args.cmdline.encode("ascii")
    extra = args.extra_cmdline.encode("ascii")
    if len(cmdline) > 511 or len(extra) > 1023:
        raise SystemExit("cmdline too long")

    digest = hashlib.sha1()
    for blob in (kernel, ramdisk, second):
        digest.update(blob)
    image_id = digest.digest().ljust(32, b"\0")

    header_version = layout.get("header_version", 0)
    header = struct.pack(
        HEADER_FMT,
        MAGIC,
        len(kernel), layout["kernel_addr"],
        len(ramdisk), layout["ramdisk_addr"],
        len(second), layout["second_addr"],
        layout["tags_addr"], page,
        header_version,
        args.os_version if args.os_version is not None else layout["os_version"],
        b"",
        cmdline,
        image_id,
        extra,
    )
    if header_version >= 1:
        # boot_img_hdr_v1: recovery_dtbo_size, recovery_dtbo_offset, header_size
        header += struct.pack("<IQI", 0, 0, 1648)

    parts = [header.ljust(page, b"\0")]
    for blob in (kernel, ramdisk, second):
        if blob:
            parts.append(blob)
            pad = align(len(blob), page) - len(blob)
            if pad:
                parts.append(b"\0" * pad)

    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    blob = b"".join(parts)
    if args.pad_to is not None:
        if len(blob) > args.pad_to:
            raise SystemExit(f"image {len(blob)} bytes exceeds --pad-to {args.pad_to}")
        blob += b"\0" * (args.pad_to - len(blob))
    out.write_bytes(blob)
    print(f"wrote {out} ({out.stat().st_size} bytes), layout={args.layout}")
    inspect_file(out)


def inspect_file(path: Path) -> dict:
    raw = path.read_bytes()
    base = 0
    if raw[:8] != MAGIC and raw[4096:4104] == MAGIC:
        base = 4096
    if raw[base:base + 8] != MAGIC:
        raise SystemExit(f"{path}: no ANDROID! magic at offset 0 or 4096")
    data = raw[base:]
    if len(data) < HEADER_SIZE:
        raise SystemExit(f"{path}: truncated boot header")
    fields = struct.unpack_from(HEADER_FMT, data, 0)
    (_, ks, ka, rs, ra, ss, sa, tags, page, hver, osver,
     name, cmdline, image_id, extra) = fields
    page_end = align(HEADER_SIZE, page)
    kend = page_end + align(ks, page)
    rend = kend + align(rs, page)
    send = rend + align(ss, page)
    rdtbo_size = rdtbo_off = parsed_header_size = 0
    if hver >= 1 and len(data) >= 1648:
        rdtbo_size, rdtbo_off, parsed_header_size = struct.unpack_from("<IQI", data, 1632)
    full_end = base + page_end + align(ks, page) + align(rs, page) + align(ss, page) + align(rdtbo_size, page)
    info = {
        "path": str(path),
        "file_size": len(raw),
        "android_header_offset": base,
        "kernel_size": ks,
        "kernel_addr": f"0x{ka:08x}",
        "ramdisk_size": rs,
        "ramdisk_addr": f"0x{ra:08x}",
        "second_size": ss,
        "second_addr": f"0x{sa:08x}",
        "tags_addr": f"0x{tags:08x}",
        "page_size": page,
        "header_version": hver,
        "os_version": f"0x{osver:08x}",
        "name": name.split(b"\0", 1)[0].decode("ascii", "replace"),
        "cmdline": cmdline.split(b"\0", 1)[0].decode("ascii", "replace"),
        "extra_cmdline": extra.split(b"\0", 1)[0].decode("ascii", "replace"),
        "id_sha1": image_id.rstrip(b"\0").hex(),
        "recovery_dtbo_size": rdtbo_size,
        "recovery_dtbo_offset": rdtbo_off,
        "v1_header_size": parsed_header_size,
        "computed_end": full_end,
        "trailing_bytes": len(raw) - full_end,
    }
    if base == 0 and ks:
        info["kernel_head_hex"] = data[page_end:page_end + 16].hex()
    if rs:
        info["ramdisk_head_hex"] = data[kend:kend + 16].hex()
    elif base == 0 and ks == 0:
        info["ramdisk_head_hex"] = data[page_end:page_end + 16].hex()
    print(json.dumps(info, indent=2, ensure_ascii=False))
    return info


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="command", required=True)

    ip = sub.add_parser("inspect", help="inspect an Android boot image")
    ip.add_argument("image")

    pp = sub.add_parser("pack", help="pack an Android boot v0 image")
    pp.add_argument("--layout", choices=sorted(LAYOUTS), required=True)
    pp.add_argument("--kernel")
    pp.add_argument("--ramdisk")
    pp.add_argument("--second")
    pp.add_argument("--cmdline", default="")
    pp.add_argument("--extra-cmdline", default="")
    pp.add_argument("--os-version", type=lambda s: int(s, 0), default=None)
    pp.add_argument("--pad-to", type=lambda s: int(s, 0), default=None, help="pad output with zeros to exact byte size")
    pp.add_argument("-o", "--output", required=True)

    args = ap.parse_args()
    if args.command == "inspect":
        inspect_file(Path(args.image))
    else:
        pack(args)


if __name__ == "__main__":
    main()
