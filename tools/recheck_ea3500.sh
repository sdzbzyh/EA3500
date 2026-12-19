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
python3 tools/test_ea3500_compat.py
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
fetch v6.12.121 drivers/net/ethernet/marvell/mv643xx_eth.c 4342e279b6d1f2013d977bc9ff2423d9b1600cd8eba54c89fd0b28040e28737b
fetch v6.12.121 net/dsa/tag_dsa.c d6ca1e0c7ecf4b6d69f83c8f2481c4e02d2ddd768eaf402b08e28c189b7e944b
python3 tools/audit_ea3500_drivers.py "$tmp/mv643xx_eth.c" "$tmp/tag_dsa.c" "$tmp/mwl8k.c"
ref=$(awk '$1=="luci" {print $2}' firmware/openwrt-25.12/feeds.lock)
gh api -H 'Accept: application/vnd.github.raw+json' "repos/openwrt/luci/contents/modules/luci-base/ucode/zoneinfo.uc?ref=$ref" > "$tmp/zoneinfo.uc"
python3 tools/test_ea3500_runtime.py "$tmp/zoneinfo.uc"
ref=efb7da7b6ce701bfc4230a4bf576e9fa060925cc
gh api -H 'Accept: application/vnd.github.raw+json' "repos/openwrt/openwrt/contents/target/linux/kirkwood/files/arch/arm/boot/dts/marvell/kirkwood-ea3500.dts?ref=$ref" > "$tmp/ea.dts"
printf '%s  %s\n' 7173b7d1445b17663346e8df7ec070e0fe04b7d11e25c2b51712c45c01743a42 "$tmp/ea.dts" | sha256sum -c -
patch --batch --fuzz=0 "$tmp/ea.dts" < firmware/openwrt-25.12/experimental/ea3500-dual-cpu.patch
for marker in 'gpio1 15 GPIO_ACTIVE_LOW' 'gpio1 16 GPIO_ACTIVE_LOW' 'gpio0 7 GPIO_ACTIVE_HIGH' 'KEY_WPS_BUTTON' 'KEY_RESTART'; do
    grep -Fq "$marker" "$tmp/ea.dts"
done
echo 'PASS: pinned EA3500 DTS + dual CPU preserves WPS, reset and power LED wiring'
node tools/test_ea3500_view.js firmware/openwrt-25.12/experimental/split/runtime/www/luci-static/resources/view/ea3500.js
python3 tools/test_ea3500_pair.py
