#!/bin/sh
# 外部有线 WAN 测试中段运行。只输出聚合计数，不打印地址、连接或规则。
set -eu
export LC_ALL=C
port=${1:-5201}
case $port in ''|*[!0-9]*|0*) exit 2;; esac
[ "$port" -le 65535 ] || exit 2
ct=/proc/net/nf_conntrack
if [ ! -r "$ct" ]; then echo 'conntrack_proc unavailable'; exit 3; fi
acct=unknown
if [ -r /proc/sys/net/netfilter/nf_conntrack_acct ]; then
    read -r acct < /proc/sys/net/netfilter/nf_conntrack_acct
fi
echo "conntrack_acct $acct"
sample() {
    read -r now rest < /proc/uptime
    echo "uptime $now"
    for dev in eth0 eth1; do
        for key in rx_bytes tx_bytes rx_dropped tx_dropped rx_errors tx_errors; do
            read -r n < "/sys/class/net/$dev/statistics/$key"
            echo "$dev/$key $n"
        done
    done
    awk -v port="$port" '
    ($1=="ipv4" || $1=="ipv6") && ($3=="tcp" || $3=="udp") {
        found=0; b=0; sw=0; hw=0
        for (i=4;i<=NF;i++) {
            if ($i ~ /^dport=/ && !found) {
                if ($i != "dport=" port) next
                found=1
            }
            if ($i=="[OFFLOAD]") sw=1
            if ($i=="[HW_OFFLOAD]") hw=1
            if ($i ~ /^bytes=[0-9]+$/) bytes[++b]=substr($i,7)
        }
        if (!found) next
        k=$1 "/" $3 "/" (hw?"hw":sw?"sw":"plain")
        flows[k]++
        if (b==2) {acct[k]++; orig[k]+=bytes[1]; reply[k]+=bytes[2]}
    }
    END {
        for (k in flows)
            printf "group %s flows=%d accounted=%d orig_bytes=%.0f reply_bytes=%.0f\n", k,flows[k],acct[k],orig[k],reply[k]
        print "snapshot_end"
    }' "$ct"
}
{
    sample
    sleep 10
    sample
    echo complete
} | awk '
$1=="uptime" {phase++; if (phase==1) start=$2; else dt=$2-start; next}
$1=="group" {print phase,$0; next}
$1=="snapshot_end" {print phase,"snapshot_end"; ends++; next}
$1=="complete" {done=1; next}
$1 ~ /^eth[01]\// && $2 ~ /^[0-9]+$/ {
    if (++hits[$1]!=phase) exit 1
    if (phase==1) old[$1]=$2
    else {delta[$1]=$2-old[$1]; if (delta[$1]<0) exit 1}
    next
}
{exit 1}
END {
    if (!done || ends!=2 || phase!=2 || dt<9.9) exit 1
    for (k in delta) n++
    if (n!=12) exit 1
    print "elapsed_s",dt
    for (k in delta) {
        printf "%s delta=%.0f",k,delta[k]
        if (k ~ /_bytes$/) printf " Mbit/s=%.3f",delta[k]*8/dt/1000000
        print ""
    }
}'
