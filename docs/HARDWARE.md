# 🧱 硬件与平台说明

- **设备：** 华为 P20 Pro，型号 `CLT-AL00`，代号 `charlotte`
- **SoC：** 海思麒麟 970（`hi3670`）
- **Wi-Fi：** Broadcom `bcm4359` PCIe Wi-Fi，使用 `bcmdhd` 驱动
- **原厂内核版本：** Huawei Linux 4.9.148（AArch64，GPL 源码）
- **本项目内核：** `4.9.148-p20pro-v10`
- **Bootloader：** 必须已解锁；刷写 `userdata` 会清除用户数据
- **根文件系统：** 位于 `userdata` 分区的 Debian 12 arm64（`ext4`）

## 🧪 虚拟化限制

零售版麒麟 970 的 HEE/EL2 固件会阻止正常访问 `/dev/kvm`（`HYP mode not available`）。系统中存在 `/dev/vhost-net`。Docker、libvirt 与 QEMU **TCG** 可以工作；零售设备上不应期待 KVM 硬件加速可用。

## 💾 本项目使用的逻辑分区

- `kernel_a`
- `recovery_ramdisk_a`
- `vbmeta_a`
- `userdata`
- `bootfail_info`

不同固件的设备节点名称与活动槽位可能不同，刷机前请先自行核对。
