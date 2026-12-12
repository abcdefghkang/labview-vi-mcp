# -*- coding: utf-8 -*-
"""用真实前面板几何（FPHb manifest）像素级重建一个面板。

输入：原工程还原_数据/10_前面板几何/calib_manifest.json（51 个元素）
输出：Rebuild_calib.vi + data/panel_rebuild_calib.csv（每个元素的位置误差）
"""
import csv
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')
TOOLS = r'C:\Users\heiyashi\AppData\Local\Temp\lvread\lvgen\tools'
sys.path.insert(0, TOOLS)
os.environ['LABVIEW_VERSION'] = '2018'
os.environ['LABVIEW_HOME'] = r'C:\Program Files (x86)\National Instruments\LabVIEW 2018'
import lvscript  # noqa: E402

MANIFEST = r'c:\Users\heiyashi\Desktop\161\产品测控软件\原工程还原_数据\10_前面板几何\calib_manifest.json'
OUT_VI = r'C:\Users\heiyashi\AppData\Local\Temp\lvread\objidx\Rebuild_calib.vi'
OUT_CSV = r'C:\Users\heiyashi\AppData\Local\Temp\lvread\objidx\panel_rebuild_calib.csv'

CANDS = {
    'stdNum': ['Numeric Control (modern)', 'Numeric'],
    'stdString': ['String Control (modern)', 'String'],
    'stdBool': ['Push Button', 'Square LED', 'Boolean Control (modern)'],
    'stdClust': ['Cluster', 'Cluster (modern)'],
    'stdGraph': ['Waveform Graph (modern)', 'Waveform Graph'],
    'tableControl': ['Table (modern)', 'Table'],
    'stdSlide': ['Slide Switch', 'Horizontal Slide'],
    'tabControl': ['Tab Control (modern)', 'Tab Control'],
    'indArr': ['Array', 'Array Control'],
}


def main():
    els = json.load(io.open(MANIFEST, encoding='utf-8-sig'))
    if os.path.exists(OUT_VI):
        os.remove(OUT_VI)
    s = lvscript.Session()
    rows, style_ok = [], {}
    try:
        s.new_vi(OUT_VI)
        panel = s.prop_get('VI', 'Panel', s.vi(OUT_VI))
        print('目标面板元素数:', len(els))
        for e in els:
            cls = e.get('cls') or '?'
            x, y, w, h = int(e['x']), int(e['y']), int(e['w']), int(e['h'])
            label = (e.get('text') or '')[:60]
            row = {'cls': cls, 'label': label, 'x': x, 'y': y, 'w': w, 'h': h,
                   'style': '', 'placed': 0, 'err': ''}
            cands = CANDS.get(cls) or []
            if cls in style_ok:
                cands = [style_ok[cls]]
            ref = None
            for st in cands:
                try:
                    ref = s.new_object(panel, st, (max(0, x), max(0, y)))
                    style_ok[cls] = st
                    row['style'] = st
                    break
                except Exception:
                    continue
            if ref is None:
                row['err'] = 'no style' if cands else 'unmapped'
                rows.append(row)
                continue
            try:
                # 2018 只接受 2 元组；传 4 元组会把控件重置到 (0,0)
                s.prop_set('Control', 'Position', ref, (x, y))
            except Exception as exc:  # noqa
                row['err'] = 'pos %s' % str(exc).splitlines()[0][:50]
            if label:
                try:
                    s.prop_set('Text', 'Text', s.prop_get('Control', 'Label', ref), label)
                except Exception as exc:  # noqa
                    row['err'] += ' label %s' % str(exc).splitlines()[0][:40]
            row['placed'] = 1
            try:
                l, t, r, b = (int(round(v)) for v in s.prop_get('Control', 'Bounds Rect', ref))
                row['got'] = '%d,%d,%d,%d' % (l, t, r, b)
                pdx, pdy = abs(l - x), abs(t - y)
                dw, dh = abs((r - l) - w), abs((b - t) - h)
                row['err'] = '%d,%d|%d,%d' % (pdx, pdy, dw, dh)
            except Exception as exc:  # noqa
                row['err'] = 'readback %s' % str(exc).splitlines()[0][:40]
            rows.append(row)
        s.save(OUT_VI)
    finally:
        try:
            s.app.Quit()
        except Exception:
            pass

    with io.open(OUT_CSV, 'w', encoding='utf-8-sig', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=['cls', 'label', 'x', 'y', 'w', 'h',
                                           'style', 'placed', 'got', 'err'])
        w.writeheader()
        w.writerows(rows)
    placed = sum(r['placed'] for r in rows)
    pos_ok = sum(1 for r in rows if r['placed'] and r['err'].split('|')[0] == '0,0')
    size_ok = sum(1 for r in rows if r['placed'] and len(r['err'].split('|')) == 2
                  and r['err'].split('|')[1] == '0,0')
    print('放置成功 %d/%d | 位置零误差 %d | 尺寸零误差 %d | VI=%d B' %
          (placed, len(rows), pos_ok, size_ok, os.path.getsize(OUT_VI)))
    print('style 映射:', style_ok)
    for r in rows:
        if not r['placed']:
            print('  SKIP %-12s %-28s %s' % (r['cls'], r['label'][:24], r['err']))
    print('CSV ->', OUT_CSV)


if __name__ == '__main__':
    main()
