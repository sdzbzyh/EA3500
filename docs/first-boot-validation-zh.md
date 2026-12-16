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

full-candidate run [#49545480767](https://github.com/sdzbzyh/EA3500/actions/runs/49545480767) 构建及自动镜像/manifest/feed 检查成功，artifact 名为 `ea3500-openwrt-25.12-full-candidate-c889da7a18b74eee6a966f17df0211121cd5948f`。用户回报的实际运行 revision 为 `r0-efb7da7`，与构建源码短 hash 相符。

### 已确认的 full-candidate 结果（2026-12-15 用户回报）

- 识别为 Linksys EA3500 (Audi)，Linux 6.12.121；系统以 SquashFS root + UBI/UBIFS overlay 启动。运行 `/overlay` 约 7.2 MiB，其中约 6.7 MiB 可用。
- `/proc/mtd` 有 9 个分区；活动槽显示 kernel1 20 MiB、ubi 16 MiB，第二槽 kernel2 20 MiB、rootfs2 16 MiB。当前 `/proc/mtd` 与新布局相符，且根文件系统已实际挂载。
- APK feeds 全部可访问；`apk update` 成功，报告 9,931 个可用包。这验证了在线 HTTPS feed、索引获取和基本联网，不等同于已验证安装/卸载任意包。
- DSA bridge 已工作，`bridge vlan show` 显示 LAN 端口在 VLAN 1 untagged/PVID。ethernet2 一条 LAN 链路为 1 Gbps；`internet` WAN 链路为 1 Gbps，`apk update` 成功也证明 DNS/HTTPS 出网可用。其他未插线 LAN 口显示 no-carrier 是正常链路状态；LAN/WAN 隔离和所有端口仍需实际逐口验证。
- 两个无线 PHY（2.4 GHz 与 5 GHz）被枚举，但 `iw dev` 没有虚拟接口；两者 Available Antennas 都是 TX 0/RX 0，启动日志仍有 `RF_ANTENNA` command error `0x2`。这是目前最大的功能缺口：不能据此宣称无线工作。接口为空可能与默认无线未启用/未配置有关，但天线命令错误需继续诊断。
- `/proc/cmdline` 还携带旧式厂商 `mtdparts`/JFFS2 root 参数，与当前设备树分区及实际 SquashFS/UBI 挂载方式不一致；现有系统已成功启动，先不改环境或重启，保留为待审的 U-Boot/启动参数问题。

### 当前安全与下一步

用户贴出的 `/proc/cmdline` 含设备序列号、UUID、MAC 与 WPS PIN 等唯一数据，本仓库不保存其值。该 WPS PIN 应视为已泄露：若 WPS 开启，立即在 LuCI 关闭 WPS；不要再次分享未脱敏日志。先确认 LuCI 可达且为简体中文，并设置唯一强 root 密码；管理端只留在 LAN，不要开放到 WAN。无线国家码按设备实际部署地区设置，不要强制 FCC。

接下来先只读确认无线是否仅因默认禁用而没有接口，并检查配置/状态（不要贴出 Wi-Fi 密钥或个人 SSID）：

```sh
uci show wireless | grep -E '=(wifi-device|wifi-iface)|\.disabled=|\.country=|\.channel=|\.band=|\.mode='
wifi status
iw reg get
logread | grep -E 'mwl8k|RF_ANTENNA|NVMEM|firmware|cfg80211'
df -h /overlay /tmp
```

如果无线在 LuCI 中已配置且启用但仍无接口/天线为零，先不要反复重载驱动或移植原厂功率表；把脱敏输出发回，继续查 MWL8K/校准路径。若只是默认关闭，再按设备实际地区设置法规域、使用 WPA2/WPA3、关闭 WPS 后逐个测试 2.4/5 GHz AP 与双向收发。

由于 overlay 只有约 6.7 MiB 空闲，暂不盲装包或配置 USB extroot。可以先浏览 LuCI 的软件包列表，但在安装前确认依赖和安装空间；内核模块尤其须匹配此镜像的精确内核 ABI。对于启动参数差异，先留存只读证据并评估恢复方案；**不要刷写、切启动槽、重启验证、写 U-Boot 环境或改分区**，直到确认下一次启动路径及恢复方式。
