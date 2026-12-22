"""按指定提交与 Actions run 复核候选；仅临时下载，绝不触发构建或刷机。"""
import argparse
import json
from pathlib import Path
import re
import subprocess
import tempfile
from verify_ea3500_pair import pair, read

API = 'repos/sdzbzyh/EA3500/actions'
PREFIXES = ('ea3500-split-RAM-ONLY-', 'ea3500-NAND-UNVALIDATED-DO-NOT-FLASH-')


def metadata(path):
    return json.loads(subprocess.check_output(['gh','api',API+path]))


def resolve_run_sha(commit_ref, info):
    """Resolve a full or abbreviated commit against the selected Actions run.

    Old source commits may no longer be present in a shallow/local checkout. The
    Actions run metadata is authoritative here; local git object availability is
    not required for reviewing an already archived build.
    """
    sha = info.get('head_sha')
    if (not isinstance(commit_ref, str) or
            not re.fullmatch(r'[0-9a-f]{7,40}', commit_ref) or
            not isinstance(sha, str) or
            not re.fullmatch(r'[0-9a-f]{40}', sha) or
            not sha.startswith(commit_ref)):
        raise ValueError('提交哈希与 Actions run 不匹配')
    return sha


def validate(run, sha, info):
    if (info['id'] != run or info['head_sha'] != sha or
            info['path'] != '.github/workflows/ea3500-split.yml' or
            info['event'] not in ('push','workflow_dispatch')):
        raise ValueError('构建来源不匹配')
    if info['status'] != 'completed' or info['conclusion'] != 'success':
        raise ValueError(f"尚无成功构建：{info['status']} / {info['conclusion']}")


def select(data, sha):
    by_name = {a['name']:a for a in data['artifacts']}
    if data['total_count'] != 2 or set(by_name) != {p+sha for p in PREFIXES}:
        raise ValueError('缺包、重复包或额外附件')
    for p in PREFIXES:
        a = by_name[p+sha]
        if (a['expired'] or not 0 < a['size_in_bytes'] <= 64<<20 or
                not re.fullmatch('sha256:[0-9a-f]{64}',a['digest'] or '') or
                not isinstance(a['id'],int) or a['id']<=0):
            raise ValueError('附件已过期、大小或摘要异常')
    return [by_name[p+sha] for p in PREFIXES]


def check(run, commit_ref):
    info = metadata(f'/runs/{run}')
    sha = resolve_run_sha(commit_ref, info)
    validate(run,sha,info)
    artifacts = select(metadata(f'/runs/{run}/artifacts'),sha)
    packages = []
    with tempfile.TemporaryDirectory() as tmp:
        for a in artifacts:
            digest = a['digest'][7:]
            archived = Path('artifacts/EA3500')/str(run)/(a['name']+'.zip')
            if archived.is_file():
                # Prefer the exact archived ZIP only after checking the API's digest.
                pkg = read(archived,digest)
            else:
                path = Path(tmp)/'archive.zip'
                try:
                    with path.open('wb') as out:
                        subprocess.run(['gh','api',API+f"/artifacts/{a['id']}/zip"],stdout=out,stderr=subprocess.PIPE,check=True)
                except subprocess.CalledProcessError as error:
                    detail = error.stderr.decode(errors='replace').strip()
                    raise ValueError(f"附件下载失败（{a['name']}）：{detail or error}") from error
                pkg = read(path,digest)
            lines = pkg['build'].decode().splitlines()
            for k,v in [('GITHUB_SHA',sha),('GITHUB_RUN_ATTEMPT',info['run_attempt']),('GITHUB_RUN_ID',run)]:
                if [s for s in lines if s.startswith(k+':')] != [f'{k}: {v}']:
                    raise ValueError('归档构建身份不唯一或不符：'+k)
            packages.append(pkg)
        pair(*packages,str(run))


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run',type=int)
    parser.add_argument('commit')
    args = parser.parse_args()
    if not re.fullmatch('[0-9a-f]{7,40}',args.commit):
        parser.error('需要 7–40 位十六进制提交哈希，并且必须与指定 Actions run 匹配')
    try:
        check(args.run,args.commit)
    except (ValueError,KeyError,OSError,subprocess.CalledProcessError) as error:
        parser.error(str(error))
