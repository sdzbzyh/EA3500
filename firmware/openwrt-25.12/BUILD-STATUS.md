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

截至 2026-12-15 UTC，完整候选 run [#49545480767](https://github.com/sdzbzyh/EA3500/actions/runs/49545480767) 已 `completed / success`。固定 OpenWrt source、五个 pinned feeds、首启默认配置、`make defconfig`、源码下载、完整构建、镜像/manifest/仓库检查及 artifact 上传全部通过。产物为 `ea3500-openwrt-25.12-full-candidate-c889da7a18b74eee6a966f17df0211121cd5948f`，24,989,220 bytes，Actions 页面保留 14 天；包含目标输出、SHA-256、feed revisions 和生成的 APK distribution feed 配置。workflow 检查 EA3500 factory image 小于等于 20 MiB，并在设备 manifest 中确认 APK、LuCI package manager、简体中文翻译、ip-bridge、MWL8K firmware。用户已刷入该候选并提交设备输出：运行 revision 与 pinned OpenWrt 短 hash 匹配；overlay 可用约 6.7 MiB；七类 APK feeds 全部 `apk update` 成功、索引 9,931 包；DSA/VLAN 基础和 1 Gbps LAN/WAN 链路有证据。两频 AP `up=true` 且 AP firmware 已加载，但实际 client traffic 尚未测。Linux 6.12 MWL8K 源码核对发现：驱动不填 `wiphy->available_antennas_*`，所以 `iw phy` 的 0/0 不是物理天线探测；主线对所有卡硬编码 RX `0x3` / TX `0x7`，命令被拒时仍继续初始化。原厂启动脚本确认 2.4 GHz 主 TX `txantenna 5`、RX enum `rxantenna 3`、禁用 `3x3rate`；公开 Marvell v5 映射表将 RX enum 3 对应 ABC/RX mask `0x7`。更进一步，两份原厂 `ap8x.ko` 反汇编确认 `wlFwApplySettings` 以 action 1、2、3 调用 `wlFwSetAntenna`，action 3 从对象偏移 `0x130` 所指数据读取两个字节并写入 RF_ANTENNA mode（结合表布局及公开 loader 映射，符合 TX2 值语义），且调用位于常规 TX-power 设置之后；与两槽 FCC/CE 表每信道均为 `0x0505` 相互印证。这里只能证明原厂驱动路径，不能推出 MWL8K 配套 AP firmware 兼容。修正已记录于提交 `22b019d` 并推送。修正版 opt-in 实验 [#49698502145](https://github.com/sdzbzyh/EA3500/actions/runs/49698502145) 与完整候选 [#49698502153](https://github.com/sdzbzyh/EA3500/actions/runs/49698502153) 已均为 `completed / success`，head SHA 均为 `22b019d3ad4a0c403a42b0404771db28491422f2`；job 中源码/feeds 获取、配置、源码下载、完整构建、输出验证与 artifact 上传各步骤全部成功。Artifacts 分别为 `ea3500-mwl8k-2tx-profile-experiment-22b019d3ad4a0c403a42b0404771db28491422f2`（24,988,860 bytes，SHA-256 `a8c38e2e7f2fc544b758164313a18bd7334a06d0b4993c756aa960e297399ad1`）和 `ea3500-openwrt-25.12-full-candidate-22b019d3ad4a0c403a42b0404771db28491422f2`（24,991,555 bytes，SHA-256 `9f2631f286ae124a132ab17bce2545885e39fae713e1549d54e7a6838e701e64`），Actions API 显示均未过期，保留至 2026-12-30。旧 run [#49692712696](https://github.com/sdzbzyh/EA3500/actions/runs/49692712696) 与 [#49692712679](https://github.com/sdzbzyh/EA3500/actions/runs/49692712679) 现也已成功，但不含修正版；较早 #49696424050、#49696613021、#49695213544 均已取消。尝试下载本轮两个新 artifacts 均在重定向 Azure blob 传输时以 EOF 失败，因此尚未本地检查镜像内容。Actions 构建成功不代表新镜像已设备验证；当前没有新的射频验证。MWL8K 两补丁仍为 opt-in，未设备实测，不得宣称收益。启动命令行仍含旧厂商 MTD/JFFS2 参数；没有触及 U-Boot、分区或设备数据。

旧 GUI baseline run [#49543430969](https://github.com/sdzbzyh/EA3500/actions/runs/49543430969) 最终在 firmware build 步骤失败；该版本即使构建成功也仅包含 LuCI 与 `ip-bridge`，不是当前完整候选。请勿使用该 run 的任何残留输出替代 full-candidate artifact。

完整候选选择 LuCI package manager、APK/mBed TLS、简体中文翻译和首次启动 UCI 默认语言、五个固定 commits 的 OpenWrt feeds、USB mass-storage/ext4/block-mount、DSA bridge 工具；不应用双 CPU 实验 patch。原厂组件评估记录在 [`closed-source-components-zh.md`](../../docs/closed-source-components-zh.md)：上游 MWL8K 当前作为基线；已恢复基于原厂静态证据的 2.4 GHz 天线策略实验，但不包含旧闭源模块本体。

新的集成实验 workflow [#49731308206](https://github.com/sdzbzyh/EA3500/actions/runs/49731308206) 已 `completed / success`（head `4ebee2ef3a371dc8e891e4247ef68637ae030ef0`，51m45s）。完整功能配置、两份 MWL8K patch、CPU port 6 DTS patch、源码下载、OpenWrt 编译、镜像/包清单检查和 artifact 上传全部成功；workflow 确认 factory image 不超 20 MiB，manifest 包含 LuCI package manager、中文、APK、MWL8K firmware、`ip-bridge` 与 `kmod-bonding`。Artifact `ea3500-integrated-full-cpu6-mwl8k-experiment-4ebee2ef3a371dc8e891e4247ef68637ae030ef0` 大小 25,216,609 bytes，Actions API digest `sha256:ba4145d77ac067f92d31bfc6b607f4137fe1e8cfd399f458ad20b96fbe6f0e68`，保留至 2026-12-30。artifact 下载仍受 sandbox→Azure blob `EOF` 阻挡，本地尚未展开检查。重复触发的等价 run #49731332091 已取消。该镜像只纳入 `kmod-bonding`，不创建 bond、不切换 LAN/WAN；OEM `ap8x.ko`/功率表没有复制进来，只有目前有证据的天线策略通过 MWL8K 移植。细节和边界见 [`集成实验镜像说明`](experimental/INTEGRATED-EXPERIMENTS-zh.md)。

等待编译期间对 OpenWrt 锁定版 DTS 做了零 fuzz dry-run；Linux v6.12.121 源码显示 DSA 核心有 conduit 切换 API，但 mv88e6xxx ops 未注册 `port_change_conduit`。88E6171 的 Global2 地址会启用 common driver 的 LAG 回调；这仍不证明实际 CPU-port bond/流量路径，需设备验证。

构建验证只证明 image/manifest/仓库配置通过，不等于实机已经验证在线 feed 签名更新、安装/卸载、无线、USB extroot 或稳定性。设备只有 64 MiB NAND、双槽各 20 MiB（4 MiB kernel + 16 MiB UBI/rootfs）和 64 MiB RAM；overlay 余量有限。用户已经刷入，因此接下来的工作是先收集只读信息、验证 LAN/LuCI/APK feed，再逐步做无线、各端口与 USB 测试；暂不再次刷写、重启到另一槽或改 U-Boot/分区。

## 64 MiB RAM OOM 日志与修复

用户提供的脱敏日志表明，sysupgrade 成功写入 kernel2/rootfs2、随后从 kernel2 校验并启动；因此本次不是刷写失败。Watchdog 的 `CARDRESET` 提示和 ramdisk 阶段 `/dev`、`/tmp` busy 卸载提示没有阻止升级。当前运行镜像显示 `r0-efb7da7`，`/proc/swaps` 为空；这是尚未包含 zram 的旧镜像状态，不是新修正版的实测结果。用户随后报告在当前固件上低负载实测 LAN/WAN 和两个 Wi-Fi 频段均正常；这确认基本连通性，但不是吞吐、长时间稳定性或启动 OOM 的通过证明。

OOM 日志（启动约 50 秒）进一步表明：`hostapd` 在处理 order-0 的文件页缺页时触发 global OOM；OOM 选择杀死的 `mac80211.sh` 只有约 868 KiB anon RSS，不能据此认定它是内存消耗大户。触发点不是 RAM 已完全耗尽：当时仍有 25,180 KiB free，但同时报告 watermark boost 18,432 KiB、min 26,624 KiB、low 28,672 KiB、high 30,720 KiB，且没有 swap。故应优先追查内核分配水位/boost与 64 MiB 低内存配置的交互；目前不能把问题简单归因为 APK 并发，也不能声称 zram 一定解决。`mac80211.sh` 被杀后，稍后两个 AP 接口都进入 bridge forwarding，但这只证明接口/桥接状态，不能证明无线客户端和流量可用。另一次启动的 APK OOM 是独立的内存压力证据。

为缓解匿名用户态页占用，配置种子新增 OpenWrt `zram-swap` 包，并在首启启用默认压缩 swap（约检测 RAM 的一半，按需分配），三个 image workflow 对包清单/seed 作检查。需待新默认与集成镜像构建通过后再计划验证；不能把 zram 当成已经验证的根因修复。目前没有执行重刷，保持设备当前可启动状态。

## zram 修正版的三种构建产物（head `56d92775cf84dd988a6282c6633633ad71101614`）

三个 Actions run 均 `completed / success`；OpenWrt 编译、镜像限额、manifest 和 artifact 上传步骤全部通过。三者均包含 `zram-swap`，并由首启默认脚本启用 swap；factory image 均通过 20 MiB 槽位上限检查。Artifacts 预计保留至 2026-12-30，**均未做设备测试，也不能据此判定 OOM 已修复**。

| 类型 | Actions run / artifact | 主要差异 | artifact 大小 |
|---|---|---|---:|
| Full-feature baseline | [#49750742179](https://github.com/sdzbzyh/EA3500/actions/runs/49750742179) · `ea3500-openwrt-25.12-full-candidate-56d92775cf84dd988a6282c6633633ad71101614`（ID `16982845921`） | 标准完整功能 + zram；不含 CPU6 DTS 实验及 EA3500 天线实验 patch | 25,057,450 bytes |
| MWL8K experiment | [#49750742181](https://github.com/sdzbzyh/EA3500/actions/runs/49750742181) · `ea3500-mwl8k-2tx-profile-experiment-56d92775cf84dd988a6282c6633633ad71101614`（ID `16980581116`） | 在完整功能/zram 上加入 MWL8K capability 和 EA3500 2.4 GHz 2TX profile patch；不含 CPU6 | 25,055,864 bytes |
| Integrated experiment | [#49750742254](https://github.com/sdzbzyh/EA3500/actions/runs/49750742254) · `ea3500-integrated-full-cpu6-mwl8k-experiment-56d92775cf84dd988a6282c6633633ad71101614`（ID `16981650184`） | 同时加入 MWL8K 天线实验、CPU port 6 DTS patch 和 `kmod-bonding`；不自动创建 bond 或切换流量 | 25,283,280 bytes |

以上大小是打包后的 Actions artifact，不是 factory image 大小。注意：旧 integrated artifacts 只有 CPU port 6 和 `kmod-bonding`，没有建立 bond，不能用于 CPU-LAG 实测。

**新自动 bond 集成构建现已完成**：[run #49766887801](https://github.com/sdzbzyh/EA3500/actions/runs/49766887801) 为 `completed / success`，head `a98d34a6eea6ac3d8355bff9530072daec6f93f9`。DTS、MWL8K 与 mv88e6xxx patch apply、首启配置、源码下载、整镜编译、限额/manifest 检查和 artifact 上传步骤全部成功。新 artifact：`ea3500-integrated-full-cpu6-mwl8k-experiment-a98d34a6eea6ac3d8355bff9530072daec6f93f9`，ID `16987870747`，25,284,919 bytes，API digest `sha256:a2502a035ac905570b3177f0200d6006b366ddfe453cfca2cb067d0f23ca0fd3`，保留至 2026-12-30 10:29 UTC。manifest 检查包含 zram、bonding、MWL8K 等所需包；首启脚本创建 `bond0`（balance-xor，eth0+eth1），驱动 patch 编译通过。**CPU-LAG、MWL8K profile 与 OOM 效果仍未在此新 artifact 上实机验证。**

## 集成镜像两次启动日志（用户实机）

用户上传的升级/启动串口日志显示：sysupgrade 写入 kernel1 成功；后续两次 Linux 6.12.121 启动均完成 DSA tree setup，识别 88E6171；每次 `zram0` 在启动约 17–22 秒挂载约 26,620 KiB swap，之后两块无线 AP firmware 5.2.8.17 均加载，AP 接口进入 br-lan forwarding。日志中未见 OOM。一次启动在约 339 秒时执行有序 network shutdown 并重启；用户确认这是主动重启，不是设备自行重启。

这份日志**没有 `bond0`、`/proc/net/bonding` 或 DSA LAG 事件**，所以它不能验收 CPU bond。它对应的旧 integrated 变体只有 CPU6 DTS 与 bonding 包；新自动 bond artifact 在这份日志之后才完成构建。日志也没有 MWL8K 的 `EA3500 2.4 GHz profile: RX ... TX ... TX2 mode ...` 确认行；AP firmware 启动不等于特殊天线 profile 已生效。当前能确认的是 zram 启用、两次启动无 OOM 记录、两个 AP interface 桥接状态成立；客户端实际流量与 2.4 GHz profile 尚待验证。

用户确认约 339 秒后的有序重启是主动执行。随后提供的运行内存快照为 MemTotal 53,724 KiB、MemFree 17,492 KiB、MemAvailable 11,736 KiB；zram swap 使用 2,116/26,620 KiB，`mm_stat` 显示有约 1.97 MB 原始数据进入压缩设备；dmesg grep 未命中 OOM 或 MWL8K profile/TX2 确认信息。故 zram 确实活跃且该采样期间无 OOM，尚不足以证明持续高负载稳定；Profile 是否工作仍不明。

## 最新整合镜像刷写与启动日志（2026-12-16）

用户说明日志包含刷写过程以及其后的一次手动重启（日志另有 sysupgrade 正常完成后的自动重启）。刷写过程中，旧系统在 sysupgrade 阶段触发了真实 global OOM：日志显示 uhttpd、rpcd、urngd 等触发分配失败，内核先后杀死 hostapd、netifd 和 sysupgrade 进程；随后升级切入 ramdisk，明确打印 `sysupgrade successful` 并重启。故这次刷写最终成功，但 OOM 并未被 zram 实验消除（发生在新镜像启动之前）；尤其不能把进程被杀后仍继续到成功，推广为安全的刷写流程保证。

升级后两次启动都加载 Linux 6.12.121、zram 26,620 KiB，bonding 驱动均创建了 `bond0`，但 `/proc/net/bonding/bond0` 两次都报告 `round-robin`、MII down，且无 slave interface 条目；这不是可用的双 CPU bond。关闭网络期间内核又报告尝试移除 `-eth0` / `-eth1` 无效。实机日志反证了上一版首启配置的正确性：netifd UCI bonding 使用 `policy` 和 `monitor_interval`，上一版却写成内核 sysfs 名 `mode` 与 `miimon`，所以实际落回默认 round-robin、轮询为 0。已修正首启脚本及 workflow/test 校验为 `policy='balance-xor'` 和 `monitor_interval='100'`，需重建并安全评估后再刷；成员没有出现在运行时状态，原因尚不能仅凭这份日志定论，下一版必须先验收 `Slave Interface`、MII 状态及 DSA LAG 日志，未通过前不做 failover/吞吐测试。

用户随后刷入 UCI option name 修正版，并上传新串口日志。该次 sysupgrade 写入 kernel2/rootfs2 后成功结束，但新系统连续两次启动均在约 49 秒/39 秒触发 ARM NULL function pointer Oops 并 kernel panic，自动重启，故设备没有成功进入可用系统。启动时 `bond0` 两个成员 eth0/eth1 均已加入；随后 DSA worker 在 `dsa_switch_do_lag_fdb_add()` 通过空函数指针跳转（PC=0），调用链为 `dsa_port_bridge_host_fdb_add` → `dsa_user_switchdev_event_work`。源代码核对确认 v6.12.121 DSA core 无条件调用 `ds->ops->lag_fdb_add()`，但 mv88e6xxx ops 没有实现该回调；此前只加 `port_change_conduit` callback 却开放了 DSA conduit/LAG 路径，属于本项目 patch 的致命缺陷。此前的 LAG 候选因此明确标记为不可启动/禁止再刷；不要继续反复重启或在其上运行 sysupgrade。

安全启动候选 commit `87c6969` / run [#49962095207](https://github.com/sdzbzyh/EA3500/actions/runs/49962095207) 已构建成功：artifact `ea3500-integrated-safe-cpu6-mwl8k-no-lag-87c6969c2d077df2beea287e881562da8aa66e54`，打包大小 25,055,360 bytes，digest `sha256:09b464ab51338af44d6f6f258d1ef848706b40c8af55c0682447f0bc36e14632`。用户已从该最新安全候选启动并报告 uptime 约 10 min、load average 0.00/0.26/0.30，`/dev/zram0` swap 26,620 KiB、使用 1,596 KiB。后续 `ip link show` 显示 eth0 UP、eth1 管理状态 DOWN、br-lan UP，ethernet2 与两个 `phy*-ap0` 为 UP；无 `bond0` 符合 no-LAG 镜像预期，因此当前网络经 eth0 conduit 运行，第二 CPU path 未启用。用户 grep 未显示 Oops/panic；MWL8K 两个 AP firmware 5.2.8.17 均启动，但 phy0/phy1 初始化阶段各有两条上游原版文案 `Command RF_ANTENNA error 0x2` / `failed to set # of RX/TX antennas`，没有 capability-derived patch 应有的 `Firmware antenna masks` 日志，也没有 `EA3500 2.4 GHz profile` 确认行。该上游原版文案证明 run #499620 的 MWL8K patch 实际未进入已运行模块：workflow 错把 mwl8k patch 放到 `target/linux/kirkwood/patches-6.12`，但该模块来自 OpenWrt mac80211 backports package (`package/kernel/mac80211`, v6.18.67)，并非 target kernel source。现已修正 workflow，将两份 MWL8K patch 顺序放到 `package/kernel/mac80211/patches/mwl/951-...`、`952-...` 并以精确 backports v6.18.67 源文件 dry-run 验证通过；新 no-LAG artifact 正在重建。run #499620 仍证明安全内核初始启动、短时低负载和 AP interface/link 状态；但并没有验收到 MWL8K 补丁。修正版需重新构建并设备验收，RF 错误是否影响客户端数据和长期稳定性仍待测。CPU-LAG FDB add/del 语义得到完整实现并通过测试前不启用 CPU bond。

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

1. 修正版实验 [#49698502145](https://github.com/sdzbzyh/EA3500/actions/runs/49698502145) 与完整候选 [#49698502153](https://github.com/sdzbzyh/EA3500/actions/runs/49698502153) 已全部构建、检查并上传 artifact 成功。artifact 下载因 sandbox 到 Azure blob 的传输 `EOF` 暂未成功；勿为此重排等价构建，可稍后仅重试获取现有 artifact。
2. 原厂无线 profile 语义已按 rootfs 与 Marvell v5 源码交叉校正：2.4 GHz 主 TX mask `0x5`、RX mask `0x7`（原厂 `rxantenna 3` 是 ABC enum）、`3x3rate=0`，以及来自功率表的 TX2 action 3 / mode `0x0505`。本地 opt-in patch 仅在 EA3500 AP firmware、2.4 GHz radio 且 firmware capability 同时包含 RX `0x7`、TX `0x5` 时设置上述主/辅助 TX 与 3RX/2TX HT advertisement，并在信道切换后重发 TX2 值；5 GHz 不动。当前改进 patch 已随 `22b019d` 推送；实验 run [#49698502145](https://github.com/sdzbzyh/EA3500/actions/runs/49698502145) 和完整候选 [#49698502153](https://github.com/sdzbzyh/EA3500/actions/runs/49698502153) 均成功完成 OpenWrt 构建与镜像检查，artifact 已上传。两份补丁亦在 Linux stable v6.12.121 的精确 `mwl8k.c` 上按序应用通过；剩余关键验收是设备射频/客户端流量验证以及取得 artifact 后的本地检查。
3. bridge-netfilter 对照已完成：原厂关闭的桥接过滤在 OpenWrt sysctl/内核默认值中已关闭，无需下游改动。原厂 QoS 默认也关闭，HTB/SFQ 仅是可选整形，不作为加速移植；继续从原厂无线设置和网口路径寻找尚未被主线覆盖的性能差异。
4. 所有性能/稳定性收益均需可重复的 A/B 测试证据。当前没有第二无线链 mask、CPU port 6、QoS 或 GPIO 改动进入默认镜像。继续避免修改 U-Boot、分区或设备数据。
