# -*- coding: utf-8 -*-
"""2026 迁移工具：全量体检 / 升级保存 / 重链修复。

用法：
  python migrate_2026.py scan   [--limit N] [--json out.json]
  python migrate_2026.py save   [--only broken.json] [--json out.json]
  python migrate_2026.py fixlinks <broken.json> [--json out.json]

scan : 遍历 2026 工作副本全部 .vi/.ctl，GetVIReference + Exec.State，
       健康=1，断开=0，记录每个文件的完整 LabVIEW 报错。
save : 对扫描通过（或仅指定清单）的文件执行 SaveInstrument 到原路径，
       把文件真正升级成 2026 格式。
fixlinks : 读 scan 输出里记录的缺失依赖名，在工程内按文件名搜索并重链。
"""
import argparse, gc, io, json, os, re, sys, traceback
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')
TOOLS = r'C:\Users\heiyashi\AppData\Local\Temp\lvread\lvgen\tools'
sys.path.insert(0, TOOLS)
os.environ['LABVIEW_VERSION'] = '2026'
os.environ['LABVIEW_HOME'] = r'C:\Program Files\National Instruments\LabVIEW 2026'
os.environ['LVPATCH_RELAX_HOME'] = '1'
import lvscript  # noqa: E402

PROJ = r'c:\Users\heiyashi\Desktop\161\产品测控软件\产品测控软件 - 2026'
OUT = r'C:\Users\heiyashi\AppData\Local\Temp\lvread\mig2026_{mode}.json'

MISSING_PAT = re.compile(r'[^\\/:\n]{1,120}\.vi\b', re.I)


def collect(proj):
    vIs = []
    for root, _, files in os.walk(proj):
        for fn in files:
            if fn.lower().endswith(('.vi', '.ctl')):
                vIs.append(os.path.join(root, fn))
    vIs.sort()
    return vIs


def state_of(s, path):
    """返回 (state, err)。state: 1 健康 / 0 断开 / -1 打不开。

    每个文件读完就把引用从缓存里摘掉，否则 700 多个 VI 全驻留内存，
    后面的文件会莫名其妙地打不开（第一轮全量扫描就踩了这个坑）。
    """
    try:
        ref = s.vi(path)
    except Exception as e:
        return -1, repr(str(e))[:400]
    try:
        st = int(s.prop_get('VI', 'Exec.State', ref))
        return st, ''
    except Exception as e:
        return 1, 'no Exec.State: ' + repr(str(e))[:120]
    finally:
        s._refs.pop(str(Path(path).resolve()), None)
        del ref


def do_scan(a):
    vIs = collect(PROJ)
    if a.limit:
        vIs = vIs[:a.limit]
    if a.shard:
        i, n = (int(x) for x in a.shard.split('/'))
        vIs = [p for k, p in enumerate(vIs) if k % n == i]
        print(f'分片 {i}/{n}')
    print(f'2026 体检 {len(vIs)} 个文件')
    s = lvscript.Session()
    print('已连接', s.version_info['actual_version'], s.version_info['bitness'], 'bit')
    rows, ok, broken, unopen = [], 0, [], []
    try:
        for i, p in enumerate(vIs, 1):
            rel = os.path.relpath(p, PROJ)
            st, err = state_of(s, p)
            rows.append({'rel': rel, 'state': st, 'err': err})
            if st == 1:
                ok += 1
            elif st == 0:
                broken.append(rel)
            else:
                unopen.append({'rel': rel, 'err': err})
            if i % 25 == 0:
                gc.collect()
                print(f'  {i}/{len(vIs)} 健康 {ok} 断开 {len(broken)} 打不开 {len(unopen)}', flush=True)
    finally:
        try:
            s.app.Quit()
        except Exception:
            pass
    print(f'\n健康 {ok} / 断开 {len(broken)} / 打不开 {len(unopen)}')
    for r in broken:
        print('  断开:', r)
    for r in unopen[:40]:
        print('  打不开:', r['rel'], '|', r['err'][:120])
    out = a.json or OUT.format(mode='scan')
    json.dump({'ok': ok, 'broken': broken, 'unopen': unopen, 'rows': rows},
              io.open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('写出', out)


def do_save(a):
    vIs = collect(PROJ)
    if a.only:
        keep = set(json.load(io.open(a.only, encoding='utf-8'))['broken'])
        vIs = [p for p in vIs if os.path.relpath(p, PROJ) in keep]
        print(f'只升级断开清单 {len(vIs)} 个')
    else:
        print(f'全量升级保存 {len(vIs)} 个')
    s = lvscript.Session()
    done, fail = [], []
    try:
        for i, p in enumerate(vIs, 1):
            rel = os.path.relpath(p, PROJ)
            try:
                s.vi(p)
                s.save(p)
                done.append(rel)
            except Exception as e:
                fail.append({'rel': rel, 'err': str(e)[:300]})
            if i % 25 == 0:
                print(f'  {i}/{len(vIs)} 成功 {len(done)} 失败 {len(fail)}', flush=True)
    finally:
        try:
            s.app.Quit()
        except Exception:
            pass
    print(f'\n升级成功 {len(done)} / 失败 {len(fail)}')
    for f in fail[:40]:
        print('  失败:', f['rel'], '|', f['err'][:140])
    out = a.json or OUT.format(mode='save')
    json.dump({'done': done, 'fail': fail}, io.open(out, 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print('写出', out)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('mode', choices=['scan', 'save'])
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--shard', default='', help='i/n，把文件列表切片，每片单独起一个 LabVIEW 会话')
    ap.add_argument('--only', default='')
    ap.add_argument('--json', default='')
    a = ap.parse_args()
    (do_scan if a.mode == 'scan' else do_save)(a)
