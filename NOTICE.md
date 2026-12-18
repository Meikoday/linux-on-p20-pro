# 📢 声明与第三方说明

## 🧪 实验与学习用途

本项目是一个个人技术实验与开源学习项目，主要面向设备研究、Linux 移植学习、内核编译实践和爱好者交流。项目不提供生产级/商业级支持、服务等级承诺（SLA）或任何明示/暗示担保，刷机与使用风险由操作者自行承担。详见 [`DISCLAIMER.md`](DISCLAIMER.md)。

## 📄 许可证结构

- [`LICENSE`](LICENSE)：GPL-2.0 完整原文（未修改）
- 项目自有脚本、文档、overlay、portal 等：**GPL-2.0-only**
- `kernel/` 中的 Huawei Linux 4.9.148 源码：**GPL-2.0**（未修改的上游 GPL 源码）
- `scripts/patches/` 中的内核补丁：**GPL-2.0**
- Debian、Docker、containerd、libvirt、QEMU、Chromium、BusyBox、systemd、NetworkManager 等：各自原始许可证

详细说明见 [`LICENSING.md`](LICENSING.md)。实验学习用途声明不限制 GPL-2.0 授予的权利。

## 🏢 非关联声明

本项目为独立的非官方社区项目，与华为、Google、Debian、Broadcom、Docker、libvirt、QEMU、Chromium 等官方无隶属、合作、赞助或背书关系。

## 📦 未包含内容

- Huawei 原厂固件、stock `vbmeta`、stock boot/recovery 镜像及专有二进制文件
- 设备序列号、真实 WiFi 配置、root 密码、SSH 私钥等个人敏感信息
- 约 2.58 GB 的 Debian userdata 镜像（含真实 `config.ini` 时不应公开分发）

## ⚖️ 合规与安全

- 使用者应自行从合法来源获取固件与源码，并遵守适用法律法规
- 仅在合法拥有或获得明确授权的设备上使用
- 零售版 Kirin 970 HEE/EL2 固件限制 `/dev/kvm` 使用；Docker 与 QEMU TCG/libvirt 是本项目支持的虚拟化路径
- 分发修改后的内核或补丁时，请遵循 GPL-2.0 的完整对应源码提供义务
