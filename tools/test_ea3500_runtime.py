"""用固定 LuCI 表和模拟的 NTP/HTTPS/UCI 检查候选运行文件；不访问真实服务。"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

repo = Path(__file__).resolve().parents[1]
split = repo/'firmware/openwrt-25.12/experimental/split'
sys.path.insert(0, str(split))
from stage import stage

source = Path(sys.argv[1]).resolve()
with tempfile.TemporaryDirectory() as tmp:
    os.chdir(tmp)
    z = Path('feeds/luci/modules/luci-base/ucode/zoneinfo.uc')
    z.parent.mkdir(parents=True)
    shutil.copyfile(source, z)
    for key in ('GITHUB_RUN_ID','GITHUB_RUN_ATTEMPT','GITHUB_SHA','OPENWRT_REF'):
        os.environ[key] = 'test-'+key
    stage()
    assert 'test-GITHUB_SHA' in Path('files/usr/share/ea3500/build').read_text()
    for js in Path('files').rglob('*.json'):
        json.loads(js.read_text())
    for shell in Path('files/usr/sbin').iterdir():
        assert os.access(shell, os.X_OK)
        subprocess.run(['sh','-n',shell],check=True)
    script = Path('files/usr/sbin/ea3500-timezone').read_text()
    for old,new in [('/tmp/sysinfo/board_name','board'),('/var/run/ea3500-tz','state'),
                    ('/usr/share/ea3500/zones','files/usr/share/ea3500/zones'),
                    ('/proc/uptime','uptime'),('/etc/init.d/system','reload')]:
        script = script.replace(old,new)
    Path('board').write_text('linksys,ea3500\n')
    Path('uptime').write_text('1500.00 0\n')
    Path('run').write_text(script)
    for name,body in {
        'uci': '''case "$1" in
            changes) echo "$PENDING" ;;
            -q) case "$3" in *.zonename) echo "$ZONE" ;; *.timezone) echo "$RULE" ;; *) echo "$AUTO" ;; esac ;;
            -P) echo "$3 $4" >> changes ;;
            *) exit 2 ;; esac''',
        'logger':'exit 0', 'reload':'echo reload >>changes',
        'uclient-fetch':'''echo request >> calls
            [ "$1 $2 $3 $4 $6" = '-q -T 8 -O https://ipapi.co/timezone/' ] || exit 2
            printf '%s' "$REPLY" > "$5"
            exit "$FETCH"'''
    }.items():
        Path(name).write_text('#!/bin/sh\n'+body+'\n')
        Path(name).chmod(0o755)
    for shell in [['sh']]+([['busybox','ash']] if shutil.which('busybox') else []):
        def run(reply='Asia/Hong_Kong', skip=False, fail=False, keep=False, **options):
            for f in ['changes','calls']+([] if keep else ['state.tries']):
                Path(f).unlink(missing_ok=True)
            env = dict(PATH=tmp+':'+os.environ['PATH'],ZONE='UTC',RULE='UTC0',AUTO='',PENDING='',FETCH='0',REPLY=reply)
            env.update(options)
            result = subprocess.run(shell+['run'],env=env)
            assert (result.returncode != 0) == fail, (shell,reply,options)
            assert Path('calls').exists() != skip
            assert Path('changes').exists() == (not fail and not skip)
            if not fail and not skip:
                changes = Path('changes').read_text()
                assert 'ea3500_auto_tz=done' in changes and changes.endswith('commit system\nreload\n')
                return changes
        assert 'HKT-8' in run()
        assert 'EST5EDT,M3.2.0,M11.1.0' in run('America/New_York\n')
        run(AUTO='done',skip=True)
        run(AUTO='0',skip=True)
        run(ZONE='Asia/Shanghai',skip=True)
        run(PENDING='system.changed',skip=True)
        for invalid in ['', 'Unknown/Zone', 'UTC;true', 'Asia/Hong_Kong\nAsia/Tokyo', 'a'*100]:
            run(invalid,fail=True)
        run(FETCH='1',fail=True)
        run(keep=True,skip=True)
        Path('state.tries').write_text('3 1\n')
        run(keep=True,skip=True)
    compat = (repo/'tools/ea3500_preflight_compat.sh').read_text()
    assert hashlib.sha256((repo/'tools/ea3500_slot_review.sh').read_bytes()).hexdigest() in compat
print('PASS: build identity, ACL/menu, timezone allowlist, DST, override, failure and retry limits')
