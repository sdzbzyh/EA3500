from pathlib import Path
import subprocess
import tempfile

script = Path(__file__).with_name('ea3500_coalesce.sh').read_text()
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    (root/'trial').write_text(script.replace('/tmp/sysinfo/board_name','board').replace('/proc/mounts','mounts')
        .replace('/sys/class/ubi/ubi0','ubi0').replace('/tmp/ea3500-coalesce.lock','lock'))
    (root/'board').write_text('linksys,ea3500\n')
    (root/'ea3500_window.sh').write_text('test "$(cat eth0) $(cat eth1)" = "64 64"\n')
    (root/'ethtool').write_text('''#!/bin/sh
case $1 in
-i) echo 'driver: mv643xx_eth';;
-c) echo "rx-usecs: $(cat "$2")"; echo 'tx-usecs: 0';;
-C) echo "$2 $4" >>calls; echo "$4" >"$2"; [ "$2:$4" != "$FAIL" ];;
esac
''')
    (root/'ethtool').chmod(0o755)
    for fs, fail, expected in [('ubifs','',2),('tmpfs','eth1:64',1),('tmpfs','',0)]:
        (root/'mounts').write_text(f'root / {fs} rw 0 0\n')
        for dev in ['eth0','eth1']:
            (root/dev).write_text('250\n')
        res = subprocess.run(['sh','./trial','isolated-ram','64'],cwd=root,
                             env={'PATH':tmp+':/usr/bin:/bin','FAIL':fail},capture_output=True)
        assert res.returncode==expected,res
        if fs=='ubifs':
            assert not (root/'calls').exists()
        assert all((root/d).read_text().strip()=='250' for d in ('eth0','eth1'))
        assert not (root/'lock').exists()
print('PASS: RAM-only RX coalescing guard, partial change rollback and normal restore')
