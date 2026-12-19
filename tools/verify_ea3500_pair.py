"""离线检查同一次 GitHub Actions 的 RAM / NAND ZIP，禁止解压到用户路径或刷写。"""
import argparse
from hashlib import sha256
from pathlib import Path
import re
import sys
import tarfile
import tempfile
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'firmware/openwrt-25.12/experimental/split'))
from ram_image import check, DEST
from check_nand import verify


def read(path, digest):
    if path.stat().st_size > 64 << 20 or sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError('外部 ZIP 摘要错误或文件过大')
    with zipfile.ZipFile(path) as z:
        names = set(z.namelist())
        if (len(names) != len(z.infolist()) or sum(i.file_size for i in z.infolist()) > 64 << 20
                or not all(re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_.+-]*', n) for n in names)):
            raise ValueError('归档成员重复、超限或名称异常')
        contents = {}
        for line in z.read('SHA256SUMS').decode().splitlines():
            signature, name = line.split('  ',1)
            if name not in names or name in contents or name == 'SHA256SUMS':
                raise ValueError('内部摘要清单异常')
            contents[name] = z.read(name)
            if sha256(contents[name]).hexdigest() != signature:
                raise ValueError('内部摘要不匹配')
        if set(contents) != names-{'SHA256SUMS'}:
            raise ValueError('摘要未覆盖全部文件')
    return contents


def pair(ram, nand, run):
    manifests = [n for n in ram if n.endswith('.manifest')]
    if len(manifests)!=1 or [n for n in nand if n.endswith('.manifest')] != manifests:
        raise ValueError('缺少唯一的软件清单')
    for name in ['build','ea3500-build.config','feed-revisions.txt',*manifests]:
        if not ram[name] or ram[name] != nand[name]:
            raise ValueError('两包不一致：'+name)
    build = ram['build'].decode().splitlines()
    if 'GITHUB_RUN_ID: '+run not in build or not any(re.fullmatch('GITHUB_SHA: [0-9a-f]{40}',s) for s in build):
        raise ValueError('构建身份不符')
    images = lambda data: [n for n in data if n.endswith(('.bin','.uImage'))]
    if images(ram) != ['ea3500-ram16.uImage']:
        raise ValueError('RAM 包内容错误')
    check(ram['ea3500-ram16.uImage'], DEST)
    candidates = images(nand)
    if len(candidates)!=1 or not candidates[0].endswith('sysupgrade.bin'):
        raise ValueError('NAND 包内容错误')
    with tempfile.TemporaryDirectory() as work:
        image = Path(work)/'candidate.bin'
        image.write_bytes(nand[candidates[0]])
        verify(image)
    print('\n'.join(build))
    print('两包摘要、构建身份、配置、清单和镜像结构匹配；不代表授权刷写。')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('run')
    for role in ('ram','nand'):
        p.add_argument(role,type=Path)
        p.add_argument(role+'_sha256',help='GitHub 对应 ZIP 的 SHA256（64 位十六进制）')
    args = p.parse_args()
    try:
        pair(read(args.ram,args.ram_sha256),read(args.nand,args.nand_sha256),args.run)
    except (ValueError, OSError, KeyError, zipfile.BadZipFile, tarfile.TarError) as exc:
        p.error(str(exc))
