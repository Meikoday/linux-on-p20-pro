# 📚 Huawei Linux 4.9.148 内核源码

本目录包含 V10 内核所基于的 **华为 Linux 4.9.148 GPL-2.0 内核源码**（未修改），为兼容 GitHub 单文件限制拆分为两个分片：

| 文件 | 大小 |
| --- | ---: |
| `kernel-huawei-4.9.148.tar.gz.part-aa` | 90,000,000 B |
| `kernel-huawei-4.9.148.tar.gz.part-ab` | 86,671,907 B |
| `SHA256SUMS` | 重组后完整 tar.gz 的 SHA256 |

## 🔗 重组与校验

```bash
cat kernel-huawei-4.9.148.tar.gz.part-aa kernel-huawei-4.9.148.tar.gz.part-ab > kernel-huawei-4.9.148.tar.gz
sha256sum -c SHA256SUMS
```

重组后 SHA256：

```text
96e20bbf927ea53d4e877c6ea8f0b4a516a523a82d3682214742fb00afc46308
```

## 📦 解压

```bash
mkdir -p ../kernel-huawei-4.9.148
tar -xzf kernel-huawei-4.9.148.tar.gz -C ../kernel-huawei-4.9.148
```

## 🩹 补丁

V10 的补丁位于 `scripts/patches/`：

- `bcmdhd-no-random-mac.patch`：修复 WiFi MAC 随机回退
- `0001-python3-cfc-generator.patch`：Huawei 构建脚本 Python 3 兼容

`scripts/build-v10-kernel.sh` 会在检测到原版随机 MAC 逻辑时自动应用 `bcmdhd-no-random-mac.patch`。

本目录源码为华为官方 GPL 发布版本；许可证与合规说明见根目录 `LICENSE` 与 `NOTICE.md`。
