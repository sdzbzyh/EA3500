"""在外部客户机采集 iperf3 TCP 接收吞吐，按方向独立比较。"""
import argparse
import json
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


def rate(path):
    data = json.loads(path.read_text())
    result = data['end']['sum_received']
    if ('error' in data or result['seconds'] < 29 or
            not 0 < result['bits_per_second'] < float('inf')):
        raise ValueError(path)
    return result['bits_per_second'] / 1e6


def collect(args):
    for case in cases():
        path = trace(args.root, args.profile, args.link, case)
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            cmd = ['iperf3', '-c', args.server, '-J', '-t', '30', '-O', '3',
                   '-P', str(case[0])]
            if case[1]:
                cmd.append('-R')
            raw = subprocess.check_output(cmd, timeout=60)
            with path.open('xb') as output:
                output.write(raw)
        print(path, rate(path), flush=True)


def compare(root):
    passed = True
    print('路径 并发 反向 原厂 上游 候选 Mbit/s')
    for link in PATHS:
        for streams, reverse, run in cases():
            if run:
                continue
            values = [statistics.median(rate(trace(root, profile, link,
                      (streams, reverse, i))) for i in range(5)) for profile in PROFILES]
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
    if args.action == 'collect':
        collect(args)
    else:
        raise SystemExit(not compare(args.root))
