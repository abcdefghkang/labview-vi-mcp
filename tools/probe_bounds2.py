# -*- coding: utf-8 -*-
"""确定「写位置」的正确属性：Position(2) / Position(4) / Bounds Rect(4)。"""
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')
TOOLS = r'C:\Users\heiyashi\AppData\Local\Temp\lvread\lvgen\tools'
sys.path.insert(0, TOOLS)
os.environ['LABVIEW_VERSION'] = '2018'
os.environ['LABVIEW_HOME'] = r'C:\Program Files (x86)\National Instruments\LabVIEW 2018'
import lvscript  # noqa: E402

V = r'C:\Users\heiyashi\AppData\Local\Temp\lvread\objidx\Bounds2.vi'
s = lvscript.Session()
try:
    if os.path.exists(V):
        os.remove(V)
    s.new_vi(V)
    panel = s.prop_get('VI', 'Panel', s.vi(V))
    ref = s.new_object(panel, 'Numeric Control (modern)', (100, 120))

    def rect():
        try:
            return tuple(s.prop_get('Control', 'Bounds Rect', ref))
        except Exception as e:
            return 'ERR %s' % str(e).splitlines()[0][:50]

    print('初始:', rect())
    for label, cls, prop, val in [
        ('Position(2)', 'Control', 'Position', (100, 120)),
        ('Position(4)', 'Control', 'Position', (150, 150, 270, 190)),
        ('Bounds Rect', 'Control', 'Bounds Rect', (200, 200, 320, 250)),
        ('GObject Bounds Rect', 'GObject', 'Bounds Rect', (260, 260, 380, 310)),
    ]:
        try:
            s.prop_set(cls, prop, ref, val)
            print('  set %-20s %-24s -> %s' % (label, str(val), rect()))
        except Exception as e:
            print('  set %-20s FAIL %s' % (label, str(e).splitlines()[0][:80]))
finally:
    try:
        s.app.Quit()
    except Exception:
        pass
