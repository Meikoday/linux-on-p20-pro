# 📶 Wi-Fi MAC 地址稳定性修复

## 🔍 问题根因

华为内核中 Broadcom `bcmdhd` 平台辅助函数 `bcm_wifi_get_mac_addr()` 会读取 NVE 中的 `MACWLAN` 项。如果该项缺失或无效，原厂代码会调用 `get_random_bytes()`，导致每次开机都生成新的随机 Wi-Fi MAC 地址。

## 🩹 内核补丁

`scripts/patches/bcmdhd-no-random-mac.patch` 修改 `drivers/huawei_platform/connectivity/bcm/wifi/device/dev_wifi.c`：

- 有效的 NVE `MACWLAN` 仍会继续使用
- NVE 值缺失或无效时返回 `-1`，不再调用 `get_random_bytes()`
- 随后 `dhd_bus_start()` 会回退到固件/NVRAM 中的默认 MAC

`scripts/build-v10-kernel.sh` 会检测原版回退逻辑并自动应用该补丁。

## 💾 用户态持久化

`p20pro-wifi-mac.service` 会在 NetworkManager 之前运行：

- 首次启动时，将当前有效的 `wlan0` MAC 写入 `/etc/p20pro/wifi-mac`（`0600`）
- 后续启动时，如果驱动提供的 MAC 发生变化，则在 NetworkManager 使用该接口前恢复已保存的 MAC

NetworkManager 还配置了：

```ini
[device]
wifi.scan-rand-mac-address=no
```

同时，Wi-Fi 连接设置为 `802-11-wireless.cloned-mac-address=preserve`。
