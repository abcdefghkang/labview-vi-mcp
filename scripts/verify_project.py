# -*- coding: utf-8 -*-
"""重构后的加载体检：逐个 GetVIReference + 读 Exec.State，找出「断开」的 VI。

判定依据（Round 23 实测）：健康且未运行的 VI execState=1；断开的 VI execState=0。
缺子 VI 会让调用者断开，所以这一步能兜住「删多了」的情况。

用法：
  python verify_project.py --proj <工程根> [--limit N] [--json out.json]
"""
import argparse, io, json, os, sys, traceback

sys.stdout.reconfigure(encoding='utf-8')
TOOLS = r'C:\Users\heiyashi\AppData\Local\Temp\lvread\lvgen\tools'
sys.path.insert(0, TOOLS)
os.environ['LABVIEW_VERSION'] = '2018'
os.environ['LABVIEW_HOME'] = r'C:\Program Files (x86)\National Instruments\LabVIEW 2018'
import lvscript  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--proj', default=r'c:\Users\heiyashi\Desktop\161\产品测控软件\产品测控软件 - 副本')
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--subdir', default='')
    ap.add_argument('--json', default=r'C:\Users\heiyashi\AppData\Local\Temp\lvread\verify_after_refactor.json')
    a = ap.parse_args()

    vIs = []
    for root, _, files in os.walk(a.proj):
        if a.subdir and a.subdir.lower() not in root.lower():
            continue
        for fn in files:
            if fn.lower().endswith(('.vi', '.ctl')):
                vIs.append(os.path.join(root, fn))
    vIs.sort()
    if a.limit:
        vIs = vIs[:a.limit]
    print(f'待体检 {len(vIs)} 个文件')

    s = lvscript.Session()
    bad, ok, err = [], 0, []
    try:
        for i, p in enumerate(vIs, 1):
            try:
                ref = s.vi(p)
                st = s.prop_get('VI', 'Exec.State', ref)
                if int(st) == 0:
                    bad.append(os.path.relpath(p, a.proj))
                else:
                    ok += 1
            except Exception as e:
                err.append((os.path.relpath(p, a.proj), str(e)[:160]))
            if i % 50 == 0:
                print(f'  {i}/{len(vIs)} 健康 {ok} 断开 {len(bad)} 异常 {len(err)}', flush=True)
    finally:
        try:
            s.app.Quit()
        except Exception:
            pass

    print(f'\n健康 {ok} / 断开 {len(bad)} / 读不到 {len(err)}')
    for p in bad:
        print('  断开:', p)
    for p, e in err[:10]:
        print('  异常:', p, e)
    json.dump({'ok': ok, 'broken': bad, 'errors': err}, io.open(a.json, 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print('写出', a.json)


if __name__ == '__main__':
    main()
