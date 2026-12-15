# OpenWrt 25.12 EA3500 构建记录

最后复查：2026-12-15（UTC）

## 固定源码

- 项目：`openwrt/openwrt`
- 分支：`openwrt-25.12`
- 提交：`efb7da7b6ce701bfc4230a4bf576e9fa060925cc`
- `target/linux/kirkwood/Makefile` 指定 Linux 6.12。

## 构建结果

**官方 EA3500 baseline 已通过 GitHub Actions 独立构建。**

- Workflow run：[#49512421700](https://github.com/sdzbzyh/EA3500/actions/runs/49512421700)，运行状态 `completed / success`。
- 构建代码提交：`f09a12c310559de43bc8b364e61f4d7979420674`（本仓库当前分支）。
- 成功步骤：Ubuntu 24.04 host dependencies、固定 OpenWrt 源码检出、`make defconfig`、`make download -j2`、`make -j2 V=s`、EA3500 镜像文件名检查与 SHA-256 生成、Actions artifact 上传。
- artifact：`ea3500-openwrt-25.12-f09a12c310559de43bc8b364e61f4d7979420674`，大小 23,475,568 bytes，保留 14 天。请从上面的 Actions run 页面下载 **Artifacts**。其中包含 Kirkwood generic 输出与 `ea3500-images.sha256`；未发布为 Release，也未提交到 Git。
- Workflow 有一条非阻塞 Node.js 20 弃用 annotation：当前使用的 checkout/upload-artifact v4 由 runner 强制运行在 Node.js 24；整个 job 仍 `success`。后续维护 workflow 时可升级到官方 v7 actions 消除该提示。
- Arena sandbox 本身仍因 OpenWrt/kernel 源码镜像出站限制而无法完成同一编译。尝试从 Actions 下载 artifact 时，GH CLI 重定向到 sandbox 不可访问的临时 blob 存储域名，故镜像未复制回本地 workspace；Actions 上传成功，artifact 可从 GitHub 页面取回。

这证明固定源码/config seed 能在标准 Linux 构建环境中完成正式 OpenWrt 构建流程。它**不代表** EA3500 实机已测试或固件可安全刷写。这个已刷入的旧 artifact 是 headless 单 CPU DSA baseline：用户串口确认 `uhttpd` 和 `/www/cgi-bin/luci` 均缺失，浏览器管理页不可用；这是我没有选择 LuCI feed/package 的构建配置遗漏。

## GUI 候选重建

已修改配置种子与 Actions workflow：先更新 pinned `openwrt-25.12` LuCI feed，再选入 `luci` Web UI 和 `ip-bridge` DSA VLAN 查看工具，并用 Actions 的 `Verify and checksum` 步骤及镜像尺寸检查验收。新候选仍是官方单 CPU DSA；不应用 dual-CPU 实验 patch。此版本尚未完成构建，不能把旧 headless artifact 当作 GUI 镜像，也不要再次刷入任何 factory 文件。候选构建成功后仍需根据当前设备已经迁移到新布局的事实，单独确认同布局升级/安装路径。

## 之前的本地构建尝试

- 在本地 sandbox 从 GitHub 上游源码编译 ncurses 6.4 和 GNU awk 5.1.60；GNU awk 的文档目标因缺少 `makeinfo` 未完成，但可执行文件已安装到临时工具目录。
- 为 `make defconfig` 存在性探测临时创建了仅响应 `--version`、拒绝实际操作的 `rsync` 和 `file` shim；仅用其跨过探测后 `make defconfig` 成功并确认 EA3500 目标/包选择。检查后已删除 shim 与 staging 链接，不留作真实构建依赖。
- 本地 `make -j2 target/linux/compile` 及 `-j1 V=s` 重试失败于下载未缓存的 `linux-6.12.121.tar.xz`，因为 sandbox 不允许连接 kernel.org/OpenWrt 镜像。此限制由 GitHub Actions runner 规避。

## 已完成的可复查验证

1. 默认 seed 选择 `kirkwood/generic/linksys_ea3500`，包含 MWL8K 驱动/固件、WPA 和 USB 存储；实验 bonding 不在默认配置中，也没有固定 FCC/US 国家码。
2. `ea3500-dual-cpu.patch` 针对固定版本真实 EA3500 DTS 执行 `patch --dry-run -p1` 成功；仅代表文本补丁可应用，不代表 DTS/内核已编译。
3. 实验补丁只改 EA3500 DTS 的 CPU port 6 / `eth1`，不修改 NAND 分区、U-Boot 环境、rootfs 边界、syscfg 或设备数据。
4. 原厂 rootfs 版本、文件数及关键无线文件摘要记录在 [`vendor-rootfs-inventory.csv`](../../docs/vendor-rootfs-inventory.csv)；没有复制原厂可执行文件、专有驱动/固件或每设备配置到仓库。
5. `python3 tools/audit_backup.py` 对现有清单项和布局通过，但保留警告：主槽 uImage payload CRC 不匹配；清单中的 `nand-full-64MiB.bin` 缺失。
6. `python3 tools/test_ea3500_firmware.py --openwrt-tree <OpenWrt-25.12-源码目录>` 通过。
7. Workflow YAML、内嵌 shell 语法、`git diff --check` 和本地工作包一致性检查通过。

## 下一步

- 从 Actions artifact 下载镜像和 SHA-256 清单，独立复核文件名、镜像类型、哈希以及内核/rootfs 分区尺寸，再决定是否进行仅 RAM 的串口/TFTP 启动。
- 实机前先解决主槽备份 payload CRC 警告，取得完整 ECC-corrected NAND 备份，并验证串口/TFTP 救援与原厂恢复流程。
- RAM 启动先验收默认 baseline 的 radio 校准、地区/功率、端口/VLAN、USB、重启与稳定性；目前没有刷写或实机验证。
- 双 CPU 变体仍须单独构建并经串口/TFTP 验收端口映射、LAN/WAN 隔离、故障回退、吞吐及长时间稳定性，不可混入默认固件或宣称性能增益。
