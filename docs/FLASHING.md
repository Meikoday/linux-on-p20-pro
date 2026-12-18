# ⚡ V10 刷机指南

> ⚠️ **警告：** 解锁 Bootloader 和刷机可能清除用户数据；如果刷错分区，还可能导致设备无法启动。请仅在你自己合法拥有的设备上操作，并充分理解风险。刷机前务必核对设备型号、分区与固件版本。

## 📦 所需镜像

- `prebuilt/kernel-v10.img`（或自行构建的 `images/kernel-v10.img`）
- `prebuilt/ramdisk-debian-boot.img`
- 使用你自己的 `config.ini` 在本地构建的 `images/debian12-chrome-v10.sparse.img`
- 设备对应的华为原厂 `vbmeta` 镜像（例如固件包中的 `vbmeta_a`）
- 一个 2 MiB 的全零 `bootfail_info_zero.img`

生成全零镜像：

```bash
truncate -s 2M bootfail_info_zero.img
```

## 📱 Fastboot 刷写流程

```bash
fastboot devices

fastboot flash kernel_a prebuilt/kernel-v10.img
fastboot flash recovery_ramdisk_a prebuilt/ramdisk-debian-boot.img
fastboot --disable-verity --disable-verification flash vbmeta_a /path/to/stock-vbmeta.img
fastboot flash userdata images/debian12-chrome-v10.sparse.img
fastboot flash bootfail_info bootfail_info_zero.img
fastboot reboot recovery
```

部分 P20 Pro 固件在探测分区时可能打印无害的 `Fetching super ... Command not allowed` 提示。请核对每个目标分区是否出现 `Sending ... OKAY` 与 `Writing ... OKAY`；如果某个分区写入结果不是 `OKAY`，请立即停止。

## ✅ 首次启动检查

```bash
cat /etc/p20pro/version          # 应显示 v10
uname -a                         # 应显示 4.9.148-p20pro-v10
stat -c '%a %U:%G' /etc/p20pro/config.ini
systemctl is-active p20pro-wifi-connect p20pro-wifi-mac p20pro-volume-shutdown systemd-timesyncd
cat /sys/class/net/wlan0/address
timedatectl
```

修改 `/etc/p20pro/config.ini` 并重启，可验证 V10 的配置重载行为。除非你完全理解后果，否则不要执行 `fastboot oem lock` 或重新锁定 Bootloader。
