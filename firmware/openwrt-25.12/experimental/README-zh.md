# EA3500 设备专项实验（双 CPU 链路与 MWL8K 天线策略）

这是从原厂解构与上游历史中得到的一个针对性增强实验，不属于默认构建。

## 为什么要试

- 原厂启动日志报告 Marvell 88E6171 的 CPU port 5 与 port 6 都以千兆全双工初始化。
- 更关键的是，OpenWrt 2015 年 swconfig 配置明确把 LAN 口 0–3 和 CPU port 5 放入 LAN VLAN；WAN 口 4 和 CPU port 6 放入独立 WAN VLAN。
- OpenWrt 2020 年切换到 DSA 后，只声明 CPU port 5 并禁用连接 port 6 的 `eth1`。当前 DTS 留有单 CPU 口的旧注释。
- Linux 6.12 DSA 文档已描述多 CPU/conduit 与 LAG；mv88e6xxx 对支持 Global 2 的芯片实现 LAG offload，88E6171 的设备信息包含该寄存器组。

这证明第二条链路曾用于原厂独立 LAN/WAN 数据路径，也说明上游当前未利用它。它**不证明**启用后会提高实际路由吞吐：EA3500 的单核 800 MHz CPU 可能先成为瓶颈；单条连接也不会因双链路变成 2 Gbps。测试目标应是多流聚合吞吐、路径隔离和故障恢复。

## 包含的文件

- `ea3500-dual-cpu.patch`：只在实验 DTS 中把 switch port 6 / Kirkwood `eth1` 暴露为第二 CPU 链路。
- `ea3500-dual-cpu.config.fragment`：只在 opt-in 集成镜像中加入 Linux bonding 模块；不要并入默认 `ea3500.config.seed`。
- `mv88e6xxx-ea3500-cpu-lag-conduit.patch` 与 `files/etc/uci-defaults/95-ea3500-cpu-bond`：仅集成镜像增加受限 DSA conduit callback，并首启自动配置 `balance-xor` 的 `bond0`（eth0+eth1）。此前成功的 #49750742254 仍是旧版“无自动 bond”artifact，不符合 CPU-LAG 实测要求。新版 integrated run #49766887801 已完成编译与镜像检查；CPU-LAG 仍待该新 artifact 上的设备验证。
- `INTEGRATED-EXPERIMENTS-zh.md` 与 `.github/workflows/ea3500-integrated-experiments.yml`：将完整功能/zram、MWL8K 两补丁、CPU port 6、DSA CPU-LAG conduit patch 和自动 bond 配置合并为单一 opt-in artifact。
- `mwl8k-cap-derived-antennas.patch`：针对 full-candidate 观察到的 MWL8K 天线诊断问题，改为公开并使用 firmware `GET_HW_SPEC` 报告的 RX/TX 能力位图，替代无差别硬编码 RX `0x3` / TX `0x7`，并输出实际采用的 mask。
- `mwl8k-ea3500-2tx-profile.patch`：将原厂明确的 EA3500 PCI IDs `11ab:2a41/2a42` 与 firmware band capability 组合识别；仅当 AP firmware 运行、radio 明确为 2.4 GHz 且 firmware 同时报出 RX mask `0x7`、TX mask `0x5` 时，启用原厂 3RX/2TX profile：RX `0x7`、主 TX `0x5`、TX2 action 3/mode `0x0505`，HT stream advertisement 为 3RX/2TX；信道切换后重发 TX2 mode。RX `0x7` 来自原厂 `rxantenna 3` 的 mode 映射，不是原样复制参数数字。目标链不全时回退到 firmware capability 并记录 warning；5 GHz 不改。

DTS 双 CPU 补丁已针对固定 OpenWrt 25.12 EA3500 DTS 做 `patch --dry-run`，但**没有编译 DTB，也没有设备实测**。

MWL8K 源码审计发现主线 Linux 6.12 没有给 `wiphy->available_antennas_rx/tx` 赋值，所以 `iw phy` 的 `Available Antennas: 0` 不能当作硬件测量；主线以固定 RX `0x3`、TX `0x7` 发 RF_ANTENNA 命令，失败后继续启动。EA3500 实测的两个 AP firmware/interface 后来均启动，故启动阶段 STA firmware 的 `0x2` 返回码尚不能证明 AP 射频不可用。能力位图补丁已针对精确 Linux v6.12 `mwl8k.c` 执行 `patch --dry-run`。

进一步从两份原厂 JFFS2 rootfs 的启动脚本确认，EA3500/EU 的 2.4 GHz 设置包括主 `txantenna 5`、`rxantenna 3`，并关闭 `3x3rate`（原厂注释：2TX/2x3 mode）。审计区域功率表后又确认，全部 2.4 GHz FCC/CE channel rows 的末列都是 `0x0505`。不只依赖公开参考实现：两份原厂 `ap8x.ko` 的反汇编均显示 `wlFwApplySettings` 调用 `wlFwSetAntenna` 的 action 1、2、3，action 3 从对象偏移 `0x130` 所指数据读取两个字节并写入 RF_ANTENNA mode 字段（结合表布局及公开 loader 映射，符合 TX2 值语义），并在常规 TX-power 设置之后调用；`loadtxpwrtable` 路径也存在。因此原厂自身确实采用独立 TX2 action 3，值 `0x0505` 不能用 `0x0203` 通用驱动默认替代。公开 v5 的 RX enum 映射表明 `rxantenna 3` 表示 ABC 三条 RX 链，对应 MWL8K mask `0x7`；因此原先把它等同 RX mask `0x3` 的假设已更正。目标 OpenWrt AP firmware 对 action 3 的兼容性仍未实机确认。

更新后的 `mwl8k-ea3500-2tx-profile.patch` 仍只在 opt-in workflow 使用：仅对 Marvell PCI IDs `0x2a41/0x2a42`、AP firmware、明确 2.4 GHz-only，且能力位图同时包含 RX `0x7` / TX `0x5` 时，才公告 3RX/2TX HT streams、设置 RX `0x7` / 主 TX `0x5`，并发送 TX2 action 3 / mode `0x0505`；信道变更后会重发该值。链能力不全时保留 firmware 原值；5 GHz 不改。与主线协议结构相同并不证明目标 AP firmware 接受 TX2 action；该兼容性仍待设备日志及射频验证。原先 patch 仅设 RX `0x3` 且未覆盖 TX2 的版本不代表当前待测 patch。所有源码实验都不是性能结论。

原厂用户 VAP 会设置 `ampdutx=1`、`amsdu=1`，但 WMM 与 QoS 都可配置，两个 rootfs 的静态默认 `qos_enable=0`。这不足以证明原厂有主线未具备的聚合或加速能力；HTB/SFQ QoS 属于流量整形，会引入 CPU/吞吐取舍，不应默认移植为性能优化。修正版提交 `22b019d` 的实验 run [#49698502145](https://github.com/sdzbzyh/EA3500/actions/runs/49698502145) 与完整候选 run [#49698502153](https://github.com/sdzbzyh/EA3500/actions/runs/49698502153) 均已 `completed / success`：固定源码与 feeds、配置、源码下载、完整镜像构建、输出检查和 artifact 上传步骤全通过。对应 artifacts 分别为 `ea3500-mwl8k-2tx-profile-experiment-22b019d3ad4a0c403a42b0404771db28491422f2`（24,988,860 bytes）及 `ea3500-openwrt-25.12-full-candidate-22b019d3ad4a0c403a42b0404771db28491422f2`（24,991,555 bytes），均由 Actions 保留至 2026-12-30。较早的 capability-only run [#49692712696](https://github.com/sdzbzyh/EA3500/actions/runs/49692712696) 与 full-candidate [#49692712679](https://github.com/sdzbzyh/EA3500/actions/runs/49692712679) 也成功，但不含本 profile 修正；更早组合 run #49696424050、#49696613021、#49695213544 已取消。Artifact 上传成功不等于设备验证；本轮下载仍在 Azure blob 传输遇到 EOF，实验变体继续保持 opt-in，不宣称性能或可靠性提升。

## 受控实验步骤

1. 用串口/TFTP 启动仅含补丁的 initramfs；先确认 DSA 能注册、port 5/6 和 `eth0`/`eth1` 均能以 1 Gbps 起链路，现有 LAN/WAN 配置及网络救援仍可用。
2. 先不设 bond，抓取 `ip -d link`、`bridge fdb show`、`bridge vlan show` 和 switch/CPU 端口计数，确认基线与 CPU port 的实际关联。
3. 再单独测试 DSA conduit LAG（bonding hash 模式）是否能被 netifd、DSA core 与 88E6171 一致接受；检查驱动没有 `LAG offload` 错误，确认两条物理链路都承载多流流量。不要预设 802.3ad/LACP 可用。
4. 做单链路拔插、重启、LAN/WAN 隔离、NAT/bridge 多流吞吐、丢包/CPU 占用和持续运行测试。单流上限按单链路评估。
5. 只有实机证明较官方单 CPU 方案有收益且无隔离/稳定性回归，才把这一变体升级为独立、明确标注的设备 profile；否则保持官方默认 DTS。

DTS 单独加入两个 CPU port 不会自动使用双链路。标准 Linux 6.12 mv88e6xxx 缺少 DSA `port_change_conduit` callback，因此新版 opt-in patch 通过受限回调允许同一交换芯片 CPU ports 的 LAG conduit；首次启动自动创建 eth0+eth1 的 balance-xor bond。当前仅完成源代码 patch apply-check，下一步必须由新集成 build 和 EA3500 串口实机验证 bond0 active、双成员计数增长、LAN/WAN 隔离及单链路故障恢复。

## 上游历史/内核依据

- [2015 swconfig LAN/WAN VLAN 分流](https://github.com/openwrt/openwrt/commit/34f6c6fc3809e3a5ecaf7698b048741d1792ba2b)
- [2020 Kirkwood 从 swconfig 转到 DSA，并禁用 eth1](https://github.com/openwrt/openwrt/commit/4fd7e539e4f90128bdd7cb71c729a4b32f5de86e)
- [Linux 6.12 DSA 多 CPU/conduit 与 LAG 文档](https://github.com/torvalds/linux/blob/v6.12/Documentation/networking/dsa/dsa.rst)
- [Linux 6.12 mv88e6xxx 88E6171 与 LAG 实现](https://github.com/torvalds/linux/blob/v6.12/drivers/net/dsa/mv88e6xxx/chip.c)
