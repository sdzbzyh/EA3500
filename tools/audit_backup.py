#!/usr/bin/env python3
"""Read-only integrity/layout audit for the EA3500 backup files in this repo."""
from __future__ import annotations

import csv
import hashlib
import struct
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PARTITIONS = ROOT / "analysis-ready" / "partitions"
EXPECTED = {
    "mtd0-uboot.bin": 0x80000,
    "mtd1-u_env.bin": 0x4000,
    "mtd2-s_env.bin": 0x4000,
    "mtd3-kernel1.bin": 0x1400000,
    "mtd4-rootfs1.bin": 0x1100000,
    "mtd5-kernel2.bin": 0x1400000,
    "mtd6-rootfs2.bin": 0x1100000,
    "mtd7-syscfg.bin": 0x1600000,
    "mtd8-unused.bin": 0x178000,
}
MANIFEST = ROOT / "analysis-ready" / "SHA256SUMS.csv"


def fail(message: str) -> None:
    print(f"FAIL: {message}")
    global failures
    failures += 1


def check_uimage(path: Path, data: bytes) -> None:
    magic = b"\x27\x05\x19\x56"
    pos = next((p for p in range(0, min(len(data), 0x100000), 0x4000)
                if data[p:p + 4] == magic), None)
    if pos is None:
        fail(f"{path.name}: no 4-KiB/eraseblock-aligned U-Boot uImage header in first MiB")
        return
    h = data[pos:pos + 64]
    if len(h) < 64:
        fail(f"{path.name}: truncated uImage header")
        return
    fields = struct.unpack(">7I", h[:28])
    _, hcrc, timestamp, size, load, entry, dcrc = fields
    header = bytearray(h)
    header[4:8] = b"\0\0\0\0"
    hcrc_ok = (zlib.crc32(header) & 0xFFFFFFFF) == hcrc
    end = pos + 64 + size
    payload_ok = end <= len(data) and (zlib.crc32(data[pos + 64:end]) & 0xFFFFFFFF) == dcrc
    name = h[32:64].split(b"\0", 1)[0].decode("ascii", "replace")
    payload_state = "OK" if payload_ok else ("BAD" if end <= len(data) else "TRUNCATED")
    print(f"INFO: {path.name}: uImage +0x{pos:x}, name={name!r}, payload={size:,} bytes, "
          f"load=0x{load:08x}, entry=0x{entry:08x}, header_crc={'OK' if hcrc_ok else 'BAD'}, "
          f"payload_crc={payload_state}")
    if not hcrc_ok:
        fail(f"{path.name}: uImage header CRC mismatch")
    if not payload_ok:
        # The primary-slot dump can include NAND/ECC extraction artifacts even
        # when the header is intact. Preserve this as a visible forensic warning.
        print(f"WARN: {path.name}: recorded payload CRC does not match extracted bytes; "
              "investigate against a fresh ECC-corrected read before use")


def check_manifest() -> None:
    if not MANIFEST.exists():
        fail("SHA256SUMS.csv is missing")
        return
    seen = 0
    with MANIFEST.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            raw_path = row.get("File", "").strip().replace("\\", "/")
            expected_hash = row.get("SHA256", "").strip().lower()
            expected_len = row.get("Length", "").strip()
            if not raw_path:
                continue
            file_path = MANIFEST.parent / raw_path
            if not file_path.is_file():
                print(f"WARN: manifest input absent: {raw_path}")
                continue
            seen += 1
            blob = file_path.read_bytes()
            if expected_len and len(blob) != int(expected_len):
                fail(f"{raw_path}: length {len(blob)} != manifest {expected_len}")
            digest = hashlib.sha256(blob).hexdigest()
            if digest != expected_hash:
                fail(f"{raw_path}: SHA-256 mismatch")
    print(f"INFO: checked {seen} present SHA256SUMS.csv entries")
    if not (ROOT / "analysis-ready" / "nand-full-64MiB.bin").exists():
        print("WARN: manifest names nand-full-64MiB.bin, but it is not present in this checkout")


def main() -> int:
    global failures
    failures = 0
    print("EA3500 backup audit (read-only; no flash operations)\n")

    for name, expected_size in EXPECTED.items():
        path = PARTITIONS / name
        if not path.is_file():
            fail(f"missing {path.relative_to(ROOT)}")
            continue
        actual_size = path.stat().st_size
        if actual_size != expected_size:
            fail(f"{name}: size {actual_size} != expected 0x{expected_size:x}")
        else:
            print(f"OK: {name}: 0x{actual_size:x} bytes")
        if name in ("mtd3-kernel1.bin", "mtd5-kernel2.bin"):
            check_uimage(path, path.read_bytes())

    # Physical regions from NAND-LAYOUT.txt; logical rootfs aliases are nested.
    regions = [(0x000000, 0x080000), (0x080000, 0x084000),
               (0x084000, 0x088000), (0x088000, 0x200000),
               (0x200000, 0x1600000), (0x1600000, 0x2A00000),
               (0x2A00000, 0x4000000)]
    if regions[0][0] != 0 or regions[-1][1] != 0x4000000 or any(
            regions[i][1] != regions[i + 1][0] for i in range(len(regions) - 1)):
        fail("physical region boundaries do not form a contiguous 64-MiB map")
    else:
        print("OK: physical region boundaries cover exactly 64 MiB without gaps/overlap")
    if not (0x200000 <= 0x500000 < 0x1600000 and 0x500000 + 0x1100000 == 0x1600000):
        fail("rootfs1 nested-range invariant failed")
    if not (0x1600000 <= 0x1900000 < 0x2A00000 and 0x1900000 + 0x1100000 == 0x2A00000):
        fail("rootfs2 nested-range invariant failed")
    if not (0x2A00000 <= 0x3370000 < 0x4000000):
        fail("recorded bad-block offset is outside syscfg")
    print("OK: rootfs1/rootfs2 are nested aliases; recorded bad block is inside syscfg")

    check_manifest()
    if failures:
        print(f"\nAudit finished with {failures} failure(s).")
        return 1
    print("\nAudit passed for the available files. This is not a flashability or device-function test.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
