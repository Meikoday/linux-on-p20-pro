#!/usr/bin/env python3
"""Build a V10 Debian 12 arm64 userdata image from a prepared base image.

Requirements for --base:
  * A Debian 12 arm64 userdata filesystem (Android sparse or raw ext4 image)
  * NetworkManager installed (nmcli available)
  * Debian's systemd-timesyncd package installed
    (/lib/systemd/systemd-timesyncd present)
  * Python 3 available (/usr/bin/python3)
  * Optional portal files from this repository installed in the base rootfs

The script writes the supplied config.ini to /etc/p20pro/config.ini
(0600 root:root), applies debian12/overlay, enables the V10 services, validates
the image, and emits a sparse image plus SHA256 checksum.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPARSE_MAGIC = 0xED26FF3A


def run(cmd, *, capture=False):
    p = subprocess.run(
        [str(x) for x in cmd],
        stdout=subprocess.PIPE if capture else None,
        stderr=subprocess.STDOUT if capture else None,
        check=False,
    )
    if p.returncode != 0:
        out = p.stdout.decode(errors="replace") if capture and p.stdout else ""
        raise RuntimeError(f"command failed ({p.returncode}): {' '.join(map(str, cmd))}\n{out}")
    return p


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def is_android_sparse(path: Path) -> bool:
    with open(path, "rb") as f:
        head = f.read(4)
    return len(head) == 4 and int.from_bytes(head, "little") == SPARSE_MAGIC


def dbg(image: Path, request: str) -> bytes:
    p = subprocess.run(
        ["debugfs", "-R", request, str(image)],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    return p.stdout


def exists(image: Path, path: str) -> bool:
    return b"Inode:" in dbg(image, f"stat {path}")


def add_file(cmds: list[str], host: Path, image_path: str) -> None:
    mode = stat.S_IFREG | (host.stat().st_mode & 0o7777)
    cmds.extend([
        f"rm {image_path}",
        f"write {host} {image_path}",
        f"set_inode_field {image_path} mode {mode:07o}",
        f"set_inode_field {image_path} uid 0",
        f"set_inode_field {image_path} gid 0",
    ])


def add_symlink(cmds: list[str], link_path: str, target: str) -> None:
    cmds.extend([f"rm {link_path}", f"symlink {link_path} {target}"])


def ensure_tools() -> None:
    missing = [t for t in ("debugfs", "e2fsck", "img2simg", "simg2img") if not shutil.which(t)]
    if missing:
        raise SystemExit("missing required host tools: " + ", ".join(missing))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", required=True, help="prepared Debian 12 arm64 userdata image (sparse or raw ext4)")
    ap.add_argument("--config", required=True, help="WiFi config.ini to bake at /etc/p20pro/config.ini")
    ap.add_argument("--overlay", default=str(ROOT / "debian12/overlay"),
                    help="V10 userland overlay directory (default: debian12/overlay)")
    ap.add_argument("--output", default=str(ROOT / "images/debian12-chrome-v10.sparse.img"),
                    help="output V10 sparse image")
    ap.add_argument("--keep-temp", action="store_true", help="keep temporary raw images")
    args = ap.parse_args()

    ensure_tools()
    base = Path(args.base).resolve()
    config = Path(args.config).resolve()
    overlay = Path(args.overlay).resolve()
    output = Path(args.output).resolve()
    if not base.is_file():
        raise SystemExit(f"base image not found: {base}")
    if not config.is_file():
        raise SystemExit(f"config file not found: {config}")
    if not overlay.is_dir():
        raise SystemExit(f"overlay directory not found: {overlay}")
    config_bytes = config.read_bytes()
    if len(config_bytes) > 8192:
        raise SystemExit("config.ini is unexpectedly large")
    lower = config_bytes.lower()
    if b"wifissid=" not in lower or b"wifipassword=" not in lower:
        raise SystemExit("config.ini must contain WifiSSID= and WifiPassword= entries")
    output.parent.mkdir(parents=True, exist_ok=True)
    tmp = ROOT / ".tmp-v10-build"
    if tmp.exists():
        shutil.rmtree(tmp)
    tmp.mkdir(parents=True)

    try:
        raw = tmp / "base.raw"
        if is_android_sparse(base):
            print("[1/7] converting sparse base image to raw")
            run(["simg2img", base, raw])
        else:
            print("[1/7] copying raw base image")
            shutil.copyfile(base, raw)

        print("[2/7] checking base Debian/NetworkManager/timesyncd prerequisites")
        if not (exists(raw, "/sbin/init") or exists(raw, "/lib/systemd/systemd")):
            raise RuntimeError("base image does not appear to contain a bootable Linux rootfs")
        for path, hint in (
            ("/usr/bin/nmcli", "install NetworkManager in the base rootfs"),
            ("/lib/systemd/systemd-timesyncd", "install Debian 12 systemd-timesyncd in the base rootfs"),
            ("/usr/bin/python3", "install python3 in the base rootfs"),
        ):
            if not exists(raw, path):
                raise RuntimeError(f"base image missing {path}: {hint}")

        print("[3/7] applying V10 overlay and config.ini")
        cmds: list[str] = []
        needed_dirs = set()
        for host in sorted(overlay.rglob("*")):
            if not host.is_file():
                continue
            rel = host.relative_to(overlay).as_posix()
            if "__pycache__" in rel or host.suffix == ".pyc" or host.name == "config.ini":
                continue
            image_path = "/" + rel
            parent = Path(image_path).parent
            p = parent
            while str(p) not in ("/", ".", ""):
                needed_dirs.add(str(p))
                p = p.parent
        for d in sorted(needed_dirs, key=lambda x: (x.count("/"), x)):
            if not exists(raw, d):
                cmds.append(f"mkdir {d}")
        for host in sorted(overlay.rglob("*")):
            if not host.is_file():
                continue
            rel = host.relative_to(overlay).as_posix()
            if "__pycache__" in rel or host.suffix == ".pyc" or host.name == "config.ini":
                continue
            add_file(cmds, host, "/" + rel)

        # Bake the user's config.ini without printing its contents.
        cfg_tmp = tmp / "config.ini"
        cfg_tmp.write_bytes(config_bytes)
        os.chmod(cfg_tmp, 0o600)
        if not exists(raw, "/etc/p20pro"):
            cmds.append("mkdir /etc/p20pro")
        add_file(cmds, cfg_tmp, "/etc/p20pro/config.ini")
        cmds.append("rm /etc/p20pro/wifi-mac")

        for d in ("/etc/systemd/system/multi-user.target.wants", "/etc/systemd/system/sysinit.target.wants"):
            if not exists(raw, d):
                cmds.append(f"mkdir {d}")
        add_symlink(cmds, "/etc/systemd/system/multi-user.target.wants/p20pro-wifi-connect.service",
                    "/etc/systemd/system/p20pro-wifi-connect.service")
        add_symlink(cmds, "/etc/systemd/system/multi-user.target.wants/p20pro-wifi-mac.service",
                    "/etc/systemd/system/p20pro-wifi-mac.service")
        add_symlink(cmds, "/etc/systemd/system/multi-user.target.wants/p20pro-volume-shutdown.service",
                    "/etc/systemd/system/p20pro-volume-shutdown.service")
        add_symlink(cmds, "/etc/systemd/system/sysinit.target.wants/systemd-timesyncd.service",
                    "/lib/systemd/system/systemd-timesyncd.service")
        add_symlink(cmds, "/etc/systemd/system/dbus-org.freedesktop.timesync1.service",
                    "/lib/systemd/system/systemd-timesyncd.service")

        cmd_file = tmp / "debugfs.cmds"
        cmd_file.write_text("\n".join(cmds) + "\n")
        dlog = subprocess.run(
            ["debugfs", "-w", "-f", str(cmd_file), str(raw)],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
            errors="replace", check=False,
        )
        if dlog.returncode != 0:
            raise RuntimeError("debugfs failed:\n" + dlog.stdout[-4000:])
        bad = [ln for ln in dlog.stdout.splitlines()
               if (ln.startswith("write:") or ln.startswith("symlink:")) and "File not found" in ln]
        if bad:
            raise RuntimeError("debugfs write failures:\n" + "\n".join(bad[:20]))

        print("[4/7] validating V10 image contents and permissions")
        if dbg(raw, "cat /etc/p20pro/version").strip() != b"v10":
            raise RuntimeError("/etc/p20pro/version is not v10")
        if dbg(raw, "cat /etc/p20pro/config.ini") != config_bytes:
            raise RuntimeError("baked /etc/p20pro/config.ini content mismatch")
        cst = dbg(raw, "stat /etc/p20pro/config.ini")
        if b"Mode:  0600" not in cst or b"User:     0" not in cst or b"Group:     0" not in cst:
            raise RuntimeError("/etc/p20pro/config.ini must be 0600 root:root")
        checks = {
            "/usr/local/bin/p20pro-wifi-connect.py": b"applied_fingerprint",
            "/usr/local/bin/p20pro-wifi-mac.py": b"STATE_FILE",
            "/usr/local/bin/p20pro-volume-shutdown.py": b"KEY_VOLUMEDOWN",
            "/etc/systemd/timesyncd.conf": b"ntp.aliyun.com",
            "/etc/NetworkManager/dispatcher.d/90-p20pro-ntp-sync": b"systemd-timesyncd.service",
            "/etc/NetworkManager/conf.d/90-p20pro-mac.conf": b"wifi.scan-rand-mac-address=no",
            "/etc/systemd/system/p20pro-wifi-connect.service": b"P20PRO_CONFIG",
            "/etc/systemd/system/p20pro-wifi-mac.service": b"Before=NetworkManager.service",
            "/etc/systemd/system/p20pro-volume-shutdown.service": b"p20pro-volume-shutdown",
        }
        for path, needle in checks.items():
            if needle not in dbg(raw, f"cat {path}"):
                raise RuntimeError(f"validation failed: {path} missing expected content")
        for link in (
            "/etc/systemd/system/multi-user.target.wants/p20pro-wifi-connect.service",
            "/etc/systemd/system/multi-user.target.wants/p20pro-wifi-mac.service",
            "/etc/systemd/system/multi-user.target.wants/p20pro-volume-shutdown.service",
            "/etc/systemd/system/sysinit.target.wants/systemd-timesyncd.service",
            "/etc/systemd/system/dbus-org.freedesktop.timesync1.service",
        ):
            if b"Type: symlink" not in dbg(raw, f"stat {link}"):
                raise RuntimeError(f"required symlink missing: {link}")
        if exists(raw, "/etc/p20pro/wifi-mac"):
            raise RuntimeError("/etc/p20pro/wifi-mac and must not be present in a clean image")

        print("[5/7] e2fsck and img2simg")
        run(["e2fsck", "-fn", raw])
        if output.exists():
            output.unlink()
        run(["img2simg", raw, output])
        digest = sha256_file(output)
        (output.parent / (output.name + ".sha256")).write_text(f"{digest}  {output.name}\n")
        print(f"V10 sparse image: {output} ({output.stat().st_size} bytes)")
        print(f"SHA256: {digest}")

        print("[6/7] round-trip sparse conversion")
        rt = tmp / "roundtrip.raw"
        run(["simg2img", output, rt])
        run(["e2fsck", "-fn", rt])
        if dbg(rt, "cat /etc/p20pro/version").strip() != b"v10":
            raise RuntimeError("round-trip version check failed")
        print("[7/7] V10 userdata validation passed")
        return 0
    finally:
        if args.keep_temp:
            print(f"temporary files kept in {tmp}")
        else:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
