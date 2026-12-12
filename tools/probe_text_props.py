# -*- coding: utf-8 -*-
"""颜色/字体：改从 Text 对象（Control.Label）试探。"""
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')
TOOLS = r'C:\Users\heiyashi\AppData\Local\Temp\lvread\lvgen\tools'
sys.path.insert(0, TOOLS)
os.environ['LABVIEW_VERSION'] = '2018'
os.environ['LABVIEW_HOME'] = r'C:\Program Files (x86)\National Instruments\LabVIEW 2018'
import lvscript  # noqa: E402

V = r'C:\Users\heiyashi\AppData\Local\Temp\lvread\objidx\TextProbe.vi'
s = lvscript.Session()
try:
    if os.path.exists(V):
        os.remove(V)
    s.new_vi(V)
    panel = s.prop_get('VI', 'Panel', s.vi(V))
    num = s.new_object(panel, 'Numeric Control (modern)', (40, 40))
    label = s.prop_get('Control', 'Label', num)

    print('== Text 对象属性 ==')
    for prop in ('Text', 'TextColors[]', 'Font', 'Font Size', 'Size', 'Color',
                 'Bold', 'Italic', 'Justification'):
        try:
            v = s.prop_get('Text', prop, label)
            extra = ''
            if prop == 'Font':
                try:
                    extra = ' | Font.Size=%s Name=%r' % (
                        s.prop_get('Font', 'Size', v), s.prop_get('Font', 'Name', v))
                except Exception as e:
                    extra = ' | Font.%s' % str(e).splitlines()[0][:60]
            print('  %-14s OK   %s%s' % (prop, str(v)[:60], extra))
        except Exception as e:
            print('  %-14s FAIL %s' % (prop, str(e).splitlines()[0][:95]))

    print('\n== 尝试改字体大小 / 颜色 ==')
    try:
        f = s.prop_get('Text', 'Font', label)
        s.prop_set('Font', 'Size', f, 18)
        print('  Font.Size=18 OK')
    except Exception as e:
        print('  Font.Size FAIL', str(e).splitlines()[0][:100])
    for val in ([0x0000C8], 0x0000C8):
        try:
            s.prop_set('Text', 'TextColors[]', label, val)
            print('  TextColors[] <- %r OK' % (val,))
            break
        except Exception as e:
            print('  TextColors[] <- %r FAIL %s' % (val, str(e).splitlines()[0][:90]))
    s.save(V)
    print('  saved', os.path.getsize(V), 'B')
finally:
    try:
        s.app.Quit()
    except Exception:
        pass
