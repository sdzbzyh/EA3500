# EA3500 集成实验镜像说明

## 现场启动失败：CPU-LAG 构建已撤销（2026-12-17）

最新自动 bond 镜像虽构建通过，但实机在两个 CPU 端口都加入 bond 后，DSA worker 于 `dsa_switch_do_lag_fdb_add()` 对空的 `mv88e6xxx_switch_ops->lag_fdb_add` 函数指针调用，造成 NULL PC 的 ARM kernel panic 和启动循环。Linux v6.12.121 的 mv88e6xxx driver 只有 LAG join/leave trunk callbacks，没有 LAG FDB add/del 实现；先前 conduit callback 并不足以支持完整 CPU-port LAG。自动 bond 与 conduit patch 已从集成/安全候选中移除。**不要刷写/再次启动 run #49819002173 或此前自动 bond artifacts，也不要在当前 LAG 代码上测试流量。**

安全候选只保留 port 6 DTS 与其余功能，不建立 bond。首次 no-LAG run #499620 虽成功启动，但用户日志显示 stock `mwl8k` 文案 `failed to set # of RX/TX antennas`；代码审计发现 workflow 曾把两份 MWL8K patch 放在 target-kernel patch queue，而 `mwl8k` 实际由 mac80211 backports v6.18.67 构建，因此该 artifact 并未包含无线改动。workflow 已修正 patch 队列位置为 `package/kernel/mac80211/patches/mwl/951-...` / `952-...`，并对 backports 对应 v6.18.67 源文件 apply-check；修正版构建/实机验收仍待完成。CPU LAG 保持阻断，需实现 FDB 回调语义、覆盖错误路径并在可恢复设备上先通过启动验收后再恢复。

## 目标

新增 workflow `.github/workflows/ea3500-integrated-experiments.yml`，将此前通过 Actions 的完整功能候选，与已经单独构建的 MWL8K 天线实验、以及双 CPU 链路 DTS 实验合入一个 **opt-in 集成构建**。这是一份构建/兼容性验证候选，不替换默认 EA3500 profile，也不是可直接刷写的发布镜像。

## 纳入内容

- OpenWrt 25.12 固定源码与 feeds、EA3500 官方设备 profile、LuCI、简体中文、APK/mBed TLS、APK 管理器与 HTTPS feeds、USB storage/ext4/block-mount、`ip-bridge`。
- MWL8K capability-derived antenna patch 与 EA3500 2.4 GHz profile patch：在 AP firmware、设备/band 以及能力位图 guard 匹配时，采用 RX `0x7`、主 TX `0x5` 和 TX2 action 3 / mode `0x0505`；仅在设备报告所需链能力时启用。
- EA3500 DTS 暴露 switch CPU port 6 / `eth1`，供后续单独验证；**安全候选不构建 `kmod-bonding`、不创建 `bond0`，不迁移 DSA conduit**。
- mv88e6xxx conduit patch 仅保留为失败实验记录，绝不放入安全/集成候选。现场已证明只加 conduit callback 会触发 DSA LAG FDB 空函数指针 panic。
- 为回应 EA3500 64 MiB RAM 上 APK 并发及双 radio 启动时的 OOM 日志，default seed 增加 `zram-swap` 并首启激活压缩 swap。
- Actions 对 factory image 执行 20 MiB slot ceiling 检查，检查包含的关键包、生成镜像 SHA-256 并上传 artifact。

## 构建结果

较早的 run [#49731308206](https://github.com/sdzbzyh/EA3500/actions/runs/49731308206) 与含 zram 的 run [#49750742254](https://github.com/sdzbzyh/EA3500/actions/runs/49750742254) 均成功，但它们**只包含 CPU port 6 DTS 与 `kmod-bonding`，没有自动建 bond，也没有 mv88e6xxx conduit callback**，因此不是用户要求的可验证 CPU-LAG 镜像。其最近 artifact 名称为 `ea3500-integrated-full-cpu6-mwl8k-experiment-56d92775cf84dd988a6282c6633633ad71101614`，25,283,280 bytes，仅作历史构建记录；不要把它当作 dual-CPU 功能验收产物。

历史 run [#49766887801](https://github.com/sdzbzyh/EA3500/actions/runs/49766887801) 与 [#49779501188](https://github.com/sdzbzyh/EA3500/actions/runs/49779501188) 构建成功，但后续现场验证证实自动 bond 候选会导致 kernel panic，均为**禁止再刷写/启动**的失效 artifact。修正 UCI 选项的 run [#49819002173](https://github.com/sdzbzyh/EA3500/actions/runs/49819002173) 同样发生可重复启动 panic（artifact digest `sha256:65bfd2de6e23d37525667804fce16e5196b02be4d83a715112e5869369a46134`），不能用于恢复。最新安全候选移除 bond 与 conduit patch，需等新 run 完成并按安全恢复顺序验证。

## 有意不做的事及 OEM 闭源驱动边界

- **不把原厂 `ap8x.ko` 或 `mod_bdutil.ko` 放进镜像**。它们是为 Linux 2.6.35.8 / ARMv5 构建的专有模块，不能作为 Linux 6.12 模块直接加载；本仓库也不保存 OEM 二进制。
- MWL8K 实验仅移植目前已有静态证据支持的 OEM 无线策略：2.4 GHz 的 3RX/2TX 天线选择及 TX2 `0x0505` action。它不等同原厂私有驱动的全部行为；其他私有功率、校准、扫描/速率、GPIO 等行为不声称已复刻。
- 不复制 OEM FCC/CE 功率表到 OpenWrt，也不固定国家码/发射功率。功率校准和法规域仍由 OpenWrt/EEPROM/firmware 当前路径负责，必须按实际地区实测。
- 双 CPU/LAG 实验目前被现场 kernel panic 阻断。当前安全候选只暴露 port 6，不启用 bonding/conduit 变更；不得宣称双路径已工作，也不得在未补齐并验证 LAG FDB add/del 前重新启用。
- 固定 Linux v6.12.121 的 `mv88e6xxx` 原本未注册 `port_change_conduit`，而 DSA 核心在将 user port 迁移到 bond conduit 时会拒绝缺少此 callback 的驱动。88E6171 `global2_addr=0x1c` 使 common driver 的 LAG 能力门控为真并注册硬件 trunk callbacks。新的 opt-in patch 将 callback 限定于同一 DSA switch 的 CPU conduit 和 LAG-capable 芯片；本地仅完成精确 `chip.c` apply-check，必须通过完整内核编译和实机测试后才可宣称有效。可复查源码：[锁定版 EA3500 DTS](https://github.com/openwrt/openwrt/blob/efb7da7b6ce701bfc4230a4bf576e9fa060925cc/target/linux/kirkwood/files/arch/arm/boot/dts/marvell/kirkwood-ea3500.dts)、[Linux v6.12.121 mv88e6xxx/chip.c](https://github.com/gregkh/linux/blob/v6.12.121/drivers/net/dsa/mv88e6xxx/chip.c)、[Linux v6.12 DSA conduit/LAG 文档](https://github.com/gregkh/linux/blob/v6.12.121/Documentation/networking/dsa/dsa.rst)。
- 成功构建/DTB 生成只证明源码能构建；不能证明设备能启动、radio 接受 action 3、port 6 建链、性能变好或长期稳定。

## 验收顺序

发生启动循环的旧自动 bond artifacts 不可再用。任何恢复操作前先停掉当前 panic 循环，并从串口只读确认 U-Boot 当前/备用槽命令、槽布局和救援方式；不要写 boot environment、不要再次 sysupgrade 覆盖另一个槽。新安全候选必须先在已知可启动槽上恢复常规 DSA（不建立 bond），确认 LAN/WAN 管理可用后再验收 Wi-Fi 和内存。CPU port 6/bond 实验需另行设计；在 `lag_fdb_add/del` 语义完整、安全地实现且通过设备启动验证前，不做 bond、吞吐或 failover 测试。
