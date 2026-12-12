# -*- coding: utf-8 -*-
"""从原 VI 用 VI Scripting 读前面板真值（类名 / 标签 / 矩形），与 manifest 对比。"""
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

SRC = r'c:\Users\heiyashi\Desktop\161\产品测控软件\产品测控软件 - 副本\上位机程序\测试操作\系统校准(APSC).vi'
OUT = r'C:\Users\heiyashi\AppData\Local\Temp\lvread\objidx\real_panel_calib.json'

s = lvscript.Session()
try:
    refs = s.find(SRC, 'Control', 0)
    print('前面板控件数:', len(refs))
    items = []
    for r in refs:
        try:
            cls = str(s.prop_get('GObject', 'Class Name', r))
        except Exception:
            cls = '?'
        try:
            lbl = str(s.prop_get('Text', 'Text', s.prop_get('Control', 'Label', r)))
        except Exception:
            lbl = ''
        try:
            l, t, rr, b = (int(round(v)) for v in s.prop_get('Control', 'Bounds Rect', r))
        except Exception:
            l = t = rr = b = -1
        items.append({'cls': cls, 'label': lbl, 'l': l, 't': t, 'r': rr, 'b': b,
                      'w': rr - l, 'h': b - t})
    json.dump(items, io.open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('written', OUT, len(items))
    for it in items[:12]:
        print('  %-14s %-22s %d,%d %dx%d' % (it['cls'], it['label'][:20], it['l'], it['t'],
                                              it['w'], it['h']))
    man = json.load(io.open(r'c:\Users\heiyashi\Desktop\161\产品测控软件\原工程还原_数据\10_前面板几何\calib_manifest.json', encoding='utf-8-sig'))
    print('manifest 元素数:', len(man), '| 真值:', len(items))
    # 按标签匹配比对坐标
    by_lab = {it['label']: it for it in items if it['label']}
    hit = same = 0
    for m in man:
        lab = (m.get('text') or '').strip()
        if lab in by_lab:
            hit += 1
            t = by_lab[lab]
            if abs(t['l'] - int(m['x'])) <= 1 and abs(t['t'] - int(m['y'])) <= 1:
                same += 1
    print('标签可匹配 %d/%d，坐标一致 %d/%d' % (hit, len(man), same, hit))
finally:
    try:
        s.app.Quit()
    except Exception:
        pass
