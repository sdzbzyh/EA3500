#!/bin/sh
# 仅供隔离 RAM 串口台架；不安装进固件。保持 TX 和 ring 不变。
set -eu
[ "${1:-}" = isolated-ram ] || exit 2
case ${2:-} in 250|125|64|32) target=$2;; *) exit 2;; esac
[ "$(cat /tmp/sysinfo/board_name)" = linksys,ea3500 ] || exit 2
awk '$2=="/" && $3=="tmpfs" {ok=1} END{exit !ok}' /proc/mounts || exit 2
[ ! -e /sys/class/ubi/ubi0 ] || exit 2
verify() {
    ethtool -c "$1" | awk -v rx="$2" '
        $1=="rx-usecs:" && $2==rx {r=1}
        $1=="tx-usecs:" && $2=="0" {t=1}
        END {exit !(r && t)}'
}
for dev in eth0 eth1; do
    ethtool -i "$dev" | grep -q '^driver: mv643xx_eth$'
    verify "$dev" 250
done
lock=/tmp/ea3500-coalesce.lock
mkdir "$lock"
changed=''
restore() {
    rc=$?
    trap - EXIT
    trap '' HUP INT TERM
    for dev in $changed; do
        if ! ethtool -C "$dev" rx-usecs 250 || ! verify "$dev" 250; then
            echo "STOP: $dev restore failed; restart RAM lab" >&2
            rc=1
        fi
    done
    rmdir "$lock" || rc=1
    exit "$rc"
}
trap restore EXIT
trap 'exit 1' HUP INT TERM
for dev in eth0 eth1; do
    verify "$dev" 250
    if [ "$target" != 250 ]; then
        changed="$dev $changed"
        ethtool -C "$dev" rx-usecs "$target"
        verify "$dev" "$target"
    fi
done
echo "RX $target us; 60s isolated trial"
sh "${0%/*}/ea3500_window.sh" 60
