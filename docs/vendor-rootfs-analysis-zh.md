# 原厂 rootfs 解构：哪些能转成 OpenWrt 适配

## 做了什么

对分区备份中的两个 rootfs JFFS2 镜像做了离线文件系统提取，检查路径、版本、启动脚本、少量模块 ELF 元数据/字符串及 firmware 哈希，并与主线 MWL8K firmware 进行比较。提取目录留在临时目录并已清理；原厂 rootfs、驱动和固件二进制暂未复制进仓库，当前是在判断哪些有必要进入单设备适配。

| 槽 | 提取到的版本 | 构建时间 | 结论 |
|---|---|---|---|
| rootfs1（当前主槽） | `1.1.39.145204` | 2012-11-14 | 主系统较新，日志也显示从此槽启动 |
| rootfs2（备用槽） | `1.0.30.126544` | 2011-12-24 | 是较早的恢复/备用系统，并非主槽的同版本镜像；应珍惜保留 |

两槽都含有原厂 Marvell Wi-Fi 组件、相同的 FCC/CE 区域功率表和大量 Linksys 用户态服务。两版 `ap8x.ko` 与 `mod_bdutil.ko` 二进制则不同；配套的 MWL8366 固件文件相同。精选文件大小、版本和差异摘要已保存为 [`vendor-rootfs-inventory.csv`](vendor-rootfs-inventory.csv)，原始二进制没有复制进仓库。

## 可用于适配的原厂证据

### 1. 双频无线：已把正确上游驱动纳入构建配置

原厂主槽含旧内核模块 `ap8x.ko`、MWL8366 固件文件及辅助固件；启动脚本将 2.4 GHz/5 GHz 功率表交给 `ap8x.ko`，日志显示两个 radio 都启动。模块是为 Linux 2.6.35.8 构建，**不能直接装入 Linux 6.12**。当前先用上游驱动建立基线；原厂二进制并不因闭源或单设备来源被排除，接下来会分别分析其 ABI、固件接口和可移植策略。

当前可行的适配不是搬运 `ap8x.ko`，而是选择 OpenWrt 25.12 EA3500 官方 profile：其 `kmod-mwl8k` PCI ID 表支持设备日志中的两个 ID，并依赖上游 `mwl8k-firmware`（MWL8366 固件）。这项来自原厂的硬件识别已经反映到 [`ea3500.config.seed`](../firmware/openwrt-25.12/ea3500.config.seed)。实际射频、EEPROM 和天线测试仍未做。

两份原厂 JFFS2 rootfs 的 EA3500 启动脚本将 **2.4 GHz** 设为 `txantenna 5`、`rxantenna 3`，并关闭 `3x3rate`；注释明确写作“2TX(2x3 mode)”。这里 `rxantenna 3` 是原厂私有驱动的选择枚举，不是 Linux 的位图 `0x3`：公开 Marvell v5 参考驱动（代码版本 6.5.0.3；并非 rootfs 内 `5.1.0.6-W8366` 专有模块的精确源码）的注释将 RX mode 3 解释为 ABC，并把 RX chainmask `0x7` 映射为 mode 3、chainmask `0x3` 映射为 mode 2（AB）；这与原厂“2TX/2x3 mode”注释一致，但私有目标二进制是否完全相同仍待实机验证。因此，按可核实的 2x3 语义对接 MWL8K 时，目标是 TX mask `0x5`（链路 0、2）和 RX mask `0x7`（三条 RX 链），不能把原厂命令参数数值直接当作 mask。此映射比早先实验中的 RX `0x3` 更符合原厂注释和驱动映射，实验 patch 已据此修正。

另一个重要证据来自两份 rootfs 随附的区域功率表：所有 2.4 GHz FCC/CE 信道行的末列均为 `0x0505`。此前只用公开 Marvell v5 参考驱动解释该字段；现在对两槽原厂 `ap8x.ko` 本身也做了 ARM ELF 符号/重定位检查和反汇编交叉验证：两个二进制的 `wlFwApplySettings` 都以 action 1、2、3 调用 `wlFwSetAntenna`，action 3 调用位于常规 TX-power 设置之后；`wlFwSetAntenna` 的 action-3 分支从对象偏移 `0x130` 所指数据读取两个字节并写入 RF_ANTENNA 命令 mode 字段。结合功率表布局及公开 loader 的字段映射，这与 `txAntenna2` 语义相符；专有模块没有可供直接确认该结构成员名称的调试类型信息。`loadtxpwrtable` 处理路径也在两个模块中存在。两模块 SHA-256 分别为 rootfs1 `409e81c5f81257c28503489ed55eafb3b21c2b1ddbdd95271a4138ec55433cf9`、rootfs2 `1bdf9633bdcb96e8354b84bdb1ebff066649b183191c9667f488a358def42bd5`；模块仅在 `/tmp` 临时提取分析，没有复制进仓库。由 rootfs 直接配置及其配套驱动共同确认：原厂 2.4 GHz 辅助 TX2 mode 是 `0x0505`，不是通用默认 `0x0203`。该值按不透明 command mode 处理，不擅自拆解 bit-field。

因此，TX2 action 3 的存在与调用语义已经由**EA3500 原厂二进制本身**确认；尚未确认的是 OpenWrt 使用的不同版本 MWL8366 AP firmware 对同一动作的兼容性。主线 MWL8K 实验 patch 仅在 EA3500 AP firmware、明确 2.4 GHz radio 且 firmware capability 同时含 RX `0x7`、TX `0x5` 时发送 action 3 / mode `0x0505`，并在信道配置变化后重发该 per-channel 设置；同时把 HT 能力广告设为 3RX/2TX。区域表在 5 GHz 使用不同 TX2 值，故该动作严格限制在识别出的 2.4 GHz radio，5 GHz 不改。以上是适配依据，不是性能提升证据。

同一用户态服务还启用 `ampdutx`、`amsdu` 和 WMM；这些属于 802.11 聚合/QoS能力开关，不是可直接移植的优势结论，需核对当前 mac80211/MWL8K 默认行为是否等价，避免重复设置或改变兼容性。`frame_burst` 默认值由用户配置决定，不视作原厂固定性能优化。

### 2. FCC/CE 表是区域限制线索，不是可直接复制的 OpenWrt 校准文件

原厂 rootfs 有 `24G_power_table_FCC/CE`、`5G_power_table_FCC/CE`。初始化脚本从产品 SKU/region 配置选择区域和可用信道，随后通过厂商私有 `iwpriv` 命令设置 region code、加载对应功率表。说明板子具有区域差异，不能不加区分地给所有 EA3500 强制 FCC 信道/功率。

这些表的格式及应用接口属于旧版 `ap8x.ko` 私有约定；OpenWrt MWL8K 走 mac80211/cfg80211 与其固件/EEPROM 处理流程，直接复制表格并不能让它生效，擅自转换还可能产生超出当地法规的发射功率。**安全适配方式**：保留区域配置能力、不在通用镜像写入某一个国家；首次配置由用户按实际销售地区设置 country/regulatory domain，再实测各频段。原厂表只作为核对 SKU/可用信道范围的参考，不作为发射功率写入源。

### 3. 板级 GPIO/按钮/LED：上游已覆盖基础项，还有可核实的扩展项

原厂系统通过 `mod_bdutil.ko` 暴露板卡、GPIO、按钮、LED、PWM LED 与 EEPROM 接口；服务脚本使用它控制电源和背面端口灯。上游 EA3500 DTS 已描述 WPS/Reset 按钮及正面电源 LED，因此这些基本控制不需移植原厂模块。

原厂的背部 LED 控制仍可作为补充适配线索；`mod_bdutil.ko` 是为旧内核构建的板级模块，不能直接塞进新内核。应从其服务调用、原厂脚本与板卡操作中还原每个 LED 的 GPIO/极性，再先用标准 DTS `gpio-leds`/OpenWrt LED trigger 重做。当前没有足够证据安全地给其他 LED 指派 GPIO；这属于待分析的接口映射，不是因为闭源而放弃。

### 4. 交换机：原厂启用两个 CPU 链路，上游只用一个，是可验证的性能/拓扑差异

原厂串口日志显示 Marvell 88E6171 的 CPU port 5 和 6 都以 1 Gbps 全双工初始化。进一步检索 OpenWrt 官方历史后，发现 2015 年的 swconfig 配置明确把 LAN 口 0–3 + CPU port 5 放进 LAN VLAN，把 WAN 口 4 + CPU port 6 放进 WAN VLAN；2020 年从 swconfig 转到 DSA 时，改为只声明 port 5 并禁用 `eth1`/port 6。也就是说，原厂双链路的价值不只是“多一条千兆线”，它曾用于把 LAN 与 WAN 流量送到不同 CPU 端口。

Linux 6.12 DSA 已有多 CPU/conduit 和 LAG 机制，mv88e6xxx 也实现 LAG offload；但当前 88E6171 DSA ops 没有 per-user-port `port_change_conduit` 回调。只加 port 6 不会自动恢复旧的 LAN/WAN 路径分配。为将此线索变成可检验的定制适配，我准备了 [`实验 DTS 补丁`](../firmware/openwrt-25.12/experimental/ea3500-dual-cpu.patch) 和 [`受控测试计划`](../firmware/openwrt-25.12/experimental/README-zh.md)：仅暴露第二个 CPU 端口，另附可选 bonding 模块配置。补丁对 25.12 上游 DTS 已通过 `patch --dry-run`，但还未编译或实机验证；它不属于默认固件，也不能单独用于刷写。

### 5. 双槽和每台设备的 syscfg：保留数据，不把原厂状态灌入新镜像

主/备用 rootfs 版本不同；U-Boot 环境、syscfg 还保存设备唯一网络标识、地区和用户设置。最终单设备私有构建可在确认用途后采用该设备所需的校准参数；身份标识和凭据仍不写入仓库。迁移时按 OpenWrt 官方 25.12 compat version 3.0 步骤处理双槽及启动长度，见 [`固件构建/迁移说明`](../firmware/openwrt-25.12/README-zh.md)。

### 6. 厂商用户态功能：提取可借鉴的功能，不搬整套 Cisco/Linksys 运行时

rootfs 还包含原厂 JNAP 管理界面、`syscfg`/`sysevent` 服务框架、访客 Wi-Fi、家长控制、QoS、USB 文件共享等程序。它们是围绕原厂服务总线和配置数据库编写的旧版系统组件；rootfs 使用旧 glibc，与 OpenWrt/musl 用户态不兼容。把网页、动态库或 init 脚本整包复制进新镜像，既不能得到可维护的 OpenWrt 服务，也会带入过时的攻击面。

可迁移的是用户可见功能的需求，再使用 OpenWrt 原生 UCI/ubus/LuCI、WPA/guest network、QoS、USB 文件系统/共享服务等重新实现。EA3500 的 NAND/RAM 资源有限，应按实际用途选择，而不是照搬原厂所有常驻服务。

性能筛选方面，rootfs 的两个静态系统默认值都为 `qos_enable=0`；QoS 服务仅在配置启用时建立 HTB/SFQ 队列和 DSCP 分类，并依据填写的 WAN 速率整形。这是管理拥塞/时延的可选策略，不是默认转发加速，开启可能降低峰值吞吐并消耗旧 CPU 资源，故没有纳入设备默认构建。原厂 LAN 服务关闭 bridge netfilter、VLAN-tagged 和 PPPoE-tagged 桥接过滤；对照固定 OpenWrt commit 的 `sysctl-br-netfilter.conf`，前三个 bridge netfilter 开关已默认关闭，而 Linux v6.12.121 的 `filter_vlan_tagged` / `filter_pppoe_tagged` 初始值也是 0。此项没有发现可增加的 EA3500 下游性能差异，不再重复覆写。

## 已落实与候选适配清单

| 原厂发现 | 处理方式 | 状态 |
|---|---|---|
| 两个 PCI 无线 ID 对应 MWL8366 | 25.12 EA3500 profile + `kmod-mwl8k` + 依赖固件 | 已写入构建种子；待编译和实机验收 |
| 原厂 EA3500 2.4 GHz `txantenna 5`、`rxantenna 3`、`3x3rate 0`；区域功率表末列 `txantenna2=0x0505` | 将 RX enum 3 映射为三链 mask `0x7`，主 TX mask `0x5`，并在独立 opt-in 实验里测试 TX2 action 3 / mode `0x0505`；只在设备、AP firmware、频段和 firmware capability 符合时启用 | rootfs 启动脚本、两槽区域表、两份原厂 `ap8x.ko` 的 ELF/重定位/反汇编及公开 Marvell v5 映射已交叉核对；两补丁在 v6.12.121 精确 `mwl8k.c` 上按序应用通过。无完整 OpenWrt tree dry-run、编译或射频验证 |
| 原厂 AP 用户 VAP 开启 AMPDU/AMSDU；系统默认 QoS 关闭 | 对照 mac80211 默认行为，避免重复启用；不移植旧 HTB/SFQ 默认作为加速 | 只读审计完成；未发现可直接转成默认性能适配的差异 |
| FCC/CE 区域表由 SKU 选择 | 通用镜像不写死国家；按用户所在地配置 OpenWrt regulatory domain | 写入适配说明；尚未做板上测试 |
| WPS/Reset、power LED | 使用上游 DTS，不复用 `bdutil` | 上游已有；需实测每项 GPIO |
| 背面 LED | 反向确认 GPIO/极性后用 DTS/LED trigger 重写 | 待硬件映射，不移植闭源模块 |
| LAN VLAN 用 CPU port 5、WAN VLAN 用 CPU port 6（2015 上游 swconfig 依据） | 已准备双链路实验 patch，研究 6.12 DSA conduit LAG；比较单流/多流和拔线回退 | 补丁 dry-run 通过，未编译/实测；不并入默认 DTS |
| 设备身份/凭据与无线校准 | 身份字段与凭据不入库；经确认的该板校准可供最终单设备私有变体使用，不跨设备迁移 | 校准文件仍待核对格式/来源；身份凭据仍排除 |
| `ap8x.ko` 与配套旧固件 | 上游 MWL8K 保持为基线；分析旧模块 ABI、固件版本、旧私有命令与校准接口，提取可兼容策略 | 已确认旧模块不能直接装入 6.12；后续继续做功能/固件兼容实验，非因闭源而排除 |

### 双槽 CRC 回放与聚合差异（实机 #50456655891 后续）

`python3 -B tools/audit_ea3500_jffs.py` 直接扫描两份完整 20 MiB 槽，首个有效目录/索引节点均在槽内 0x2d0000，比 0x300000 导出边界早 192 KiB；不据此改写现行布局。校验 JFFS2 头、节点、名称或数据 CRC，按目录项版本和 inode 片段重放，支持原样、ZERO、RTIME、zlib。只读内存分析，不执行、释放或提交厂商文件。按父 inode 和名称选取局部最新项，不是完整可达目录树，不以数量替代原清单；旧槽内核 CRC 异常不影响独立节点复核。

- mtd3/mtd5 分别扫描到 1988/1455 个可重组普通文件项，各 21 个 .ko 项。两套 ap8x.ko SHA256 不同，均已固化验证。两份 mod_bdutil.ko 命中 mvEthSwitchRegWrite，不能推出 NAT 快速路径。所扫描内容未命中 mv_nfp、mvnfp、fastpath、fast_nat、fastnat、hw_nat 等明文，不排除不同命名或内嵌实现。
- 双槽脚本均复核到 wdev0 txantenna 5、3x3rate 0、rxantenna 3 以及 VAP ampdutx 1、amsdu 1。这是对旧证据的独立回放，不是实际聚合率。实测 caps 0x2fef6bb9 / 0x2fefebbc 对应 RX/TX 掩码 7/5、7/7，均含 MIMO、HT40、SGI20/40、AMPDU、MAX_AMSDU；[mwl8k.c](https://github.com/gregkh/linux/blob/v6.18.67/drivers/net/wireless/marvell/mwl8k.c#L2427) 按位数构造 MCS，2.4 GHz 为 3RX/2TX，5 GHz 为 3RX/3TX 能力，不代表实际协商。Intel 6205 只能验证至两流。
- [AP 发送](https://github.com/gregkh/linux/blob/v6.18.67/drivers/net/wireless/marvell/mwl8k.c#L1997) 对 HT STA、非 EAPOL QoS 数据按 STA/TID 统计；约一秒窗口、严格大于 64 包且 is_ampdu_allowed 才尝试新建流，仍需队列和 BA 协商。4 WMM、最多 8 AMPDU 队列并非天线数。固件控速，驱动清除 TX 状态速率索引，不能用缺失 TX rate 判断单流。后续应区分 AP 发往客户端与反向，在客户端取接收速率及 BA 证据。
- [mac80211 tx.c:3561](https://github.com/gregkh/linux/blob/v6.18.67/net/mac80211/tx.c#L3561) 软件聚合函数检查 TX_AMSDU，固定 mwl8k.c 未见设置该标志。HT MAX_AMSDU 是接收能力，不能作为主机 TX A-MSDU 已启用证据；不能排除固件内部处理，也不能直接强开标志。`sh tools/recheck_ea3500.sh` 固定上游校验，非实际编译后报文跟踪。
