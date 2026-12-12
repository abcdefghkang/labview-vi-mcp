# -*- coding: utf-8 -*-
"""试写尺寸：Control.Bounds / GObject.Bounds 是否可写。"""
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')
TOOLS = r'C:\Users\heiyashi\AppData\Local\Temp\lvread\lvgen\tools'
sys.path.insert(0, TOOLS)
os.environ['LABVIEW_VERSION'] = '2018'
os.environ['LABVIEW_HOME'] = r'C:\Program Files (x86)\National Instruments\LabVIEW 2018'
import lvscript  # noqa: E402

V = r'C:\Users\heiyashi\AppData\Local\Temp\lvread\objidx\Bounds3.vi'
s = lvscript.Session()
try:
    if os.path.exists(V):
        os.remove(V)
    s.new_vi(V)
    panel = s.prop_get('VI', 'Panel', s.vi(V))
    ref = s.new_object(panel, 'Numeric Control (modern)', (100, 120))

    def rect():
        return tuple(s.prop_get('Control', 'Bounds Rect', ref))

    print('初始:', rect())
    for cls, prop, val in [('Control', 'Bounds', (300, 140)),
                           ('GObject', 'Bounds', (260, 120)),
                           ('Control', 'Size', (400, 200)),
                           ('Control', 'Style', 'Modern')]:
        try:
            s.prop_set(cls, prop, ref, val)
            print('  set %-8s %-8s %-14s -> %s' % (cls, prop, str(val), rect()))
        except Exception as e:
            print('  set %-8s %-8s FAIL %s' % (cls, prop, str(e).splitlines()[0][:80]))
finally:
    try:
        s.app.Quit()
    except Exception:
        pass
