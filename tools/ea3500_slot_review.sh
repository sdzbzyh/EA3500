#!/bin/sh
# 仅核对启动参数和当前布局。不要输出完整环境，也不调用上游选槽函数。
set -eu
export LC_ALL=C
fail() { echo "STOP: $1" >&2; exit 1; }

check_geometry() {
    # NAND boots can rename only the rootfs actually attached to ubi0.
    local backing=none
    if [ -r "$3" ]; then
        backing=$(cat "$3") || fail 'ubi0 backing partition'
        case "$backing" in 4|6) ;; *) fail 'ubi0 backing partition' ;; esac
    fi
    awk -v active="$backing" 'BEGIN { split("u-boot u_env s_env kernel1 rootfs1 kernel2 rootfs2 syscfg unused", n)
                 split("00080000 00004000 00004000 01400000 01000000 01400000 01000000 01600000 00178000", s) }
         /^mtd/ { i++
                  if ((i==5 || i==7) && active==i-1 && $4=="\"ubi\"") n[i]="ubi"
                  if (NF != 4 || $1 != ("mtd" (i-1) ":") || $2 != s[i] ||
                        $3 != "00004000" || $4 != ("\"" n[i] "\"")) bad=1 }
         END { exit (bad || i != 9) }' "$1" || fail 'MTD layout'
    awk 'NF && $1 !~ /^#/ { n++; if (NF != 4 || $1 != "/dev/mtd1" || $2 != "0x0" ||
         $3 != "0x4000" || $4 != "0x4000") bad=1 } END { exit (bad || n != 1) }' "$2" || fail 'fw_env.config'
}

read_key() {
    fw_printenv -n "$1" || fail "cannot read $1"
}

check_read() {
    cmd=$(read_key "$1") || exit 1
    case "$cmd" in
        "nand read.e 0x2000000 $2 0x400000;"*) echo "$1: 4 MiB" ;;
        "nand read.e 0x2000000 $2 0x300000;"*) echo "$1: legacy 3 MiB"; legacy=1 ;;
        *) fail "$1 unexpected read command" ;;
    esac
}

review() {
    check_geometry "$1" "$2" "$4"
    legacy=0
    check_read nandboot 0x200000
    check_read altnandboot 0x1600000
    [ "$legacy" = 0 ] || fail 'legacy boot read length'
    part=$(read_key boot_part) || exit 1
    cmd=$(read_key bootcmd) || exit 1
    case "$part:$cmd" in
        '1:run nandboot'|'1:"run nandboot"') expected=4 ;;
        '2:run altnandboot'|'2:"run altnandboot"') expected=6 ;;
        *) fail 'boot_part/bootcmd unknown or inconsistent' ;;
    esac
    echo "environment selected slot: $part"
    if awk '$2=="/" && ($3=="tmpfs" || $3=="ramfs") { found=1 } END { exit !found }' "$3"; then
        fail 'RAM root: cannot confirm active NAND slot'
    fi
    awk '$2=="/rom" && $3=="squashfs" { found=1 } END { exit !found }' "$3" || fail 'unknown root'
    [ -r "$4" ] && [ "$(cat "$4")" = "$expected" ] || fail 'ubi0 backing partition unknown or inconsistent'
    echo 'Observed geometry, read prefixes and ubi0 agree; NOT flash approval.'
}

[ "$(cat /tmp/sysinfo/board_name)" = linksys,ea3500 ] || fail 'board'
review /proc/mtd /etc/fw_env.config /proc/mounts /sys/class/ubi/ubi0/mtd_num
