"""Replay the measured IRQ interval; MDIO sysfs values below are synthetic."""
from pathlib import Path
import shutil
import subprocess
import tempfile

script = Path(__file__).with_name('ea3500_window.sh').read_text()
with tempfile.TemporaryDirectory() as root:
    wd = Path(root)
    for phase, irq in enumerate((612209, 634895)):
        proc = wd/str(phase)/'proc'
        proc.mkdir(parents=True)
        (proc/'uptime').write_text(f'{100+phase*60}.00 0\n')
        (proc/'interrupts').write_text(f'28: {irq} controller Edge f1072004.mdio-bus\n')
        (proc/'meminfo').write_text(f'MemAvailable: {12000-phase} kB\n')
        (proc/'vmstat').write_text('oom_kill 0\n')
        (proc/'stat').write_text('cpu 1 2 3 4 5 6 7\n')
        stats = wd/str(phase)/'sys/class/mdio_bus/test:0/statistics'
        stats.mkdir(parents=True)
        for name in ('transfers', 'transfers_28', 'errors'):
            (stats/name).write_text(str(0 if name=='errors' else phase*120)+'\n')
    script = script.replace('/proc/', '$phase/proc/').replace('/sys/', '$phase/sys/').replace('set -eu','set -eu\nphase=0').replace('sleep 1;', 'phase=1;')
    # Expand paths passed to awk; the fixture uses relative filenames.
    script = script.replace('"$phase/proc/interrupts"','ARGV[1]').replace('"$phase/proc/stat"','ARGV[4]')
    for cmd in [['sh']]+([['busybox','ash']] if shutil.which('busybox') else []):
        result = subprocess.run(cmd, input=script, cwd=wd, text=True, capture_output=True, check=True)
        assert 'delta=22686 rate=378.10/s' in result.stdout, result.stdout
        assert 'mdio/test:0/transfers_28 delta=120 rate=2.00/s' in result.stdout
        assert 'sampled_min_available_KiB 11999' in result.stdout
    (stats/'errors').unlink()
    assert subprocess.run(['sh'], input=script, cwd=wd, text=True, capture_output=True).returncode
print('PASS: timed IRQ replay, synthetic MDIO address counters and missing sample')
