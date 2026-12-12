# -*- coding: utf-8 -*-
"""美观版：用 classic 风格、与既有控件对齐的尺寸和位置，在原 VI 副本上加一个指示器。"""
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
WORK = r'C:\Users\heiyashi\AppData\Local\Temp\lvread\objidx\APSC_美观.vi'
DESK = r'C:\Users\heiyashi\Desktop\APSC_改后.vi'


def label_of(s, r):
    try:
        return str(s.prop_get('Text', 'Text', s.prop_get('Control', 'Label', r)))
    except Exception:
        return ''


def main():
    if os.path.exists(WORK):
        os.remove(WORK)
    shutil.copyfile(SRC, WORK)
    s = lvscript.Session()
    try:
        refs = s.find(WORK, 'Control', 0)
        # 找一个参照控件：AI采集值（148x26）
        ref_by_label = {}
        for r in refs:
            ref_by_label.setdefault(label_of(s, r), r)
        ref = ref_by_label.get('AI实际值') or ref_by_label.get('AI采集值')
        print('参照控件矩形:', tuple(int(round(v)) for v in s.prop_get('Control', 'Bounds Rect', ref)))

        panel = s.prop_get('VI', 'Panel', s.vi(WORK))
        # 与「实际值」同排、「标定值」同列 => (285, 283)，尺寸 148x26
        ni = s.new_object(panel, 'Numeric Indicator (classic)', (285, 283), bounds=(148, 26))
        r0 = tuple(int(round(v)) for v in s.prop_get('Control', 'Bounds Rect', ni))
        print('初建:', r0, '%dx%d' % (r0[2] - r0[0], r0[3] - r0[1]))
        # 宽度反解到 148（Text Width 的 c=19）
        try:
            s.prop_set('Numeric', 'Text Width', ni, 148 - 19)
        except Exception as exc:  # noqa
            print('  宽度设置失败', str(exc).splitlines()[0][:50])
        s.prop_set('Text', 'Text', s.prop_get('Control', 'Label', ni), '校验值')
        try:
            s.prop_set('Numeric', 'Radix Visible', ni, False)
        except Exception:
            pass
        s.prop_set('Control', 'Position', ni, (285, 283))
        r1 = tuple(int(round(v)) for v in s.prop_get('Control', 'Bounds Rect', ni))
        print('调整后:', r1, '%dx%d' % (r1[2] - r1[0], r1[3] - r1[1]), '标签实际读出:', label_of(s, ni))
        s.save(WORK)
        print('保存', os.path.getsize(WORK), 'B')
    finally:
        try:
            s.app.Quit()
        except Exception:
            pass

    s2 = lvscript.Session()
    try:
        ok = False
        for r in s2.find(WORK, 'Control', 0):
            if label_of(s2, r) == '校验值':
                ok = True
                print('重开: 校验值', tuple(int(round(v)) for v in s2.prop_get('Control', 'Bounds Rect', r)))
        print('重开发现新增控件:', ok)
        print('控件总数:', len(s2.find(WORK, 'Control', 0)))
    finally:
        try:
            s2.app.Quit()
        except Exception:
            pass
    shutil.copyfile(WORK, DESK)
    print('桌面:', DESK, os.path.getsize(DESK), 'B')


if __name__ == '__main__':
    main()
