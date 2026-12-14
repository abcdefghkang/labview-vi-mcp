"""Batch-normalize block-diagram layout with a strict topology gate.

Per VI: fingerprint -> clean_up_diagram -> fingerprint -> save only if identical.
Disk is never written for a VI that fails the gate.

用法: batch_normalize.py <root> [exclude.txt] [checkpoint.txt]
  exclude.txt     每行一个要跳过的 VI（绝对路径或相对 root）
  checkpoint.txt  进度断点，逐行记录 OK/SKIP/FAIL + 绝对路径；已记录的 VI 本轮不再处理

特性：LabVIEW 会话中途断开时最多重连 20 次，已完成的进度不丢。
"""
import asyncio
import os
import sys
from collections import Counter
from pathlib import Path

TOOLS = Path(os.environ['LOCALAPPDATA']) / 'LabVIEWNativeMCP' / 'tools'
sys.path.insert(0, str(TOOLS))
from mcp_client import connect  # noqa: E402

ROOT = Path(sys.argv[1]).resolve()
EXCLUDE_ARG = sys.argv[2] if len(sys.argv) > 2 else ''
CKPT = Path(sys.argv[3]).resolve() if len(sys.argv) > 3 else None

EXCLUDE = set()
if EXCLUDE_ARG and os.path.exists(EXCLUDE_ARG):
    for line in open(EXCLUDE_ARG, encoding='utf-8'):
        line = line.strip()
        if not line:
            continue
        p = Path(line)
        if not p.is_absolute():
            p = ROOT / p
        try:
            EXCLUDE.add(str(p.resolve()).lower())
        except OSError:
            pass


def fp(snap):
    nodes = Counter((n.get('class') or '', (n.get('label') or '').strip(),
                     len(n.get('terminals') or [])) for n in snap['nodes'])
    ctrls = Counter(((c.get('label') or ''), c.get('class') or '', bool(c.get('indicator')))
                    for c in snap['controls'])
    return (len(snap['objects']), len(snap['nodes']), len(snap['controls']),
            len(snap['wires']), len(snap['terminals']), nodes, ctrls)


FINISHED = set()


def load_ckpt():
    done = set(FINISHED)
    if CKPT and CKPT.exists():
        for line in CKPT.read_text(encoding='utf-8').splitlines():
            parts = line.split('\t', 1)
            if len(parts) == 2:
                done.add(parts[1].lower())
    return done


def mark(tag, path):
    FINISHED.add(path.lower())
    if CKPT:
        with CKPT.open('a', encoding='utf-8') as fh:
            fh.write('%s\t%s\n' % (tag, path))


async def process(lv, files, stats):
    streak = 0  # 连续异常计数：连续 3 次视为会话失联
    for p in files:
        path = str(p)
        rel = p.relative_to(ROOT).as_posix()
        try:
            before = fp(await lv.call('inspect_vi', path=path))
        except Exception as exc:  # noqa: BLE001
            streak += 1
            print('SKIP %-58s %s' % (rel, str(exc)[:70]), flush=True)
            mark('SKIP', path)
            stats['skipped'] += 1
            if streak >= 3:
                raise RuntimeError('session lost (3 consecutive failures)')
            continue
        streak = 0
        try:
            await lv.call('clean_up_diagram', path=path)
            after = fp(await lv.call('inspect_vi', path=path))
            if after != before:
                raise RuntimeError('topology changed')
            await lv.call('save_vi', path=path)
            stats['done'] += 1
            streak = 0
            print('OK   %s' % rel, flush=True)
            mark('OK', path)
        except Exception as exc:  # noqa: BLE001
            try:
                await lv.call('open_vi', path=path, reload=True)
            except Exception:  # noqa: BLE001
                streak += 1
            print('FAIL %-58s %s' % (rel, str(exc)[:110]), flush=True)
            mark('FAIL', path)
            stats['failed'] += 1
            if streak >= 3:
                raise RuntimeError('session lost (3 consecutive failures)')


async def main():
    files = sorted(ROOT.rglob('*.vi'))
    if EXCLUDE:
        files = [p for p in files if str(p).lower() not in EXCLUDE]
    print('TARGETS %d  (excluded %d)' % (len(files), len(EXCLUDE)), flush=True)

    stats = {'done': 0, 'failed': 0, 'skipped': 0}
    attempts = 0
    while attempts < 20:
        attempts += 1
        done_set = load_ckpt()
        pending = [p for p in files if str(p).lower() not in done_set]
        if not pending:
            break
        try:
            async with connect() as lv:
                await process(lv, pending, stats)
        except Exception as exc:  # noqa: BLE001
            print('RECONNECT #%d: %s' % (attempts, str(exc)[:120]), flush=True)
            await asyncio.sleep(5)

    print('SUMMARY ok=%d failed=%d skipped=%d total=%d'
          % (stats['done'], stats['failed'], stats['skipped'], len(files)), flush=True)


asyncio.run(main())
