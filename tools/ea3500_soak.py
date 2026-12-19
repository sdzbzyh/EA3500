"""检查 ea3500-lab watch-24h 保存的纯文本日志，不依赖路由器时钟。"""
import argparse
import math
import re
from pathlib import Path

PORTS = ('eth0', 'eth1', 'ethernet2', 'internet')
FIELDS = ('MemAvailable:', 'SUnreclaim:', 'SwapFree:', 'pswpin', 'pswpout',
          'pgscan_direct', 'allocstall_normal', 'oom_kill')


def check(lines, *, prior_rx=None):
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
        elif 'EA3500 RX invalid' in line and prior_rx is not None and rows:
            # 末尾 review 重放 dmesg。只隔离已知的启动期签名，不豁免其他警告。
            old = re.fullmatch(r'\[\s*(\d+\.\d+)\] ieee80211 phy1: EA3500 RX invalid '
                               r'band=0 freq=2437 ap=1 2g=0 5g=1'
                               r'(?: count=\d+ last_mhz=\d+ scan=[01] radio=[01])?', line.strip())
            if not old or not float(old[1]) < rows[0]['t']:
                raise ValueError('窗口内新增或无法归属的异常 RX')
            prior_rx.append(float(old[1]))
        elif any(s in line for s in ('WARNING: CPU', 'EA3500 RX invalid', 'EA3500 map p', 'Out of memory', 'Kernel panic', 'Oops:', 'UBIFS error')):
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
    for before, after in zip(rows, rows[1:]):
        if any(after[k] < before[k] for k in FIELDS[3:]):
            raise ValueError('累计计数回退，检查重启或回绕')
    return len(rows), min(x['MemAvailable:'] for x in rows), rows[-1]['pswpout']-rows[0]['pswpout']


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('log', type=Path)
    parser.add_argument('--separate-prior-rx', action='store_true', help='单独报告窗口前已知 phy1 2437 日志，仅供排查')
    args = parser.parse_args()
    prior = [] if args.separate_prior_rx else None
    try:
        with args.log.open() as stream:
            count, low, swap = check(stream, prior_rx=prior)
    except (ValueError, IndexError, OSError) as exc:
        parser.error(str(exc))
    if prior:
        print(f'窗口前已有 {len(prior)} 条 phy1 异常 RX 日志，不能认定整次启动无异常。')
    print(f'{count} 次采样；最低可用 {low} KiB，换出增量 {swap} 页。仍需复核串口及服务可用性。')
