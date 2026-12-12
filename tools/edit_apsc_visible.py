# -*- coding: utf-8 -*-
"""改在「看得见」的地方：Caption（界面显示的是 Caption，不是 Label）+ 可视区内新增控件。"""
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
WORK = r'C:\Users\heiyashi\AppData\Local\Temp\lvread\objidx\APSC_改后2.vi'
DESK = r'C:\Users\heiyashi\Desktop\APSC_改后.vi'


def txt(s, owner):
    try:
        return str(s.prop_get('Text', 'Text', owner))
    except Exception:
        return ''


def main():
    if os.path.exists(WORK):
        os.remove(WORK)
    shutil.copyfile(SRC, WORK)
    s = lvscript.Session()
    try:
        refs = s.find(WORK, 'Control', 0)
        rows = []
        for r in refs:
            try:
                cap = s.prop_get('Control', 'Caption', r)
                ctext = txt(s, cap)
            except Exception:
                cap, ctext = None, ''
            try:
                vis = bool(s.prop_get('Control', 'Visible', r))
            except Exception:
                vis = None
            rows.append({'ref': r, 'cap': cap, 'ctext': ctext,
                         'label': txt(s, s.prop_get('Control', 'Label', r)) if True else '',
                         'vis': vis})
        print('控件 %d' % len(rows))
        shown = [x for x in rows if x['ctext']]
        print('有 Caption 文本的:', len(shown))
        print('  ' + ', '.join(x['ctext'][:12] for x in shown[:14]))

        # 1) 改可见 Caption
        changed = []
        for x in shown:
            if x['ctext'] in ('退出', '线性拟合', '保存系数', '清除'):
                s.prop_set('Text', 'Text', x['cap'], x['ctext'] + ' ✓')
                changed.append(x['ctext'])
        print('改 Caption:', changed)

        # 2) 可视区内新增指示器（左下空白）
        panel = s.prop_get('VI', 'Panel', s.vi(WORK))
        ni = s.new_object(panel, 'Numeric Indicator (modern)', (60, 520), bounds=(148, 26))
        try:
            cap = s.prop_get('Control', 'Caption', ni)
            s.prop_set('Text', 'Text', cap, '脚本新增指示器')
            s.prop_set('Control', 'Caption Visible', ni, True)
        except Exception as exc:  # noqa
            print('  caption 设置失败', str(exc).splitlines()[0][:50])
        print('新指示器:', tuple(int(round(v)) for v in s.prop_get('Control', 'Bounds Rect', ni)))
        s.save(WORK)
        print('保存 %d B' % os.path.getsize(WORK))
    finally:
        try:
            s.app.Quit()
        except Exception:
            pass

    s2 = lvscript.Session()
    try:
        refs2 = s2.find(WORK, 'Control', 0)
        caps = []
        for r in refs2:
            try:
                caps.append(str(s2.prop_get('Text', 'Text', s2.prop_get('Control', 'Caption', r))))
            except Exception:
                pass
        print('重开：控件 %d' % len(refs2))
        for k in ('退出 ✓', '线性拟合 ✓', '保存系数 ✓', '清除 ✓', '脚本新增指示器'):
            print('  %-14s %s' % (k, k in caps))
    finally:
        try:
            s2.app.Quit()
        except Exception:
            pass
    shutil.copyfile(WORK, DESK)
    print('桌面:', DESK, os.path.getsize(DESK), 'B')


if __name__ == '__main__':
    main()
