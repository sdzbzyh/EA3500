"""检查 EA3500 升级包结构，不解包到磁盘，不代替设备 sysupgrade 兼容检查。"""
import sys
import tarfile
from ram_image import check


def verify(path):
    with tarfile.open(path, 'r:') as archive:
        parts = {}
        directory = None
        for item in archive:
            if item.isdir():
                if directory is not None or item.name not in ('sysupgrade-linksys_ea3500', 'sysupgrade-linksys,ea3500'):
                    raise ValueError('非预期升级目录')
                directory = item.name
                continue
            prefix, _, name = item.name.partition('/')
            if (prefix != directory
                    or not item.isfile() or name in parts or name not in ('CONTROL', 'kernel', 'root')):
                raise ValueError('升级包结构异常：' + item.name)
            limit = {'CONTROL': 4096, 'kernel': 4 << 20, 'root': 16 << 20}[name]
            if not 0 < item.size <= limit:
                raise ValueError('空文件或超过分区上限：' + name)
            parts[name] = archive.extractfile(item).read()
        if set(parts) != {'CONTROL', 'kernel', 'root'} or not parts['root'].startswith(b'hsqs'):
            raise ValueError('缺少升级组件或根文件系统不是 SquashFS')
        if parts['CONTROL'].strip() != ('BOARD=' + directory[len('sysupgrade-'):]).encode():
            raise ValueError('CONTROL 板型与目录不符')
        check(parts['kernel'], 0x8000)
        print('内核原始预留剩余字节（未计坏块）：', (4 << 20) - len(parts['kernel']))
        print('EA3500 NAND uImage CRC 和地址通过；内核及根文件系统字节数：',
              len(parts['kernel']), len(parts['root']))


if __name__ == '__main__':
    verify(sys.argv[1])
