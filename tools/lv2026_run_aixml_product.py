# -*- coding: utf-8 -*-
"""2026 上直接跑 AIXML 产物：先读属性（不调 find），再 run 读值。"""
import os
import sys
import traceback

sys.stdout.reconfigure(encoding='utf-8')
DST = r'C:\Users\heiyashi\AppData\Local\Temp\lvread\lv2026'
sys.path.insert(0, os.path.join(DST, 'tools'))
os.environ['LABVIEW_VERSION'] = '2026'
os.environ['LABVIEW_HOME'] = r'C:\Program Files\National Instruments\LabVIEW 2026'
os.environ['LVPATCH_RELAX_HOME'] = '1'
import lvscript  # noqa: E402

TARGET = r'C:\Users\heiyashi\AppData\Local\Temp\lvread\aixtest\RoundTrip_v2b.vi'
s = lvscript.Session()
try:
    ref = s.vi(TARGET)
    for name in ('Name', 'Path', 'Panel', 'Diagram', 'ConnectorPane'):
        try:
            print('%-14s %s' % (name, str(s.prop_get('VI', name, ref))[:60]))
        except Exception as exc:  # noqa
            print('%-14s FAIL %s' % (name, str(exc).splitlines()[0][:70]))
    got = s.run(TARGET, {'X': 5.0, 'K': 2.0, 'B': 3.0}, ['Y', 'Y2'])
    print('run ->', got)
    ok = abs(float(got.get('Y', -1)) - 13.0) < 1e-9 and abs(float(got.get('Y2', -1)) - 7.0) < 1e-9
    print('VERDICT:', 'PASS' if ok else 'FAIL')
except Exception:
    traceback.print_exc()
finally:
    try:
        s.app.Quit()
    except Exception:
        pass
