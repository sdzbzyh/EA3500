"""在外部客户机采集 iperf3 TCP 接收吞吐，按方向独立比较。"""
import argparse
import json
import math
import statistics
import subprocess
from pathlib import Path

PROFILES = ('stock', 'upstream', 'candidate')
PATHS = ('wan', 'lan', 'wifi24', 'wifi5')


def cases():
    for streams in (1, 4):
        for reverse in (False, True):
            for run in range(5):
                yield streams, reverse, run


def trace(root, profile, link, case):
    streams, reverse, run = case
    return root / profile / link / f'{streams}-{"down" if reverse else "up"}-{run}.json'


def rate(raw, case, seen):
    data = json.loads(raw)
    start = data['start']
    spec = start['test_start']
    cookie = start['cookie']
    result = data['end']['sum_received']
    seconds, bits = result['seconds'], result['bits_per_second']
    if ('error' in data or spec['protocol'] != 'TCP' or spec.get('bidir') or
            spec['num_streams'] != case[0] or spec['reverse'] != case[1] or
            spec['duration'] != 30 or spec['omit'] != 3 or
            not 29 <= seconds <= 32 or type(bits) not in (int, float) or
            not math.isfinite(bits) or bits <= 0):
        raise ValueError('测试参数或接收数据不符合采集规范')
    if not isinstance(cookie, str) or not cookie.strip() or cookie in seen:
        raise ValueError('缺失或重复的 iperf3 会话标识')
    seen.add(cookie)
    return bits / 1e6


def read_rate(path, case, seen):
    try:
        return rate(path.read_bytes(), case, seen)
    except (OSError, KeyError, ValueError, TypeError, OverflowError, AttributeError) as exc:
        raise ValueError(f'{path}: {exc}') from exc


def collect(args):
    seen = set()
    for case in cases():
        path = trace(args.root, args.profile, args.link, case)
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            cmd = ['iperf3', '-c', args.server, '-J', '-t', '30', '-O', '3',
                   '-P', str(case[0])]
            if case[1]:
                cmd.append('-R')
            raw = subprocess.check_output(cmd, timeout=60)
            rate(raw, case, set())  # 无效结果不得占用断点续采文件
            with path.open('xb') as output:
                output.write(raw)
        print(path, read_rate(path, case, seen), flush=True)


def compare(root):
    seen = set()
    passed = True
    print('路径 并发 反向 原厂 上游 候选 Mbit/s')
    for link in PATHS:
        for streams, reverse, run in cases():
            if run:
                continue
            group = [(streams, reverse, i) for i in range(5)]
            values = [statistics.median(read_rate(trace(root, profile, link, c), c, seen)
                                        for c in group) for profile in PROFILES]
            ok = values[2] >= max(values[:2])
            print(link, streams, reverse, *map(lambda x: round(x, 3), values),
                  '通过' if ok else '退化')
            passed &= ok
    return passed


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('root', type=Path)
    sub = parser.add_subparsers(required=True, dest='action')
    capture = sub.add_parser('collect')
    capture.add_argument('profile', choices=PROFILES)
    capture.add_argument('link', choices=PATHS)
    capture.add_argument('server')
    sub.add_parser('compare')
    args = parser.parse_args()
    try:
        if args.action == 'collect':
            collect(args)
        else:
            raise SystemExit(not compare(args.root))
    except ValueError as exc:
        parser.error(f'无效证据：{exc}')
