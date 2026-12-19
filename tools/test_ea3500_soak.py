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
long_run = ''.join(f'uptime {i}\n'+sample for i in range(300, 86701, 300))
rx = 'ieee80211 phy1: EA3500 RX invalid band=0 freq=2437 ap=1 2g=0 5g=1\n'
prior = []
check((long_run+'[ 79.666943] '+rx).splitlines(), prior_rx=prior)
assert prior == [79.666943]
for data, mode in [(long_run+'[ 79.666943] '+rx, None), (long_run+'[300.00] '+rx, []),
                   (long_run+rx, []), (long_run+'[1.00] '+rx.replace('phy1','phy0'), []),
                   (long_run.replace('pswpout 0','pswpout 1',1), [])]:
    try:
        check(data.splitlines(), prior_rx=mode)
    except ValueError:
        continue
    raise AssertionError('unexpected soak acceptance')
print('PASS: strict soak default, prior RX separation, boundary and counter regression')
