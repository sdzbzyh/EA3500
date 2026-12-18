"""仅生成临时离线抓包样本。"""
from pathlib import Path
from tempfile import TemporaryDirectory
import struct
from ea3500_isolation import inspect, verdict

macs = [bytes([2, 0, 0, 0, 0, i]) for i in (1, 2)]
arp = bytes.fromhex('08060001080006040001') + bytes(20)
dhcp = b'\x08\x00\x45'+bytes(8)+b'\x11'+bytes(10)+b'\x00D\x00C'+bytes(240)+bytes.fromhex('63825363')
nd = b'\x86\xdd\x60'+bytes(5)+b'\x3a\xff'+bytes(32)+b'\x87'+bytes(23)
with TemporaryDirectory() as tmp:
    paths = [Path(tmp)/x for x in ('lan','wan')]
    for scenario, expected in [('clean',0),('missing',2),('leak',1),('vlan',1)]:
        for side, path in enumerate(paths):
            with path.open('wb') as out:
                out.write(struct.pack('<IHHIIII', 0xa1b2c3d4, 2, 4, 0, 0, 65535, 1))
                samples = [arp, arp, dhcp, nd, arp, dhcp, nd, arp]
                if scenario=='missing' and side:
                    samples[2]=arp
                for i, data in enumerate(samples):
                    foreign = side and i==4 and scenario in ('leak','vlan')
                    tag = bytes.fromhex('81000001') if scenario=='vlan' else b''
                    frame = b'\xff'*6+macs[0 if foreign else side]+tag+data
                    out.write(struct.pack('<IIII', 3*i, 0, len(frame), len(frame))+frame)
        assert verdict(inspect(paths,macs))==expected
    paths[0].write_bytes(paths[0].read_bytes()[:-2])
    try:
        inspect(paths,macs)
    except ValueError:
        pass
    else:
        raise AssertionError('未拒绝截断帧')
print('PASS: offline Ethernet capture, missing coverage, leak, VLAN, truncation')
