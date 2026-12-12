# -*- coding: utf-8 -*-
"""LV2026 闭环实验：打开 AIXML 生成的 VI → 就地加节点/连线 → 保存 → 运行读值。"""
import os
import sys
import time
import traceback

sys.stdout.reconfigure(encoding='utf-8')
DST = r'C:\Users\heiyashi\AppData\Local\Temp\lvread\lv2026'
sys.path.insert(0, os.path.join(DST, 'tools'))
os.environ['LABVIEW_VERSION'] = '2026'
os.environ['LABVIEW_HOME'] = r'C:\Program Files\National Instruments\LabVIEW 2026'
import lvscript  # noqa: E402

TARGET = r'C:\Users\heiyashi\AppData\Local\Temp\lvread\aixtest\RoundTrip_y_eq_kx_b.vi'
OUT = r'C:\Users\heiyashi\AppData\Local\Temp\lvread\lv2026\out\RoundTrip_Edited_2026.vi'

s = lvscript.Session()
try:
    print('identity :', lvscript._installation_identity(lvscript.LV))
    try:
        print('styles   :', s.search_styles('', limit=3)['total'])
    except Exception as exc:  # 2026 的 RingConstant 类名与 18/21 不同，此枚举接口不可用
        print('styles   : N/A ->', str(exc).splitlines()[0][:90])
    t0 = time.time()
    ref = s.vi(TARGET)
    print('open OK  : %.2fs ref=%s' % (time.time() - t0, ref))
    print('nodes    :', len(s.find(TARGET, 'Node')), 'controls:', len(s.find(TARGET, 'Control')))

    panel = s.prop_get('VI', 'Panel', ref)
    # 找标签为 Y 的指示器
    y_term = None
    for c in s.find(TARGET, 'Control'):
        try:
            lab = s.prop_get('Text', 'Text', s.prop_get('Control', 'Label', c))
            print('  control label=%r' % lab)
            if str(lab).strip() == 'Y':
                y_term = s.prop_get('Control', 'Terminal', c)
        except Exception:  # noqa
            pass
    print('Y terminal:', y_term)

    y2 = s.new_object(panel, 'Numeric Indicator (modern)', (300, 40))
    s.prop_set('Text', 'Text', s.prop_get('Control', 'Label', y2), 'Y2')
    y2_term = s.prop_get('Control', 'Terminal', y2)
    add = s.new_object(s.diagram(TARGET), 'Add', (180, 300))
    t_add = s._terminals(add)

    def wire(src, dst):
        s.method('Terminal', 'Connect Wire', dst, **{'Wire Source': src, 'Auto Route? (F)': True})

    wire(y_term, t_add['x'])
    wire(y_term, t_add['y'])
    wire(t_add['x+y'], y2_term)

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    if os.path.exists(OUT):
        os.remove(OUT)
    s.save(TARGET)          # 先回原文件
    print('save OK  :', os.path.getsize(TARGET), 'bytes')
    got = s.run(TARGET, {'X': 5.0, 'K': 2.0, 'B': 3.0}, ['Y', 'Y2'])
    print('run      :', got, '=> Y=13, Y2=26', 'PASS' if abs(got.get('Y2', 0) - 26.0) < 1e-9 else 'FAIL')
except Exception:
    traceback.print_exc()
finally:
    try:
        s.app.Quit()
    except Exception:
        pass
