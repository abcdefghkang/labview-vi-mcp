# -*- coding: utf-8 -*-
"""v4：用真值几何 + new_object(bounds=(w,h)) 一次指定尺寸重建面板。"""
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

SRC = r'C:\Users\heiyashi\AppData\Local\Temp\lvread\objidx\real_panel_calib.json'
OUT_VI = r'C:\Users\heiyashi\AppData\Local\Temp\lvread\objidx\Rebuild_calib_v4.vi'
OUT_CSV = r'C:\Users\heiyashi\AppData\Local\Temp\lvread\objidx\panel_rebuild_calib_v4.csv'
STYLE = {'String': 'String Control (modern)', 'Boolean': 'Push Button',
         'Digital': 'Numeric Control (modern)', 'Slide': 'Slide Switch',
         'Cluster': 'Cluster (modern)', 'XYGraph': 'XY Graph (modern)',
         'Table': 'Table (modern)', 'TabControl': 'Tab Control (modern)'}


def main():
    items = json.load(io.open(SRC, encoding='utf-8'))
    if os.path.exists(OUT_VI):
        os.remove(OUT_VI)
    s = lvscript.Session()
    rows = []
    try:
        s.new_vi(OUT_VI)
        panel = s.prop_get('VI', 'Panel', s.vi(OUT_VI))
        for it in items:
            cls = it['cls']
            row = {'cls': cls, 'label': it['label'][:40], 'want': '%dx%d' % (it['w'], it['h']),
                   'placed': 0, 'got': '', 'dw': '', 'dh': '', 'dp': '', 'note': ''}
            style = STYLE.get(cls)
            if not style:
                row['note'] = 'no-style'
                rows.append(row)
                continue
            try:
                ref = s.new_object(panel, style, (max(0, it['l']), max(0, it['t'])),
                                   bounds=(max(8, it['w']), max(8, it['h'])))
            except Exception as exc:  # noqa
                row['note'] = 'place %s' % str(exc).splitlines()[0][:40]
                rows.append(row)
                continue
            row['placed'] = 1
            if it['label']:
                try:
                    s.prop_set('Text', 'Text', s.prop_get('Control', 'Label', ref),
                               it['label'][:60])
                except Exception:
                    pass
            try:
                l, t, r, b = (int(round(v)) for v in s.prop_get('Control', 'Bounds Rect', ref))
                row['got'] = '%d,%d %dx%d' % (l, t, r - l, b - t)
                row['dp'] = max(abs(l - it['l']), abs(t - it['t']))
                row['dw'] = abs((r - l) - it['w'])
                row['dh'] = abs((b - t) - it['h'])
            except Exception as exc:  # noqa
                row['note'] = 'read %s' % str(exc).splitlines()[0][:40]
            rows.append(row)
        s.save(OUT_VI)
    finally:
        try:
            s.app.Quit()
        except Exception:
            pass

    with io.open(OUT_CSV, 'w', encoding='utf-8-sig', newline='') as fh:
        wr = csv.DictWriter(fh, fieldnames=['cls', 'label', 'want', 'placed', 'got',
                                            'dp', 'dw', 'dh', 'note'])
        wr.writeheader()
        wr.writerows(rows)
    pl = sum(r['placed'] for r in rows)
    p_ok = sum(1 for r in rows if r['placed'] and isinstance(r['dp'], int) and r['dp'] <= 1)
    w_ok = sum(1 for r in rows if r['placed'] and isinstance(r['dw'], int) and r['dw'] <= 2)
    h_ok = sum(1 for r in rows if r['placed'] and isinstance(r['dh'], int) and r['dh'] <= 2)
    print('真值元素 %d | 放置 %d | 位置≤1px %d | 宽≤2px %d | 高≤2px %d | VI=%d B' %
          (len(rows), pl, p_ok, w_ok, h_ok, os.path.getsize(OUT_VI)))
    for r in rows:
        if not r['placed']:
            print('  SKIP %-12s %-20s %s' % (r['cls'], r['label'], r['note']))
    print('CSV ->', OUT_CSV)


if __name__ == '__main__':
    main()
