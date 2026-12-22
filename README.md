# Linksys EA3500 固件取证与适配

> **[最新联合推进与迁移](docs/联合推进与迁移.md)**：#50259969692 已在第一槽 NAND 实测。新版 #50456655891 集成时区、诊断和版本追踪，未实机验收。新版本不自动更新设备。

> **[历史联合开发版与台架操作](docs/联合验收.md)**：`4574fa2` 改动启动与升级流程，RAM 已首启，NAND 未验收，不用于刷写。

> **[历史候选交付与验收清单](docs/候选交付.md)**：#50224497553 已通过 30 分钟 RAM 观察。双侧隔离、该版 NAND 和三方性能尚未验收，不直接刷写。

> **[继续开发请先读沙箱回收后交接记录](docs/续接工作.md)**：构建编号、串口故障、复测脚本及 RAM 镜像使用边界。
>
> **2026-12-21 主机复核**：归档构建 #50473305650 的 RAM/NAND 成对 ZIP 已按 GitHub API 摘要完成本地验证；复核器现可对不在当前 Git 克隆中的历史提交，使用 Actions `head_sha` 安全匹配。完整主机回归 `sh tools/recheck_ea3500.sh` 通过；备份审计仍保留已知主槽载荷 CRC 不符及完整 NAND dump 缺失警告。此结果不等于 NAND 获准刷写，也不替代隔离、无线、长期稳定性和性能实机验收；本轮未写入设备或触发新构建。

仓库保存 EA3500 原厂 NAND 分区备份、串口日志及一次旧版 OpenWrt 临时启动记录。经过进一步上游检索，当前适配基线已改为 **OpenWrt 25.12 官方 `linksys_ea3500` 设备 profile**，而不是备份/测试用的 OpenWrt 23.05.5 initramfs。

## 历史基线（以下为早期移植记录，当前状态以候选交付为准）

- OpenWrt 上游 25.12 为 EA3500 提供了专用 Kirkwood profile（Linux 6.12），包含 MWL8K 无线驱动及固件依赖、WPA、GPIO 和 Marvell DSA 交换机支持。
- 原设备日志中的 `11ab:2a41`、`11ab:2a42` PCI 无线设备由 MWL8K 驱动支持。旧版临时镜像未出现 Wi-Fi 驱动，不能据此断定新 profile 不支持无线。
- 官方 profile 使用 4 MiB 内核和槽内 +4 MiB rootfs；仓库中的原厂备份/U-Boot 启动参数仍体现旧的 3 MiB 布局。用户已刷入 factory 并报告新内核、MTD/UBI 分区成功启动；但当前 `/etc/fw_env.config` 缺失，尚未只读确认 `nandboot`/`altnandboot` 及冷启动回退。**不要普通 sysupgrade、不要盲写启动环境或再次刷写。**
- 25.12 配置种子和适配/安全步骤见 [`firmware/openwrt-25.12/README-zh.md`](firmware/openwrt-25.12/README-zh.md)、[`ea3500.config.seed`](firmware/openwrt-25.12/ea3500.config.seed)；GitHub Actions 构建说明见 [工作流说明](docs/github-actions-build-zh.md)。此前成功构建并已启动的 artifact 未包含 LuCI（用户已在串口确认 `uhttpd`/LuCI 缺失）；已补上 LuCI feed 与配置，GUI 候选镜像待重新构建和容量验收。首启结论见 [脱敏记录](docs/first-boot-validation-zh.md)。
- 原厂 JFFS2 rootfs 已离线解构；主/备用系统版本不同；原厂 Wi-Fi 使用旧私有驱动和 FCC/CE 区域表。历史 OpenWrt 还证实原厂用 CPU port 5 承载 LAN VLAN、port 6 承载 WAN VLAN；已准备非默认的双 CPU 链路实验补丁。拆解结论见 [`原厂 rootfs 适配分析`](docs/vendor-rootfs-analysis-zh.md)，实验详情见 [`双 CPU 链路实验`](firmware/openwrt-25.12/experimental/README-zh.md)。
- 分区审计还发现主槽备份载荷 CRC 与 uImage 头不匹配，清单所列完整 64 MiB dump 缺失。迁移前需重新做 ECC 修正读取并准备串口/TFTP 救援。

## 只读复核

```sh
python3 tools/audit_backup.py
```

这只检查仓库文件和布局，不会验证设备 Wi-Fi，也不会写 flash。
