"""EA3500 OEM JFFS2 只读清单；从完整槽读取，不落盘、不执行镜像内容。"""
from collections import defaultdict, Counter
from pathlib import Path
import hashlib
import re
import struct
import zlib


def crc(data):
    return zlib.crc32(data, 0xffffffff) ^ 0xffffffff


def scan(image):
    entries, nodes, stats = {}, defaultdict(list), Counter()
    for m in re.finditer(b'\x85\x19[\x01\x02]\xe0', image):
        i = m.start()
        if i % 4 or i+12 > len(image):
            continue
        size, check = struct.unpack_from('<II', image, i+4)
        if crc(image[i:i+8]) != check:
            continue
        if not stats:
            stats['start'] = i
        raw = image[i:i+size]
        if size > 16384-i%16384 or len(raw)!=size or size<40:
            stats['bad_length'] += 1
            continue
        if raw[2]==1:
            parent, version, ino = struct.unpack_from('<III', raw, 12)
            name = raw[40:]
            if len(name)!=raw[28] or (crc(raw[:32]),crc(name))!=struct.unpack_from('<II',raw,32):
                stats['bad_dir'] += 1
                continue
            key = parent, name
            if key not in entries or version>entries[key][0]:
                entries[key] = version, ino
            stats['dir'] += 1
        else:
            if size<68 or (crc(raw[68:]),crc(raw[:60]))!=struct.unpack_from('<II',raw,60):
                stats['bad_inode'] += 1
                continue
            ino,version,mode = struct.unpack_from('<III', raw,12)
            length, = struct.unpack_from('<I',raw,28)
            offset,csize,dsize,codec = struct.unpack_from('<IIIB',raw,44)
            if mode & 0o170000 == 0o020000:
                stats["char_device"] += 1
                continue
            if csize!=size-68 or offset+dsize>length or length>len(image):
                stats['unsupported'] += 1
                continue
            nodes[ino].append((version,mode,length,offset,dsize,codec,raw[68:]))
            stats['inode'] += 1
    return entries,nodes,stats


def rtime(block, n):
    positions = [0]*256
    out = bytearray()
    if len(block)%2:
        return None
    for value, repeat in zip(block[::2], block[1::2]):
        out.append(value)
        start = positions[value]
        positions[value] = len(out)
        if len(out)+repeat>n:
            return None
        for j in range(repeat):
            out.append(out[start+j])
    return bytes(out)


def recover(parts):
    data, valid = bytearray(), bytearray()
    for _,mode,length,offset,n,codec,block in sorted(parts):
        if mode & 0o170000 != 0o100000:
            return None
        if codec==6:
            dec = zlib.decompressobj()
            block = dec.decompress(block,n+1)
            if not dec.eof or dec.unused_data:
                return None
        elif codec==1:
            block = bytes(n)
        elif codec==2:
            block = rtime(block,n)
            if block is None:
                return None
        elif codec!=0:
            return None
        if len(block)!=n:
            return None
        for buf in (data,valid):
            del buf[length:]
            buf.extend(bytes(length-len(buf)))
        data[offset:offset+n] = block
        valid[offset:offset+n] = b'\1'*n
    return bytes(data) if parts and all(valid) else None


def audit(path):
    entries,nodes,stats = scan(path.read_bytes())
    assert stats['start']==0x2d0000 and stats['inode']>9000
    modules, hits = [], Counter()
    verified = set()
    for (_,name),(_,ino) in entries.items():
        if not ino or not nodes[ino] or nodes[ino][0][1]&0o170000!=0o100000:
            continue
        data = recover(nodes[ino])
        if data is None:
            stats['partial']+=1
            continue
        stats['regular']+=1
        if re.fullmatch(rb'[a-zA-Z0-9_.-]+\.ko',name):
            modules.append(name.decode())
        if name==b'ap8x.ko':
            digest = hashlib.sha256(data).hexdigest()
            assert digest == ('409e81c5f81257c28503489ed55eafb3b21c2b1ddbdd95271a4138ec55433cf9'
                              if path.name.startswith('mtd3') else
                              '1bdf9633bdcb96e8354b84bdb1ebff066649b183191c9667f488a358def42bd5')
            verified.add(name)
        if name==b'service_wifi_infra_phy.sh':
            assert all(b'iwpriv wdev0 '+arg in data for arg in (b'txantenna 5',b'3x3rate 0',b'rxantenna 3'))
            verified.add(name)
        if name==b'service_wifi_user.sh':
            assert all(b'iwpriv $VIRTUAL_INTERFACE '+arg in data for arg in (b'ampdutx 1',b'amsdu 1'))
            verified.add(name)
        if name==b'mod_bdutil.ko' and b'mvEthSwitchRegWrite' in data:
            verified.add(name)
        lower = data.lower()
        for term in (b'mv_nfp',b'mvnfp',b'fastpath',b'fast_nat',b'fastnat',b'hw_nat',b'mv_eth',b'eth_proc',b'mveth'):
            if term in lower:
                hits[term]+=1
    print(path.name,stats,hits)
    assert len(verified)==4 and len(modules)==21
    print('PASS: 21 module entries, ap8x digest, antenna/aggregation scripts and switch symbol')


if __name__=='__main__':
    for name in ('mtd3-kernel1.bin','mtd5-kernel2.bin'):
        audit(Path(__file__).resolve().parents[1]/'analysis-ready/partitions'/name)
