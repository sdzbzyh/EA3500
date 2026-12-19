# EA3500 only. Called after the normal image metadata and running-slot checks.
# Repeat package checks in stage 2; never infer a slot from an empty variable.
ea3500_validate_tar() {
    # dir/kernel/root are also used for readback by the stage-2 caller.
    [ "$(get_magic_long "$1")" = 73797375 ] || return 1
    nand_verify_tar_file "$1" cat >&2 || return 1
    dir=$(tar tf "$1" | awk '
        NR == 1 && /^sysupgrade-linksys[,_]ea3500\/$/ {d=$0; next}
        !d || index($0,d)!=1 {bad=1; next}
        {n[substr($0,length(d)+1)]++}
        END {if (bad || NR!=4 || n["CONTROL"]!=1 || n["kernel"]!=1 || n["root"]!=1) exit 1; print d}') || return 1
    [ -n "$dir" ] || return 1
    local control board
    board=${dir#sysupgrade-}
    control=$(tar xOf "$1" "${dir}CONTROL" | wc -c)
    [ "$control" -gt 0 ] && [ "$control" -le 4096 ] || return 1
    [ "$(tar xOf "$1" "${dir}CONTROL")" = "BOARD=${board%/}" ] || return 1
    kernel=$(tar xOf "$1" "${dir}kernel" | wc -c)
    root=$(tar xOf "$1" "${dir}root" | wc -c)
    [ "$kernel" -gt 64 ] && [ "$kernel" -le 4194304 ] &&
        [ "$root" -gt 0 ] && [ "$root" -le 16777216 ] || return 1
    [ "$(get_magic_long_tar "$1" cat "${dir}kernel")" = 27051956 ] || return 1
    [ "$(identify_tar "$1" cat "${dir}root")" = squashfs ] || return 1
}

ea3500_match() {
    local expected observed
    [ -c "$2" ] || return 1
    expected=$(tar xOf "$1" "$3" | sha256sum) || return 1
    observed=$(head -c "$4" "$2" | sha256sum) || return 1
    [ -n "$expected" ] && [ "$expected" = "$observed" ]
}

ea3500_write_inactive() {
    local active next boot current vol ubi idx dir kernel root
    ea3500_validate_tar "$1" || return 1
    case "$(fw_printenv -n nandboot)" in "nand read.e 0x2000000 0x200000 0x400000;"*) ;; *) return 1 ;; esac
    case "$(fw_printenv -n altnandboot)" in "nand read.e 0x2000000 0x1600000 0x400000;"*) ;; *) return 1 ;; esac
    active=$(fw_printenv -n boot_part) || return 1
    current=$(fw_printenv -n bootcmd) || return 1
    case "$active:$current:$(cat /sys/class/ubi/ubi0/mtd_num)" in
        '1:run nandboot:4'|'1:"run nandboot":4') next=2; boot=altnandboot ;;
        '2:run altnandboot:6'|'2:"run altnandboot":6') next=1; boot=nandboot ;;
        *) return 1 ;;
    esac
    CI_KERNPART="kernel$next"
    CI_UBIPART="rootfs$next"
    idx=$(find_mtd_index "$CI_KERNPART") || return 1
    case "$next:$idx" in 1:3|2:5) ;; *) return 1 ;; esac
    case "$next:$(find_mtd_index "$CI_UBIPART")" in 1:4|2:6) ;; *) return 1 ;; esac
    command -v sha256sum >/dev/null && command -v head >/dev/null || return 1
    [ -z "${CI_ROOT_UBIPART:-}${CI_DATA_UBIPART:-}${CI_SKIP_KERNEL_MTD:-}" ] || return 1
    [ "$(printf check | head -c 2)" = ch ] || return 1
    [ "$(printf test | sha256sum | cut -d ' ' -f1)" = 9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08 ] || return 1
    nand_upgrade_tar "$1" || return 1
    ubi=$(nand_find_ubi "$CI_UBIPART") || return 1
    vol=$(nand_find_volume "$ubi" "$CI_ROOTPART") || return 1
    ea3500_match "$1" "/dev/mtd$idx" "${dir}kernel" "$kernel" || return 1
    ea3500_match "$1" "/dev/$vol" "${dir}root" "$root" || return 1
    nand_do_restore_config && sync || return 1
    # Commit both settings together only after the writes and config restore.
    # Preserve the existing command spelling, including literal outer quotes.
    case "$current" in
        '"'*) boot="\"run $boot\"" ;;
        *) boot="run $boot" ;;
    esac
    printf 'boot_part %s\nbootcmd %s\n' "$next" "$boot" | fw_setenv -s - || return 1
    [ "$(fw_printenv -n boot_part)" = "$next" ] && [ "$(fw_printenv -n bootcmd)" = "$boot" ]
}
