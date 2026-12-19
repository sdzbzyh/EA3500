"""用模拟 iw/dmesg 检查 LuCI 只读无线摘要，不接触宿主的内核日志。"""
from pathlib import Path
import subprocess
import shutil

base = Path(__file__).resolve().parents[1]/'firmware/openwrt-25.12/experimental/split'
source = (base/'runtime/usr/sbin/ea3500-diagnostics').read_text()
part = source[source.index('iw dev 2>'):]
mock = '''iw() {
cat <<'DATA'
Interface phy1-ap0
    ssid PRIVATE
    channel 36 (5180 MHz), width: 40 MHz, center1: 5190 MHz
    txpower 18.00 dBm
DATA
}
dmesg() {
cat <<'DATA'
[2.0] ieee80211 phy1: EA3500 AP queues wmm=4 ampdu=6
[3.0] ieee80211 phy1: EA3500 TX BA ok=1 fail=0 tid=2 window=64 rc=0
[4.0] ieee80211 phy1: EA3500 TX BA ok=2 fail=0 tid=2 window=64 rc=0
[5.0] ieee80211 phy1: EA3500 RX invalid count=3 last_mhz=5180
[6.0] ieee80211 phy0: EA3500 TX BA ok=0 fail=1 PRIVATE
[7.0] unrelated PRIVATE
DATA
}
'''
for shell in [['sh']]+([['busybox','ash']] if shutil.which('busybox') else []):
    out = subprocess.run(shell, input=mock+part, capture_output=True, text=True, check=True).stdout
    assert set(out.splitlines()) == {'Radio phy1-ap0 36 40 18.00',
        'WifiStat phy1-ap0 ok 2','WifiStat phy1-ap0 fail 0','WifiStat phy1-ap0 ampdu 6',
        'WifiStat phy1-ap0 count 3','WifiStat phy0-ap0 ok 0','WifiStat phy0-ap0 fail 1'},out
print('PASS: iw and MWL8K numeric summaries, separate PHY, latest counters and privacy')
