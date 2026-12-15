# OpenWrt 25.12 EA3500 构建记录

最后复查：2026-12-15（UTC）

## 固定源码

- 项目：`openwrt/openwrt`
- 分支：`openwrt-25.12`
- 提交：`efb7da7b6ce701bfc4230a4bf576e9fa060925cc`
- `target/linux/kirkwood/Makefile` 指定 Linux 6.12。

源码树曾在临时目录检出用于核对及应用 patch dry-run；第三方 OpenWrt 源码不复制进本备份仓库。后续可按 [`README-zh.md`](README-zh.md) 的 clone/checkout 命令精确恢复。

## 构建尝试与当前结论

本轮实际补工具并推进了一步，不再仅停留于依赖清单：

- 从 GitHub 上游源码编译 ncurses 6.4 和 GNU awk 5.1.60；ncurses 头文件/库已供本 sandbox 的 OpenWrt host checks 使用，gawk 由临时 PATH 提供。GNU awk 完整文档目标因缺少 `makeinfo` 未完成，但 `gawk` 可执行文件已构建并安装到临时工具目录。
- 为 `make defconfig` 检查另建了**仅可响应 `--version`、拒绝其他操作**的临时 `rsync` 和 `file` 检查 shim。它们不是这些程序的实现，也不支持构建/文件操作；不能用于 `make` 固件编译。用这些有明确限制的 shim 仅跨过依赖存在性探测后，`make defconfig` 成功，归一化配置确认仍选择 `kirkwood/generic/linksys_ea3500`，并保留 MWL8K/WPA/USB 包。检查后已删除 shim 及 OpenWrt host-bin 中指向 shim 的软链接，没有把假实现留作后续构建依赖。
- 随后执行 `make -j2 target/linux/compile`，再以 `-j1 V=s` 重试。目标内核所需 `linux-6.12.121.tar.xz` 不在缓存，构建工具尝试的 kernel.org/OpenWrt 镜像均因本 sandbox 的出站网络限制失败。故**内核、DTB、toolchain、固件均未编译或打包**。

因此，OpenWrt `.config` 已经过 `make defconfig`，但整个固件仍未独立编译成功。当前主要阻塞转为获取内核及后续工具链/包源码；不能把临时 `file`/`rsync` shim 当作已满足真实构建依赖，也不能把归一化 `.config` 或任何临时文件当作固件。

## 已完成的可复查验证

1. **配置检查**：确认默认 seed 选择 `kirkwood/generic/linksys_ea3500`，包含 MWL8K 驱动/固件、WPA 和 USB 存储包；实验 bonding 不在默认配置中，也没有固定 FCC/US 国家码。
2. **上游补丁检查**：`ea3500-dual-cpu.patch` 已针对固定版本真实 EA3500 DTS 执行 `patch --dry-run -p1`，应用位置成功。只验证文本补丁可应用，不代表 DTS schema 或内核能编译。
3. **实验隔离检查**：确认实验补丁只改 EA3500 DTS 的 CPU port 6 / `eth1`，不修改 NAND 分区、U-Boot 环境、rootfs 边界、syscfg 或设备数据。
4. **rootfs 取证归档检查**：主/备用 JFFS2 的版本、文件数及关键无线文件尺寸记入 [`vendor-rootfs-inventory.csv`](../../docs/vendor-rootfs-inventory.csv)。未把提取出的原厂可执行文件、专有驱动/固件或每设备配置复制进仓库。
5. **数据完整性审计**：`python3 tools/audit_backup.py` 对当前可用清单项和布局运行通过，但保留两条警告：主槽 uImage 载荷 CRC 不匹配；清单所列 `nand-full-64MiB.bin` 不存在。
6. **工作包自动检查**：`python3 tools/test_ea3500_firmware.py --openwrt-tree <OpenWrt-25.12-源码目录>` 通过；其中 patch 检查针对固定版本 DTS 执行 dry-run。
7. **仓库检查**：`git diff --check` 通过。

## 下一步的阻塞条件

在联网 Linux 构建机补齐上述 host dependencies 后，重新执行 `make defconfig`，检查归一化 `.config`，再分别构建：

- 官方单 CPU DSA baseline（生产候选）。
- 应用实验 patch + bonding package 的 dual-CPU variant（只供实验）。

两者都必须检查 factory 镜像内核 4 MiB 限制、UBI/rootfs 16 MiB 分区限制和 SHA-256。实验版还必须通过串口/TFTP 实机测试；本仓库不能代替设备上的 VLAN、CPU-link、吞吐、单链路故障和回退验证。
