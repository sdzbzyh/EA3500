"""对三套系统同负载的补充实测 CSV 作保守比较，不生成虚构实测。"""
import argparse
import csv
import math
import statistics
from pathlib import Path
from ea3500_bench import PROFILES

LOW = ('ping_p95_ms', 'udp_loss_pct')
HIGH = ('dual24_mbps', 'dual5_mbps', 'usb_read_mib_s', 'usb_write_mib_s')
HEADER = ('profile', 'round', 'evidence', *LOW, *HIGH)


def compare(lines):
    rows = csv.DictReader(lines)
    if tuple(rows.fieldnames or ()) != HEADER:
        raise ValueError('需要列 '+','.join(HEADER))
    samples, ids = {}, set()
    for row in rows:
        key = row['profile'], row['round']
        evidence = (row['evidence'] or '').strip()
        if (None in row or key in samples or not evidence or evidence in ids or
                key[0] not in PROFILES or key[1] not in ('1','2','3','4','5')):
            raise ValueError(f'第 {rows.line_num} 行分组或证据编号异常')
        ids.add(evidence)
        values = {k: float(row[k]) for k in LOW+HIGH}
        if (not all(math.isfinite(v) and v >= 0 for v in values.values()) or
                values['udp_loss_pct'] > 100 or any(values[k] == 0 for k in HIGH+LOW[:1])):
            raise ValueError(f'第 {rows.line_num} 行数据超范围')
        samples[key] = values
    if len(samples) != 15:
        raise ValueError('每个固件需 5 轮，共 15 行')
    for k in LOW+HIGH:
        a,b,c = [statistics.median(samples[p,str(i)][k] for i in range(1,6)) for p in PROFILES]
        yield k,a,b,c,(c <= min(a,b) if k in LOW else c >= max(a,b))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv', type=Path)
    args = parser.parse_args()
    try:
        with args.csv.open(encoding='utf-8-sig', newline='') as stream:
            results = list(compare(stream))
    except (OSError, ValueError, TypeError, csv.Error) as exc:
        parser.error(str(exc))
    print('指标 原厂 主线 候选 结论')
    for k,a,b,c,ok in results:
        print(k,a,b,c,'通过' if ok else '退化')
    raise SystemExit(not all(r[-1] for r in results))
