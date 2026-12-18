"""检查 ea3500-lab watch-24h 保存的纯文本日志，不依赖路由器时钟。"""
import argparse
import math
from pathlib import Path

PORTS = ('eth0', 'eth1', 'ethernet2', 'internet')
FIELDS = ('MemAvailable:', 'SUnreclaim:', 'SwapFree:', 'pswpin', 'pswpout',
          'pgscan_direct', 'allocstall_normal', 'oom_kill')


def check(lines):
    rows = []
    for line in lines:
        words = line.split()
        if not words:
            continue
        key = words[0]
        if key == 'uptime':
            stamp = float(words[1])
            if not math.isfinite(stamp) or stamp < 0 or (rows and not 0 < stamp-rows[-1]['t'] <= 360):
                raise ValueError('重启、采样倒序或中断超过 6 分钟')
            rows.append({'t': stamp})
        elif key in (*PORTS, *FIELDS):
            if not rows or key in rows[-1] or len(words) != (7 if key in PORTS else 2):
                raise ValueError('重复或损坏字段 '+key)
            values = tuple(map(int, words[1:]))
            if min(values) < 0:
                raise ValueError('负数计数')
            rows[-1][key] = values if key in PORTS else values[0]
        elif any(s in line for s in ('WARNING: CPU', 'EA3500 RX invalid', 'EA3500 map p', 'Out of memory')):
            raise ValueError('内核告警，人工核查')
    if not rows or rows[-1]['t']-rows[0]['t'] < 86400:
        raise ValueError('不足 24 小时')
    for row in rows:
        if not all(k in row for k in (*PORTS, *FIELDS)):
            raise ValueError('采样不完整')
        if row['oom_kill']:
            raise ValueError('出现 OOM')
        for port in PORTS:
            if row[port][0] != 1 or row[port] != rows[0][port]:
                raise ValueError(port+' 载波、掉链、错误或丢弃计数异常，人工核查')
    return len(rows), min(x['MemAvailable:'] for x in rows), rows[-1]['pswpout']-rows[0]['pswpout']


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('log', type=Path)
    args = parser.parse_args()
    try:
        with args.log.open() as stream:
            count, low, swap = check(stream)
    except (ValueError, IndexError, OSError) as exc:
        parser.error(str(exc))
    print(f'{count} 次采样；最低可用 {low} KiB，换出增量 {swap} 页。仍需复核串口及服务可用性。')
