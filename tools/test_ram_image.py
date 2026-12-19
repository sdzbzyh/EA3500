"""合成 uImage 测试：仅测镜像格式和搬运边界，不代表设备启动。"""
from pathlib import Path
import runpy
import struct
from zlib import crc32

relocate = runpy.run_path(str(Path(__file__).resolve().parents[1] /
    'firmware/openwrt-25.12/experimental/split/ram_image.py'))['relocate']


def sample(size):
    body = (bytes(36) + struct.pack('<I', 0x016f2818) + b'linksys,ea3500\0').ljust(size, b'\0')
    head = bytearray(struct.pack('>7I4B32x', 0x27051956, 0, 0, size, 32768, 32768,
                                 crc32(body), 5, 2, 2, 0))
    struct.pack_into('>I', head, 4, crc32(head))
    return bytes(head) + body


src = sample(8 << 20)
result = relocate(src)
assert result[64:] == src[64:]
assert struct.unpack_from('>II', result, 16) == (0x1000000, 0x1000000)
for bad in (src[:-1], src[:-1] + b'x', src[:4] + bytes(4) + src[8:], sample((16 << 20) + 1)):
    try:
        relocate(bad)
    except ValueError:
        continue
    raise AssertionError('未拒绝无效输入')
print('PASS')

import io
import sys
import tarfile
import tempfile
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'firmware/openwrt-25.12/experimental/split'))
from check_nand import verify

with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / 'sysupgrade.bin'
    for case in ('normal', 'ram', 'large', 'mixed', 'board', 'duplicate', 'missing-dir'):
        kernel = {'ram': relocate(sample(4096)), 'large': src}.get(case, sample(4096))
        with tarfile.open(path, 'w') as tar:
            folder = tarfile.TarInfo('sysupgrade-linksys_ea3500/')
            folder.type = tarfile.DIRTYPE
            if case != 'missing-dir':
                tar.addfile(folder)
            ctrl = b'BOARD=other' if case == 'board' else b'BOARD=linksys_ea3500\n'
            files = [('CONTROL', ctrl), ('kernel', kernel), ('root', b'hsqs')]
            if case == 'duplicate':
                files.append(files[-1])
            for name, data in files:
                prefix = 'sysupgrade-linksys,ea3500/' if case == 'mixed' and name == 'root' else folder.name
                item = tarfile.TarInfo(prefix + name)
                item.size = len(data)
                tar.addfile(item, io.BytesIO(data))
        try:
            verify(path)
        except ValueError:
            assert case != 'normal'
        else:
            assert case == 'normal', case
