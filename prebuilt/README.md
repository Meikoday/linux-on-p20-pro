# 📦 预编译产物

| 文件 | 大小 | SHA256 |
| --- | ---: | --- |
| `kernel-v10.img` | 15,460,352 B | `5cae89302781ff8ffbe28a071dd017eef823228add9f0dc3ce848792d2b04e3f` |
| `ramdisk-debian-boot.img` | 663,552 B | `366177b0bef9cee55660029ccf3f14ba95dda69648fad760a16c7e85ec44fb92` |

## 📖 说明

- `kernel-v10.img`：`4.9.148-p20pro-v10` 内核，基于 Huawei 4.9.148 GPL 源码及 `scripts/v10-kernel.fragment` 构建，包含 `bcmdhd-no-random-mac.patch` 修复
- `ramdisk-debian-boot.img`：Debian 启动 initramfs，其 `init` 源码位于 `scripts/ramdisk-init`

## 🚫 未包含内容

- Debian `userdata` 镜像（约 2.58 GB）：包含固化 `config.ini` 时会保存真实 WiFi 凭据，请使用 `scripts/build-v10-userdata.py` 自行构建
- Huawei 原厂固件（包括 stock `vbmeta`）：请使用自有设备对应的官方固件包
- 2 MiB 全零 `bootfail_info_zero.img`：可用 `truncate -s 2M bootfail_info_zero.img` 生成

## ✅ 校验

```bash
sha256sum -c kernel-v10.img.sha256
sha256sum -c ramdisk-debian-boot.img.sha256
```
