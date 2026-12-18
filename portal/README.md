# 🖥️ Portal 与 Kiosk 源码

本目录包含只读状态面板、Chromium kiosk、Xorg fbdev、显示电源管理与启动辅助脚本。

## 📂 安装路径建议

| 源码 | 目标路径 |
| --- | --- |
| `server.py`、`index.html` | `/opt/yizhi-portal/` |
| `p20pro-power-manager.py`、`fbhold.py`、`display-on.py`、`grow-rootfs.sh`、`wait-kiosk.sh` | `/usr/local/bin/` |
| `*.service` | `/etc/systemd/system/` |
| `10-fbdev.conf`、`10-p20pro-power.conf`、`20-p20pro-input.conf` | `/etc/X11/xorg.conf.d/` |
| `10-root-lan.conf` | `/etc/ssh/sshd_config.d/` |
| `splash.fb.z` | `/usr/local/share/p20pro/splash.fb.z` |

## ⚙️ 启用服务

将上述文件安装到目标路径后，使用 `systemctl enable` 或等价的符号链接启用：

- `p20pro-power-manager.service`
- `yizhi-portal.service`
- `yizhi-kiosk.service`
- `xorg-fbdev.service`
- `fbhold.service`
- `yizhi-display-on.service`
- `yizhi-growfs.service`

> 🔐 `10-root-lan.conf` 为可选的局域网 root SSH 登录配置。启用前请设置强密码，并按需调整 `sshd_config`。

> 📝 当前 WiFi 连接服务位于 `debian12/overlay/`，本目录仅包含 Portal / Kiosk 相关文件。
