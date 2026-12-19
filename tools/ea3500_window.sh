#!/bin/sh
# 只读串口采样；启动后尽早调用，不能覆盖调用之前的内存低谷。
set -eu
case ${1:-60} in 10|60|180) seconds=${1:-60} ;; *) exit 2 ;; esac
sample() {
    awk '
    FILENAME=="/proc/uptime" {print "uptime_s",$1}
    FILENAME=="/proc/interrupts" && $NF ~ /(mdio-bus|eth0|eth1|mwl8k)$/ {print "irq" $1 $NF,$2}
    /^(MemAvailable|SwapFree|SUnreclaim):/ {print $1,$2}
    /^(allocstall_normal|pgscan_direct|pswpin|pswpout|oom_kill) / {print $1,$2}
    FILENAME=="/proc/stat" && $1=="cpu" {print "irq_ticks",$7; print "softirq_ticks",$8}
    ' /proc/uptime /proc/interrupts /proc/meminfo /proc/vmstat /proc/stat
}
{
    sample
    for i in $(seq 1 "$seconds"); do sleep 1; awk '/^MemAvailable:/{print "min",$2}' /proc/meminfo; done
    sample
} | awk '
$1=="min" || $1=="MemAvailable:" {if (!seen++ || $2<low) low=$2}
$1=="min" {next}
!($1 in first) {first[$1]=$2; next}
$1=="uptime_s" {dt=$2-first[$1]; if(dt<=0)exit 1; print "elapsed_s",dt; next}
$1 ~ /:$/ {print $1,first[$1],"->",$2,"KiB"; next}
{d=$2-first[$1]; if(d<0 || dt<=0)exit 1; printf "%s delta=%d rate=%.2f/s\n",$1,d,d/dt}
END {if(dt<=0 || !seen)exit 1; print "sampled_min_available_KiB",low}'
