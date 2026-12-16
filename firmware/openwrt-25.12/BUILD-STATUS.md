# OpenWrt 25.12 EA3500 构建记录

最后复查：2026-12-16（UTC）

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

## 完整功能候选与当前 Actions 状态

截至 2026-12-15 UTC，完整候选 run [#49545480767](https://github.com/sdzbzyh/EA3500/actions/runs/49545480767) 已 `completed / success`。固定 OpenWrt source、五个 pinned feeds、首启默认配置、`make defconfig`、源码下载、完整构建、镜像/manifest/仓库检查及 artifact 上传全部通过。产物为 `ea3500-openwrt-25.12-full-candidate-c889da7a18b74eee6a966f17df0211121cd5948f`，24,989,220 bytes，Actions 页面保留 14 天；包含目标输出、SHA-256、feed revisions 和生成的 APK distribution feed 配置。workflow 检查 EA3500 factory image 小于等于 20 MiB，并在设备 manifest 中确认 APK、LuCI package manager、简体中文翻译、ip-bridge、MWL8K firmware。用户已刷入最新产物并提交设备输出：运行 revision 与 pinned OpenWrt 短 hash 匹配；overlay 可用约 6.7 MiB；七类 APK feeds 全部 `apk update` 成功、索引 9,931 包；DSA/VLAN 基础和 1 Gbps LAN/WAN 链路有证据。两频 AP `up=true` 且 AP firmware 已加载，但实际 client traffic 尚未测。Linux 6.12 MWL8K 源码核对发现：驱动不填 `wiphy->available_antennas_*`，所以 `iw phy` 的 0/0 不是物理天线探测；主线对所有卡硬编码 RX `0x3` / TX `0x7`，命令被拒时仍继续初始化。进一步原厂 rootfs 审计确认 EA3500 2.4 GHz 启动脚本为主 TX `txantenna 5`、RX enum `rxantenna 3`、禁用 `3x3rate`；公开 Marvell v5 映射表证明 RX enum 3 对应 ABC/RX mask `0x7`。随附 FCC/CE 2.4 GHz channel tables 的 `txantenna2` 字段全为 `0x0505`。本地 opt-in patch 已更新为 3RX/2TX 和 TX2 action 3 实验，但未包含在已触发 Actions runs 中，构建与实机验证尚待。两个 feed 浅克隆修复已推送；独立实验 run [#49692712696](https://github.com/sdzbzyh/EA3500/actions/runs/49692712696) 与完整候选 run [#49692712679](https://github.com/sdzbzyh/EA3500/actions/runs/49692712679) 均已通过 feeds/source 下载并进入固件编译，尚无最终结果。后续实现的 2.4 GHz profile build [#49696424050](https://github.com/sdzbzyh/EA3500/actions/runs/49696424050) 因新提交取代旧 pending run 而取消；此前提交版本的 profile build [#49696613021](https://github.com/sdzbzyh/EA3500/actions/runs/49696613021) 为 pending，完整候选 [#49695213544](https://github.com/sdzbzyh/EA3500/actions/runs/49695213544) 也 pending；它们不含本地最新 RX mask/TX2 修正。当前修正尚未触发 Actions。MWL8K 两补丁仍是 opt-in，未设备实测，不得宣称收益。启动命令行仍含旧厂商 MTD/JFFS2 参数，尚未触及 U-Boot/分区，也不属于当前性能适配实现。

旧 GUI baseline run [#49543430969](https://github.com/sdzbzyh/EA3500/actions/runs/49543430969) 最终在 firmware build 步骤失败；该版本即使构建成功也仅包含 LuCI 与 `ip-bridge`，不是当前完整候选。请勿使用该 run 的任何残留输出替代 full-candidate artifact。

完整候选选择 LuCI package manager、APK/mBed TLS、简体中文翻译和首次启动 UCI 默认语言、五个固定 commits 的 OpenWrt feeds、USB mass-storage/ext4/block-mount、DSA bridge 工具；不应用双 CPU 实验 patch。原厂组件评估记录在 [`closed-source-components-zh.md`](../../docs/closed-source-components-zh.md)：上游 MWL8K 当前作为基线；用户确认最终仓库私有且构建仅用于这一台设备，后续会继续检查原厂驱动、固件、校准表的兼容性与实际收益，不因闭源/隐私顾虑预先排除。

构建验证只证明 image/manifest/仓库配置通过，不等于实机已经验证在线 feed 签名更新、安装/卸载、无线、USB extroot 或稳定性。设备只有 64 MiB NAND、双槽各 20 MiB（4 MiB kernel + 16 MiB UBI/rootfs）和 64 MiB RAM；overlay 余量有限。用户已经刷入，因此接下来的工作是先收集只读信息、验证 LAN/LuCI/APK feed，再逐步做无线、各端口与 USB 测试；暂不再次刷写、重启到另一槽或改 U-Boot/分区。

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

## 当前下一步：验证构建并完善可证实的下游差异

1. 最新查询：旧实验 [#49692712696](https://github.com/sdzbzyh/EA3500/actions/runs/49692712696) 与完整候选 [#49692712679](https://github.com/sdzbzyh/EA3500/actions/runs/49692712679) 仍在运行；含最终 profile guard 的实验 [#49696613021](https://github.com/sdzbzyh/EA3500/actions/runs/49696613021) 与完整候选 [#49695213544](https://github.com/sdzbzyh/EA3500/actions/runs/49695213544) 为 pending，尚无结果；较早 profile run #49696424050 已由后续 run 取代并取消。后续需确认最终构建/镜像检查。
2. 原厂无线 profile 语义已按 rootfs 与 Marvell v5 源码交叉校正：2.4 GHz 主 TX mask `0x5`、RX mask `0x7`（原厂 `rxantenna 3` 是 ABC enum）、`3x3rate=0`，以及来自功率表的 TX2 action 3 / mode `0x0505`。本地 opt-in patch 仅在 EA3500 AP firmware、2.4 GHz radio 且 firmware capability 同时包含 RX `0x7`、TX `0x5` 时设置上述主/辅助 TX 与 3RX/2TX HT advertisement，并在信道切换后重发 TX2 值；5 GHz 不动。当前这份改进 patch 尚未进入远端 Actions 或设备测试；两份补丁已在 Linux stable v6.12.121 的精确 `mwl8k.c` 上按序应用并通过离线一致性测试，仍需 OpenWrt source-tree dry-run、实际编译和设备验证。
3. bridge-netfilter 对照已完成：原厂关闭的桥接过滤在 OpenWrt sysctl/内核默认值中已关闭，无需下游改动。原厂 QoS 默认也关闭，HTB/SFQ 仅是可选整形，不作为加速移植；继续从原厂无线设置和网口路径寻找尚未被主线覆盖的性能差异。
4. 所有性能/稳定性收益均需可重复的 A/B 测试证据。当前没有第二无线链 mask、CPU port 6、QoS 或 GPIO 改动进入默认镜像。继续避免修改 U-Boot、分区或设备数据。
