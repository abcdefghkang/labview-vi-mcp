# -*- coding: utf-8 -*-
"""真实用例：在 系统校准(APSC).vi 副本上改面板 + 插一段框图逻辑，保存后重开验证。"""
import os
import shutil
import sys

sys.stdout.reconfigure(encoding='utf-8')
TOOLS = r'C:\Users\heiyashi\AppData\Local\Temp\lvread\lvgen\tools'
sys.path.insert(0, TOOLS)
os.environ['LABVIEW_VERSION'] = '2018'
os.environ['LABVIEW_HOME'] = r'C:\Program Files (x86)\National Instruments\LabVIEW 2018'
import lvscript  # noqa: E402

SRC = r'c:\Users\heiyashi\Desktop\161\产品测控软件\产品测控软件 - 副本\上位机程序\测试操作\系统校准(APSC).vi'
WORK = r'C:\Users\heiyashi\AppData\Local\Temp\lvread\objidx\APSC_改后.vi'
DESK = r'C:\Users\heiyashi\Desktop\APSC_改后.vi'
NEWLAB = '脚本计算_采集加标定'


def lab(s, ref):
    try:
        return str(s.prop_get('Text', 'Text', s.prop_get('Control', 'Label', ref)))
    except Exception:
        return ''


def rect(s, ref):
    try:
        return tuple(int(round(v)) for v in s.prop_get('Control', 'Bounds Rect', ref))
    except Exception:
        return None


def main():
    if os.path.exists(WORK):
        os.remove(WORK)
    shutil.copyfile(SRC, WORK)
    print('副本 %d B -> %s' % (os.path.getsize(WORK), WORK))
    s = lvscript.Session()
    try:
        refs = s.find(WORK, 'Control', 0)
        by = {}
        for r in refs:
            by.setdefault(lab(s, r), r)
        print('控件 %d，标签索引 %d' % (len(refs), len(by)))

        # 1) 框图：加 Add 节点
        diag = s.diagram(WORK)
        node = s.new_object(diag, 'Add', (200, 700))
        terms = list(s._terminals(node))
        print('Add 端子:', terms)

        # 2) 面板：新增指示器
        panel = s.prop_get('VI', 'Panel', s.vi(WORK))
        ni = s.new_object(panel, 'Numeric Indicator (modern)', (1000, 700), bounds=(148, 26))
        s.prop_set('Text', 'Text', s.prop_get('Control', 'Label', ni), NEWLAB)
        print('新指示器:', rect(s, ni))

        # 3) 连线：AI采集值 + AI标定值 -> Add -> 新指示器
        ta = s.prop_get('Control', 'Terminal', by['AI采集值'])
        tb = s.prop_get('Control', 'Terminal', by['AI标定值'])
        tc = s.prop_get('Control', 'Terminal', ni)
        t = s._terminals(node)
        for dest, src in ((t['x'], ta), (t['y'], tb), (tc, t['x+y'])):
            s.method('Terminal', 'Connect Wire', dest,
                     **{'Wire Source': src, 'Auto Route? (F)': True})
        print('连线 3 根完成')

        # 4) 改面板：标签 + 位置
        b = by['加载校准系数']
        s.prop_set('Text', 'Text', s.prop_get('Control', 'Label', b), '加载校准系数_脚本改')
        s.prop_set('Control', 'Position', b, (900, 620))
        print('  加载校准系数 ->', lab(s, b), rect(s, b))
        r2 = by['返回上一层']
        s.prop_set('Control', 'Position', r2, (825, 600))
        print('  返回上一层 ->', rect(s, r2))
        s.save(WORK)
        print('保存 %d B' % os.path.getsize(WORK))
    finally:
        try:
            s.app.Quit()
        except Exception:
            pass

    # 重开验证
    s2 = lvscript.Session()
    try:
        refs2 = s2.find(WORK, 'Control', 0)
        labs = {lab(s2, r) for r in refs2}
        print('重开：控件 %d' % len(refs2))
        print('  新控件在: %s' % (NEWLAB in labs))
        print('  改过标签在: %s' % ('加载校准系数_脚本改' in labs))
        print('  旧标签消失: %s' % ('加载校准系数' not in labs))
        wires = s2.find(WORK, 'Wire')
        nodes = s2.find(WORK, 'Node')
        print('  线数 %d，节点数 %d' % (len(wires), len(nodes)))
    finally:
        try:
            s2.app.Quit()
        except Exception:
            pass
    shutil.copyfile(WORK, DESK)
    print('已复制到桌面:', DESK, os.path.getsize(DESK), 'B')


if __name__ == '__main__':
    main()
