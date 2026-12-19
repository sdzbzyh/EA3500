"""隔离目录内演练兼容脚本，不接触设备文件、环境或网络。"""
from pathlib import Path
import hashlib
import subprocess
import tempfile

base = Path(__file__).resolve().parent
script = (base/'ea3500_preflight_compat.sh').read_text()
old = b'old checker\n'
upgrade = b'never executed\n'
new = b'#!/bin/sh\n[ ! -f deny ]\n'
for key, payload in [('old',old),('upgrade',upgrade),('new',new)]:
    line = next(s for s in script.splitlines() if s.startswith(key+'='))
    script = script.replace(line,key+'='+hashlib.sha256(payload).hexdigest())
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    for name in ('/usr/sbin','/tmp','/lib/upgrade'):
        script = script.replace(name, '.'+name)
        (root/name[1:]).mkdir(parents=True)
    (root/'tmp/sysinfo').mkdir()
    (root/'tmp/sysinfo/board_name').write_text('linksys,ea3500\n')
    (root/'compat').write_text(script)
    (root/'lib/upgrade/ea3500.sh').write_bytes(upgrade)
    target = root/'usr/sbin/ea3500-slot-review'
    target.write_bytes(old)
    candidate = root/'ea3500_slot_review.sh'
    candidate.write_bytes(new+b'# mismatch')
    def run(mode, ok, expected):
        p = subprocess.run(['sh','./compat',mode],cwd=root,capture_output=True)
        assert (p.returncode==0)==ok and target.read_bytes()==expected, p
        assert (root/'lib/upgrade/ea3500.sh').read_bytes()==upgrade
    run('apply',False,old)
    candidate.write_bytes(new)
    (root/'deny').touch()
    run('apply',False,old)
    (root/'deny').unlink()
    run('check',True,old)
    run('apply',True,new)
    run('apply',False,new)
    run('restore',True,old)
print('PASS: isolated preflight compatibility, digest refusal, dry run, replacement and restore')
