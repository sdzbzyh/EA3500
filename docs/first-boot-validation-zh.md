# EA3500 首次实机启动记录（脱敏）

历史记录来源：用户在 2026-12-15 刷入早期 OpenWrt 25.12 官方 EA3500 headless baseline 后提供的串口日志。它不是后来构建并刷入的 full-candidate。原始日志含设备唯一信息，未复制到仓库；以下保留旧版现象作为对照。Full-candidate run #49545480767 已构建成功，用户报告已刷入；其设备级验收尚待新的脱敏日志确认，当前状态见 [`BUILD-STATUS.md`](../firmware/openwrt-25.12/BUILD-STATUS.md)。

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

这段步骤是旧 baseline 时代的建议。不要为查看 U-Boot 环境而安排额外重启；先以当前运行系统的只读信息核对，未经确认不要保存或修改环境。

## 已刷入 full-candidate 后的下一步

full-candidate run [#49545480767](https://github.com/sdzbzyh/EA3500/actions/runs/49545480767) 构建及自动镜像/manifest/feed 检查成功，artifact 名为 `ea3500-openwrt-25.12-full-candidate-c889da7a18b74eee6a966f17df0211121cd5948f`。用户报告已刷入；尚无此版本的串口/网络功能实测日志，因此不要把旧 baseline 日志当成新版本结果。

先只用一台 LAN 有线客户端连接，确认 `192.168.1.1` LuCI 是否可达、是否简体中文；登录后立即设置唯一强 root 密码，不要让管理界面从 WAN 可达，也不要启用 WPS。无线国家码按设备实际使用地区设置。**此阶段不要再刷写、切另一启动槽、重启、写 U-Boot 环境或改分区。**

可从 LAN SSH 或串口运行以下只读检查；`apk update` 只刷新仓库索引，不会安装软件包。先核对 feeds 和 overlay 空间，再决定是否继续：

```sh
ubus call system board
cat /etc/openwrt_release
cat /proc/cmdline
cat /proc/mtd
df -h
cat /etc/apk/repositories.d/distfeeds.list
apk update
ip link show
bridge vlan show
iw dev
iw phy
logread | grep -E 'mwl8k|RF_ANTENNA|NVMEM|mv88e|link|apk'
```

请回传以上结果的脱敏版本，以及 LAN/WAN 各端口的链路情况、LuCI/简体中文是否正常、`apk update` 的成功或错误信息、无线是否能创建 AP 并双向收发。分享前遮盖所有序列号、UUID、MAC、WPS PIN、公网 IP、Wi-Fi 密码和密钥。暂不安装额外包或设置 USB extroot，直到确认 feeds 签名更新成功且 `/overlay` 有足够余量。
