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

## 完整功能候选与当前 Actions 状态

截至 2026-12-15 UTC，完整候选 run [#49545480767](https://github.com/sdzbzyh/EA3500/actions/runs/49545480767) 已 `completed / success`。固定 OpenWrt source、五个 pinned feeds、首启默认配置、`make defconfig`、源码下载、完整构建、镜像/manifest/仓库检查及 artifact 上传全部通过。产物为 `ea3500-openwrt-25.12-full-candidate-c889da7a18b74eee6a966f17df0211121cd5948f`，24,989,220 bytes，Actions 页面保留 14 天；包含目标输出、SHA-256、feed revisions 和生成的 APK distribution feed 配置。workflow 检查 EA3500 factory image 小于等于 20 MiB，并在设备 manifest 中确认 APK、LuCI package manager、简体中文翻译、ip-bridge、MWL8K firmware。用户已刷入最新产物并提交设备输出：运行 revision 与 pinned OpenWrt 短 hash 匹配；overlay 可用约 6.7 MiB；七类 APK feeds 全部 `apk update` 成功、索引 9,931 包；DSA/VLAN 基础和 1 Gbps LAN/WAN 链路有证据。后续无线状态检查发现两频 AP `up=true` 且加载 AP firmware，但默认 SSID 为开放无加密、regdomain 为 `00`；用户应先设合法地区、WPA2-PSK/AES、关闭 WPS，再测客户端关联/双向流量。Linux 6.12 MWL8K 源码核对发现：驱动不填 `wiphy->available_antennas_*`，所以 `iw phy` 的 0/0 不是物理天线探测；主线对所有卡硬编码 RX `0x3` / TX `0x7`，命令被拒时仍继续初始化。两颗 AP firmware/interface 后续均成功启动，但实际 client traffic 尚未测。EA3500 下游实验补丁 `experimental/mwl8k-cap-derived-antennas.patch` 已对固定 Linux v6.12 `mwl8k.c` 做 dry-run。独立 opt-in workflow [#49691174866](https://github.com/sdzbzyh/EA3500/actions/runs/49691174866) 在 pinned feed 检出步骤失败，尚未到 kernel patch/build；Actions 日志下载遇 EOF，具体错误行不可得。已修正两个 build workflow：在固定 feed commit 不在 shallow clone 时加深 50 commits 再检出。此改动将重新触发独立实验及常规构建；补丁未纳入默认配置、未设备实测，不得宣称收益或刷入。启动命令行仍含旧厂商 MTD/JFFS2 参数，需只读评估；未写 U-Boot/分区。

旧 GUI baseline run [#49543430969](https://github.com/sdzbzyh/EA3500/actions/runs/49543430969) 最终在 firmware build 步骤失败；该版本即使构建成功也仅包含 LuCI 与 `ip-bridge`，不是当前完整候选。请勿使用该 run 的任何残留输出替代 full-candidate artifact。

完整候选选择 LuCI package manager、APK/mBed TLS、简体中文翻译和首次启动 UCI 默认语言、五个固定 commits 的 OpenWrt feeds、USB mass-storage/ext4/block-mount、DSA bridge 工具；不应用双 CPU 实验 patch。闭源组件评估记录在 [`closed-source-components-zh.md`](../../docs/closed-source-components-zh.md)：原厂驱动 ABI 不匹配且无可验证再分发许可，因此未盲目移植；使用上游 MWL8K 路线。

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

## 当前下一步：刷后只读验收

用户报告 full-candidate 已刷入。下一步先用网线接 EA3500 的 LAN 口，从 LAN 客户端查看 LuCI（默认应为 `http://192.168.1.1`）；如能登录，立即设置唯一强 root 密码、选择实际部署地区并确认界面为简体中文。不要从 WAN 暴露 LuCI/SSH，不要启用 WPS。然后通过 LAN SSH/串口采集脱敏的 board、启动参数、MTD、overlay 空间、APK feeds 更新、DSA 端口/VLAN、MWL8K 无线状态与内核日志，作为新的首启记录。

先执行只读检查及 `apk update`（仅刷新索引，不安装包）；检查更新成功且 `/overlay` 有余量之前，不进行软件包安装，不配置 USB extroot、不跨槽重启、不再刷写。观察之前记录到的 `RF_ANTENNA` / `NVMEM` 无线警告是否仍出现。用户反馈日志并确认 LAN、Wi-Fi 和实际仓库工作后，再安排小步功能测试。

设备主槽备份仍有 uImage payload CRC 不匹配且完整 ECC-corrected NAND dump 缺失；`fw_printenv` 配置也未确认。不要运行 `fw_setenv`，不要保存 U-Boot 环境、改分区或盲目重刷。双 CPU 变体仍须独立构建和验收，不可混入当前默认固件或宣称有性能收益。
