"""单次启动串口或 dmesg 脱敏摘要；只输出白名单字段，不回显原始日志。"""
import argparse
import json
from pathlib import Path
import re

STAMP = re.compile(r'\[\s*(\d+\.\d+)\]\s*(.*)')
RX = re.compile(r'phy(\d+): EA3500 RX invalid band=(\d+) freq=(\d+) ap=([01]) 2g=([01]) 5g=([01])(?: count=(\d+) last_mhz=(\d+) scan=([01]) radio=([01]))?$')


def summarize(lines):
    mounts, events, counts = [], [], {}
    result = dict(ubi0_1_mounts=mounts, rx_logs=events, warnings=0,
                  overlay_s=None, ubi0_bad=None, ubi0_corrupt=None)
    last = -1
    for line in lines:
        m = STAMP.search(line.strip())
        if not m:
            continue
        t, msg = float(m[1]), m[2]
        if t < last:
            raise ValueError('时间倒序或重复导出，请按单次启动拆分日志')
        last = t
        if 'WARNING: CPU' in msg or 'Out of memory:' in msg:
            result['warnings'] += 1
        ubi = re.search(r'ubi0: good PEBs: \d+, bad PEBs: (\d+), corrupted PEBs: (\d+)', msg)
        if ubi:
            result.update(ubi0_bad=int(ubi[1]), ubi0_corrupt=int(ubi[2]))
        if 'mount_root: switching to ubifs overlay' in msg:
            result['overlay_s'] = t
        if 'UBIFS (ubi0:1):' in msg:
            if 'Mounting in' in msg:
                mounts.append({'start_s': t})
            elif mounts:
                row = mounts[-1]
                if 'recovery needed' in msg:
                    row['needed_s'] = t
                elif 'recovery completed' in msg:
                    row['completed_s'] = t
                    if 'needed_s' in row:
                        row['recovery_ms'] = round((t-row['needed_s'])*1000, 3)
                elif 'mounted UBI device' in msg and '"rootfs_data"' in msg:
                    row['mounted_s'] = t
                elif 'un-mount UBI device' in msg:
                    row['unmount_log_s'] = t
        if 'EA3500 RX invalid' not in msg:
            continue
        rx = RX.search(msg)
        if not rx:
            raise ValueError('异常 RX 行截断或格式未知')
        event = dict(zip(('phy','band','freq','ap','2g','5g','count','last_mhz','scan','radio'),
                         (int(v) if v is not None else None for v in rx.groups())))
        event['at_s'] = t
        if event['count'] is not None:
            old = counts.get(event['phy'])
            if old is not None:
                delta = event['count']-old
                event['unlogged_between'] = delta-1 if delta>0 else None
                event['counter_reset_or_wrap'] = delta<=0
            counts[event['phy']] = event['count']
        events.append(event)
    if not mounts and not events and result['ubi0_bad'] is None:
        raise ValueError('缺少可识别的 EA3500 启动证据')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('logs', nargs='+', type=Path)
    args = parser.parse_args()
    try:
        for index, path in enumerate(args.logs, 1):
            with path.open(errors='replace') as stream:
                print(json.dumps(dict(sample=index, **summarize(stream)), ensure_ascii=False))
    except ValueError as exc:
        parser.error(str(exc))
