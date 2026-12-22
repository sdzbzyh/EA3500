"""只使用临时合成归档。"""
from verify_ea3500_pair import read, pair
from pathlib import Path
from hashlib import sha256
import tempfile
import zipfile
import tarfile
import struct
import io
import zlib


def sample(addr):
    payload = bytes(36)+struct.pack('<I',0x016f2818)+b'linksys,ea3500\0'
    head = bytearray(struct.pack('>7I4B32x',0x27051956,0,0,len(payload),addr,addr,zlib.crc32(payload),5,2,2,0))
    struct.pack_into('>I',head,4,zlib.crc32(head))
    return head+payload


def reject(fn,*args):
    try:
        fn(*args)
    except ValueError:
        return
    raise AssertionError('未拒绝异常归档')


with tempfile.TemporaryDirectory() as tmp:
    p = Path(tmp)/'input.zip'
    common = {'build':b'GITHUB_RUN_ID: 1\nGITHUB_SHA: '+b'1'*40,'ea3500-build.config':b'config',
              'feed-revisions.txt':b'feeds','profile.manifest':b'packages'}
    def archive(name,data):
        contents = {**common,name:data}
        with zipfile.ZipFile(p,'w') as z:
            for key,value in contents.items():
                z.writestr(key,value)
            z.writestr('SHA256SUMS',''.join(f'{sha256(v).hexdigest()}  {k}\n' for k,v in contents.items()))
        return read(p,sha256(p.read_bytes()).hexdigest())
    ram = archive('ea3500-ram16.uImage',sample(0x1000000))
    reject(read,p,'0'*64)
    data = io.BytesIO()
    with tarfile.open(fileobj=data,mode='w') as tar:
        folder = tarfile.TarInfo('sysupgrade-linksys_ea3500/')
        folder.type = tarfile.DIRTYPE
        tar.addfile(folder)
        for key,value in [('CONTROL',b'BOARD=linksys_ea3500\n'),('kernel',sample(0x8000)),('root',b'hsqs')]:
            item = tarfile.TarInfo(folder.name+key)
            item.size = len(value)
            tar.addfile(item,io.BytesIO(value))
    nand = archive('sysupgrade.bin',data.getvalue())
    pair(ram,nand,'1')
    reject(pair,ram,nand,'2')
    reject(pair,ram,{**nand,'build':b'other'},'1')
    reject(pair,ram,{**nand,'factory.bin':b'x'},'1')
print('PASS: synthetic paired archives and mismatches')

from ea3500_release_check import validate, select, resolve_run_sha, PREFIXES
sha = '1'*40
info = dict(id=1, head_sha=sha, path='.github/workflows/ea3500-split.yml',
            event='push', status='completed', conclusion='success')
validate(1,sha,info)
assert resolve_run_sha('1'*7,info) == sha
assert resolve_run_sha(sha,info) == sha
reject(resolve_run_sha,'2'*7,info)
reject(resolve_run_sha,'1'*41,info)
for bad in [dict(status='pending'),dict(conclusion='failure'),dict(path='other'),dict(head_sha='2'*40)]:
    reject(validate,1,sha,{**info,**bad})
artifacts = [dict(name=p+sha,expired=False,size_in_bytes=123,digest='sha256:'+sha+'0'*24,id=i+1)
             for i,p in enumerate(PREFIXES)]
response = dict(total_count=2,artifacts=artifacts[::-1])
assert select(response,sha)==artifacts
for bad in [dict(expired=True),dict(digest=''),dict(size_in_bytes=0),dict(name=artifacts[1]['name'])]:
    reject(select,dict(total_count=2,artifacts=[{**artifacts[0],**bad},artifacts[1]]),sha)
print('PASS: Actions source, state, identity, ordering, expiry and artifact metadata')
