# 🔐 Wi-Fi 配置与热重载

创建 `/etc/p20pro/config.ini`（或在构建 `userdata` 时传入私有配置文件）：

```ini
WifiSSID=你的WiFi名称
WifiPassword=你的WiFi密码
```

配置要求：

- 路径：`/etc/p20pro/config.ini`
- 权限：`0600`
- 属主：`root:root`
- 配置键不区分大小写；解析器兼容首尾空白、简单引号、注释（`#` / `;`）以及 INI 节标题
- `WifiSSID` 不能为空

脱敏示例见 `examples/config.ini.example`。

## 🔄 重载与连接行为

`p20pro-wifi-connect.service` 每次开机都会启动并运行 `p20pro-wifi-connect.py`：

- 服务启动时读取 `/etc/p20pro/config.ini`
- 仅在内存中计算 SSID/密码的哈希，绝不把哈希或密码写入日志
- 即使 NetworkManager 已通过其他配置连接到网络并获得 IPv4，也会重新应用当前配置
- 每 10 秒重新读取配置文件；检测到变化后断开并连接到新网络
- 连接失败时每 15 秒重试一次
- 服务使用 `Environment=P20PRO_CONFIG=/etc/p20pro/config.ini`

常用检查命令：

```bash
systemctl status p20pro-wifi-connect.service --no-pager
journalctl -u p20pro-wifi-connect.service -b --no-pager | tail -n 40
nmcli -g GENERAL.CONNECTION device show wlan0
```

如需在不重启的情况下更换网络，编辑 `/etc/p20pro/config.ini` 后等待约 10 秒即可生效，也可以重启设备。切勿提交真实 `config.ini`。
