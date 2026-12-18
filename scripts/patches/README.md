# 🩹 内核补丁

在构建前将补丁应用到对应的 Huawei Linux 4.9.148 源码树：

| 补丁 | 作用 |
| --- | --- |
| `bcmdhd-no-random-mac.patch` | 修改 `drivers/huawei_platform/connectivity/bcm/wifi/device/dev_wifi.c`：当 NVE `MACWLAN` 缺失或无效时返回错误，而不是调用 `get_random_bytes()`，让 `bcmdhd` 回退到固件/NVRAM 默认 MAC |
| `0001-python3-cfc-generator.patch` | 修复 Huawei 构建脚本在 Python 3 环境下寻找 Python 2 `python` 解释器的问题 |

> ⚙️ `scripts/build-v10-kernel.sh` 会自动检测源码中的原版随机 MAC 回退逻辑，并应用 `bcmdhd-no-random-mac.patch`。

更多实现说明见 [docs/MAC_ADDRESS_FIX.md](../../docs/MAC_ADDRESS_FIX.md)。
