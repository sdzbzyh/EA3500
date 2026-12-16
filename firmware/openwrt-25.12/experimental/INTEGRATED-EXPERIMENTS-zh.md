# EA3500 集成实验镜像说明

## 目标

新增 workflow `.github/workflows/ea3500-integrated-experiments.yml`，将此前通过 Actions 的完整功能候选，与已经单独构建的 MWL8K 天线实验、以及双 CPU 链路 DTS 实验合入一个 **opt-in 集成构建**。这是一份构建/兼容性验证候选，不替换默认 EA3500 profile，也不是可直接刷写的发布镜像。

## 纳入内容

- OpenWrt 25.12 固定源码与 feeds、EA3500 官方设备 profile、LuCI、简体中文、APK/mBed TLS、APK 管理器与 HTTPS feeds、USB storage/ext4/block-mount、`ip-bridge`。
- MWL8K capability-derived antenna patch 与 EA3500 2.4 GHz profile patch：在 AP firmware、设备/band 以及能力位图 guard 匹配时，采用 RX `0x7`、主 TX `0x5` 和 TX2 action 3 / mode `0x0505`；仅在设备报告所需链能力时启用。
- EA3500 DTS 暴露 switch CPU port 6 / `eth1`，并构建 `kmod-bonding`；集成实验首启配置自动建立 `balance-xor` `bond0`，把 `eth0`/`eth1` 作为成员。
- opt-in Linux v6.12 `mv88e6xxx` patch 为同一交换芯片的用户口到 CPU-LAG conduit 提供受限 DSA callback；硬件 trunk 仍由现有 mv88e6xxx LAG callbacks 配置。
- 为回应 EA3500 64 MiB RAM 上 APK 并发及双 radio 启动时的 OOM 日志，default seed 增加 `zram-swap` 并首启激活压缩 swap。
- Actions 对 factory image 执行 20 MiB slot ceiling 检查，检查包含的关键包、生成镜像 SHA-256 并上传 artifact。

## 构建结果

较早的 run [#49731308206](https://github.com/sdzbzyh/EA3500/actions/runs/49731308206) 与含 zram 的 run [#49750742254](https://github.com/sdzbzyh/EA3500/actions/runs/49750742254) 均成功，但它们**只包含 CPU port 6 DTS 与 `kmod-bonding`，没有自动建 bond，也没有 mv88e6xxx conduit callback**，因此不是用户要求的可验证 CPU-LAG 镜像。其最近 artifact 名称为 `ea3500-integrated-full-cpu6-mwl8k-experiment-56d92775cf84dd988a6282c6633633ad71101614`，25,283,280 bytes，仅作历史构建记录；不要把它当作 dual-CPU 功能验收产物。

新增的 `mv88e6xxx` conduit patch 与首启自动 bond 配置已通过本地静态检查和对精确 Linux v6.12.121 `chip.c` 的 patch dry-run；新版集成 run [#49766887801](https://github.com/sdzbzyh/EA3500/actions/runs/49766887801) 现已 `completed / success`，DTS/MWL8K/DSA patch、首启配置、整镜编译、factory 20 MiB 限额、manifest 和 artifact 上传均通过。Artifact `ea3500-integrated-full-cpu6-mwl8k-experiment-a98d34a6eea6ac3d8355bff9530072daec6f93f9`（25,284,919 bytes；digest `sha256:a2502a035ac905570b3177f0200d6006b366ddfe453cfca2cb067d0f23ca0fd3`，保留至 2026-12-30 10:29 UTC）首启会自动配置 `balance-xor bond0`，成员 eth0+eth1。旧 #49750742254 artifact 没有此配置，不适用于 CPU-LAG 验收。新 artifact 仍未在 EA3500 实机验证，编译成功不等于硬件功能通过。

## 有意不做的事及 OEM 闭源驱动边界

- **不把原厂 `ap8x.ko` 或 `mod_bdutil.ko` 放进镜像**。它们是为 Linux 2.6.35.8 / ARMv5 构建的专有模块，不能作为 Linux 6.12 模块直接加载；本仓库也不保存 OEM 二进制。
- MWL8K 实验仅移植目前已有静态证据支持的 OEM 无线策略：2.4 GHz 的 3RX/2TX 天线选择及 TX2 `0x0505` action。它不等同原厂私有驱动的全部行为；其他私有功率、校准、扫描/速率、GPIO 等行为不声称已复刻。
- 不复制 OEM FCC/CE 功率表到 OpenWrt，也不固定国家码/发射功率。功率校准和法规域仍由 OpenWrt/EEPROM/firmware 当前路径负责，必须按实际地区实测。
- 双 CPU 功能已从“仅带模块”推进为 opt-in 自动建 `balance-xor` CPU-port bond，并为 DSA conduit 变更增加受限 mv88e6xxx callback。它仍不证明 88E6171 CPU LAG 的真实转发、LAN/WAN 隔离、分流或单链路故障切换有效；这必须用新镜像在 EA3500 上实际验收。
- 固定 Linux v6.12.121 的 `mv88e6xxx` 原本未注册 `port_change_conduit`，而 DSA 核心在将 user port 迁移到 bond conduit 时会拒绝缺少此 callback 的驱动。88E6171 `global2_addr=0x1c` 使 common driver 的 LAG 能力门控为真并注册硬件 trunk callbacks。新的 opt-in patch 将 callback 限定于同一 DSA switch 的 CPU conduit 和 LAG-capable 芯片；本地仅完成精确 `chip.c` apply-check，必须通过完整内核编译和实机测试后才可宣称有效。可复查源码：[锁定版 EA3500 DTS](https://github.com/openwrt/openwrt/blob/efb7da7b6ce701bfc4230a4bf576e9fa060925cc/target/linux/kirkwood/files/arch/arm/boot/dts/marvell/kirkwood-ea3500.dts)、[Linux v6.12.121 mv88e6xxx/chip.c](https://github.com/gregkh/linux/blob/v6.12.121/drivers/net/dsa/mv88e6xxx/chip.c)、[Linux v6.12 DSA conduit/LAG 文档](https://github.com/gregkh/linux/blob/v6.12.121/Documentation/networking/dsa/dsa.rst)。
- 成功构建/DTB 生成只证明源码能构建；不能证明设备能启动、radio 接受 action 3、port 6 建链、性能变好或长期稳定。

## 验收顺序

先审阅新 artifact 内的 `INTEGRATED-EXPERIMENT-CONTENTS.txt`、factory image SHA-256 和 manifest；保存当前启动槽/网络配置并确认串口/TFTP 救援与回退路径。该镜像会在首次启动自动建立 bond0，可能影响当前管理路径；无串口救援时不要刷写。刷入后依序检查 `/proc/net/bonding/bond0` 显示 balance-xor 且 eth0/eth1 均 MII up、`dmesg` 无 DSA/LAG 错误、各 LAN/WAN 实际连通与 VLAN 隔离；执行多个并发流并比较 eth0/eth1 counters 是否都增长；最后在串口维持可用的情况下单独下线一个 bond member，确认网络切换后恢复。无线则分别检查 2.4/5 GHz 客户端连接、速率/流量与 MWL8K 天线初始化日志。此为高风险实验，每一步失败即停止并回滚；构建通过不等于设备验收通过。
