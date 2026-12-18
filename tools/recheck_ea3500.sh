#!/bin/sh
# 在新沙箱重建源码核查环境；不会刷机、触发构建或改写仓库。
set -eu
export PYTHONDONTWRITEBYTECODE=1
cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
fetch() {
    file="$tmp/${2##*/}"
    gh api -H 'Accept: application/vnd.github.raw+json' "repos/gregkh/linux/contents/$2?ref=$1" > "$file"
    printf '%s  %s\n' "$3" "$file" | sha256sum -c -
}
python3 tools/audit_backup.py
python3 tools/test_ea3500_slot.py
python3 tools/test_ea3500_upgrade.py
python3 tools/test_ea3500_isolation.py
python3 tools/test_ea3500_soak.py
python3 tools/test_ea3500_bench.py
python3 tools/test_ea3500_extra.py
python3 tools/test_ram_image.py
fetch v6.18.67 drivers/net/wireless/marvell/mwl8k.c 62f16adafd64394279ce4d5861a1d8cbde09fd2f1ff9de53d6f0649175d71647
fetch v6.12.121 net/dsa/dsa.c 4dfae0925e6023dcdb5e1104f1bf70cb1f845f5030a42920f79b221334a30a62
fetch v6.12.121 drivers/net/dsa/mv88e6xxx/chip.c c26287211a77ac92abe6785e0245ae908fe86e99fc3dc3676bf101fbf93e5a95
python3 tools/test_ea3500_firmware.py --mwl8k-source "$tmp/mwl8k.c"
python3 tools/test_ea3500_split.py "$tmp/dsa.c" "$tmp/chip.c"
