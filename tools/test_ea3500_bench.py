"""仅验证验收逻辑；合成数据不作为性能证据。"""
import io
import json
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from ea3500_bench import cases, compare, trace, PROFILES, PATHS

with TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()):
    root = Path(tmp)
    for profile in PROFILES:
        for link in PATHS:
            for case in cases():
                path = trace(root, profile, link, case)
                path.parent.mkdir(parents=True, exist_ok=True)
                spec = dict(protocol='TCP', num_streams=case[0], reverse=int(case[1]), duration=30, omit=3)
                result = dict(seconds=30, bits_per_second=1000000)
                data = dict(start=dict(cookie=str(path), test_start=spec), end=dict(sum_received=result))
                path.write_text(json.dumps(data))
    assert compare(root)
    for i in range(3):
        p = trace(root, 'stock', 'wan', (1, False, i))
        original = p.read_text()
        p.write_text(original.replace('1000000', '1100000'))
        assert compare(root) == (i < 2)
    for bad in [path.read_text().replace('TCP', 'UDP'), path.read_text().replace('"reverse": 1', '"reverse": 0'),
                trace(root, 'candidate', 'wifi5', (4, True, 0)).read_text(), '{}']:
        path.write_text(bad)
        try:
            compare(root)
        except ValueError:
            continue
        raise AssertionError('误收无效证据')
print('PASS: 240 synthetic sessions, median, regression and invalid evidence')
