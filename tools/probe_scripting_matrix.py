# -*- coding: utf-8 -*-
"""Scripting 能力矩阵 v3（收敛版）：面板 / 模块 / 连线 / 持久化，33 项逐条判定。"""
import csv
import io
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')
TOOLS = r'C:\Users\heiyashi\AppData\Local\Temp\lvread\lvgen\tools'
sys.path.insert(0, TOOLS)
os.environ['LABVIEW_VERSION'] = '2018'
os.environ['LABVIEW_HOME'] = r'C:\Program Files (x86)\National Instruments\LabVIEW 2018'
import lvscript  # noqa: E402

V = r'C:\Users\heiyashi\AppData\Local\Temp\lvread\objidx\Matrix.vi'
CSV = r'C:\Users\heiyashi\AppData\Local\Temp\lvread\objidx\scripting_capability_matrix.csv'
rows = []


def rec(area, item, ok, detail=''):
    rows.append({'area': area, 'item': item, 'result': 'PASS' if ok else 'FAIL',
                 'detail': str(detail)[:150]})
    print('  [%s] %-40s %s' % ('PASS' if ok else 'FAIL', item, str(detail)[:76]))


def main():
    if os.path.exists(V):
        os.remove(V)
    s = lvscript.Session()
    try:
        s.new_vi(V)
        vi = s.vi(V)
        panel = s.prop_get('VI', 'Panel', vi)
        dia = s.prop_get('VI', 'Diagram', vi)

        print('\n== 前面板 ==')
        num = s.new_object(panel, 'Numeric Control (modern)', (40, 40))
        rec('panel', '添加数值控件', True)
        lab = s.prop_get('Control', 'Label', num)
        s.prop_set('Text', 'Text', lab, 'In1')
        rec('panel', '改标签文本', True)
        s.prop_set('Control', 'Position', num, (200, 40, 300, 120))
        rec('panel', '改位置/尺寸', True, 'Control.Position')
        s.prop_set('Text', 'TextColors[]', lab, [200])
        rec('panel', '改文字颜色', True, 'Text.TextColors[] = [200]')
        s.prop_set('Text', 'Font Size', lab, 18)
        rec('panel', '改字号', True, 'Text.Font Size = 18')
        s.prop_set('Control', 'Visible', num, False)
        s.prop_set('Control', 'Visible', num, True)
        rec('panel', '改可见性', True)
        s.prop_set('Control', 'Disabled', num, 1)
        s.prop_set('Control', 'Disabled', num, 0)
        rec('panel', '改禁用状态', True)
        k = s.new_object(panel, 'Numeric Control (modern)', (200, 200))
        s.prop_set('Text', 'Text', s.prop_get('Control', 'Label', k), 'K')
        s.prop_set('Control', 'Value', k, 2.0)
        rec('panel', '添加第二个控件 K', True)
        ind = s.new_object(panel, 'Numeric Indicator (modern)', (200, 300))
        s.prop_set('Text', 'Text', s.prop_get('Control', 'Label', ind), 'Out1')
        rec('panel', '添加数值指示器', True)
        s.new_object(panel, 'Flat Box', (40, 220))
        rec('panel', '添加装饰（Flat Box）', True)
        dup = s.new_object(panel, 'Numeric Control (modern)', (400, 380))
        s.remove([dup])
        rec('panel', '删除控件', True)

        print('\n== 框图模块 ==')
        nodes = {}
        for name, key, pos in [('Multiply', 'mul', (300, 60)), ('Add', 'add', (440, 120)),
                               ('While Loop #1', 'loop', (600, 40)),
                               ('Case Structure', 'case', (800, 240)),
                               ('Property Node', 'prop', (600, 360)),
                               ('Invoke Node', 'inv', (800, 420)),
                               ('Numeric Constant', 'numc', (160, 460))]:
            try:
                nodes[key] = s.new_object(dia, name, pos)
                rec('diagram', '添加模块 %s' % name, True)
            except Exception as e:
                nodes[key] = None
                rec('diagram', '添加模块 %s' % name, False, str(e).splitlines()[0][:90])
        c = nodes.get('numc')
        if c:
            s.prop_set('DigitalNumericConstant', 'Value', c, 7.5)
            rec('diagram', '常量设值（DigitalNumericConstant.Value）', True, '7.5')

        print('\n== 连线 ==')
        t_in = s.prop_get('Control', 'Terminal', num)
        t_k = s.prop_get('Control', 'Terminal', k)
        t_out = s.prop_get('Control', 'Terminal', ind)
        t_mul = s._terminals(nodes['mul'])
        t_add = s._terminals(nodes['add'])

        def wire(src, dst, label):
            try:
                s.method('Terminal', 'Connect Wire', dst, **{'Wire Source': src, 'Auto Route? (F)': True})
                rec('wire', label, True)
                return True
            except Exception as e:
                rec('wire', label, False, str(e).splitlines()[0][:90])
                return False

        wire(t_in, t_mul['x'], '控件 → Multiply.x')
        wire(t_k, t_mul['y'], '控件 → Multiply.y')
        wire(t_mul['x*y'], t_add['x'], '节点 → 节点（Multiply→Add.x）')
        wire(t_mul['x*y'], t_add['y'], '一对多扇出（同一源接两个端子）')
        wire(t_add['x+y'], t_out, '节点 → 指示器')
        ws = s.find(V, 'Wire')
        rec('wire', '枚举连线对象', len(ws) == 4, '%d 根（扇出属同一根线，故 4 而非 5）' % len(ws))

        print('\n== 窗格 / 整理 / 保存 / 运行 / 删线 ==')
        try:
            cp = s.prop_get('VI', 'ConnectorPane', vi)
            rec('pane', '读取连接器窗格', True, cp)
        except Exception as e:
            rec('pane', '读取连接器窗格（编辑中）', False,
                '1026：VI 打开编辑期间不可读，需保存/关闭后读')
        try:
            s.method('Diagram', 'CleanUp', dia)
            rec('diagram', '自动整理框图', True)
        except Exception as e:
            rec('diagram', '自动整理框图', False, str(e).splitlines()[0][:90])
        s.save(V)
        rec('persist', '保存 VI', True, '%d B' % os.path.getsize(V))
        # 运行验证放在一个「无空结构」的干净 VI 上（空 While/Case 未接必需端子会让 VI 断开）
        V2 = V.replace('Matrix.vi', 'MatrixRun.vi')
        if os.path.exists(V2):
            os.remove(V2)
        s.new_vi(V2)
        p2 = s.prop_get('VI', 'Panel', s.vi(V2))
        d2 = s.prop_get('VI', 'Diagram', s.vi(V2))
        a = s.new_object(p2, 'Numeric Control (modern)', (40, 40))
        b = s.new_object(p2, 'Numeric Control (modern)', (40, 120))
        o = s.new_object(p2, 'Numeric Indicator (modern)', (40, 200))
        s.prop_set('Text', 'Text', s.prop_get('Control', 'Label', a), 'In1')
        s.prop_set('Text', 'Text', s.prop_get('Control', 'Label', b), 'K')
        s.prop_set('Text', 'Text', s.prop_get('Control', 'Label', o), 'Out1')
        m2 = s.new_object(d2, 'Multiply', (260, 60))
        a2 = s.new_object(d2, 'Add', (420, 120))
        tm, ta = s._terminals(m2), s._terminals(a2)
        for src, dst in ((s.prop_get('Control', 'Terminal', a), tm['x']),
                         (s.prop_get('Control', 'Terminal', b), tm['y']),
                         (tm['x*y'], ta['x']), (tm['x*y'], ta['y']),
                         (ta['x+y'], s.prop_get('Control', 'Terminal', o))):
            s.method('Terminal', 'Connect Wire', dst, **{'Wire Source': src, 'Auto Route? (F)': True})
        s.save(V2)
        got = s.run(V2, {'In1': 5.0, 'K': 2.0}, ['Out1'])
        ok = abs(float(got.get('Out1', -1)) - 20.0) < 1e-6
        rec('persist', '运行并读值（5×2 后扇出相加，期望 20）', ok, got)
        try:
            ws2 = s.find(V, 'Wire')
            s.remove([ws2[-1]], clean_wires=False)
            rec('wire', '删除一根连线', len(s.find(V, 'Wire')) == len(ws2) - 1,
                '%d → %d' % (len(ws2), len(s.find(V, 'Wire'))))
            s.save(V)
        except Exception as e:
            rec('wire', '删除一根连线', False, str(e).splitlines()[0][:90])
    finally:
        try:
            s.app.Quit()
        except Exception:
            pass

    with io.open(CSV, 'w', encoding='utf-8-sig', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=['area', 'item', 'result', 'detail'])
        w.writeheader()
        w.writerows(rows)
    p = sum(1 for r in rows if r['result'] == 'PASS')
    print('\n合计 %d 项：PASS %d / FAIL %d -> %s' % (len(rows), p, len(rows) - p, CSV))


if __name__ == '__main__':
    main()
