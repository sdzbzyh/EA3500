# EA3500 原厂组件兼容性与单设备适配记录（OpenWrt 25.12）

## 适配范围与判断原则

本工作目标是为用户本人这一台 EA3500 研究、兼容并启用原厂中确有价值的组件；最终仓库将转为私有。**私有仓库、单设备用途和闭源属性本身，不再作为排除原厂二进制或校准数据的理由。**需要验证的是组件能否与 OpenWrt/Linux 6.12 配合、是否能实际工作，以及是否带来有依据的改善。能适配的就纳入设备专用构建或移植其功能；无法直接兼容的，继续做接口/格式分析，不以“旧”或“闭源”作为停止点。

用户此前明确不在聊天或仓库记录设备唯一标识、Wi-Fi 密钥或 WPS PIN；这条仍然有效。它不阻止保存经过确认、仅适用于此板的无线校准/射频表或原厂 firmware。未经解析的数据应以明确标注的设备专用输入隔离，不能误作通用 EA3500 参数。

## 已取得的二进制证据

| 组件/证据 | 已知事实 | 适配含义与下一步 |
|---|---|---|
| 原厂 `ap8x.ko`（两槽版本） | ELF32 little-endian ARM，`vermagic=2.6.35.8 mod_unload ARMv5`，ELF `.modinfo` 标注 `license=Proprietary`；模块中可见旧内核符号（如 `create_proc_entry`、旧 DMA/定时器/线程接口）。两槽二进制略有差异。模块内嵌的驱动版本字符串为 `5.1.0.6-W8366-GPL`；它不是已确认的固件版本，也不覆盖 `.modinfo` 的 proprietary 标注。 | 不能直接插入 Linux 6.12。由于缺少源码和可复现构建链，不能简单重编；仍可继续做符号、命令和行为层面的分析，把必要策略移植到主线 `mwl8k`，或仅在隔离实验中验证兼容性，不纳入默认镜像。 |
| 原厂 `88W8366.bin` | 两槽相同，大小 105,708 bytes；与上游 `fmimage_8366_ap-1/-2/-3.fw` 和 `fmimage_8366.fw` 均非字节相同。同包 `ap8x.ko` 的驱动版本字符串为 `5.1.0.6-W8366-GPL`；原厂运行时固件版本尚未从静态文件确定。 | 不能假定文件差异代表更好或更兼容；需判明固件 API 代际、驱动请求的 firmware 名称及支持命令，再决定是否构建原厂固件实验。当前上游 linux-firmware `WHENCE` 标注 MWL8366 AP firmware `5.2.8.16`；其 2013 年 API v3 更新记录提及额外 AMPDU streams。已刷 full-candidate 的设备日志报告 AP firmware `5.2.8.17`，与 WHENCE 值不一致，须从精确 OpenWrt firmware package/build artifact 再核对版本。当前主线固件可能较新，这是重要比较基线，而非拒绝测试原厂文件的理由。 |
| 原厂 `hlpimage_W8366.bin` | 2,476 bytes，与上游 `mwl8k/helper_8366.fw` 字节完全一致。 | 可直接由现有上游 firmware 包提供；不需要保留重复原厂副本。 |
| 原厂 `mod_bdutil.ko` | 旧内核 ARM module；板级 GPIO、LED、switch register、PWM 与 EEPROM 接口耦合 Marvell Kirkwood/BSP 符号。 | 不把 2.6.35 模块直接装进 6.12；先提取可观察的 GPIO/LED/交换机操作及板级映射，再用主线 DTS、LED/GPIO 或 switch API 实现。若确实需要二进制适配，再另建隔离实验。 |
| FCC/CE power tables、射频校准 | rootfs 含 2.4/5 GHz FCC/CE 表；两槽四张区域表相同。两张 2.4 GHz 区域表所有信道末列均为 `0x0505`；两份原厂 `ap8x.ko` 的反汇编确认 action 3 从对象偏移 `0x130` 所指数据取两个字节并写入 RF_ANTENNA mode 字段；结合表布局及公开 loader 映射，符合 TX2 值语义。 | `0x0505` 和原厂 TX2 action 3 路径均有本机 rootfs 证据；MWL8K 对目标 AP firmware 兼容性仍待设备确认。表中功率值不可直接套入不兼容接口或越过法规功率限制。 |

## 已识别的原厂无线策略

- 两份 rootfs 的 EA3500 启动脚本设置主 TX `txantenna 5`、RX `rxantenna 3`，并关闭 `3x3rate`；原厂注释为“2TX(2x3 mode)”。公开 Marvell v5 的 RX enum 映射表确认 mode 3 是 ABC（三条 RX），因此对应 MWL8K RX mask `0x7`，不是把数值 3 原样当 mask。原厂 2.4 GHz FCC/CE power table 每个信道末列均为 `txantenna2=0x0505`。对两份原厂 `ap8x.ko` 的反汇编进一步确认：`wlFwApplySettings` 对 `wlFwSetAntenna` 依次使用 action 1、2、3；action 3 从对象偏移 `0x130` 所指数据读取两个字节并写入命令 mode 字段（结合功率表布局及公开 loader 映射，符合 TX2 值语义），调用点位于常规 TX-power 设置之后；`loadtxpwrtable` 处理路径也存在。因此 TX2 action 3 及其原厂调用路径不再只是从公开参考驱动类推。仍待实机确认的是 MWL8K 所配不同版本 AP firmware 对该 action 的兼容性，以及设备上的实际收发行为。opt-in patch 按“3RX/2TX + TX2”隔离适配；不代表性能已改善。
- 用户 VAP 脚本启用 `ampdutx`、`amsdu`；系统静态默认 WMM enabled、QoS disabled。应对照主线 HT capability、mac80211 AMPDU/AMSDU 行为；QoS 的 HTB/SFQ 服务是可选流量整形，而不是硬件转发加速。
- `mwl8k-cap-derived-antennas.patch` 依据 firmware `GET_HW_SPEC` 能力字段约束可用链；EA3500 profile patch 在 AP firmware 的 opt-in 路径按 board/band 和 capabilities guard 选择主 TX mask `0x5` / RX mask `0x7`，发送独立 TX2 action `3` / mode `0x0505`，信道变化后重发，并公告 3RX/2TX HT streams。该 API 对目标 MWL8366 AP firmware 的兼容性与实机行为仍待验证。

## 单设备构建策略

- 基础候选继续使用 OpenWrt `mwl8k`，作为已知可运行的基线；原厂组件不因闭源或私有而预先排除。
- 对原厂 `.ko`、firmware、power tables 分别建立隔离的 opt-in 构建变体，先确认 ABI/API/版本依赖，再逐项编译和比较；若原厂 firmware 是旧 API 或不支持主线所需功能，则保留上游新 firmware，并移植可验证的原厂策略。
- 只有确需该设备的无线校准时，才在单设备 variant 引用对应校准文件；不要把它误选进其他设备或通用构建。设备身份字段、凭据仍不纳入仓库。
- 所有兼容性及性能结论以补丁/镜像构建结果和可重复的对照测试为准；未编译、未实机验证的内容继续标为实验，不作改善承诺。

## 当前缺口

已完成原厂 ELF 元数据、固件版本线索、固件文件哈希和若干启动策略的初步审计；已从 rootfs 区域表及两份原厂 `ap8x.ko` 反汇编确认原厂 TX2 action 3 / `0x0505` 的数据路径。尚未用 EA3500 目标 AP firmware 验证 MWL8K 的 action 3 是否兼容、是否在信道切换后持续生效，以及实际 2.4 GHz 收发和 MCS 行为。这些是下一步适配/实机验收任务，不是继续拒绝原厂组件的理由。
