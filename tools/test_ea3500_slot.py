"""离线模拟串口与启动槽，绝不调用设备环境工具。"""
from pathlib import Path
import re
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
script = (root / 'tools/ea3500_slot_review.sh').read_text().split('\n[ "$(cat /tmp/sysinfo/board_name)"')[0]
old = (root / 'com15_OpenWrt 23.05.5.txt').read_text(errors='replace')
commands = [re.search(rf'^{key}=(nand read\.e [^;]+;)', old, re.M)[1] for key in ('nandboot', 'altnandboot')]
assert all(c.endswith(' 0x300000;') for c in commands)
modern = [c.replace('0x300000;', '0x400000;') for c in commands]
layout = ''.join(f'mtd{i}: {size:08x} 00004000 "{label}"\n' for i, (label, size) in enumerate(zip(
    'u-boot u_env s_env kernel1 rootfs1 kernel2 rootfs2 syscfg unused'.split(),
    [524288, 16384, 16384, 20<<20, 16<<20, 20<<20, 16<<20, 22<<20, 0x178000])))
mock = '''
fw_printenv() { [ "$1" = -n ] && cat "$2"; }
review mtd config mounts ubi
'''


def run(expected, reads=modern, part='1', cmd='run nandboot', ubi='4', ram=False, mtd=layout):
    with tempfile.TemporaryDirectory() as tmp:
        for key, value in dict(mtd=mtd, config='/dev/mtd1 0x0 0x4000 0x4000 ', ubi=ubi,
                               mounts='tmpfs / tmpfs rw' if ram else '/dev/root /rom squashfs ro',
                               nandboot=reads[0]+' PRIVATE', altnandboot=reads[1]+' PRIVATE',
                               boot_part=part, bootcmd=cmd).items():
            Path(tmp, key).write_text(value+'\n')
        p = subprocess.run(['sh'], input=script+mock, cwd=tmp, text=True, capture_output=True)
        assert (p.returncode == 0) == (expected == 'agree') and expected in p.stdout+p.stderr, p
        assert 'PRIVATE' not in p.stdout+p.stderr


run('agree')
run('agree', part='2', cmd='run altnandboot', ubi='6')
run('legacy boot', commands)
run('legacy boot', [modern[0], commands[1]])
run('unexpected', modern[::-1])
run('boot_part/bootcmd', part='2')
run('ubi0 backing', ubi='6')
run('RAM root', ram=True)
run('MTD layout', mtd=layout.replace('01000000', '01100000'))
run('agree', cmd='"run nandboot"')
run('agree', part='2', cmd='"run altnandboot"', ubi='6')
run('RAM root', part='2', cmd='"run altnandboot"', ram=True)
run('ubi0 backing', part='2', cmd='"run altnandboot"')
for bad in ('"run nandboot"', '"run altnandboot', 'run altnandboot"', '"run altnandboot";', '"run  altnandboot"'):
    run('boot_part/bootcmd', part='2', cmd=bad, ubi='6')
slot1 = layout.replace('"rootfs1"', '"ubi"')
slot2 = layout.replace('"rootfs2"', '"ubi"')
run('agree', cmd='"run nandboot"', mtd=slot1)
run('agree', part='2', cmd='"run altnandboot"', ubi='6', mtd=slot2)
run('MTD layout', mtd=slot2)
run('MTD layout', mtd=slot1.replace('"rootfs2"', '"ubi"'))
run('MTD layout', mtd=slot1.replace('01000000', '01100000', 1))
run('ubi0 backing', part='2', cmd='run altnandboot', mtd=slot1)
print('PASS: 24 offline slot checks')
