# EA3500 双 GMAC 静态分流实验（仅 RAM）

2026-12-17，基于 `2686f65`。常规 integrated 构建不安装分流补丁；独立 ea3500-split 工作流复用同一套无线、软件流表和 DTS 配置，只上传 initramfs、配置、版本及摘要，禁止当作 sysupgrade 或 factory 镜像。实验的目标是分离 WAN/LAN 数据路径，不是加速单核 CPU，也不宣称实现硬件 NAT。

## 为什么只打开 eth1 不够

根据固定 OpenWrt DTS，端口 0–3 为 ethernet1–4，4 为 internet，5 接 eth0；已有实验 DTS 增加 6 接 eth1。对照 Linux v6.12.121：

- [net/dsa/dsa.c](https://github.com/gregkh/linux/blob/v6.12.121/net/dsa/dsa.c) 的 dsa_tree_setup_cpu_ports 优先选择首个本地 CPU 口。补丁在交换芯片 setup 之前、默认分配之后，检查 EA3500、7 口、两个不同 conduit、五个用户口，完整匹配才将 0–3 指向 5、4 指向 6。不是动态重绑，没有 bond 或 LAG 回调。
- [chip.c](https://github.com/gregkh/linux/blob/v6.12.121/drivers/net/dsa/mv88e6xxx/chip.c) 的 mv88e6xxx_port_vlan 原先让独立端口使用整个交换机的上联，桥端口允许所有 CPU 口。针对本板 88E6171 本地物理用户入口，改为该端口自己的 CPU 口加同桥用户口。保留去除自身位的逻辑，不改虚拟桥 PVT、全局管理帧目的、镜像、标签、FDB 或 VTU。不能由此证明所有特殊帧会按相同路径转发。只测试四 LAN 同桥、WAN 独立的默认拓扑，不将 WAN 加进 LAN 桥。
- [dsa.h](https://github.com/gregkh/linux/blob/v6.12.121/include/net/dsa.h) 中 dsa_upstream_port 读取每端口 cpu_dp；dsa_switch_upstream_port 取第一个可用口，不能替代前者。88E6171 存在全局 CPU 目的设置，不能视为两个完全独立的交换机。需实测控制帧、广播、未知单播、重复收包及源 MAC 学习。

## 离线复现

将上述 Linux 源码的 dsa.c 和 chip.c 保存到临时目录，运行 `python3 tools/test_ea3500_split.py /tmp/dsa.c /tmp/chip.c`。输入 SHA256 分别为 `4dfae0925e6023dcdb5e1104f1bf70cb1f845f5030a42920f79b221334a30a62`、`c26287211a77ac92abe6785e0245ae908fe86e99fc3dc3676bf101fbf93e5a95`。零模糊应用补丁，抽取赋值和掩码 C 逻辑并用主机 cc 编译，独立口、四 LAN 同桥、两个桥、重复 conduit、缺失用户口测试通过。模型不覆盖 Linux 启动顺序、板型判断、真实寄存器及网络流量。

## 实机验收顺序

1. 必须具备串口和已验证的 TFTP 内存启动路径。隔离实验网络，WAN 不接运营商，使用两台外部主机，不改环境、不写 NAND。先校验 SHA256SUMS。若无可靠恢复手段，跳过实验。64 MiB 下 initramfs 的内存压力不同于闪存启动。
2. 串口观察 `dmesg | grep -E 'EA3500 split|eth[01]|88E6171|Oops|panic|oom'`，应出现 `EA3500 split: LAN CPU5/eth0 WAN CPU6/eth1`。`ip link show` 检查 internet 的下层接口和 LAN 口。没有标识、链路不符、OOM 或回溯都停止。
3. `cat /proc/net/dev` 前后对照：单独向 LAN 网关发包主要增加 eth0；在隔离 WAN 主机与路由器 WAN 地址间进行 ARP 测试主要增加 eth1。正常路由下载应是 eth1 RX、eth0 TX；上传相反。后台广播会造成少量其他计数，不能仅看接口 UP。
4. 两侧主机抓包验证 ARP、DHCP、IPv6 邻居发现和广播不跨 WAN/LAN 泄漏，无重复、MAC 抖动；LAN 互通，WAN 独立，防火墙策略不变。异常立即停止，断开实验网络，重启回原启动路径。
5. 通过以上检查才运行 `tools/ea3500_bench.py`，同版本同启动方式对照，观察吞吐、延迟、CPU 占用和丢包。RAM 版不能代替最终闪存版性能验收。

## Starting kernel 之前停止：高地址搬运对照

旧串口日志显示 U-Boot 代码区 0x00600000–0x0067fff0，BSS 至 0x006cfb20。23.05.5 成功样本负载 5031718 字节，从 0x8000 搬至 0x4d4726（末端不含），未覆盖代码。若同样的 legacy uImage 负载超过 0x5f8000 字节，且 bootm 按头部执行复制，便会写入 U-Boot 代码区。栈和临时数据也可能更低；这不是保证安全的尺寸。尚无失败样本及完整串口，不能断定根因。仅改变 TFTP 地址不会改变头内目的地址。

本次仅为 split 实验将外层 load/entry 改为 0x01000000，修复头 CRC，保持 ARM zImage、附加 DTB 和数据 CRC 不变。固定 Kirkwood 配置有 AUTO_ZRELADDR；仍需验证旧引导器、解压重定位和 64 MiB 内存余量。`python3 tools/test_ram_image.py` 已验证合成样本和错误拒绝。已有对应的 EA3500 initramfs-uImage 也可用 `python3 firmware/openwrt-25.12/experimental/split/ram_image.py 原文件 ea3500-ram16.uImage` 本地转换。不得用于 NAND、factory、sysupgrade。

仅在已配置隔离 TFTP 网络且有串口恢复能力时逐行执行，检查下载字节、头地址及 CRC，任何不符都停止。不要 saveenv。

```text
tftpboot 0x02000000 ea3500-ram16.uImage
iminfo 0x02000000
setenv bootargs console=ttyS0,115200 root=/dev/ram rw
bootm 0x02000000
```

只对新高地址镜像使用以上流程。保持源地址 32 MiB，目的地址及入口 16 MiB；这不是改变 Linux 最终物理内存基址。若仍卡住，请记录从 TFTP 到停止的完整串口，脱敏后分析。旧 split 产物不含此处理。

## 高地址实机首测

用户实测 #50057681675（74071d4），Audi R2.2，U-Boot 1.1.4 / Marvell 3.5.9。TFTP 0x02000000 收到 7413523 字节，负载 7413459，正好相差 64。iminfo 和 bootm 校验成功，load/entry 均 0x01000000，出现独立 OK、Starting kernel 和 Linux 6.12.121 控制台。命令行 root=/dev/ram rw，根挂载 tmpfs，确认不是 NAND 系统。实际目标区间 [0x01000000,0x01711ed3)；相同负载按旧地址会占 [0x8000,0x719ed3)，与 U-Boot 代码及 BSS 相交。此前失败样本未取得，无法证明唯一原因；不复试低地址。U-Boot 自行更新 boot_count，所以 RAM 启动不代表整机绝无持久化写入。

2.778 秒打印 LAN CPU5/eth0 WAN CPU6/eth1，4.348 秒 DSA tree 0 setup。eth0/eth1 均 UP、MTU 1508；用户端口 MTU 1500。eth0 ifindex 2，四 LAN iflink 2；eth1 ifindex 3，internet iflink 3。ethernet2/lower_eth0、internet/lower_eth1 存在。两外部口均协商千兆全双工。

| 接口 | 收包 | 发包 | RX/TX 错误及丢弃 |
|---|---:|---:|---|
| eth0 | 1773 | 832 | 均 0 |
| ethernet2 | 1766 | 816 | 均 0 |
| eth1 | 1054 | 1155 | 均 0 |
| internet | 1048 | 1148 | 均 0 |

两条上联已有双向活动；非受控快照不证明没有重复帧或跨域泄漏。另有 ethernet1 TX drop 4、br-lan TX drop 2。未见 panic、OOM 或内核回溯；早期仍有 fw_env.config 和 NVMEM 提示。syscfg 已知坏块 3292。根 tmpfs 使用 15.3 MiB；MemAvailable 3428 KiB，ZRAM swap 使用 11264/26620 KiB。不在 RAM 系统做包更新或压力测试。WAN 已有载波且 root 未设密码，只接隔离实验设备。下一步先核对桥成员、VLAN 和防火墙，再在用户恢复传输测试后做双侧独立抓包和隔离验证。禁止用此 RAM 文件刷写。

### #50057681675 启动约 11 分钟：只读配置核对通过

- `bridge link` 和 `brif` 一致：br-lan 只有 ethernet1–4、phy0-ap0、phy1-ap0；ethernet2 和两 AP forwarding，其他三口无载波。eth0 的 upper 只有四 LAN，eth1 只有 internet，与先前 iflink、lower 一致。wan/wan6 均指向 internet。桥及成员显示 VID 1 PVID untagged，但 vlan_filtering=0，不能据此推断芯片 VTU 隔离。
- UCI 默认 input/forward REJECT，WAN 区 input REJECT、forward DROP，软件卸载为 1。仅确认配置，未核对完整运行规则，不证明二层隔离。
- eth1、ethernet2、internet 均为 up/down 计数 1/0；eth0 为 2/1，符合 preinit 与正式网络阶段两次 up 的时序，不能确定 down 原因。本轮 WAN 未再掉链，不证明旧故障已修复。
- 负载 0.07/0.17/0.13，MemAvailable 6080 KiB，swap 12032/26620 KiB。zram 原始 12275712 B、压缩 6251451 B、分配 8609792 B。暂缓无线和传输测试；不据此合入 NAND。下一关是隔离环境中双侧验证二层转发，不是跑分。

### 第二轮 RAM：硬件回读诊断，不改变转发策略

Linux v6.12.121 `chip.c` 中 `mv88e6xxx_bridge_map` 会在桥成员变化时重算本地入口映射；离桥还会恢复独立端口。PVT 跳过本地物理设备，不能用本地映射证明虚拟桥转发行为。`mv88e6xxx_port_db_load_purge` 在相应 FID 中对静态单播设置单一端口位，其他条目可合并端口位。`tag_dsa.c` 按源设备和端口查找用户接口。以上都不能靠 Linux 的 upper/lower 单独验收。`global1.c` 的 `mv88e6095_g1_set_cpu_port` 改写全局 MONITOR_CTL 的 ARP_DEST 字段，而非逐端口目的；两个 CPU 口设置可能覆盖同一字段，需看实际值，不强制改回 5。

本次仅在 split 实验中，已有映射写入成功后读回 PORT_BASE_VLAN（0x06）并掩掉非端口位；端口初始化后读取一次 G1 MONITOR_CTL（0x1a）。诊断失败记录警告，不改变原写操作的返回值。不增加寄存器写入，不在数据包路径打印。仅保留 RAM 产物，另存实际 backports `mac80211-rx-context.txt`，供后续核对旧版 RX 告警行，不能替代历史模块符号。

使用与首测相同的高地址启动方法，隔离 WAN，待四口入桥后串口运行 `dmesg | grep -E 'EA3500 (split|map|monitor)'`，仅保存这一次命令输出为 map.log，电脑执行 `python3 tools/check_ea3500_map.py map.log`。p0–p3 最初可为 0x20，最终应依次为 0x2e、0x2d、0x2b、0x27；p4 一直为 0x40；p5、p6 的 0x5f、0x3f 是 CPU 入口原有全端口去自身，不是外部口互通证明。工具检查历史写读匹配、初始化期间用户口限制和最后一次写后回读，不能检测其他路径后续改写、实际跨域帧或 FDB 内容。合成正常、重复启动、错映射、写读不符、缺端口、读失败用例已复核。暂缓传输与无线测试。

### 第二轮实机结果：#50208951232（d151976）

Actions 成功；[布局、单次 dmesg 摘录及 backports 构建源码节选](evidence/50208951232/)已归档。map.txt 为用户回传内容去重复和设备前缀后的转录。运行 `python3 tools/check_ea3500_map.py docs/evidence/50208951232/map.txt` 通过。7 次初始化、10 次入桥读写均相符，p0–6 各自最后一次 2e/2d/2b/27/40/5f/3f。并非同一时刻全表快照。3.648 秒 G1 0x1a=0x666f，ARP_DEST=6，不说明所有 ARP 经 WAN；没有依据改写。LAN2 和 WAN 都协商千兆，eth0 收发 1107/418 包、eth1 446/481，均无错误或丢弃；ethernet2 RX drop 22，ethernet1 TX drop 4，br-lan TX drop 2，需对比增量。Available 3944 KiB，swap 11820/26620 KiB。内核未见回溯，early userspace 仍有 fw_env.config 和 NVMEM 提示。

本版 rx.c:5400 对应 WARN_ON(!sband)，不是 MCS 检查。旧 #50055137201 同 backports 版本的六次告警很可能是已入范围但 wiphy 未注册的频段；未取得旧模块逐行核对。v6.18.67 mwl8k_rxd_ap_process 按描述符 channel > 14 判为 5 GHz，否则为 2.4 GHz，尚无触发时的描述符证据。若复现先限频记录 phy/channel/band/注册频段，不伪造信道或删除 WARN。仍待独立二层隔离验证，维持 RAM-only。

### #50208951232 续测：FDB、fw4 及计数增量

同一客户端在 ethernet2 上有 `master br-lan` 和 `vlan 4095 self` 动态条目。Linux v6.12.121 [mv88e6xxx.h](https://github.com/gregkh/linux/blob/v6.12.121/include/linux/dsa/mv88e6xxx.h) 定义独立 VID 0、桥 VID VLAN_N_VID−1；[chip.c](https://github.com/gregkh/linux/blob/v6.12.121/drivers/net/dsa/mv88e6xxx/chip.c#L2207-L2221) 在桥未启用 VLAN filtering 时使用后者作私有 PVID。勿手工配置 VID 4095。未见该客户端跨 WAN 学习，空 MDB 不能证明组播隔离。

相对首个快照，eth0 与 ethernet2 均增加 RX/TX 7042/6673 包，eth1 为 7233/7195，internet 为 7232/7195。各口错误和丢弃计数无新增，WAN changes/down/up=1/0/1。netifd 获得 DHCPv4 租约并报告 wan 和 wan6 up；不代表 IPv6 端到端可用。fw4 forward policy drop、TCP/UDP flow add、已建立/关联放行、LAN→WAN 及 WAN 例外规则已加载，未证明卸载命中或二层隔离。radio0/1 各两次 -95，具体命令未知；dnsmasq 单次 UBus Invalid argument 待观察，不能由时间跳变推断原因。
