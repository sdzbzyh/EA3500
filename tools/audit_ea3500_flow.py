"""对固定 Linux 源码检查能力传播、连接标记及快路径计账顺序，非运行时探针。"""
from pathlib import Path
import sys

root = Path(sys.argv[1])


def ordered(name, *tokens):
    text = (root/(name+'.c')).read_text()
    pos = 0
    for token in tokens:
        found = text.find(token, pos)
        if found < 0:
            raise ValueError(f'{name}: missing or reordered {token}')
        pos = found + len(token)


ordered('mv643xx_eth', 'CHECKSUM_PARTIAL', 'tag_bytes = hdr_len - ETH_HLEN',
        'length - hdr_len > mp->shared->tx_csum_limit', 'tag_bytes & ~12',
        'skb_checksum_help(skb)', 'MAC_HDR_EXTRA_4_BYTES', 'MAC_HDR_EXTRA_8_BYTES',
        'dev->features = NETIF_F_SG | NETIF_F_IP_CSUM | NETIF_F_TSO;',
        'dev->vlan_features = dev->features;', 'dev->features |= NETIF_F_RXCSUM;')
ordered('user', 'dsa_user_xmit(', 'p->xmit(skb, dev)', 'user->features = conduit->vlan_features')
ordered('nft_flow_offload', 'nf_conntrack_tcp_established(ct)', 'NF_CT_EXT_HELPER',
        'nf_ct_is_confirmed(ct)', 'test_and_set_bit(IPS_OFFLOAD_BIT',
        'flow_offload_add(flowtable, flow)', 'clear_bit(IPS_OFFLOAD_BIT')
ordered('nf_conntrack_standalone', 'seq_print_acct(s, ct, IP_CT_DIR_ORIGINAL)',
        'seq_print_acct(s, ct, IP_CT_DIR_REPLY)', '[HW_OFFLOAD]', '[OFFLOAD]')
ordered('nf_flow_table_ip', 'nf_flow_nat_ip(flow, skb', 'ip_decrease_ttl(iph)',
        'NF_FLOWTABLE_COUNTER', 'nf_ct_acct_update(', 'neigh_xmit(NEIGH_ARP_TABLE',
        'NF_FLOWTABLE_COUNTER', 'nf_ct_acct_update(', 'neigh_xmit(NEIGH_ND_TABLE')
print('PASS: IPv4 TX eligibility, DSA inheritance, flow admission, flags and conditional accounting')
