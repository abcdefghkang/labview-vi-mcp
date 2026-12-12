# -*- coding: utf-8 -*-
"""找能回读控件矩形的属性（Position 在 2018 上只写不读）。"""
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')
TOOLS = r'C:\Users\heiyashi\AppData\Local\Temp\lvread\lvgen\tools'
sys.path.insert(0, TOOLS)
os.environ['LABVIEW_VERSION'] = '2018'
os.environ['LABVIEW_HOME'] = r'C:\Program Files (x86)\National Instruments\LabVIEW 2018'
import lvscript  # noqa: E402

V = r'C:\Users\heiyashi\AppData\Local\Temp\lvread\objidx\Bounds.vi'
s = lvscript.Session()
try:
    if os.path.exists(V):
        os.remove(V)
    s.new_vi(V)
    panel = s.prop_get('VI', 'Panel', s.vi(V))
    ref = s.new_object(panel, 'Numeric Control (modern)', (100, 120))
    s.prop_set('Control', 'Position', ref, (100, 120, 220, 160))
    for cls, prop in [('Control', 'Position'), ('Control', 'Bounds'), ('Control', 'Bounds Rect'),
                      ('Control', 'Container Bounds'), ('GObject', 'Bounds'),
                      ('GObject', 'Bounds Rect'), ('Control', 'Size')]:
        try:
            v = s.prop_get(cls, prop, ref)
            print('  %-8s %-18s OK   %s' % (cls, prop, v))
        except Exception as e:
            print('  %-8s %-18s FAIL %s' % (cls, prop, str(e).splitlines()[0][:80]))
finally:
    try:
        s.app.Quit()
    except Exception:
        pass
