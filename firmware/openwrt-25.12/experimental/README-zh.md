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
- `ea3500-dual-cpu.config.fragment`：可选地加入 Linux bonding 模块；不要并入默认 `ea3500.config.seed`。
- `mwl8k-cap-derived-antennas.patch`：针对 full-candidate 观察到的 MWL8K 天线诊断问题，改为公开并使用 firmware `GET_HW_SPEC` 报告的 RX/TX 能力位图，替代无差别硬编码 RX `0x3` / TX `0x7`，并输出实际采用的 mask。
- `mwl8k-ea3500-2tx-profile.patch`：将原厂明确的 EA3500 PCI IDs `11ab:2a41/2a42` 与 firmware band capability 组合识别；仅对 2.4 GHz radio，且 firmware 明确具备所需链路时，按原厂选择 TX `0x5` / RX `0x3`，并把该 band 的 HT stream advertisement 限制为两条链。设备不支持所需链时回退到 firmware 上报值并记录 warning；5 GHz 不改。这个实验把“物理可用能力”与“原厂选择使用的链”分开处理。

DTS 双 CPU 补丁已针对固定 OpenWrt 25.12 EA3500 DTS 做 `patch --dry-run`，但**没有编译 DTB，也没有设备实测**。

MWL8K 源码审计发现主线 Linux 6.12 没有给 `wiphy->available_antennas_rx/tx` 赋值，所以 `iw phy` 的 `Available Antennas: 0` 不能当作硬件测量；主线以固定 RX `0x3`、TX `0x7` 发 RF_ANTENNA 命令，失败后继续启动。EA3500 实测的两个 AP firmware/interface 后来均启动，故启动阶段 STA firmware 的 `0x2` 返回码尚不能证明 AP 射频不可用。能力位图补丁已针对精确 Linux v6.12 `mwl8k.c` 执行 `patch --dry-run`。

进一步从两份原厂 JFFS2 rootfs 的启动脚本确认，EA3500/EU 的 2.4 GHz 实际策略是 `txantenna 5`、`rxantenna 3` 并关闭 `3x3rate`（原厂注释：2TX/2x3 mode），与主线固定 TX `0x7` 不同。新增的 `mwl8k-ea3500-2tx-profile.patch` 在 capability patch 之后应用：仅对 Marvell PCI IDs `0x2a41/0x2a42` 且 firmware 报告为 2.4 GHz-only 的 radio，检查 RX/TX capability 中确有目标链后，才将 RF_ANTENNA 命令和 2.4 GHz HT stream advertisement 限制为 RX `0x3` / TX `0x5`；否则保留原报告值并记录 warning。5 GHz capability/速率保持原样。两份补丁已在 Linux stable tag `v6.12.121` 的精确 `mwl8k.c` 上顺序应用测试通过；Actions 正在排队构建同一内核版本的 EA3500 镜像。完整内核/镜像构建与设备 A/B 尚未完成，因此该设置仍是待验证适配，不宣称提升性能。

原厂用户 VAP 会设置 `ampdutx=1`、`amsdu=1`，但 WMM 与 QoS 都可配置，两个 rootfs 的静态默认 `qos_enable=0`。这不足以证明原厂有主线未具备的聚合或加速能力；HTB/SFQ QoS 属于流量整形，会引入 CPU/吞吐取舍，不应默认移植为性能优化。前一轮 opt-in 构建 [#49692712696](https://github.com/sdzbzyh/EA3500/actions/runs/49692712696) 与完整候选 [#49692712679](https://github.com/sdzbzyh/EA3500/actions/runs/49692712679) 已越过 package source 下载并进入镜像编译；前一轮实验只含 capability-mask patch，不含新增 2.4 GHz profile。新组合实验首轮 [#49696424050](https://github.com/sdzbzyh/EA3500/actions/runs/49696424050) 被最新提交的 queued run 取代；包含最终代码的 [#49696613021](https://github.com/sdzbzyh/EA3500/actions/runs/49696613021) 已排队，完整候选复核 [#49695213544](https://github.com/sdzbzyh/EA3500/actions/runs/49695213544) 同样排队，等待 runner 执行。该变体不进入默认固件，未设备实测，不能宣称提升性能或可靠性。

## 受控实验步骤

1. 用串口/TFTP 启动仅含补丁的 initramfs；先确认 DSA 能注册、port 5/6 和 `eth0`/`eth1` 均能以 1 Gbps 起链路，现有 LAN/WAN 配置及网络救援仍可用。
2. 先不设 bond，抓取 `ip -d link`、`bridge fdb show`、`bridge vlan show` 和 switch/CPU 端口计数，确认基线与 CPU port 的实际关联。
3. 再单独测试 DSA conduit LAG（bonding hash 模式）是否能被 netifd、DSA core 与 88E6171 一致接受；检查驱动没有 `LAG offload` 错误，确认两条物理链路都承载多流流量。不要预设 802.3ad/LACP 可用。
4. 做单链路拔插、重启、LAN/WAN 隔离、NAT/bridge 多流吞吐、丢包/CPU 占用和持续运行测试。单流上限按单链路评估。
5. 只有实机证明较官方单 CPU 方案有收益且无隔离/稳定性回归，才把这一变体升级为独立、明确标注的设备 profile；否则保持官方默认 DTS。

DTS 单独加入两个 CPU port 并不会自动把 LAN/WAN 分别绑定到不同 conduit。当前 mv88e6171 DSA ops 没有显式 per-user-port `port_change_conduit` 回调；因此不能只改 DTS 就宣称恢复了原厂 LAN/WAN 双路径。实验阶段应重点确认 conduit/LAG 是否可配置，以及 88E6171 CPU 端口组合是否可硬件 offload。

## 上游历史/内核依据

- [2015 swconfig LAN/WAN VLAN 分流](https://github.com/openwrt/openwrt/commit/34f6c6fc3809e3a5ecaf7698b048741d1792ba2b)
- [2020 Kirkwood 从 swconfig 转到 DSA，并禁用 eth1](https://github.com/openwrt/openwrt/commit/4fd7e539e4f90128bdd7cb71c729a4b32f5de86e)
- [Linux 6.12 DSA 多 CPU/conduit 与 LAG 文档](https://github.com/torvalds/linux/blob/v6.12/Documentation/networking/dsa/dsa.rst)
- [Linux 6.12 mv88e6xxx 88E6171 与 LAG 实现](https://github.com/torvalds/linux/blob/v6.12/drivers/net/dsa/mv88e6xxx/chip.c)
