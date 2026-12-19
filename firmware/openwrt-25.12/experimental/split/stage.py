"""从已锁定的 LuCI feed 生成时区白名单，并在候选固件写入构建身份。"""
import hashlib
import os
from pathlib import Path
import re
import shutil


def zones(source):
    raw = source.read_bytes()
    if hashlib.sha256(raw).hexdigest() != '54162a073660ea65706aa920a10cfbd3ee4d345e1e4ab3bed8a8d56c9cab3863':
        raise ValueError('LuCI 时区源变化，请重新审查')
    matches = re.findall(r"^\s*'([^']+)': '([^']+)',$", raw.decode(), re.M)
    if len(matches) < 300 or len(dict(matches)) != len(matches):
        raise ValueError('时区表不完整')
    return ''.join(f'{name}\t{rule}\n' for name, rule in matches)


def stage():
    root = Path('files')
    shutil.copytree(Path(__file__).parent/'runtime', root, dirs_exist_ok=True)
    share = root/'usr/share/ea3500'
    share.mkdir(parents=True, exist_ok=True)
    (share/'zones').write_text(zones(Path('feeds/luci/modules/luci-base/ucode/zoneinfo.uc')))
    keys = ('GITHUB_RUN_ID', 'GITHUB_RUN_ATTEMPT', 'GITHUB_SHA', 'OPENWRT_REF')
    (share/'build').write_text('Linksys EA3500 | dual GMAC candidate | LAN CPU5 / WAN CPU6\n' +
                               ''.join(f'{key}: {os.environ[key]}\n' for key in keys))


if __name__ == '__main__':
    stage()
