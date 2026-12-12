# -*- coding: utf-8 -*-
"""2026 侧：打开 AIXML v2 产物，数节点；并尝试用 IDispatch 类型信息枚举属性名。"""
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


def typeinfo_names(ref, limit=80):
    """尝试 MSAA/IDispatch 类型信息枚举。"""
    try:
        count = ref.GetTypeInfoCount()
        ti = ref.GetTypeInfo(0)
        n = ti.GetTypeAttr().cFuncs
        names = []
        for i in range(min(n, 400)):
            fd = ti.GetFuncDesc(i)
            try:
                names.append(ti.GetNames(fd.memid, 1)[0])
            except Exception:  # noqa
                pass
        return count, n, names[:limit]
    except Exception as exc:  # noqa
        return None, None, 'ERR %s' % str(exc).splitlines()[0][:120]


TARGETS = [
    r'C:\Users\heiyashi\AppData\Local\Temp\lvread\aixtest\RoundTrip_y_eq_kx_b.vi',
    r'C:\Users\heiyashi\AppData\Local\Temp\lvread\aixtest\RoundTrip_v2b.vi',
]
s = lvscript.Session()
try:
    for p in TARGETS:
        print('\n=== %s (%d B) ===' % (os.path.basename(p), os.path.getsize(p)))
        ref = s.vi(p)
        print('  open OK')
        try:
            print('  nodes  :', len(s.find(p, 'Node')))
        except Exception as exc:  # noqa
            print('  nodes  : ERR', str(exc).splitlines()[0][:90])
        for name in ('Panel', 'Diagram', 'ConnectorPane', 'Name'):
            try:
                print('  %-13s %s' % (name, str(s.prop_get('VI', name, ref))[:50]))
            except Exception as exc:  # noqa
                print('  %-13s FAIL %s' % (name, str(exc).splitlines()[0][:70]))
        cnt, fn, names = typeinfo_names(ref)
        if isinstance(names, list):
            print('  typeinfo: count=%s funcs=%s' % (cnt, fn))
            keep = [n for n in names if n in ('Panel', 'Diagram', 'FrontPanel', 'BlockDiagram',
                                              'Title', 'OwningProject', 'Description')]
            print('  typeinfo sample:', keep[:10])
            print('  typeinfo total(<=400):', len(names))
        else:
            print('  typeinfo:', names)
except Exception:
    traceback.print_exc()
finally:
    try:
        s.app.Quit()
    except Exception:
        pass
