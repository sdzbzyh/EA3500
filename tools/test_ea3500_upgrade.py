"""离线模拟双槽写入，禁止调用实际设备工具。"""
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import shutil

base = Path(__file__).resolve().parents[1]
split = base/'firmware/openwrt-25.12/experimental/split'
source = (split/'upgrade-ea3500.sh').read_text().replace('/sys/class/ubi/ubi0/mtd_num','active').replace('/dev/', './').replace('[ -c ', '[ -f ')
mock = '''
get_magic_long() { echo 73797375; }
get_magic_long_tar() { echo 27051956; }
nand_verify_tar_file() { tar tf "$1" >/dev/null; }
identify_tar() { echo squashfs; }
fw_printenv() { cat "$2"; }
find_mtd_index() { case $1 in kernel1) echo 3;; kernel2) echo 5;; rootfs1) echo 4;; rootfs2) echo 6;; esac; }
nand_upgrade_tar() {
    echo "$CI_KERNPART $CI_UBIPART" >>log
    [ "$fault" != write ] || return 1
    cp sysupgrade-linksys_ea3500/kernel "mtd$(find_mtd_index "$CI_KERNPART")"
    cp sysupgrade-linksys_ea3500/root volume
    if [ "$fault" = corrupt ]; then echo X > volume; fi
}
nand_find_ubi() { echo ubi1; }
nand_find_volume() { echo volume; }
nand_do_restore_config() { echo restore >>log; [ "$fault" != restore ]; }
sync() { echo sync >>log; }
fw_setenv() {
    echo commit >>log
    [ "$fault" != commit ] || return 1
    while read -r key value; do echo "$value" > "$key"; done
}
fault=$1
ea3500_write_inactive image.tar
'''
with TemporaryDirectory() as tmp:
    t = Path(tmp)
    d = t/'sysupgrade-linksys_ea3500'
    d.mkdir()
    for key in ('CONTROL','kernel','root'):
        (d/key).write_bytes(key.encode()*128)
    (t/'nandboot').write_text('nand read.e 0x2000000 0x200000 0x400000;')
    (t/'altnandboot').write_text('nand read.e 0x2000000 0x1600000 0x400000;')
    (t/'test.sh').write_text(source+mock)
    for fault in ('ok','quoted','mismatch','suffix','write','corrupt','restore','commit','slot','badboard','extra'):
        (d/'CONTROL').write_text('BOARD=other' if fault=='badboard' else 'BOARD=linksys_ea3500\n')
        if fault == 'extra':
            (d/'extra').touch()
        subprocess.run(['tar','cf','image.tar',d.name],cwd=t,check=True)
        for part in (1,2):
            for shell in [['sh']]+([['busybox','ash']] if shutil.which('busybox') else []):
                (t/'active').write_text(str(0 if fault=='slot' else 2+2*part))
                (t/'boot_part').write_text(str(part))
                commands = {1:'run nandboot', 2:'run altnandboot'}
                cmd = commands[3-part if fault=='mismatch' else part]
                if fault in ('quoted','mismatch','suffix'):
                    cmd = f'"{cmd}"' + (';' if fault=='suffix' else '')
                (t/'bootcmd').write_text(cmd)
                ok = fault in ('ok','quoted')
                (t/'log').write_text('')
                p = subprocess.run(shell+['test.sh',fault],cwd=t)
                log = (t/'log').read_text().splitlines()
                assert (p.returncode==0)==ok, (shell,fault,log)
                assert ('commit' in log)==(ok or fault=='commit'), log
                assert (not log)==(fault in ('extra','slot','mismatch','suffix','badboard')), log
                if log:
                    assert log[0]==f'kernel{3-part} rootfs{3-part}'
                if ok:
                    expected = commands[3-part]
                    assert (t/'bootcmd').read_text().strip() == (f'"{expected}"' if fault=='quoted' else expected)
                    assert log[1:]==['restore','sync','commit']
                else:
                    assert (t/'boot_part').read_text()==str(part)
print('PASS: mock inactive-slot writes, readback, restore, commit and faults')
