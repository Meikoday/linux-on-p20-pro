# 📱 Linux on Huawei P20 Pro

> 在华为 P20 Pro（`CLT-AL00` / `charlotte`）上运行 **Debian 12 arm64** 的社区项目  
> 自编译 Huawei Linux 4.9.148 内核 · 自定义 initramfs · 轻量 Chromium 状态面板

`ARM64`　`Debian 12`　`Linux 4.9.148-p20pro-v10`　`GPL-2.0-only`　`V10 单版本源码树`

> 🧪 **仅供实验与学习交流**：本项目为个人技术实验与开源学习项目，不提供生产级/商业级支持或任何担保，刷机和使用风险由操作者自行承担。详见 [DISCLAIMER.md](DISCLAIMER.md)。
>
> ⚠️ **非官方社区项目**：与华为、Google、Debian、Broadcom、Docker、libvirt、QEMU 等官方无关。需要解锁 Bootloader，仅供自有设备实验与学习使用。

---

## 🚀 项目简介

本项目将华为 P20 Pro（`CLT-AL00` / `charlotte`）改造为一台可运行 Debian 12 arm64 的小型 Linux 设备。项目提供：

- 面向 Kirin 970 / P20 Pro 定制的 `4.9.148-p20pro-v10` 内核
- 可启动 Debian `userdata` 的自定义 boot ramdisk
- 可重复构建的内核源码、配置片段、补丁与用户态 overlay
- Docker / libvirt / QEMU TCG 运行环境
- WiFi 自动连接、配置热重载、自动 NTP、MAC 地址持久化
- Chromium kiosk、只读状态面板、显示电源管理、音量键关机等功能

> 📌 本仓库是 **单一 V10 源码树**，不保留旧版本文件或历史产物。华为 Linux 4.9.148 GPL 内核源码已随仓库一并分享。

---

## ✨ 核心特性

### 🧠 内核与容器

- 内核版本：`4.9.148-p20pro-v10`
- Docker / containerd / overlay2 / cgroup v1 支持
- nftables、iptables/nft 兼容层、桥接与 NAT 转发
- ARM64 KVM / vhost / virtio 配置项（零售版 Kirin 970 HEE/EL2 固件下 KVM 硬件加速不可用，Docker 与 QEMU TCG 可用）
- `bcmdhd` WiFi MAC 随机回退修复

### 📶 WiFi 与网络

- **每次开机**重新读取并应用 `/etc/p20pro/config.ini` 中的 SSID / 密码
- 即使 NetworkManager 已连接旧配置并拿到 IPv4，也会按当前配置重新应用
- 运行中每 10 秒检测配置变化，修改 SSID / 密码后自动切换
- 连接失败每 15 秒重试
- 日志只记录状态，不输出 WiFi 密码
- NetworkManager 禁止扫描阶段随机 MAC，连接使用 `cloned-mac-address=preserve`

### 🕒 自动 NTP

- 启用 `systemd-timesyncd`
- 主 NTP：`ntp.aliyun.com`、`ntp1.aliyun.com`
- 备用：`time.cloudflare.com`、`pool.ntp.org`
- 首次获得 IPv4 时由 NetworkManager dispatcher 和 WiFi 脚本双重触发立即同步
- 时区保持 `Asia/Shanghai`（除非用户手动更改）

### 🔐 MAC 地址稳定

- 内核补丁阻止 NVE `MACWLAN` 无效时生成随机 MAC
- `p20pro-wifi-mac.service` 首次启动持久化有效 MAC 到 `/etc/p20pro/wifi-mac`
- 后续启动如驱动 MAC 变化，自动恢复持久化 MAC
- 用户态与 NetworkManager 双重保障

### 🎛️ 交互、显示与关机

- 音量上 + 音量下同时按住 5 秒 → 振动两下 → `shutdown now`
- 提前松开任意按键取消
- 本地只读状态面板：`http://127.0.0.1:1111`
- Chromium kiosk、Xorg fbdev、显示电源管理、启动画面与 60 秒无操作息屏
- USB ACM 串口 gadget（主机侧 `/dev/ttyACM0` / COM 口）
- framebuffer / UART 回退 shell
- 首次启动自动扩展 `userdata` ext4 文件系统

### 🧰 启动与恢复

- `scripts/ramdisk-init`：挂载 proc/sys/dev、初始化 USB ACM、尝试挂载 Debian 根分区并 `switch_root`
- 预编译 `prebuilt/ramdisk-debian-boot.img` 可直接用于启动
- 提供串口、framebuffer 与 UART 回退诊断入口

---

## 🧩 功能实现索引

| 功能 | 主要实现位置 |
| --- | --- |
| V10 内核 | `scripts/build-v10-kernel.sh`、`scripts/v10-kernel.fragment`、`kernel/` |
| WiFi 配置重载 | `debian12/overlay/usr/local/bin/p20pro-wifi-connect.py`、`p20pro-wifi-connect.service` |
| WiFi MAC 固定 | `scripts/patches/bcmdhd-no-random-mac.patch`、`debian12/overlay/usr/local/bin/p20pro-wifi-mac.py` |
| 自动 NTP | `debian12/overlay/etc/systemd/timesyncd.conf`、`90-p20pro-ntp-sync` |
| 音量键关机 | `debian12/overlay/usr/local/bin/p20pro-volume-shutdown.py` |
| 状态面板与 kiosk | `portal/server.py`、`portal/index.html`、`portal/yizhi-kiosk.service` |
| 显示电源管理 | `portal/p20pro-power-manager.py`、`portal/p20pro-power-manager.service` |
| 启动 initramfs | `scripts/ramdisk-init`、`prebuilt/ramdisk-debian-boot.img` |
| 容器 / 虚拟化 | `scripts/v10-kernel.fragment` + Debian 软件包 |

更完整的实现细节见 [docs/V10.md](docs/V10.md)；上游参考见 [docs/REFERENCES.md](docs/REFERENCES.md)。

---

## 🧱 仓库结构

| 路径 | 说明 |
| --- | --- |
| `README.md` | 项目总览、构建与使用入口 |
| `docs/` | V10 技术说明、硬件、构建、配置、刷机、MAC/NTP、参考资料 |
| `kernel/` | Huawei Linux 4.9.148 GPL 源码（分成两个小于 100 MB 的分片） |
| `scripts/` | V10 内核构建、userdata 构建、boot 镜像打包、补丁与 initramfs 源码 |
| `debian12/overlay/` | V10 用户态覆盖层：systemd 服务、WiFi/MAC/NTP/关机脚本与配置 |
| `portal/` | 状态面板、kiosk、Xorg、电源管理、启动画面源码 |
| `prebuilt/` | 预编译 `kernel-v10.img` 与 `ramdisk-debian-boot.img` + SHA256 |
| `examples/` | 脱敏 `config.ini.example` |
| `CONTRIBUTORS.md` | 项目贡献者与协助者 |
| `DISCLAIMER.md` | 实验学习用途与免责声明 |
| `LICENSING.md` | 许可证结构与分发说明 |
| `NOTICE.md` | 第三方组件与合规声明 |
| `LICENSE` | GPL-2.0-only 许可证全文 |

---

## ⚙️ 内核源码与编译

### 📦 内核源码

华为 Linux 4.9.148 GPL 源码位于 `kernel/`，因单文件大小限制拆成两部分：

| 文件 | 大小 |
| --- | ---: |
| `kernel/kernel-huawei-4.9.148.tar.gz.part-aa` | 90,000,000 B |
| `kernel/kernel-huawei-4.9.148.tar.gz.part-ab` | 86,671,907 B |

重组与校验：

```bash
cd kernel
cat kernel-huawei-4.9.148.tar.gz.part-aa kernel-huawei-4.9.148.tar.gz.part-ab > kernel-huawei-4.9.148.tar.gz
sha256sum -c SHA256SUMS
mkdir -p ../kernel-huawei-4.9.148
tar -xzf kernel-huawei-4.9.148.tar.gz -C ../kernel-huawei-4.9.148
```

重组后 SHA256：

```text
96e20bbf927ea53d4e877c6ea8f0b4a516a523a82d3682214742fb00afc46308
```

### 🔨 编译 V10 内核

准备 ARM64 Android GCC 4.9 工具链后：

```bash
export KERNEL_SRC="$PWD/kernel-huawei-4.9.148"
export TOOLCHAIN="/path/to/aarch64-linux-android-4.9-toolchain"
./scripts/build-v10-kernel.sh
```

脚本会自动完成：

1. 检查内核源码与工具链
2. 检测并自动应用 `scripts/patches/bcmdhd-no-random-mac.patch`
3. 合并 `scripts/v10-kernel.fragment`
4. 编译 `Image.gz` 并打包 `images/kernel-v10.img`
5. 生成 `artifacts/v10/kernel/` 与 SHA256

详细步骤见 [docs/BUILDING.md](docs/BUILDING.md)。

---

## 📦 V10 构建产物

| 产物 | 大小 | SHA256 |
| --- | ---: | --- |
| `prebuilt/kernel-v10.img` | 15,460,352 B | `5cae89302781ff8ffbe28a071dd017eef823228add9f0dc3ce848792d2b04e3f` |
| `prebuilt/ramdisk-debian-boot.img` | 663,552 B | `366177b0bef9cee55660029ccf3f14ba95dda69648fad760a16c7e85ec44fb92` |

> 🚫 Debian userdata 镜像（约 **2.58 GB**）未包含在 Git 中：文件体积大，且在使用真实凭据时会包含固化的 `/etc/p20pro/config.ini`。请使用你自己的配置在本地构建。

---

## 🛠️ 构建 V10 userdata

准备一个 Debian 12 arm64 的 base userdata 镜像（需含 NetworkManager、`systemd-timesyncd`、Python 3），然后执行：

```bash
python3 scripts/build-v10-userdata.py \
  --base /path/to/debian12-arm64-base.sparse.img \
  --config /path/to/private/config.ini \
  --overlay debian12/overlay \
  --output images/debian12-chrome-v10.sparse.img
```

构建脚本会写入 `config.ini`（`0600 root:root`）、应用 V10 overlay、启用 WiFi/MAC/NTP/音量键关机服务，并执行 `e2fsck`、稀疏转换与往返校验。

---

## ⚡ 快速开始

1. 阅读 [docs/HARDWARE.md](docs/HARDWARE.md) 与 [docs/BUILDING.md](docs/BUILDING.md)
2. 重组并校验 `kernel/` 源码，准备 ARM64 工具链
3. 运行 `scripts/build-v10-kernel.sh`（或直接使用 `prebuilt/kernel-v10.img`）
4. 准备 Debian 12 arm64 base 镜像与私有 `config.ini`
5. 运行 `scripts/build-v10-userdata.py` 生成 V10 userdata
6. 按 [docs/FLASHING.md](docs/FLASHING.md) 使用 Fastboot 刷入

> ⚠️ 刷机前必须确认设备型号、分区与固件匹配；错误刷写可能导致设备无法启动。

---

## 📚 文档索引

- [📘 V10 技术说明](docs/V10.md)
- [🧱 硬件与平台说明](docs/HARDWARE.md)
- [🛠️ 构建指南](docs/BUILDING.md)
- [🔐 WiFi 配置与热重载](docs/CONFIGURATION.md)
- [⚡ 刷机指南](docs/FLASHING.md)
- [📶 MAC 地址稳定性修复](docs/MAC_ADDRESS_FIX.md)
- [🕒 自动 NTP](docs/NTP.md)
- [🔗 参考资料](docs/REFERENCES.md)
- [🧪 实验与学习用途声明](DISCLAIMER.md)
- [📄 许可证说明](LICENSING.md)
- [🖥️ Portal / Kiosk 源码](portal/README.md)
- [📦 预编译产物说明](prebuilt/README.md)
- [📚 内核源码说明](kernel/README.md)
- [🩹 内核补丁说明](scripts/patches/README.md)

---

## 🧑‍💻 贡献者

- **Meikoday** — 项目作者与维护者
- **OpenAI (Codex)** — 开发、代码审查、构建/刷机自动化与文档协助
- **DeepSeek** — 开发与技术协助

详见 [CONTRIBUTORS.md](CONTRIBUTORS.md)。

---

## ⚠️ 安全与合规

- 🧪 本项目仅供**技术研究、实验、学习与交流**使用，不提供生产级/商业级支持或担保
- ⚠️ 解锁 Bootloader、刷机和修改系统文件存在数据丢失、无法启动等风险，请自行备份并承担全部责任
- ⚖️ 请仅在合法拥有或获得明确授权的设备上使用，并遵守当地法律法规与上游许可证
- 🔐 请勿提交真实 `config.ini`、root 密码、SSH 私钥、设备序列号或华为原厂固件
- 📦 华为原厂固件（包括 stock `vbmeta`）不随仓库分发，请使用自有设备对应的固件包
- 🧠 内核源码与补丁来自 Huawei Linux 4.9.148 GPL-2.0 发布
- 📄 “实验与学习用途”声明属于项目定位与风险提示，不限制 GPL-2.0 授予使用者的权利；详见 [DISCLAIMER.md](DISCLAIMER.md) 与 [LICENSING.md](LICENSING.md)

---

## 📄 许可证

- 根目录 [`LICENSE`](LICENSE) 为 **GPL-2.0** 原文，未作修改
- 本项目自有脚本、文档、overlay、portal 等采用 **GPL-2.0-only**
- `kernel/` 中的 Huawei Linux 4.9.148 源码与 `scripts/patches/` 补丁遵循 **GPL-2.0**
- 第三方组件（Debian、Docker、libvirt、QEMU、Chromium、BusyBox、systemd、NetworkManager 等）遵循其各自许可证
- 许可范围与分发注意事项详见 [LICENSING.md](LICENSING.md)；实验学习用途与免责声明详见 [DISCLAIMER.md](DISCLAIMER.md)
