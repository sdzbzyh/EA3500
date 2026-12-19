#!/bin/sh
# 只读当前内存构成；输出固定进程分类，不输出参数、文件名或任意进程名称。
set -eu
awk '
FILENAME=="/proc/meminfo" && /^(MemTotal|MemAvailable|Slab|SReclaimable|SUnreclaim|Shmem|SwapFree|SwapCached|KernelStack|PageTables|AnonPages|Dirty|Writeback):/ {print $1,$2,"KiB"}
FILENAME=="/proc/vmstat" && /^(allocstall_normal|pgscan_direct|pswpin|pswpout|oom_kill) / {print $1,$2}
' /proc/meminfo /proc/vmstat
if [ -r /sys/block/zram0/mm_stat ]; then
    awk '{print "zram_bytes original compressed physical peak",$1,$2,$3,$5}' /sys/block/zram0/mm_stat
fi
# smaps_rollup 可能未编入小内存内核，缺失时不把 RSS 当作 PSS。
awk '
BEGIN {
    for(i=1;i<ARGC;i++) {
        path=ARGV[i]; group="other"; rss=0
        while ((getline line < path)>0) {
            split(line,f)
            if (f[1]=="Name:" && f[2] ~ /^(hostapd|wpa_supplicant|netifd|procd|ubusd|rpcd|uhttpd|dnsmasq|odhcpd|dropbear|ntpd|klogd|logd|ash|awk)$/) group=f[2]
            if (f[1]=="VmRSS:") rss=f[2]+0
        }
        close(path)
        if (!rss) continue
        total[group]+=rss; count[group]++
        sub(/status$/,"smaps_rollup",path)
        while ((getline line < path)>0) {
            split(line,f)
            if (f[1]=="Pss:") {pss[group]+=f[2]; measured[group]++; break}
        }
        close(path)
    }
    for(g in total) print "group",g,"tasks",count[g],"rss_KiB",total[g],"pss_KiB",(measured[g]==count[g]?pss[g]:"NA")
    exit
}' /proc/[0-9]*/status
