# EA3500 集成实验镜像说明

## 目标

新增 workflow `.github/workflows/ea3500-integrated-experiments.yml`，将此前通过 Actions 的完整功能候选，与已经单独构建的 MWL8K 天线实验、以及双 CPU 链路 DTS 实验合入一个 **opt-in 集成构建**。这是一份构建/兼容性验证候选，不替换默认 EA3500 profile，也不是可直接刷写的发布镜像。

## 纳入内容

- OpenWrt 25.12 固定源码与 feeds、EA3500 官方设备 profile、LuCI、简体中文、APK/mBed TLS、APK 管理器与 HTTPS feeds、USB storage/ext4/block-mount、`ip-bridge`。
- MWL8K capability-derived antenna patch 与 EA3500 2.4 GHz profile patch：在 AP firmware、设备/band 以及能力位图 guard 匹配时，采用 RX `0x7`、主 TX `0x5` 和 TX2 action 3 / mode `0x0505`；仅在设备报告所需链能力时启用。
- EA3500 DTS 暴露 switch CPU port 6 / `eth1`，并构建 `kmod-bonding`，供手动实验。
- 为回应 EA3500 64 MiB RAM 上 APK 并发及双 radio 启动时的 OOM 日志，default seed 增加 `zram-swap` 并首启激活压缩 swap。
- Actions 对 factory image 执行 20 MiB slot ceiling 检查，检查包含的关键包、生成镜像 SHA-256 并上传 artifact。

## 构建结果

Run [#49731308206](https://github.com/sdzbzyh/EA3500/actions/runs/49731308206) 已完成且所有 job/step 成功。workflow 检查 factory image 不超过 20 MiB，并确认 manifest 含 LuCI package manager、简体中文、APK、`ip-bridge`、MWL8K firmware 与 `kmod-bonding`。Artifact 名称为 `ea3500-integrated-full-cpu6-mwl8k-experiment-4ebee2ef3a371dc8e891e4247ef68637ae030ef0`，大小 25,216,609 bytes，Actions archive digest 为 `sha256:ba4145d77ac067f92d31bfc6b607f4137fe1e8cfd399f458ad20b96fbe6f0e68`，截至 2026-12-30 可下载。Sandbox 本地下载在 Azure blob 请求时失败（EOF），所以没有本地镜像文件；请从上述 Actions run 页面下载 artifact。构建通过不等于硬件已实测。

## 有意不做的事及 OEM 闭源驱动边界

- **不把原厂 `ap8x.ko` 或 `mod_bdutil.ko` 放进镜像**。它们是为 Linux 2.6.35.8 / ARMv5 构建的专有模块，不能作为 Linux 6.12 模块直接加载；本仓库也不保存 OEM 二进制。
- MWL8K 实验仅移植目前已有静态证据支持的 OEM 无线策略：2.4 GHz 的 3RX/2TX 天线选择及 TX2 `0x0505` action。它不等同原厂私有驱动的全部行为；其他私有功率、校准、扫描/速率、GPIO 等行为不声称已复刻。
- 不复制 OEM FCC/CE 功率表到 OpenWrt，也不固定国家码/发射功率。功率校准和法规域仍由 OpenWrt/EEPROM/firmware 当前路径负责，必须按实际地区实测。
- 双 CPU DTS patch 只暴露第二个 CPU link；bonding 模块只被纳入镜像。构建不会创建 bond、不会重配 LAN/WAN，不证明 DSA conduit、LAG offload、端口隔离或故障切换有效。
- 对固定 OpenWrt DTS 与 Linux stable `v6.12.121` 的只读源码核对进一步显示：CPU port 6 patch 对 OpenWrt 锁定提交的 DTS 文件可在 `patch --dry-run --fuzz=0` 下应用；Linux DSA 核心提供 `port_change_conduit`，但 `mv88e6xxx_switch_ops` 没有注册该回调，`mv88e6171_ops` 仅配置 CPU/egress port 基础操作。88E6171 `global2_addr=0x1c` 使 common driver 的 LAG 能力门控为真，并注册 LAG callbacks；这说明可继续做 LAG 实验，不代表端到端 CPU-port bond 或 LAN/WAN 分流已经可用。可复查源码：[锁定版 EA3500 DTS](https://github.com/openwrt/openwrt/blob/efb7da7b6ce701bfc4230a4bf576e9fa060925cc/target/linux/kirkwood/files/arch/arm/boot/dts/marvell/kirkwood-ea3500.dts)、[Linux v6.12.121 mv88e6xxx/chip.c](https://github.com/gregkh/linux/blob/v6.12.121/drivers/net/dsa/mv88e6xxx/chip.c)、[Linux v6.12 DSA conduit/LAG 文档](https://github.com/gregkh/linux/blob/v6.12.121/Documentation/networking/dsa/dsa.rst)。
- 成功构建/DTB 生成只证明源码能构建；不能证明设备能启动、radio 接受 action 3、port 6 建链、性能变好或长期稳定。

## 验收顺序

先审阅 artifact 内的 `INTEGRATED-EXPERIMENT-CONTENTS.txt`、镜像 SHA-256 和 manifest；保存当前启动槽/网络配置并具备串口/TFTP 救援与可验证回退方案。没有这些条件，不要刷写该实验镜像。若满足实验条件，应先只验证启动、LuCI/APK feed、LAN/WAN 和 AP 基线，再独立检查 `eth1`/CPU port 6、MWL8K 的 kernel 日志和客户端流量；最后才尝试配置 bonding/conduit。不要同时改变多项设置。吞吐/隔离/稳定性必须与当前已运行镜像做可重复对照。
