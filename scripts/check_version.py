"""Compare only a validated version tag. No download, execution or installation."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
REPO = 'ZhangRulei/dinessr-compliance-review'
URL = 'https://github.com/' + REPO + '/releases/latest'
STATE = Path(os.getenv('LOCALAPPDATA') or Path.home() / '.cache') / 'dinessr-compliance-review' / 'last-check.json'


def parts(tag):
    if not isinstance(tag, str) or not re.fullmatch(r'v(?:0|[1-9]\d{0,7})(?:\.(?:0|[1-9]\d{0,7})){2}', tag, re.ASCII):
        raise ValueError('invalid stable tag')
    return tuple(map(int, tag[1:].split('.')))


def latest():
    env = os.environ.copy()
    env.update(GH_PROMPT_DISABLED='1', GH_NO_UPDATE_NOTIFIER='1', GH_NO_EXTENSION_UPDATE_NOTIFIER='1')
    r = subprocess.run(
        ['gh', 'api', '--hostname', 'github.com', 'repos/' + REPO + '/releases/latest', '--jq', '.tag_name'],
        cwd=ROOT, stdin=subprocess.DEVNULL, capture_output=True, timeout=6, env=env, check=True)
    tag = r.stdout.decode('ascii').strip()
    parts(tag)
    return tag


def status(force=False, fetch=latest, state=STATE):
    if os.getenv('DINESSR_OFFLINE') == '1':
        return {'状态':'离线模式'}
    try:
        local = (ROOT / 'VERSION').read_text(encoding='ascii').strip()
        here = parts(local)
    except (OSError, ValueError):
        return {'状态':'本地版本不可读'}
    ts = time.time()
    cached = False
    remote = None
    if not force:
        try:
            data = json.loads(state.read_text(encoding='utf8'))
            saved = data['remote']
            if saved is not None:
                parts(saved)
            if data['repo'] == REPO and data['local'] == local and 0 <= ts - data['time'] < (600 if saved else 60):
                remote, cached = saved, True
        except (OSError, ValueError, TypeError, KeyError):
            pass
    if not cached:
        try:
            remote = fetch()
            parts(remote)
        except (OSError, ValueError, subprocess.SubprocessError):
            remote = None
        try:
            state.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=state.parent, delete=False, mode='w', encoding='utf8') as f:
                json.dump(dict(repo=REPO, local=local, remote=remote, time=ts), f)
            os.replace(f.name, state)
        except OSError:
            pass
    if not remote:
        return {'状态':'未能核实最新版本','本地':local,'说明':'请检查网络、GitHub CLI 和仓库读取权限。可继续本地审核。'}
    there = parts(remote)
    label = '发现新版' if there > here else ('版本一致' if there == here else '本地版本领先')
    return {'状态':label,'本地':local,'最新正式版':remote,'发布页':URL,'缓存':cached}


def safe_status(force=False):
    try:
        return status(force)
    except Exception:
        return {'状态':'版本检查失败，继续本地审核'}


def notice():
    result = safe_status()
    if result['状态'] not in ('版本一致','离线模式'):
        print(json.dumps({'Skill版本检查':result},ensure_ascii=True),file=sys.stderr)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fresh', action='store_true', help='每个新审核任务使用一次')
    print(json.dumps(safe_status(parser.parse_args().fresh),ensure_ascii=False))
