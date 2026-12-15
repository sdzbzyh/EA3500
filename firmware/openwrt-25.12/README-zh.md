# EA3500 适配方案：上游 OpenWrt 25.12 官方设备配置

## 选型结论

这次改用**OpenWrt 上游 `openwrt-25.12` 分支的 `linksys_ea3500` 官方 profile**，不再把仓库内那份 23.05.5 临时启动镜像当作适配基准。

- 上游 Kirkwood target：Linux **6.12**。
- 官方 EA3500 profile：`linksys_ea3500`，板型兼容名 `linksys,audi`。
- profile 明确包含 `kmod-mwl8k`、`wpad-basic-mbedtls`、GPIO 按键、DSA 交换机驱动；`kmod-mwl8k` 自动依赖 `mwl8k-firmware`。固件包使用上游 linux-firmware 中标注 Marvell license 的固件文件，发布/再分发时应遵守相应许可；不要从原厂系统私自拷贝专有 `ap8x.ko`。
- 设备启动日志中的 PCI IDs `11ab:2a41`、`11ab:2a42` 均在 Linux `mwl8k` 驱动表中映射到 MWL8366。也就是说，之前测试镜像看不到 Wi-Fi 驱动，并不能说明 EA3500 无法运行 OpenWrt Wi-Fi；更合理的方向是使用官方为 EA3500 准备、带上对应驱动和固件的 profile。
- 官方 DTS 匹配 64 MiB RAM、88F6282、双 PCIe、88E6171 DSA、LAN/WAN 端口、按钮/LED 和 NAND。

这比“拿 23.05.5 的临时 uImage 当适配源”更合适：直接使用 upstream 的设备树、无线驱动、无线 firmware 包、网络默认配置和双分区升级逻辑。它仍然是**构建/验收基线**，不能仅凭 profile 存在就保证每块个体板子的无线校准数据与射频表现正确。

GitHub 上还找到一个 EA3500 自定义 OpenWrt 构建仓库 [KazuDante89/EA3500-OpenWRT](https://github.com/KazuDante89/EA3500-OpenWRT)，但最后更新在 2023 年，工作流指向未固定提交的 LEDE `master` 并使用通用 Actions 模板；没有证据表明它包含比当前上游更多、可复现且维护中的设备专属修复，因此不作为构建基线。真正有价值的历史线索来自 OpenWrt 上游提交：2015 swconfig 通过两个 CPU 口分隔 LAN/WAN，2020 DSA 迁移时禁用了第二个 CPU 链路。这个线索已经形成一个非默认的实机实验补丁，详见 [`experimental/README-zh.md`](experimental/README-zh.md)。

## 与此设备备份的关键差异：分区迁移

上游 25.12 官方 profile 的内核大小为 **4 MiB**，rootfs 从槽偏移 `+4 MiB` 开始；而仓库现有 U-Boot 环境仍按 `0x300000`（3 MiB）读取内核，已启动测试日志中的 rootfs 起点也是 `0x00500000`（物理地址）/ 槽内 `+3 MiB`。旧布局为 kernel/rootfs `20/17 MiB`，新布局为 `20/16 MiB`。

因此上游明确标记了 **device compatibility version 3.0**：从旧分区布局迁移不能按普通 sysupgrade 直接升级。官方迁移要求调整主槽和备用槽 `nandboot` / `altnandboot` 命令的内核读取长度（由 3 MiB 改为 4 MiB），并使用 factory-style 镜像完成重新布局。不要把此处改动理解成“只改一个 DTS 就能刷”：U-Boot 环境、双槽状态、NAND 坏块、镜像格式和回退顺序都必须一致。

**我没有对设备执行环境写入、分区擦写或升级。** 当前主槽备份还存在载荷 CRC 不匹配；刷写前必须重新获取并校验 ECC 修正后的可靠备份，并确保串口/TFTP 救援可用。未经这些条件确认，不要照抄升级命令，也不要从 Web 管理页面盲刷。

## 构建配置

配置种子在本目录的 [`ea3500.config.seed`](ea3500.config.seed)。它选择官方 EA3500 profile、Marvell 8366 无线驱动/固件、WPA、LuCI Web 管理界面及 USB 存储基础包；构建前需从固定 `openwrt-25.12` feed 安装 LuCI。无线/DSA/GPIO 等官方设备包也会由 profile 自动带入。种子没有把 country 锁为 FCC/US；原厂解构显示区域来自 SKU 并对应不同信道/功率表，设备首次配置应按其实际使用地区设定。原厂表不能直接交给 MWL8K，详见 [`原厂 rootfs 分析`](../../docs/vendor-rootfs-analysis-zh.md)。已刷入的旧 artifact 未包含 LuCI；新 GUI 候选未验收前不要再次刷写。

在可联网的 Linux 构建机上：

```sh
git clone --branch openwrt-25.12 https://github.com/openwrt/openwrt.git openwrt-ea3500
cd openwrt-ea3500
git checkout efb7da7b6ce701bfc4230a4bf576e9fa060925cc
./scripts/feeds update luci
./scripts/feeds install -a -p luci
cp /path/to/EA3500/firmware/openwrt-25.12/ea3500.config.seed .config
make defconfig
# 确认 profile、LuCI 和驱动选择没有被 defconfig 丢弃：
grep -E 'TARGET_kirkwood|mwl8k|wpad-basic|PACKAGE_luci|usb-storage|fs-ext4|block-mount' .config
make download
make -j"$(nproc)" V=s
```

构建后先检查 `bin/targets/kirkwood/generic/` 中目标设备的 factory/initramfs/sysupgrade 制品、元数据和 SHA-256；确认内核压到 profile 规定的 4 MiB 内、UBI/rootfs 没有超出目标分区。`ea3500.config.seed` 是种子而不是固件文件；当前仓库没有放入构建出的二进制镜像。当前构建尝试及复核结果见 [`BUILD-STATUS.md`](BUILD-STATUS.md)。

## 设备验收顺序

1. **先 RAM 启动**：只用 EA3500/Audi 对应 initramfs，通过串口/TFTP 启动；核对 board name、DTS、两个 MWL8366、无线固件加载、两张 radio 的 AP/STA、LAN/WAN DSA、USB 和内存余量。
2. **先看射频数据**：核实两张卡的 EEPROM/校准数据可读、2.4/5 GHz 国家码/功率/天线链路正确。不要覆盖 syscfg，也不要把某设备的序列号、MAC、WPS PIN 或射频校准数据打包分享。
3. **迁移前备份**：用 NAND-aware、ECC-corrected 方式备份并复核 U-Boot、u_env、s_env、两个 firmware 槽、syscfg；尤其重新解决主槽 CRC 警告。确认 TFTP/串口救援能实际恢复。
4. **之后才迁移**：严格按被 pin 的上游 25.12 兼容性提示执行分区迁移；更新两条 U-Boot 启动命令、使用 factory-style 镜像、保留未写入的一槽作为回退并验证冷启动。不要将 `.config.seed`、initramfs、备份分区或 OOB 文件当成刷机镜像。
5. **最后才评估“满血”**：验证双频吞吐/稳定性、各以太网口/VLAN、USB 存储、配置持久化、断电重启、恢复出厂和安全升级；若 LuCI/额外服务导致 rootfs 或 RAM 超预算，应优先保证无线与路由稳定。

## 固定的上游参考

本方案以 OpenWrt commit `efb7da7b6ce701bfc4230a4bf576e9fa060925cc`（`openwrt-25.12` 分支）作为可复现参考：

- [EA3500 image profile / 4 MiB 内核 / compat version 3.0 migration](https://github.com/openwrt/openwrt/blob/efb7da7b6ce701bfc4230a4bf576e9fa060925cc/target/linux/kirkwood/image/Makefile)
- [EA3500 DTS / NAND / switch / PCIe](https://github.com/openwrt/openwrt/blob/efb7da7b6ce701bfc4230a4bf576e9fa060925cc/target/linux/kirkwood/files/arch/arm/boot/dts/marvell/kirkwood-ea3500.dts)
- [EA3500 双槽升级逻辑](https://github.com/openwrt/openwrt/blob/efb7da7b6ce701bfc4230a4bf576e9fa060925cc/target/linux/kirkwood/base-files/lib/upgrade/linksys.sh)
- [Marvell MWL8K 驱动及固件依赖](https://github.com/openwrt/openwrt/blob/efb7da7b6ce701bfc4230a4bf576e9fa060925cc/package/kernel/mac80211/marvell.mk)
- [MWL8366 固件包](https://github.com/openwrt/openwrt/blob/efb7da7b6ce701bfc4230a4bf576e9fa060925cc/package/firmware/linux-firmware/marvell.mk)
