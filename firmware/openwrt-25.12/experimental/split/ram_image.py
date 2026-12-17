"""EA3500：校验旧式 ARM uImage，仅为 TFTP 实验重定位 zImage 外层头。"""
import struct
import sys
from pathlib import Path
from zlib import crc32

TFTP = 0x02000000
DEST = 0x01000000


def check(data, addr):
    if len(data) < 112:
        raise ValueError('镜像截断')
    magic, hcrc, _, size, load, entry, dcrc, os_id, arch, kind, comp = struct.unpack_from('>7I4B', data)
    if (magic, os_id, arch, kind, comp) != (0x27051956, 5, 2, 2, 0):
        raise ValueError('不是无外层压缩的 Linux ARM kernel uImage')
    if (load, entry) != (addr, addr) or size != len(data) - 64:
        raise ValueError('地址或负载长度不符')
    if crc32(data[:4] + bytes(4) + data[8:64]) != hcrc or crc32(data[64:]) != dcrc:
        raise ValueError('uImage CRC 错误')
    if struct.unpack_from('<I', data, 64 + 36)[0] != 0x016f2818:
        raise ValueError('无 ARM zImage 魔数')
    if b'linksys,ea3500\x00' not in data[64:]:
        raise ValueError('未找到 EA3500 设备树标识')
    if addr + size > TFTP or TFTP + len(data) > 64 * 1024**2:
        raise ValueError('搬运区间重叠或超过 RAM')
    return size


def relocate(data):
    size = check(data, 0x8000)
    print(f'原始搬运范围 [0x8000, {0x8000 + size:#x})，进入 U-Boot 代码区：{0x8000 + size > 0x600000}')
    header = bytearray(data[:64])
    struct.pack_into('>I', header, 4, 0)
    struct.pack_into('>II', header, 16, DEST, DEST)
    struct.pack_into('>I', header, 4, crc32(header))
    result = bytes(header) + data[64:]
    check(result, DEST)
    print(f'新搬运范围 [{DEST:#x}, {DEST + size:#x})，TFTP 地址 {TFTP:#x}，文件 {len(result)} 字节')
    return result


if __name__ == '__main__':
    image = relocate(Path(sys.argv[1]).read_bytes())
    with Path(sys.argv[2]).open('xb') as output:
        output.write(image)
