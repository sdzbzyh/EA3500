"""从单次启动的 dmesg 核查默认四 LAN 桥的硬件端口掩码。"""
import re
import sys
from pathlib import Path


def check(text):
    if text.count('EA3500 split: LAN CPU5/eth0 WAN CPU6/eth1') != 1:
        raise ValueError('需要单次启动的完整 dmesg，且分流标识必须唯一')
    if re.search(r'EA3500 (map p\d+|monitor) read error', text):
        raise ValueError('寄存器读取失败')
    observed = {}
    for port, requested, actual in re.findall(
            r'EA3500 map p(\d+) requested=(0x[0-9a-f]+) read=(0x[0-9a-f]+)', text):
        i, want, got = int(port), int(requested, 16), int(actual, 16)
        if want != got:
            raise ValueError(f'p{i} 写入和回读不符：{want:#x}/{got:#x}')
        if i < 4 and (got & 0x70 != 0x20 or got & (1 << i)):
            raise ValueError(f'LAN p{i} 在初始化或入桥时掩码异常：{got:#x}')
        if i == 4 and got != 0x40:
            raise ValueError(f'WAN p4 掩码异常：{got:#x}')
        observed[i] = got
    for i, expected in enumerate((0x2e, 0x2d, 0x2b, 0x27, 0x40, 0x5f, 0x3f)):
        if observed.get(i) != expected:
            raise ValueError(f'p{i} 最后一次回读缺失或非默认拓扑，预期 {expected:#x}')
    monitor = re.search(r'EA3500 monitor raw=(0x[0-9a-f]+) arp_dest=(\d+)', text)
    if not monitor or (int(monitor[1], 16) >> 4) & 15 != int(monitor[2]):
        raise ValueError('全局监控寄存器记录缺失或字段不一致')
    return int(monitor[2])


if __name__ == '__main__':
    try:
        dest = check(Path(sys.argv[1]).read_text(errors='replace'))
    except ValueError as exc:
        sys.exit(str(exc))
    print(f'默认端口掩码回读通过，ARP_DEST={dest}；不代表二层隔离或性能通过。')
