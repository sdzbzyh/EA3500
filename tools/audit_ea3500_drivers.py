"""只读复核 OEM 备槽 gzip、串口与上游驱动，输出定向证据，不提取用户数据。"""
import hashlib
from pathlib import Path
import re
import struct
import sys
import zlib

repo = Path(__file__).resolve().parents[1]
parts = repo/'analysis-ready/partitions'
for slot, filename, start in [(1,'mtd3-kernel1.bin',0),(2,'mtd5-kernel2.bin',0x40000)]:
    image = (parts/filename).read_bytes()[start:]
    magic, _, _, size, _, _, crc = struct.unpack_from('>7I',image)
    payload = image[64:64+size]
    assert magic == 0x27051956 and len(payload) == size
    if zlib.crc32(payload) != crc:
        if slot == 2:
            raise ValueError('备槽校验异常')
        print('OEM 1: CRC mismatch; excluded')
        continue
    with_header = payload.index(b'\x1f\x8b\x08')
    gz = zlib.decompressobj(31)
    kernel = gz.decompress(payload[with_header:], 16<<20)
    assert gz.eof and slot == 2
    assert hashlib.sha256(kernel).hexdigest() == 'f55ff3b15d61c7fca8f3681c6cd484bc05fa522b9197082003b90005054a0428'
    assert b'mv_eth_rx_pool_fill' in kernel and b'Linux version 2.6.35.8' in kernel
    print('OEM 2: gzip offset', hex(start+64+with_header), 'bytes', len(kernel))
    strings = re.findall(rb'[ -~]{4,}',kernel)
    for marker in ('segmentation offload','receive offload','mvNfp','fastpath','fast_nat','hw_nat','mv_eth_nfp','nfp_init','fastnat','mv_nfp'):
        print(marker, sum(marker.lower().encode() in s.lower() for s in strings))

log = (repo/'com15.log.txt').read_text(errors='replace')
for expected in ['4 RX queues','2 TX Queues','q0=128 q1=128 q2=128 q3=128','q0=532 q1=532',
                 'SKB Recycle supported - (Disabled)','SKB Reuse supported - (Disabled)']:
    assert expected in log
print('OEM serial: 4 RX x 128, 2 TX x 532; SKB reuse/recycle disabled')
eth, tag, mwl = [Path(p).read_text() for p in sys.argv[1:4]]
for key, n in [('RX',128),('TX',512)]:
    assert re.search(rf'#define DEFAULT_{key}_QUEUE_SIZE\s+{n}\b',eth)
for text in ('set_rx_coal(mp, 250)', 'set_tx_coal(mp, 0)', 'skb_checksum_help(skb)',
             'tso_build_hdr(', 'netif_napi_add(', 'NETIF_F_SG | NETIF_F_IP_CSUM | NETIF_F_TSO'):
    assert text in eth
assert 'skb_pull_rcsum(skb, DSA_HLEN)' in tag
print('Linux source defaults: 128 RX / 512 TX, coalesce 250/0 us; not device readings')
assert mwl.count('if (rxd->channel > 14)') == 2 and 'ieee80211_hw_set(hw, HAS_RATE_CONTROL)' in mwl
for cap in (0x2fef6bb9, 0x2fefebbc):
    flags = {k: int(re.search(rf'#define MWL8K_CAP_{k}\s+(0x[0-9a-fA-F]+)',mwl)[1],16)
             for k in ('AMPDU','MAX_AMSDU','RX_ANTENNA_MASK','TX_ANTENNA_MASK')}
    print(hex(cap), 'RX/TX mask bits', *(bin(cap & flags[k+'_ANTENNA_MASK']).count('1') for k in ('RX','TX')),
          'AMPDU/MAX_AMSDU flags', *(bool(cap & flags[k]) for k in ('AMPDU','MAX_AMSDU')))

# 固定 backports 对应上游；独立调用仍可只提供原三个文件。
for token in ('MWL8K_AMPDU_PACKET_THRESHOLD 64', 'tx_stats->pkts > MWL8K_AMPDU_PACKET_THRESHOLD',
              'tx_stats->start_time + HZ', 'mwl8k_tx_count_packet(sta, tid)',
              'mwl8k_ampdu_allowed(sta, tid)', 'ieee80211_hw_set(hw, AMPDU_AGGREGATION)',
              'info->status.rates[0].idx = -1', 'IEEE80211_HT_CAP_MAX_AMSDU'):
    assert token in mwl, token
assert not re.search(r'ieee80211_hw_set\(\w+,\s*TX_AMSDU\)',mwl)
for caps, tx in [(0x2fef6bb9,5),(0x2fefebbc,7)]:
    assert (caps>>14)&7 == tx and (caps>>17)&7 == 7
    for feature in ('SHORTGI_20MHZ','SHORTGI_40MHZ','40MHZ','MIMO','AMPDU','MAX_AMSDU'):
        mask = re.search(rf'#define MWL8K_CAP_{feature}\s+(0x[0-9a-fA-F]+)',mwl)[1]
        assert caps & int(mask,16), feature
if len(sys.argv)==5:
    mac = Path(sys.argv[4]).read_text()
    assert 'if (!ieee80211_hw_check(&local->hw, TX_AMSDU))\n\t\treturn false;' in mac
    assert 'frag_tail = &skb_shinfo(head)->frag_list;' in mac and '*frag_tail = skb;' in mac
    assert 'dma_map_single(&priv->pdev->dev, skb->data, skb->len,' in mwl
    print('PASS: HT masks, per-TID AMPDU gate, mac80211 TX_AMSDU prerequisite')
