# 🕒 自动 NTP 时间同步

系统已启用 `systemd-timesyncd`，并通过 `sysinit.target` 在开机时启动。

## ⚙️ 配置

`/etc/systemd/timesyncd.conf`：

```ini
[Time]
NTP=ntp.aliyun.com ntp1.aliyun.com
FallbackNTP=time.cloudflare.com pool.ntp.org
RootDistanceMaxSec=5
PollIntervalMinSec=32
PollIntervalMaxSec=2048
ConnectionRetrySec=15
SaveIntervalSec=60
```

如有需要，可将服务器替换为你偏好的 NTP 时间源。系统时区为 `Asia/Shanghai`（除非用户手动修改）；NTP 只负责校准系统时钟。

## 🚀 首次联网立即同步

当网络接口获得 IPv4 地址后，`/etc/NetworkManager/dispatcher.d/90-p20pro-ntp-sync` 会在 `up`、`dhcp4-change` 和 `connectivity-change` 事件中运行。它会执行 `timedatectl set-ntp true` 并重启 `systemd-timesyncd.service`，每次开机最多执行一次（标记文件：`/run/p20pro-ntp-sync.done`）。

`p20pro-wifi-connect.py` 在首次检测到 IPv4 后也会触发同一套一次性同步流程，作为 dispatcher 事件遗漏时的第二条保障路径。

## ✅ 验证

```bash
timedatectl
systemctl status systemd-timesyncd.service --no-pager
journalctl -u systemd-timesyncd.service -b --no-pager | tail -n 30
```
