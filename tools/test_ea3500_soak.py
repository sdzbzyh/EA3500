from ea3500_soak import check, PORTS, FIELDS

sample = ''.join(f'{k} 0\n' for k in FIELDS) + ''.join(f'{p} 1 0 0 0 0 0\n' for p in PORTS)
log = ''.join(f'uptime {i}\n'+sample for i in range(0, 86401, 300))
assert check(log.splitlines())[0] == 289
for broken in (log.replace('internet 1', 'internet 0', 1), log.replace('oom_kill 0', 'oom_kill 1', 1),
               log.replace('uptime 300\n'+sample, ''), log[:-20], log+'WARNING: CPU'):
    try:
        check(broken.splitlines())
    except ValueError:
        continue
    raise AssertionError('未识别异常日志')
print('PASS: synthetic 24h counters, carrier loss, OOM, gaps and warnings')
