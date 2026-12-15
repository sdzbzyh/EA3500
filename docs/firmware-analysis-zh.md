# Linksys EA3500 固件分析与适配决策

> 结论基于仓库内原始 NAND 分区文件、`com15.log.txt`（原厂启动）和 `com15_OpenWrt 23.05.5.txt`（串口 TFTP 临时启动）作出。这里只做离线分析；没有设备写入或复位测试。

## 执行摘要

**当前适配基线改为 OpenWrt 上游 `openwrt-25.12` 的 `linksys_ea3500` 官方 profile（固定参考 commit `efb7da7b6ce701bfc4230a4bf576e9fa060925cc`），不再使用仓库里的 23.05.5 临时镜像作源。** 上游 Kirkwood target 使用 Linux 6.12，EA3500 profile 已包含 MWL8K 驱动/固件、WPA、GPIO 和 DSA。此设备日志里的 PCI IDs `11ab:2a41` 与 `11ab:2a42` 在 MWL8K 驱动中均映射到 MWL8366，因此这是比旧测试镜像更有依据的无线适配路线。设备个体校准数据和实际射频性能仍须实测。

| 候选 | 有利证据 | 限制 | 决策 |
|---|---|---|---|
| 原厂 EA3500 1.1.39.145204 | 设备自身进入用户空间；日志有原厂 `ap8x.ko`、双 radio/hostapd 运行证据 | Linux 2.6.35.8（2012）；维护与安全性落后 | 保留作回退基准 |
| OpenWrt 23.05.5，Linux 5.15.167 临时镜像 | 2024 initramfs 通过 U-Boot TFTP 启动；NAND/MTD、坏块扫描、88E6171 DSA、以太网、USB 有记录 | `root=/dev/ram`，只是一份临时测试镜像；该记录没有无线驱动加载证据 | 仅作历史启动参考，**不作为适配源** |
| OpenWrt 25.12 官方 `linksys_ea3500` profile | 上游设备树与升级逻辑；Kirkwood Linux 6.12；profile 包含 `kmod-mwl8k` 和固件依赖，PCI IDs 与驱动匹配 | 官方 compat version 3.0 改变内核/rootfs 分界；要改 U-Boot 两个启动命令，必须迁移分区；还需逐台验证校准/射频 | **当前首选适配基线**，准备了构建配置种子，未生成或刷入镜像 |
| 直接把现有 NAND 分区/整份备份作为固件 | 无 | 原厂代码、JFFS2、NAND 坏块/OOB/ECC 与逻辑重叠分区都混在取证数据中，不是可刷升级包 | 禁止直接刷写 |

25.12 与旧布局的差异是迁移的关键：官方 profile 内核从 3 MiB 扩大到 4 MiB，rootfs 起点从槽内 +3 MiB 改为 +4 MiB；因此不能普通 sysupgrade 跨布局。迁移要求与备份、串口/TFTP 恢复和备用槽回退一起规划，不能只换一份镜像。实际操作前应先完成 RAM 启动验收。

“满血”的验收标准仍包括：双频无线 AP/STA 稳定；所有 LAN/WAN 端口映射、VLAN、双向千兆链路正常；USB 主机/存储工作；配置保存、断电重启、恢复出厂和 TFTP 救援可用；NAND ECC/坏块处理正确；设备内存压力下长期稳定。

## 硬件基线（仓库证据）

- U-Boot 1.1.4，Marvell 3.5.9；板卡标识 `audi R2.2 LE`，设备型号 EA3500。
- Marvell 88F6282 / Feroceon ARMv5TE 单核，800 MHz；板载 DDR2 64 MiB。OpenWrt 启动后报告约 55 MiB 可用内存总量（内核/保留区占用后），这对现代服务和无线堆栈有明显约束。
- Hynix 64 MiB SLC NAND，512 字节数据页 + 16 字节 OOB，16 KiB 擦除块，8-bit 总线，Hamming 1-bit ECC。
- 已记录坏擦除块：物理偏移 `0x03370000`（位于 syscfg 区域）。应由 NAND 驱动按坏块标记处理；不可按普通 NOR/原始线性文件去擦写/回灌。
- Marvell 88E6171 交换芯片（PCI/SoC 外设日志显示型号 0x1710）；OpenWrt 日志确认 DSA 注册，多个 LAN/WAN 端口被配置，至少一个 LAN 链路以 1 Gbps 全双工进入转发状态。
- OpenWrt 临时启动记录探测到两个 PCI 端点 `11ab:2a41`、`11ab:2a42`；Linux MWL8K 驱动的 PCI ID 表将两者都识别为 MWL8366，OpenWrt 25.12 官方 EA3500 profile 明确选入 `kmod-mwl8k`，且该模块依赖 Marvell 8366 固件包。原厂日志有双 radio、2.4 GHz 2x3 及专有 `ap8x.ko` 运行证据。旧临时镜像没有无线加载证据，但这不等同于 EA3500 硬件不受支持；需用新 profile 的 RAM 镜像验证双频、EEPROM/校准、功率、国家码和实际传输。
- OpenWrt 日志中 Orion EHCI USB 主机启动成功。需要再插真实设备验证供电、枚举和持续读写。

## NAND 物理布局与备份含义

仓库的 `analysis-ready/NAND-LAYOUT.txt` 给出 64 MiB 的数据区布局，偏移与边界如下。数值均为十六进制；**这些名称不代表物理 NAND 上互不重叠的独立芯片区域**。

| 物理区间 | 逻辑名称 | 容量 | 说明 |
|---|---|---:|---|
| `0x00000000–0x00080000` | uboot | 512 KiB | 原厂 bootloader；不可覆盖 |
| `0x00080000–0x00084000` | u_env | 16 KiB | U-Boot 环境；包含启动参数/设备配置 |
| `0x00084000–0x00088000` | s_env | 16 KiB | 环境/状态区 |
| `0x00088000–0x00200000` | unused | 1.46875 MiB | 间隙区 |
| `0x00200000–0x01600000` | kernel1 / rootfs1 | 20 MiB 槽 | `rootfs1` 是槽内从 `0x00500000` 起的 17 MiB **嵌套逻辑分区**，与 kernel1 物理范围重叠 |
| `0x01600000–0x02a00000` | kernel2 / rootfs2 | 20 MiB 槽 | `rootfs2` 从 `0x01900000` 起，亦为嵌套逻辑分区 |
| `0x02a00000–0x04000000` | syscfg | 22 MiB | 厂商配置/数据；记录的坏块落在这里 |

U-Boot 环境把主/备用启动槽分别从 NAND `0x200000` 和 `0x1600000` 读取最多 3 MiB 的内核映像，rootfs 作为 JFFS2 分区挂载。取证到的主槽 uImage 头声明 Linux 2.6.35.8，载荷 2,682,360 字节；备用槽文件开头有空洞，uImage 在相对偏移 `0x40000`，需尊重坏块/OOB布局，不能照搬文件偏移到 NAND 物理写入。审计可验证两份头部 CRC，但主槽当前提取文件中的载荷 CRC 与 uImage 头声明不符；这与原厂串口日志记录的 U-Boot 校验成功不一致。应在任何镜像重用前用 NAND ECC 修正后的新读取复核主槽，不要据此备份重新刷写。

目录含 `analysis-ready/partitions/` 的数据区文件，另有 `oob/`、`ecc/`、`analysis-ready/oob-separated/`。NAND 的数据页、OOB、ECC 及坏块标记各有语义；`partitions/*.bin` 是用于分析的分区数据，不是 NAND 原始页流，也不是可以直接刷写的固件包。检查摘要清单时会发现它提及 `nand-full-64MiB.bin`，但该文件并不在当前工作树；不能把它当作现成输入。

## OpenWrt 实机日志能证明什么

`com15_OpenWrt 23.05.5.txt` 记录了 U-Boot TFTP 下载 `linksys_ea3500-initramfs-uImage`，U-Boot 检查 ARM uImage 校验和后启动 Linux 5.15.167。关键事实：

1. 启动参数是 `root=/dev/ram`，因此这是**内存中的 initramfs 测试**，不是从 NAND 启动，也不是已安装的 OpenWrt。
2. Linux 识别 64 MiB NAND 和已知坏块，建立 9 个 MTD 分区；记录中 syscfg/坏块地址吻合。
3. Marvell 88E6171 switch/DSA 驱动注册，LAN bridge 起来并有端口进入转发；USB EHCI 主机驱动成功启动。
4. 设备在提示符下报告 OpenWrt 23.05.5 / Linux 5.15.167，内存总量约 55 MiB。
5. 该次 23.05.5 临时镜像启动阶段枚举了两个 PCI 设备，但日志中没有无线驱动、radio 或无线传输测试。因此只证明**这份旧测试镜像没有无线验证**；不能推断 EA3500 无线不受支持。25.12 官方 profile 的 MWL8K 适配见后文。
6. 日志提示未设置 root 密码。任何公开测试镜像都应在联网前设强密码、禁用不必要的远程管理并完成基本防火墙配置。

串口日志后半包含交互命令与终端回显错位；需将其视为不完整现场记录，不把未出现的输出解释为成功或失败。

## 适配计划：官方 OpenWrt 25.12 profile

适配种子和具体构建步骤放在 [`firmware/openwrt-25.12/README-zh.md`](../firmware/openwrt-25.12/README-zh.md)，配置片段是 [`ea3500.config.seed`](../firmware/openwrt-25.12/ea3500.config.seed)。选择上游官方 EA3500 profile，而非对日志里的 23.05.5 临时镜像做改造。该 profile 已提供设备树、双槽更新支持、MWL8K 驱动及 8366 固件包依赖。

### 1. 先准备可恢复状态

- 离线保留原始 dump 的只读副本；重新做 ECC 修正读取并解决主槽 uImage 载荷 CRC 不一致。清单所列完整 64 MiB 数据 dump 当前缺失。
- 确认串口控制台、TFTP 救援和恢复原厂系统的介质/步骤有效。记录 U-Boot 环境和双槽状态；绝不覆盖唯一的 U-Boot、环境、syscfg 或无线校准数据。
- 设备唯一 MAC、序列号、UUID、WPS PIN 等不得写入公开构建配置、issue 或截图。

### 2. 用官方 profile 构建并 RAM 启动

- 按 `firmware/openwrt-25.12/README-zh.md` 固定上游版本并使用配置种子构建；种子选择 `linksys_ea3500`、`kmod-mwl8k`/`mwl8k-firmware`、WPA 与 USB 存储基础包。
- 先用匹配设备的 initramfs 通过串口/TFTP 启动，不调用 `sysupgrade`、不写 NAND。确认两个 MWL8366 端点驱动成功、两张 radio 的 EEPROM/校准数据可读，分别测试 2.4/5 GHz、AP/STA、国家码、功率、加密和持续传输。
- 测试各 LAN/WAN 口的物理对应、DSA/VLAN、USB 存储、按钮/LED、重启、内存占用。驱动/固件能加载仍不等于 RF 校准及无线覆盖正确。

### 3. 只有通过验收后才迁移 NAND

- 25.12 官方 profile 将内核区从 3 MiB 扩到 4 MiB，rootfs 起点由槽内 +3 MiB 调整到 +4 MiB。官方将其标为 compat version 3.0，旧布局不能普通 sysupgrade；需要按对应版本提示调整主/备用槽 `nandboot` 和 `altnandboot` 的 NAND 读取长度，并使用 factory-style 镜像迁移。
- 当前 U-Boot 环境仍为 3 MiB，因此在升级前要确认两条启动命令都正确改写且能读回验证；先核实镜像格式、体积、ECC/坏块写入流程、TFTP 救援和原厂恢复，再计划迁移。此动作有变砖风险，本分析没有执行任何环境写入或刷写。
- 不要先按旧思路“只更新备用槽”：上游升级路径和新的 4 MiB 分区布局是同一迁移的一部分。必须使用精确版本的上游迁移说明，并确保串口在场、未动槽可作为回退。

## 当前可交付与未完成项

已准备 25.12 的 profile 配置种子、构建说明及上游固定版本引用；尚未在当前沙箱构建出固件二进制，也未对设备执行 RAM 启动或 NAND 写入测试。要完成真正的“满血适配”，还需实际构建并检查镜像尺寸、在设备上通过串口/TFTP 逐项验收双频、以太网、USB、校准、重启和恢复。

## 复核

```sh
python3 tools/audit_backup.py
```

审计仅做只读检查；其结果可帮助发现文件缺失/哈希不一致和布局误读，不会证明刷写兼容性或硬件功能。
