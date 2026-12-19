"""合成 /proc 与 sysfs，验证地址过滤、计账缺失及端口方向。"""
from pathlib import Path
import shutil
import subprocess
import tempfile

script = Path(__file__).with_name('ea3500_flow.sh').read_text()
with tempfile.TemporaryDirectory() as tmp:
    base = Path(tmp)
    ct = base/'proc/net/nf_conntrack'
    ct.parent.mkdir(parents=True)
    ct.write_text('''ipv4 2 tcp 6 ESTABLISHED src=PRIVATE dport=5201 bytes=23 dport=123 bytes=420 [OFFLOAD]
ipv4 2 tcp 6 ESTABLISHED src=OTHER dport=123 bytes=25 dport=5201 bytes=421 [OFFLOAD]
ipv6 10 udp 17 src=SECRET dport=5201 dport=234 [HW_OFFLOAD]
ipv4 2 tcp 6 33 ESTABLISHED dport=5201 dport=222 [ASSURED]
''')
    (base/'proc/uptime').write_text('20.00 3\n')
    for dev in ('eth0','eth1'):
        stats = base/'sys/class/net'/dev/'statistics'
        stats.mkdir(parents=True)
        for key in 'rx_bytes tx_bytes rx_dropped tx_dropped rx_errors tx_errors'.split():
            (stats/key).write_text('0\n')
    script = script.replace('/proc/', 'proc/').replace('/sys/', 'sys/').replace('sleep 10', '''echo '30.00 3' >proc/uptime
    echo 12500000 >sys/class/net/eth1/statistics/rx_bytes''')
    for cmd in [['sh']]+([['busybox','ash']] if shutil.which('busybox') else []):
        (base/'proc/uptime').write_text('20.00 3\n')
        (stats/'rx_bytes').write_text('0\n')
        out = subprocess.run(cmd, cwd=base, input=script, capture_output=True, text=True, check=True).stdout
        assert 'ipv4/tcp/sw flows=1 accounted=1 orig_bytes=23 reply_bytes=420' in out
        assert 'ipv6/udp/hw flows=1 accounted=0' in out and 'ipv4/tcp/plain flows=1' in out
        assert 'eth1/rx_bytes delta=12500000 Mbit/s=10.000' in out
        assert not any(word in out for word in ['PRIVATE','SECRET','OTHER','src=','dport='])
    ct.unlink()
    assert subprocess.run(['sh'], cwd=base, input=script, capture_output=True, text=True).returncode==3
print('PASS: flow flags, original destination, missing accounting, redaction and GMAC rates')
