"""离线检查两侧同步 Ethernet PCAP。只输出计数，不发送任何报文。"""
import argparse
import struct
from collections import Counter
from pathlib import Path

KINDS = ('ARP', 'DHCP', 'ND')
MAGIC = {bytes.fromhex(k): v for k, v in {
    'd4c3b2a1': ('<', 1_000_000), 'a1b2c3d4': ('>', 1_000_000),
    '4d3cb2a1': ('<', 1_000_000_000), 'a1b23c4d': ('>', 1_000_000_000)}.items()}


def packets(path):
    with path.open('rb') as f:
        order, scale = MAGIC.get(f.read(4), (None, None))
        if not order or struct.unpack(order+'HHIIII', f.read(20))[-1] != 1:
            raise ValueError('仅支持 Ethernet classic pcap，不支持 pcapng 或 any')
        while header := f.read(16):
            sec, frac, length, total = struct.unpack(order+'IIII', header)
            if length != total or not 14 <= length <= 65535 or frac >= scale:
                raise ValueError('截断或非法包头')
            frame = f.read(length)
            if len(frame) != length:
                raise ValueError('截断帧')
            yield sec+frac/scale, frame


def classify(frame):
    if not frame[0] & 1:
        return None
    proto, data = frame[12:14], frame[14:]
    while proto in (b'\x81\x00', b'\x88\xa8'):
        proto, data = data[2:4], data[4:]
    if proto == b'\x08\x06' and len(data) >= 28 and data[:8] == bytes.fromhex('0001080006040001'):
        return 'ARP'
    if proto == b'\x08\x00' and len(data) >= 20 and data[9] == 17:
        offset = (data[0] & 15)*4
        udp = data[offset:]
        if (data[0] >> 4 == 4 and offset >= 20 and udp[:4] == b'\x00D\x00C'
                and udp[244:248] == bytes.fromhex('63825363')):
            return 'DHCP'
    if (proto == b'\x86\xdd' and len(data) >= 64 and data[0] >> 4 == 6
            and data[6:8] == b'\x3a\xff' and data[40] == 135):
        return 'ND'
    return None


def inspect(paths, sources):
    if len(set(sources)) != 2 or any(len(m) != 6 or m[0]&1 or not any(m) for m in sources):
        raise ValueError('需要两台不同的端点网卡地址')
    # 只保留时间边界。共同窗口必须由两侧各自的流量覆盖。
    bounds = []
    for path in paths:
        first, last = float('inf'), 0
        for stamp, _ in packets(path):
            first, last = min(first, stamp), max(last, stamp)
        bounds.append((first, last))
    start, stop = max(x[0] for x in bounds), min(x[1] for x in bounds)
    if stop-start < 10:
        raise ValueError('两侧共同窗口不足 10 秒')
    rows = []
    for side, path in enumerate(paths):
        local, foreign = Counter(), Counter()
        for stamp, frame in packets(path):
            if not start <= stamp <= stop:
                continue
            if frame[6:12] == sources[1-side]:
                foreign[classify(frame) or 'other'] += 1
            elif frame[6:12] == sources[side] and start+1 <= stamp <= stop-1:
                kind = classify(frame)
                if kind:
                    local[kind] += 1
        rows.append((local, foreign))
    return rows


def verdict(rows):
    if any(foreign for _, foreign in rows):
        return 1
    if any(local[k] < 2 for local, _ in rows for k in KINDS):
        return 2
    return 0


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('lan', type=Path)
    p.add_argument('wan', type=Path)
    p.add_argument('lan_mac')
    p.add_argument('wan_mac')
    args = p.parse_args()
    try:
        rows = inspect([args.lan, args.wan], [bytes.fromhex(m.replace(':', ''))
                                             for m in (args.lan_mac, args.wan_mac)])
    except (OSError, ValueError, struct.error) as exc:
        p.error(str(exc))
    for side, (local, foreign) in zip(('LAN', 'WAN'), rows):
        print(side, '本侧样本', dict(local), '对侧源帧', dict(foreign))
    status = verdict(rows)
    print(('本次未发现对侧源地址穿透，仍须核查重复和捕获盲区', '发现对侧源地址，停止验收', '样本不足')[status])
    raise SystemExit(status)
