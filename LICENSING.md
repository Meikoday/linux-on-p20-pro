# 📄 许可证说明

## 🧭 许可范围总览

| 范围 | 许可证 | 说明 |
| --- | --- | --- |
| 项目自有脚本、文档、overlay、portal 等 | **GPL-2.0-only** | 完整文本见 [`LICENSE`](LICENSE) |
| `kernel/` 中 Huawei Linux 4.9.148 源码 | **GPL-2.0** | 华为官方 GPL 发布源码，未修改；按原始许可证执行 |
| `scripts/patches/` 中的内核补丁 | **GPL-2.0** | 针对 Huawei GPL 内核源码的派生修改 |
| Debian 12、Docker、libvirt、QEMU、Chromium、BusyBox、NetworkManager、systemd 等 | **各自许可证** | 本项目不改变其原有许可证与版权 |
| Huawei 原厂固件、stock `vbmeta`、设备专有文件 | **不包含** | 请从合法来源自行获取并遵守其许可条款 |

## 🧩 为什么保留 GPL-2.0-only

- 内核源码与补丁基于 Huawei Linux 4.9.148 的 GPL-2.0 发布
- 为避免与上游 GPL 许可冲突，本项目不额外附加“禁止商用”“仅限个人使用”等限制
- “仅供实验与学习交流”属于项目定位与风险提示，详见 [`DISCLAIMER.md`](DISCLAIMER.md)，不限制 GPL-2.0 赋予使用者的权利
- 如果你将本项目用于生产或商业环境，请自行评估稳定性、合规性与安全性，并自行承担全部责任

## 📦 分发注意事项

1. 分发本项目或修改版本时，请保留 [`LICENSE`](LICENSE)、[`NOTICE.md`](NOTICE.md)、[`CONTRIBUTORS.md`](CONTRIBUTORS.md) 及相关版权/许可声明
2. 如分发修改后的内核或内核补丁，请按照 GPL-2.0 要求提供对应的完整源代码
3. 不要移除内核源码、Debian 软件包、Docker/libvirt/QEMU 等第三方组件中的原始版权与许可证声明
4. 不要在仓库中提交真实 `config.ini`、设备序列号、SSH 私钥、root 密码或原厂专有固件

## ✅ 许可证选择

本项目的自有代码与文档统一采用 **GPL-2.0-only**，与所依赖的 GPL-2.0 内核工作保持一致。完整许可证文本以 [`LICENSE`](LICENSE) 为准。
