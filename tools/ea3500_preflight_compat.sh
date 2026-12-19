#!/bin/sh
# 仅给 #50259969692 使用。默认只读；显式 apply 只替换预检脚本，不执行升级。
set -eu
umask 077
cd "$(dirname "$0")"
old=5cb7c2ae63afa71b673729e403195f3d881e9a435324fdd32308814406705840
upgrade=b50bfe333d0fd94ac59ad2fa38e56e358737bf2bcb2668a5b46efd803f6496d2
new=95e4d0aedb5ccdf2a28adb9214cb555d364c32c7faebc27b559ddb789885e6a7
target=/usr/sbin/ea3500-slot-review
bak=/tmp/ea3500-slot-review.original
verify() {
    [ -f "$2" ] && [ ! -L "$2" ] && [ "$(sha256sum "$2" | cut -d ' ' -f1)" = "$1" ] || {
        echo "STOP: unexpected file $2" >&2; exit 1;
    }
}
[ "$(cat /tmp/sysinfo/board_name)" = linksys,ea3500 ] || exit 1
verify "$upgrade" /lib/upgrade/ea3500.sh
case ${1:-check} in
    check|apply)
        verify "$old" "$target"
        verify "$new" ea3500_slot_review.sh
        sh ./ea3500_slot_review.sh
        [ "${1:-check}" = apply ] || exit 0
        [ ! -e "$bak" ] && [ ! -L "$bak" ] || exit 1
        cp "$target" "$bak"
        verify "$old" "$bak"
        src=ea3500_slot_review.sh
        hash=$new ;;
    restore)
        verify "$new" "$target"
        verify "$old" "$bak"
        src=$bak
        hash=$old ;;
    *) exit 2 ;;
esac
tmp=$(mktemp /usr/sbin/.ea3500-review.XXXXXX)
trap 'rm -f "$tmp"' EXIT
cp "$src" "$tmp"
chmod 755 "$tmp"
verify "$hash" "$tmp"
mv -f "$tmp" "$target"
verify "$hash" "$target"
echo 'Only slot-review changed. No firmware or environment operation.'
