# EA3500 首次实机启动记录（脱敏）

记录来源：用户在刷入 OpenWrt 25.12 官方 EA3500 factory 镜像后的串口日志（2026-12-15）。原始日志含设备唯一信息，未复制到仓库；以下仅保存脱敏后的技术结论。

## 首启通过项

- Linux **6.12.121** 成功启动，设备树识别为 **Linksys EA3500 (Audi)**；内核报告 64 MiB RAM。
- NAND 识别为 Hynix 64 MiB SLC，512-byte page、16 KiB erase block；坏块扫描定位到已知 syscfg 区域。DTS 建立了 9 个 MTD 分区：U-Boot、两个环境区、两组 kernel/rootfs 槽、syscfg 与 unused。
- 新布局的 kernel/rootfs 分界按 4 MiB 内核区建出：kernel1 的逻辑 rootfs 从 `0x00600000` 起；第二槽 UBI 区从 `0x01a00000` 起、大小 16 MiB。
- UBI 成功 attach，SquashFS root 与 UBIFS `rootfs_data` overlay 均成功挂载，进入 procd/控制台；这是 factory 镜像在设备上启动并挂载新系统的直接证据。
- PCI 枚举到了两颗 Marvell MWL8366。MWL8K 报告两颗 radio 的 firmware 版本，说明 PCI、驱动和 firmware 加载路径已启动。
- Marvell 88E6171 DSA switch 被识别，DSA tree setup 完成；SoC `eth0` 与一条 LAN 口分别报告 1 Gbps full duplex。`bridge` 命令缺失是旧镜像没有选择 iproute2 bridge 工具，并不表示 DSA 驱动未启动；下一版 GUI 候选会加入 `ip-bridge`。USB EHCI host 启动。

## 仍未通过或未验证

1. **Web 管理界面未纳入此次 baseline 构建**：配置种子没有选择 `luci`，构建 workflow 也没有更新 LuCI feed；EA3500 profile 自身没有添加 LuCI。因此不能假定镜像会提供浏览器界面。先从串口确认 `uhttpd` 与 `/www/cgi-bin/luci`；若缺失，Web 页面不可用是镜像组件缺省，并非 NAND 启动失败。构建 GUI 变体前应检查 16 MiB UBI/rootfs 容量，并确认可安全安装/更新的方法。
2. 两颗 radio 均出现 `RF_ANTENNA` command error `0x2`，随后报告无法设置 RX/TX 天线数。驱动和 firmware 已加载不等于无线正常；需验证 antenna masks、AP/STA 创建、客户端双向收发与持续稳定性。暂不固定发射功率/国家码，也不要把原厂专有功率表移植过来。
3. 日志出现 `Failed to find NVMEM device`。当前还不能断定它是否影响校准/板级数据；应结合 `iw phy`、radio 功能和用户态错误确认。
4. `fw_printenv` 报 `/etc/fw_env.config` 缺失，因此 OpenWrt 用户态尚不能读取 U-Boot 环境。不要在此状态下运行 `fw_setenv`；需通过串口只读核对 `nandboot`、`altnandboot` 与当前 4 MiB 内核布局是否匹配。
5. 仍有来自旧启动参数的 `root=/dev/mtdblock… rootfstype=jffs2`、MTD partition parse warning 和 unknown kernel command-line parameters；与此同时固定分区 DTS 和 UBI/SquashFS 已实际挂载成功。应记录 `/proc/cmdline`、`/proc/mtd` 与只读 U-Boot 环境，确认两槽下一次冷启动行为，不要仅凭这条 warning 擅改启动环境。
6. 日志仅证明一条 LAN 物理链路起 1 Gbps；其他 LAN/WAN 映射、隔离、USB 存储枚举、配置保存、断电冷启动、双频吞吐/稳定性均待实测。

## 隐私与安全

提交到聊天的原始日志包含序列号、UUID、MAC 和 WPS PIN 等设备唯一字段。仓库不保存这些值；之后分享日志请遮盖 `serial_number`、`uuid`、`device_mac`、`wps_pin` 及任何 MAC。该 WPS PIN 应视为已泄露：若启用 WPS，先关闭 WPS 或改用新的 PIN；除非必要，不启用 WPS。

## 下一步（只读优先）

系统当前已启动，不要再刷写或改分区。先在 OpenWrt 控制台采集并脱敏：

```sh
ubus call system board
cat /proc/mtd
ip -br link
bridge vlan show
iw dev
iw phy
rfkill list
logread | grep -E 'mwl8k|RF_ANTENNA|NVMEM|mv88e|link'
```

如需确认启动槽与 U-Boot 内核读取长度，在串口监控下安排受控重启、打断到 U-Boot 提示符，只执行只读 `printenv nandboot altnandboot bootcmd`。先核对实际值与已刷镜像的布局；未经确认不要保存或修改环境。完成只读核验后，再逐项做 LAN/WAN、双频无线和 USB 功能验收。
