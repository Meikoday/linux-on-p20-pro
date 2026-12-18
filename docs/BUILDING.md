# 🛠️ V10 构建指南

本仓库包含 V10 内核源码归档、内核配置片段、补丁、预编译内核与启动 ramdisk，以及整合后的用户态 overlay。Debian `userdata` 镜像因体积较大且可能包含固化的 `config.ini`，不纳入 Git 仓库。

## 🖥️ 宿主机要求

- Linux x86_64 宿主机
- Python 3
- `debugfs`、`e2fsck`、`simg2img`、`img2simg`（`e2fsprogs` + Android 稀疏镜像工具）
- 宿主机 `gcc` / `g++` 编译器
- Huawei Linux 4.9.148 GPL 内核源码，以及 ARM64 Android GCC 4.9 工具链
- 构建 `userdata` 时还需准备一份 Debian 12 arm64 `userdata` 基础镜像

> 📌 除特别说明外，以下命令均在仓库根目录执行。

## 1️⃣ 重组内核源码

```bash
cd kernel
cat kernel-huawei-4.9.148.tar.gz.part-aa kernel-huawei-4.9.148.tar.gz.part-ab > kernel-huawei-4.9.148.tar.gz
sha256sum -c SHA256SUMS
mkdir -p ../kernel-huawei-4.9.148
tar -xzf kernel-huawei-4.9.148.tar.gz -C ../kernel-huawei-4.9.148
cd ..
```

重组后的归档文件 SHA256 必须为：

```text
96e20bbf927ea53d4e877c6ea8f0b4a516a523a82d3682214742fb00afc46308
```

## 2️⃣ 编译 V10 内核

```bash
export KERNEL_SRC="$PWD/kernel-huawei-4.9.148"
export TOOLCHAIN="/path/to/aarch64-linux-android-4.9-toolchain"
./scripts/build-v10-kernel.sh
```

构建脚本会执行以下步骤：

1. 校验 `KERNEL_SRC` 与 ARM64 GCC 4.9 工具链。
2. 如果源码中仍包含原版 `get MAC from Random` 回退逻辑，则自动应用 `scripts/patches/bcmdhd-no-random-mac.patch`。
3. 将 `scripts/v10-kernel.fragment` 合并到华为 `merge_kirin970_defconfig`。
4. 编译 `Image.gz`，并使用 `scripts/mkbootimg.py` 打包为 `images/kernel-v10.img`。
5. 校验内核头信息/cmdline，并生成校验和文件。

构建产物：

- `images/kernel-v10.img` 及 `.sha256`
- `artifacts/v10/kernel/`（包含 `Image`、`Image.gz`、`System.map`、`kernel.config`、检查 JSON 与校验和）

## 3️⃣ 准备 Debian 12 arm64 userdata 基础镜像

V10 构建脚本会在现有 Debian 12 arm64 `userdata` 镜像上应用用户态 overlay。合适的基础镜像应包含：

- Debian 12 arm64 用户态、systemd、正确的 `root:root` 属主关系及所需 setuid 权限
- NetworkManager（`/usr/bin/nmcli`）
- Debian 12 `systemd-timesyncd` 软件包（`/lib/systemd/systemd-timesyncd`）
- Python 3（`/usr/bin/python3`）
- 可选的 kiosk 组件（Chromium、Xorg、fbdev/输入配置）与 Portal 文件，安装方式见 `portal/README.md`
- 构建脚本将写入初始 `/etc/p20pro/config.ini`；请勿在共享基础镜像中预置真实凭据

## 4️⃣ 应用 Portal 与 overlay 源码

- 核心 V10 服务与配置会从 `debian12/overlay/` 自动应用
- Portal/kiosk 文件来自 `portal/`；目标路径与服务启用方式见 `portal/README.md`
- 构建脚本会创建 V10 服务符号链接，并写入权限为 `0600`、属主为 `root:root` 的 `/etc/p20pro/config.ini`

## 5️⃣ 构建 V10 userdata 镜像

```bash
python3 scripts/build-v10-userdata.py \
  --base /path/to/debian12-arm64-base.sparse.img \
  --config /path/to/private/config.ini \
  --overlay debian12/overlay \
  --output images/debian12-chrome-v10.sparse.img
```

构建脚本会执行以下步骤：

1. 将基础镜像转换为临时 raw 镜像，或直接复制 raw 镜像。
2. 检查 systemd、NetworkManager、Python 3 与 `systemd-timesyncd` 是否齐全。
3. 应用 `debian12/overlay/`。
4. 将提供的 `config.ini` 写入 `/etc/p20pro/config.ini`，权限设为 `0600`，属主为 `root:root`。
5. 启用 `p20pro-wifi-connect`、`p20pro-wifi-mac`、`p20pro-volume-shutdown` 与 `systemd-timesyncd`。
6. 执行 `e2fsck -fn`，使用 `img2simg` 转为稀疏镜像，生成 `.sha256`，并执行稀疏镜像往返校验。

生成的稀疏镜像在 6 GiB ext4 文件系统下约为 2.58 GB。如果镜像中包含私人 `config.ini`，请勿公开发布。
