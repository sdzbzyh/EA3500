#!/usr/bin/env python3
"""Offline consistency checks for the EA3500 OpenWrt adaptation work package."""
from __future__ import annotations

import argparse
import csv
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "firmware" / "openwrt-25.12"
SEED = BASE / "ea3500.config.seed"
PATCH = BASE / "experimental" / "ea3500-dual-cpu.patch"
MWL8K_PATCH = BASE / "experimental" / "mwl8k-cap-derived-antennas.patch"
MWL8K_EA3500_PATCH = BASE / "experimental" / "mwl8k-ea3500-2tx-profile.patch"
CPU_LAG_PATCH = BASE / "experimental" / "mv88e6xxx-ea3500-cpu-lag-conduit.patch"
CPU_BOND_DEFAULT = BASE / "experimental" / "files" / "etc" / "uci-defaults" / "95-ea3500-cpu-bond"
MWL8K_WORKFLOW = ROOT / ".github" / "workflows" / "ea3500-mwl8k-experiment.yml"
INTEGRATED_WORKFLOW = ROOT / ".github" / "workflows" / "ea3500-integrated-experiments.yml"
FRAGMENT = BASE / "experimental" / "ea3500-dual-cpu.config.fragment"
LUCI_DEFAULT = BASE / "files" / "etc" / "uci-defaults" / "99-luci-zh-cn"
ZRAM_DEFAULT = BASE / "files" / "etc" / "uci-defaults" / "90-enable-zram-swap"
WORKFLOW = ROOT / ".github" / "workflows" / "ea3500-openwrt-build.yml"
CLOSED_SOURCE_REVIEW = ROOT / "docs" / "closed-source-components-zh.md"
FEEDS_LOCK = BASE / "feeds.lock"
INVENTORY = ROOT / "docs" / "vendor-rootfs-inventory.csv"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def parse_config(path: Path) -> dict[str, str]:
    result: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        key, sep, value = line.partition("=")
        require(bool(sep), f"malformed config line in {path.name}: {line!r}")
        result[key] = value
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--openwrt-tree", type=Path,
                        help="optional clean OpenWrt 25.12 checkout; dry-run experimental DTS patch")
    parser.add_argument("--mwl8k-source", type=Path,
                        help="optional exact Linux v6.12 mwl8k.c; apply-check ordered antenna patches")
    parser.add_argument("--mv88e6xxx-source", type=Path,
                        help="optional exact Linux v6.12 mv88e6xxx chip.c; apply-check CPU LAG patch")
    args = parser.parse_args()

    cfg = parse_config(SEED)
    required = {
        "CONFIG_TARGET_kirkwood": "y",
        "CONFIG_TARGET_kirkwood_generic": "y",
        "CONFIG_TARGET_kirkwood_generic_DEVICE_linksys_ea3500": "y",
        "CONFIG_PACKAGE_kmod-mwl8k": "y",
        "CONFIG_PACKAGE_mwl8k-firmware": "y",
        "CONFIG_PACKAGE_wpad-basic-mbedtls": "y",
        "CONFIG_PACKAGE_luci": "y",
        "CONFIG_PACKAGE_luci-app-package-manager": "y",
        "CONFIG_LUCI_LANG_zh_Hans": "y",
        "CONFIG_PACKAGE_apk-mbedtls": "y",
        "CONFIG_PACKAGE_ip-bridge": "y",
        "CONFIG_PACKAGE_kmod-usb-storage": "y",
        "CONFIG_PACKAGE_kmod-fs-ext4": "y",
        "CONFIG_PACKAGE_block-mount": "y",
        "CONFIG_PACKAGE_zram-swap": "y",
    }
    for key, value in required.items():
        require(cfg.get(key) == value, f"default seed missing/wrong {key}={value}")
    require(not any(k in cfg for k in ("CONFIG_PACKAGE_kmod-bonding",
                                        "CONFIG_DEFAULT_wifi_country",
                                        "CONFIG_PACKAGE_ap8x")),
            "experimental bonding, forced country, or vendor driver leaked into default seed")
    require(LUCI_DEFAULT.is_file() and LUCI_DEFAULT.stat().st_mode & 0o111,
            "first-boot Simplified Chinese LuCI default is missing or not executable")
    require("zh_cn" in LUCI_DEFAULT.read_text(encoding="utf-8"),
            "first-boot LuCI default does not select zh_cn")
    require(ZRAM_DEFAULT.is_file() and ZRAM_DEFAULT.stat().st_mode & 0o111,
            "first-boot zram-swap activation is missing or not executable")
    require("/etc/init.d/zram enable" in ZRAM_DEFAULT.read_text(encoding="utf-8")
            and "/etc/init.d/zram start" in ZRAM_DEFAULT.read_text(encoding="utf-8"),
            "zram swap must be enabled and started on first boot")
    feed_rows = [line.split() for line in FEEDS_LOCK.read_text(encoding="utf-8").splitlines()
                 if line.strip() and not line.lstrip().startswith("#")]
    require({row[0] for row in feed_rows} == {"packages", "luci", "routing", "telephony", "video"}
            and all(len(row) == 2 and re.fullmatch(r"[0-9a-f]{40}", row[1]) for row in feed_rows),
            "all standard package feeds must be pinned to full commit hashes")
    workflow = WORKFLOW.read_text(encoding="utf-8")
    for marker in ["./scripts/feeds update -a", "./scripts/feeds install -a",
                   "feeds.lock", "repositories.d/distfeeds.list", "cancel-in-progress: false",
                   "CONFIG_LUCI_LANG_zh_Hans=y",
                   "CONFIG_PACKAGE_apk-mbedtls=y", "CONFIG_PACKAGE_zram-swap=y"]:
        require(marker in workflow, f"build workflow missing full-feature guard {marker!r}")
    require(CLOSED_SOURCE_REVIEW.is_file(), "closed-source component assessment is missing")
    print("PASS: LuCI package manager, APK, Chinese defaults/translations, and feed setup are selected")

    patch_text = PATCH.read_text(encoding="utf-8")
    require(patch_text.count("--- a/") == 1 and patch_text.count("+++ b/") == 1,
            "experimental patch must touch exactly one file")
    required_patch_text = [
        "kirkwood-ea3500.dts", "port@6", "reg = <6>;",
        "ethernet = <&eth1port>;", "ethernet1-port@0 {", 'status = "okay";',
        'phy-mode = "rgmii-id";', 'phy-mode = "rgmii";',
    ]
    for text in required_patch_text:
        require(text in patch_text, f"experimental patch missing {text!r}")
    for forbidden in ["partition@", 'label = "syscfg"', 'label = "u-boot"',
                      "CONFIG_TARGET_", "mtd write", "nand erase"]:
        require(forbidden not in patch_text, f"unsafe/unrelated content in experimental patch: {forbidden}")
    lab_cfg = parse_config(FRAGMENT)
    require(lab_cfg == {"CONFIG_PACKAGE_kmod-bonding": "y"},
            "experimental config fragment must only add bonding")
    require("CONFIG_PACKAGE_kmod-bonding" not in cfg,
            "bonding must remain opt-in, outside the default image")
    print("PASS: dual-CPU change is isolated as an opt-in DTS patch + bonding fragment")

    mwl8k_patch = MWL8K_PATCH.read_text(encoding="utf-8")
    for marker in ["available_antennas_rx", "available_antennas_tx",
                   "MWL8K_CAP_RX_ANTENNA_MASK", "MWL8K_CAP_TX_ANTENNA_MASK",
                   "Firmware antenna masks", "rx_antenna_mask", "tx_antenna_mask"]:
        require(marker in mwl8k_patch, f"MWL8K experimental patch missing {marker!r}")
    added_mwl8k_lines = "\n".join(line[1:] for line in mwl8k_patch.splitlines()
                                   if line.startswith("+") and not line.startswith("+++"))
    require("MWL8K_RF_ANTENNA_RX, 0x3" not in added_mwl8k_lines
            and "MWL8K_RF_ANTENNA_TX, 0x7" not in added_mwl8k_lines,
            "MWL8K experiment still uses unconditional antenna masks")
    ea3500_patch = MWL8K_EA3500_PATCH.read_text(encoding="utf-8")
    for marker in ["PCI_VENDOR_ID_MARVELL", "0x2a41", "0x2a42",
                   "MWL8K_EA3500_2GHZ_RX_MASK",
                   "MWL8K_EA3500_2GHZ_TX_MASK",
                   "MWL8K_EA3500_2GHZ_TX2_MODE",
                   "MWL8K_RF_ANTENNA_TX2", "MWL8K_CAP_RX_ANTENNA_SHIFT",
                   "MWL8K_CAP_TX_ANTENNA_SHIFT", "using firmware-reported streams",
                   "mwl8k_is_ea3500_2ghz_radio", "priv->ap_fw",
                   "mwl8k_ea3500_2ghz_profile_has_chains",
                   "failed to re-apply EA3500", "band == MWL8K_CAP_2GHZ4"]:
        require(marker in ea3500_patch, f"EA3500 MWL8K profile patch missing {marker!r}")
    for macro, value in [("MWL8K_EA3500_2GHZ_RX_MASK", "0x7"),
                         ("MWL8K_EA3500_2GHZ_TX_MASK", "0x5"),
                         ("MWL8K_EA3500_2GHZ_TX2_MODE", "0x0505")]:
        require(re.search(rf"^\+#define {macro}\s+{value}$", ea3500_patch, re.M),
                f"EA3500 MWL8K profile has incorrect {macro} value")
    require("mwl8k-cap-derived-antennas.patch" not in WORKFLOW.read_text(encoding="utf-8")
            and "mwl8k-ea3500-2tx-profile.patch" not in WORKFLOW.read_text(encoding="utf-8"),
            "unverified MWL8K experiments must not leak into the default firmware build")
    experiment_workflow = MWL8K_WORKFLOW.read_text(encoding="utf-8")
    for marker in ["204-mwl8k-cap-derived-antennas.patch",
                   "205-mwl8k-ea3500-2tx-profile.patch",
                   "mwl8k-ea3500-2tx-profile.patch",
                   "CONFIG_PACKAGE_zram-swap=y", "kmod-zram zram-swap"]:
        require(marker in experiment_workflow,
                f"opt-in MWL8K workflow missing ordered patch {marker!r}")
    integrated_workflow = INTEGRATED_WORKFLOW.read_text(encoding="utf-8")
    for marker in ["ea3500-dual-cpu.patch",
                   "package/kernel/mac80211/patches/mwl/951-mwl8k-cap-derived-antennas.patch",
                   "package/kernel/mac80211/patches/mwl/952-mwl8k-ea3500-2tx-profile.patch",
                   "CONFIG_PACKAGE_zram-swap", "CONFIG_PACKAGE_luci",
                   "INTEGRATED-EXPERIMENT-CONTENTS.txt", "do not create a",
                   "DSA LAG FDB", "20 * 1024 * 1024"]:
        require(marker in integrated_workflow,
                f"safe integrated workflow missing {marker!r}")
    for unsafe_marker in ["ea3500-dual-cpu.config.fragment",
                          "mv88e6xxx-ea3500-cpu-lag-conduit.patch",
                          "target/linux/kirkwood/patches-6.12/204-mwl8k-cap-derived-antennas.patch",
                          "experimental/files/etc/uci-defaults/95-ea3500-cpu-bond",
                          "CONFIG_PACKAGE_kmod-bonding=y\" >> .config",
                          "balance-xor", "eth0+eth1"]:
        require(unsafe_marker not in integrated_workflow,
                f"boot-looping CPU-LAG experiment leaked into safe build: {unsafe_marker!r}")
    require("cp \"$GITHUB_WORKSPACE/firmware/openwrt-25.12/experimental/ap8x.ko\"" not in integrated_workflow,
            "legacy OEM ap8x.ko must not be injected into the Linux 6.12 image")
    require(CPU_BOND_DEFAULT.is_file() and CPU_BOND_DEFAULT.stat().st_mode & 0o111,
            "integrated CPU-bond first-boot configuration is missing or not executable")
    bond_default = CPU_BOND_DEFAULT.read_text(encoding="utf-8")
    for marker in ["network.ea3500_cpu_bond.type='bonding'",
                   "network.ea3500_cpu_bond.policy='balance-xor'",
                   "network.ea3500_cpu_bond.xmit_hash_policy='layer2+3'",
                   "network.ea3500_cpu_bond.monitor_interval='100'",
                   "network.ea3500_cpu_bond.ports='eth0'",
                   "network.ea3500_cpu_bond.ports='eth1'",
                   "network.ea3500_cpu_bond_iface='interface'",
                   "network.ea3500_cpu_bond_iface.device='bond0'",
                   "network.ea3500_cpu_bond_iface.proto='none'"]:
        require(marker in bond_default, f"CPU bond defaults missing {marker!r}")
    require("network.ea3500_cpu_bond.mode=" not in bond_default
            and "network.ea3500_cpu_bond.miimon=" not in bond_default,
            "bonding UCI must use netifd's policy and monitor_interval option names")
    require(not (BASE / "files" / "etc" / "uci-defaults" / CPU_BOND_DEFAULT.name).exists(),
            "experimental CPU bond must not leak into baseline images")
    cpu_lag_patch = CPU_LAG_PATCH.read_text(encoding="utf-8")
    for marker in ["mv88e6xxx_port_change_conduit", "dsa_is_user_port",
                   "mv88e6xxx_has_lag", "port_change_conduit"]:
        require(marker in cpu_lag_patch, f"mv88e6xxx CPU-LAG patch missing {marker!r}")
    if args.mv88e6xxx_source:
        require(args.mv88e6xxx_source.is_file()
                and args.mv88e6xxx_source.name == "chip.c",
                "--mv88e6xxx-source must name an exact chip.c file")
        with tempfile.TemporaryDirectory(prefix="ea3500-mv88e6xxx-patch-") as tmp:
            tree = Path(tmp)
            target = tree / "drivers" / "net" / "dsa" / "mv88e6xxx" / "chip.c"
            target.parent.mkdir(parents=True)
            shutil.copy2(args.mv88e6xxx_source, target)
            result = subprocess.run(
                ["patch", "--dry-run", "--batch", "-p1", "-d", str(tree)],
                input=cpu_lag_patch, text=True, capture_output=True, check=False,
            )
            if result.returncode:
                raise AssertionError("CPU LAG patch dry-run failed:\\n" +
                                     result.stdout + result.stderr)
        print("PASS: mv88e6xxx CPU-LAG patch applies to supplied kernel source")
    else:
        print("SKIP: mv88e6xxx patch dry-run (pass --mv88e6xxx-source PATH to run it)")
    if args.mwl8k_source:
        require(args.mwl8k_source.is_file() and args.mwl8k_source.name == "mwl8k.c",
                "--mwl8k-source must name an exact mwl8k.c file")
        with tempfile.TemporaryDirectory(prefix="ea3500-mwl8k-patch-") as tmp:
            tree = Path(tmp)
            target = tree / "drivers" / "net" / "wireless" / "marvell" / "mwl8k.c"
            target.parent.mkdir(parents=True)
            shutil.copy2(args.mwl8k_source, target)
            for patch_text in (mwl8k_patch, ea3500_patch,
                               (BASE / "experimental/split/953-mwl8k-rx-band.patch").read_text()):
                result = subprocess.run(
                    ["patch", "--batch", "--fuzz=0", "-p1", "-d", str(tree)],
                    input=patch_text, text=True, capture_output=True, check=False,
                )
                if result.returncode:
                    raise AssertionError("ordered MWL8K patch apply failed:\\n" +
                                         result.stdout + result.stderr)
            source = target.read_text()
            ba = source.split("rc = mwl8k_create_ba(hw, stream, buf_size, vif);", 1)[1]
            require(ba.index("spin_lock(&priv->stream_lock)") < ba.index("priv->ea_ba_fail++")
                    < ba.index("priv->ea_ba_ok++") < ba.index("net_ratelimit()")
                    < ba.index("EA3500 TX BA") < ba.index("stream->state = AMPDU_STREAM_ACTIVE"),
                    "BA outcome must be counted under stream lock before logging")
            require(source.index("priv->num_ampdu_queues = MWL8K_MAX_AMPDU_QUEUES")
                    < source.index("EA3500 AP queues"), "log bounded AMPDU queue count")
            rx = source.split("static int rxq_process(", 1)[1].split("return processed;", 1)[0]
            require(rx.index("priv->ea_bad_rx++") < rx.index("net_ratelimit()") and
                    "READ_ONCE(priv->sw_scan_start)" in rx and
                    "WRITE_ONCE(priv->ea_last_mhz, channel->center_freq)" in source,
                    "RX evidence must count before log throttling and retain channel context")
            require(rx.index("rxq->rxd_count--") < rx.index("status.band >= NUM_NL80211_BANDS")
                    < rx.index("!hw->wiphy->bands[status.band]") < rx.index("dev_kfree_skb_any(skb)")
                    < rx.index("processed++") < rx.index("continue;") < rx.index("ieee80211_rx_irqsafe"),
                    "invalid RX must consume descriptor, free skb and charge budget before delivery")
            require(source.index("priv->active_fw_caps = caps;") < source.index("if (priv->caps)"),
                    "active capabilities must refresh before the registration guard")
            for start, end, marker in [
                ("mwl8k_cmd_rf_antenna(struct", "CMD_SET_BEACON.", "EA3500 RF action="),
                ("static int mwl8k_config(", "mwl8k_fw_unlock(hw);", "failed to re-apply EA3500"),
                ("/* Configure only the antenna chains", "/* Disable interrupts */", "failed to set EA3500"),
            ]:
                block = source.split(start, 1)[1].split(end, 1)[0]
                require(marker in block, f"misplaced driver code: {marker}")
        print("PASS: capability and EA3500 2.4 GHz profile patches apply in order")
    else:
        print("SKIP: MWL8K patch dry-run (pass --mwl8k-source PATH to run it)")

    with INVENTORY.open("r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    require(len(rows) >= 20, "sanitized rootfs inventory unexpectedly incomplete")
    versions = {r["slot"]: r["rootfs_version"] for r in rows}
    require(versions.get("rootfs1") == "1.1.39.145204", "rootfs1 version mismatch")
    require(versions.get("rootfs2") == "1.0.30.126544", "rootfs2 version mismatch")
    require(any(r["path"] == "modules/2.6.35.8/ap8x.ko" for r in rows),
            "legacy wireless module absent from findings inventory")
    require(not any(re.search(r"(?i)\b(?:[0-9a-f]{2}:){5}[0-9a-f]{2}\b|\b[0-9a-f]{32}\b", ",".join(r.values()))
                    for r in rows), "possible device-unique value in rootfs inventory")
    print("PASS: inventory preserves useful rootfs metadata without device secrets or binary payloads")

    if args.openwrt_tree:
        expected = args.openwrt_tree / "target/linux/kirkwood/files/arch/arm/boot/dts/marvell/kirkwood-ea3500.dts"
        require(expected.is_file(), f"not an OpenWrt tree with expected EA3500 DTS: {expected}")
        result = subprocess.run(
            ["patch", "--dry-run", "--batch", "-p1", "-d", str(args.openwrt_tree)],
            input=patch_text, text=True, capture_output=True, check=False,
        )
        if result.returncode:
            raise AssertionError("patch dry-run failed:\n" + result.stdout + result.stderr)
        print("PASS: experimental patch applies cleanly to the supplied upstream source tree")
    else:
        print("SKIP: source-tree patch dry-run (pass --openwrt-tree PATH to run it)")

    print("PASS: offline EA3500 firmware-work consistency checks")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (AssertionError, OSError, csv.Error) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        sys.exit(1)
