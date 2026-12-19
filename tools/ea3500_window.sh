#!/bin/sh
# 只读串口采样；启动后尽早调用，不能覆盖调用之前的内存低谷。
set -eu
case ${1:-60} in 10|60|180) seconds=${1:-60} ;; *) exit 2 ;; esac
sample() {
    read -r t rest < /proc/uptime
    echo "uptime_s $t"
    # Linux mdio_bus statistics 是软件累计值；不调用 ethtool 或访问 PHY 寄存器。
    for dir in /sys/class/mdio_bus/*/statistics; do
        [ -r "$dir/transfers" ] || continue
        bus=${dir%/statistics}
        for file in "$dir"/transfers "$dir"/reads "$dir"/writes "$dir"/errors "$dir"/transfers_*; do
            [ -r "$file" ] || continue
            read -r n < "$file" || return 1
            printf 'mdio/%s/%s %s\n' "${bus##*/}" "${file##*/}" "$n"
        done
    done
    awk '
    FILENAME=="/proc/interrupts" && $NF ~ /(mdio-bus|eth0|eth1|mwl8k)$/ {print "irq" $1 $NF,$2}
    /^(MemAvailable|SwapFree|SUnreclaim):/ {print $1,$2}
    /^(allocstall_normal|pgscan_direct|pswpin|pswpout|oom_kill) / {print $1,$2}
    FILENAME=="/proc/stat" && $1=="cpu" {print "irq_ticks",$7; print "softirq_ticks",$8}
    ' /proc/interrupts /proc/meminfo /proc/vmstat /proc/stat
}
{
    sample
    for i in $(seq 1 "$seconds"); do sleep 1; awk '/^MemAvailable:/{print "min",$2}' /proc/meminfo; done
    sample
    echo complete
} | awk -v duration="$seconds" '
$1=="complete" {done=1; next}
NF!=2 || $2 !~ /^[0-9]+([.][0-9]+)?$/ {exit 1}
$1=="uptime_s" {phase++}
$1!="min" && ++hits[$1]!=phase {exit 1}
$1=="min" || $1=="MemAvailable:" {if (!seen++ || $2<low) low=$2}
$1=="min" {next}
!($1 in first) {first[$1]=$2; next}
$1=="uptime_s" {dt=$2-first[$1]; if(dt<duration-0.1)exit 1; print "elapsed_s",dt; next}
$1 ~ /:$/ {print $1,first[$1],"->",$2,"KiB"; next}
/^mdio\// {mdio=1; if ($1 ~ /\/transfers_/ && $2==first[$1]) next}
{d=$2-first[$1]; if(d<0 || dt<=0)exit 1; printf "%s delta=%d rate=%.2f/s\n",$1,d,d/dt}
END {
    if (!done || phase!=2 || seen!=duration+2 || hits["oom_kill"]!=2) exit 1
    for (k in hits) if (hits[k]!=2) exit 1
    if (!mdio) print "mdio_statistics unavailable"
    print "sampled_min_available_KiB",low
}'
