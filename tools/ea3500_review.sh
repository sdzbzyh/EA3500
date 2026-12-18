#!/bin/sh
# 串口只读复核，不打印密码、MAC、IP 或引导环境变量。
for i in eth0 eth1 ethernet1 ethernet2 ethernet3 ethernet4 internet; do
    p=/sys/class/net/$i
    printf '%s index/link/carrier/down: ' "$i"
    for f in ifindex iflink carrier carrier_down_count; do
        printf '%s ' "$(cat "$p/$f" 2>/dev/null || echo NA)"
    done
    echo
done
ls /sys/class/net/br-lan/brif/
dmesg | grep -E 'EA3500 (map|monitor|split|RX invalid|TX2 accepted)|WARNING: CPU|[Oo]ut of memory'
for p in /sys/class/ieee80211/phy*/device/driver; do readlink "$p"; done
[ -s /etc/fw_env.config ] && echo 'fw_env.config=present' || echo 'fw_env.config=missing'
ubus list | grep '^dnsmasq'
logread | grep -E 'command failed: Not supported|dnsmasq.*UBus error'
free
