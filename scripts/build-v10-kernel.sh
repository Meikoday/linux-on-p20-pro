#!/usr/bin/env bash
# Build the LinuxForHuaWei V10 kernel (Huawei CLT-AL00 / charlotte, Linux 4.9.148).
# Target: native Docker containers + ARM64 KVM/vhost virtualization support,
# plus the V10 bcmdhd MAC fix (no random fallback when NVE MACWLAN is invalid).
set -euo pipefail

ROOT=${ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}
K=${K:-${KERNEL_SRC:-$ROOT/src/kernel-huawei-9.1}}
B=${B:-$ROOT/build/v10-kernel}
TC=${TC:-${TOOLCHAIN:-$ROOT/src/toolchain}}
OUT=${OUT:-$ROOT/artifacts/v10/kernel}
LOGS=${LOGS:-$ROOT/logs}
FRAGMENT=${FRAGMENT:-$ROOT/scripts/v10-kernel.fragment}
CROSS=$TC/bin/aarch64-linux-android-

if [ ! -d "$K" ]; then
  echo "KERNEL_SRC not found: $K" >&2
  echo "Set KERNEL_SRC to the Huawei CLT-AL00 4.9.148 GPL source tree." >&2
  exit 1
fi
if [ ! -x "$TC/bin/aarch64-linux-android-gcc" ]; then
  echo "TOOLCHAIN not found: $TC" >&2
  echo "Set TOOLCHAIN to an ARM64 Android GCC 4.9 toolchain." >&2
  exit 1
fi

DEV_WIFI="$K/drivers/huawei_platform/connectivity/bcm/wifi/device/dev_wifi.c"
if [ -f "$DEV_WIFI" ] && grep -q 'get MAC from Random' "$DEV_WIFI"; then
  echo "[patch] applying bcmdhd-no-random-mac.patch"
  patch -d "$K" -p1 < "$ROOT/scripts/patches/bcmdhd-no-random-mac.patch"
fi

# Match the stock kernel_a cmdline; append a userspace-only systemd option.
# Keeping page_tracker/unmovable_isolate1/printktimer is important on this device.
STOCK_CMDLINE='loglevel=4 initcall_debug=n page_tracker=on unmovable_isolate1=2:192M,3:224M,4:256M printktimer=0xfff0a000,0x534,0x538 androidboot.selinux=enforcing buildvariant=user'
CMDLINE="$STOCK_CMDLINE systemd.unified_cgroup_hierarchy=0"

mkdir -p "$B" "$OUT" "$LOGS" "$ROOT/build/bin" "$ROOT/images"
ln -sf /usr/bin/python3 "$ROOT/build/bin/python"
if head -n 1 "$TC/bin/aarch64-linux-android-gcc" | grep -q '^#!/usr/bin/python$'; then
  sed -i '1s|^#!/usr/bin/python$|#!/usr/bin/python3|' \
    "$TC/bin/aarch64-linux-android-gcc" "$TC/bin/aarch64-linux-android-g++"
fi
export PATH="$TC/bin:$ROOT/build/bin:$PATH"

HOSTCC_BIN=${HOSTCC_BIN:-gcc-12}
HOSTCXX_BIN=${HOSTCXX_BIN:-g++-12}
command -v "$HOSTCC_BIN" >/dev/null || HOSTCC_BIN=gcc
command -v "$HOSTCXX_BIN" >/dev/null || HOSTCXX_BIN=g++

make_k() {
  make -C "$K" O="$B" ARCH=arm64 SUBARCH=arm64 CROSS_COMPILE="$CROSS" \
    HOSTCC="$HOSTCC_BIN" HOSTCXX="$HOSTCXX_BIN" \
    KBUILD_BUILD_USER=codex KBUILD_BUILD_HOST=LinuxForHuaWei "$@"
}

echo "[1/6] clean configure merge_kirin970_defconfig"
# Huawei's 4.9 source has a broken hi1102a clean/defconfig rule that makes
# "make mrproper" fail when O= is used. Remove only our out-of-tree build dir,
# never the source tree, then configure from a clean out directory.
if [ -d "$B" ]; then
  python3 - "$B" <<'PY'
import shutil, sys
shutil.rmtree(sys.argv[1])
PY
fi
mkdir -p "$B"
: > "$LOGS/v10-kernel-config.log"
make_k merge_kirin970_defconfig >> "$LOGS/v10-kernel-config.log" 2>&1

python3 - "$B/.config" "$FRAGMENT" <<'PY'
from pathlib import Path
import re, sys

cfg_path = Path(sys.argv[1])
frag_path = Path(sys.argv[2])
lines = cfg_path.read_text().splitlines()
overrides = {}
order = []
for raw in frag_path.read_text().splitlines():
    line = raw.strip()
    m = re.match(r'^(CONFIG_[A-Za-z0-9_]+)=(.*)$', line)
    if m:
        key, val = m.group(1), m.group(2)
    else:
        m = re.match(r'^# (CONFIG_[A-Za-z0-9_]+) is not set$', line)
        if not m:
            continue
        key, val = m.group(1), 'n'
    if key not in overrides:
        order.append(key)
    overrides[key] = val

kept = []
for line in lines:
    key = None
    m = re.match(r'^(CONFIG_[A-Za-z0-9_]+)=', line)
    if m:
        key = m.group(1)
    else:
        m = re.match(r'^# (CONFIG_[A-Za-z0-9_]+) is not set$', line)
        if m:
            key = m.group(1)
    if key in overrides:
        continue
    kept.append(line)

# Drop INITRAMFS settings entirely; V10 uses the external ramdisk partition.
kept = [l for l in kept if not re.match(r'^(# )?CONFIG_INITRAMFS_(SOURCE|ROOT_UID|ROOT_GID)\b', l)]

for key in order:
    val = overrides[key]
    if val == 'n':
        kept.append(f'# {key} is not set')
    else:
        kept.append(f'{key}={val}')

cfg_path.write_text('\n'.join(kept) + '\n')
print(f'applied {len(overrides)} override options from {frag_path}')
PY

make_k olddefconfig >> "$LOGS/v10-kernel-config.log" 2>&1

echo "[2/6] verify critical kernel configuration"
python3 - "$B/.config" <<'PY'
from pathlib import Path
import sys

cfg = {}
for raw in Path(sys.argv[1]).read_text().splitlines():
    line = raw.strip()
    if line.startswith('CONFIG_') and '=' in line:
        k, v = line.split('=', 1)
        cfg[k] = v
    elif line.startswith('# CONFIG_') and line.endswith(' is not set'):
        cfg[line[2:].split()[0]] = 'n'

required_y = [
    # namespaces + IPC + security
    'CONFIG_NAMESPACES', 'CONFIG_UTS_NS', 'CONFIG_IPC_NS', 'CONFIG_PID_NS',
    'CONFIG_NET_NS', 'CONFIG_USER_NS', 'CONFIG_SYSVIPC', 'CONFIG_POSIX_MQUEUE',
    'CONFIG_SECCOMP', 'CONFIG_SECCOMP_FILTER', 'CONFIG_KEYS', 'CONFIG_BINFMT_MISC',
    # cgroups
    'CONFIG_CGROUPS', 'CONFIG_CGROUP_SCHED', 'CONFIG_FAIR_GROUP_SCHED',
    'CONFIG_CFS_BANDWIDTH', 'CONFIG_CGROUP_CPUACCT', 'CONFIG_CGROUP_FREEZER',
    'CONFIG_CGROUP_PIDS', 'CONFIG_CGROUP_DEVICE', 'CONFIG_MEMCG', 'CONFIG_CPUSETS',
    'CONFIG_BLK_CGROUP', 'CONFIG_CGROUP_NET_CLASSID', 'CONFIG_CGROUP_NET_PRIO',
    'CONFIG_BPF_SYSCALL', 'CONFIG_CGROUP_BPF',
    # filesystems/network
    'CONFIG_OVERLAY_FS', 'CONFIG_VETH', 'CONFIG_BRIDGE', 'CONFIG_BRIDGE_NETFILTER',
    'CONFIG_NETFILTER', 'CONFIG_NF_CONNTRACK', 'CONFIG_NF_NAT', 'CONFIG_IP_NF_IPTABLES',
    'CONFIG_IP_NF_FILTER', 'CONFIG_IP_NF_NAT', 'CONFIG_NF_TABLES', 'CONFIG_NF_TABLES_INET',
    'CONFIG_NFT_CHAIN_ROUTE_IPV4', 'CONFIG_NFT_CHAIN_NAT_IPV4',
    'CONFIG_NFT_CHAIN_ROUTE_IPV6', 'CONFIG_NFT_CHAIN_NAT_IPV6',
    'CONFIG_NFT_META', 'CONFIG_NFT_MASQ_IPV4', 'CONFIG_NFT_MASQ_IPV6',
    'CONFIG_NFT_REDIR_IPV4', 'CONFIG_NFT_REDIR_IPV6',
    'CONFIG_NETFILTER_XT_MATCH_PHYSDEV', 'CONFIG_NFT_BRIDGE_META',
    'CONFIG_NFT_BRIDGE_REJECT',
    'CONFIG_VXLAN', 'CONFIG_MACVLAN', 'CONFIG_TUN', 'CONFIG_DEVTMPFS',
    # virtualisation
    'CONFIG_VIRTUALIZATION', 'CONFIG_KVM', 'CONFIG_KVM_ARM_HOST',
    'CONFIG_VHOST_NET', 'CONFIG_VSOCKETS', 'CONFIG_VHOST_VSOCK',
    'CONFIG_VIRTIO', 'CONFIG_VIRTIO_BLK', 'CONFIG_VIRTIO_NET',
]
forbidden_y = [
    'CONFIG_HISI_HHEE', 'CONFIG_HISI_HHEE_TOKEN', 'CONFIG_HUAWEI_CFI',
    'CONFIG_MODULE_SIG', 'CONFIG_ANDROID_PARANOID_NETWORK',
]
required_n = forbidden_y + ['CONFIG_HW_CGROUP_PIDS']

missing = [k for k in required_y if cfg.get(k) != 'y']
unexpected = [k for k in required_n if cfg.get(k) == 'y']
print(f'checked {len(required_y)} required=y options; missing={len(missing)}')
for k in missing:
    print('MISSING', k, '=>', cfg.get(k, '<absent>'))
print(f'checked {len(required_n)} required=not-y options; unexpected={len(unexpected)}')
for k in unexpected:
    print('UNEXPECTED', k, '=> y')
if missing or unexpected:
    raise SystemExit(1)

print('selected feature summary:')
for k in required_y:
    print(f'  {k}=y')
for k in required_n:
    print(f'  {k}={cfg.get(k, "<absent>")}')
PY

echo "[3/6] compile Image.gz"
make_k -j"$(nproc)" Image.gz > "$LOGS/v10-kernel-build.log" 2>&1

echo "[4/6] collect artifacts"
cp "$B/arch/arm64/boot/Image.gz" "$OUT/Image.gz"
cp "$B/arch/arm64/boot/Image" "$OUT/Image"
cp "$B/System.map" "$OUT/System.map"
cp "$B/.config" "$OUT/kernel.config"

echo "[5/6] pack and validate kernel-v10.img"
python3 "$ROOT/scripts/mkbootimg.py" pack --layout kernel --kernel "$OUT/Image.gz" \
  --cmdline "$CMDLINE" -o "$ROOT/images/kernel-v10.img" > "$OUT/pack.log"
python3 "$ROOT/scripts/mkbootimg.py" inspect "$ROOT/images/kernel-v10.img" \
  > "$OUT/kernel-v10.inspect.json"

python3 - "$ROOT/images/kernel-v10.img" "$OUT/kernel-v10.inspect.json" "$STOCK_CMDLINE" <<'PY'
from pathlib import Path
import json, sys, hashlib

img = Path(sys.argv[1])
info = json.loads(Path(sys.argv[2]).read_text())
stock_cmdline = sys.argv[3]
assert info['file_size'] <= 24 * 1024 * 1024, info['file_size']
assert info['android_header_offset'] == 0
assert info['kernel_addr'] == '0x00080000', info['kernel_addr']
assert info['ramdisk_addr'] == '0x07c00000', info['ramdisk_addr']
assert info['second_addr'] == '0x00f00000', info['second_addr']
assert info['tags_addr'] == '0x07a00000', info['tags_addr']
assert info['page_size'] == 2048
assert info['header_version'] == 1
assert info['os_version'] == '0x12000141'
assert info['extra_cmdline'] == ''
assert info['cmdline'].startswith(stock_cmdline), info['cmdline']
assert 'systemd.unified_cgroup_hierarchy=0' in info['cmdline']
raw = img.read_bytes()
assert raw.rfind(b'AVBf') == -1, 'unexpected AVB footer'
print(json.dumps(info, indent=2))
print('sha256', hashlib.sha256(raw).hexdigest())
PY

echo "[6/6] checksums and symbol checks"
grep -q ' kvm_init$' "$OUT/System.map"
grep -q ' kvm_arch_init$' "$OUT/System.map"
grep -q ' veth_newlink$' "$OUT/System.map"
grep -q ' br_add_bridge$' "$OUT/System.map"
(cd "$OUT" && sha256sum Image Image.gz System.map kernel.config > SHA256SUMS)
(cd "$ROOT/images" && sha256sum kernel-v10.img > kernel-v10.img.sha256)
echo "V10 kernel built successfully: $ROOT/images/kernel-v10.img"
ls -lh "$ROOT/images/kernel-v10.img" "$OUT/Image.gz"
