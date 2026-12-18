#!/bin/sh
# 在路由器上采集五分钟载波、丢包和错误计数；不修改网络配置。
set -eu
cd /sys/class/net/internet || exit 1
echo 'uptime_s carrier changes down up rx_errors tx_errors rx_dropped tx_dropped'
i=0
while [ "$i" -le 60 ]; do
    read -r now rest < /proc/uptime
    printf '%s' "$now"
    for f in carrier carrier_changes carrier_down_count carrier_up_count statistics/rx_errors statistics/tx_errors statistics/rx_dropped statistics/tx_dropped; do
        value=$(cat "$f" 2>/dev/null) || value=NA
        printf ' %s' "$value"
    done
    printf '\n'
    i=$((i+1))
    [ "$i" -gt 60 ] || sleep 5
done
