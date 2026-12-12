# -*- coding: utf-8 -*-
"""导出 LabVIEW 原生对象索引（name -> primResID），并可选实测端子名。

这份索引同时服务两条路线：
  · VI Scripting：new_object(owner, name) 的合法名字表
  · AIXML      ：<Node _name="X"> 对应的 primResID（如 Add=1050、Multiply=1052）

用法：
  python lvobj_index.py --tools <lvscript目录> --lv 2018 --out <csv> [--terminals "<查询词>"] [--limit 40]
"""
import argparse
import csv
import io
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')


def classify(name):
    n = name.lower()
    if any(k in n for k in ('control', 'indicator', 'led', 'button', 'switch', 'ring',
                            'chart', 'graph', 'gauge', 'tank', 'slider', 'knob',
                            'string', 'path', 'table', 'tree', 'listbox', 'tab')):
        if any(k in n for k in ('constant', 'node', 'class', 'refnum')):
            return 'function/refnum'
        return 'panel'
    if any(k in n for k in ('structure', 'loop', 'sequence', 'formula', 'event',
                            'case', 'diagram', 'disable')):
        return 'structure'
    if any(k in n for k in ('array', 'cluster', 'variant', 'index', 'bundle', 'unbundle',
                            'build', 'split', 'subset', 'delete', 'insert', 'replace',
                            'initialize', 'transpose', 'reshape')):
        return 'array-cluster'
    if any(k in n for k in ('file', 'path', 'tdms', 'spreadsheet', 'xml', 'json', 'ini',
                            'config', 'write', 'read', 'open', 'close')):
        return 'file-io'
    if any(k in n for k in ('daq', 'visa', 'serial', 'tcp', 'udp', 'can', 'modbus',
                            'instrument', 'gpib')):
        return 'io-device'
    if any(k in n for k in ('string', 'format', 'scan', 'number to', 'to number',
                            'concatenate', 'match', 'search', 'trim', 'replace')):
        return 'string'
    if any(k in n for k in ('add', 'subtract', 'multiply', 'divide', 'increment',
                            'decrement', 'abs', 'square', 'sqrt', 'log', 'exp',
                            'sin', 'cos', 'tan', 'compare', 'greater', 'less', 'equal',
                            'select', 'min', 'max', 'round', 'quotient', 'remainder')):
        return 'numeric'
    return 'other'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tools', required=True)
    ap.add_argument('--lv', default='2018')
    ap.add_argument('--out', required=True)
    ap.add_argument('--terminals', default='')
    ap.add_argument('--limit', type=int, default=40)
    a = ap.parse_args()

    sys.path.insert(0, a.tools)
    os.environ['LABVIEW_VERSION'] = a.lv
    home = {True: r'C:\Program Files (x86)\National Instruments\LabVIEW 2018',
            False: r'C:\Program Files\National Instruments\LabVIEW %s' % a.lv}
    os.environ['LABVIEW_HOME'] = home[a.lv == '2018']
    os.environ['LVPATCH_RELAX_HOME'] = '1'
    import lvscript

    s = lvscript.Session()
    try:
        styles = s._native_styles()
        rows = sorted(((int(v), k) for k, v in styles.items()))
        with io.open(a.out, 'w', encoding='utf-8-sig', newline='') as fh:
            w = csv.writer(fh)
            w.writerow(['primResID', 'name', 'category'])
            for rid, name in rows:
                w.writerow([rid, name, classify(name)])
        from collections import Counter
        cats = Counter(classify(n) for _, n in rows)
        print('%s: %d 个原生对象 -> %s' % (a.lv, len(rows), a.out))
        print('分类:', dict(cats))
        print('面板类样例:', [n for _, n in rows if classify(n) == 'panel'][:8])
        print('结构类:', [n for _, n in rows if classify(n) == 'structure'])
        print('数值类样例:', [n for _, n in rows if classify(n) == 'numeric'][:10])

        if a.terminals:
            q = a.terminals.casefold()
            hits = [n for _, n in rows if q in n.casefold()][:a.limit]
            tmp = os.path.join(os.path.dirname(os.path.abspath(a.out)), 'index_probe.vi')
            if os.path.exists(tmp):
                os.remove(tmp)
            s.new_vi(tmp)
            d = s.diagram(tmp)
            p = s.prop_get('VI', 'Panel', s.vi(tmp))
            for i, name in enumerate(hits):
                owner = p if classify(name) == 'panel' else d
                try:
                    ref = s.new_object(owner, name, (40 + (i % 8) * 110, 40 + (i // 8) * 110))
                    terms = list(s._terminals(ref))
                    print('  %-42s OK   %s' % (name, terms[:6]))
                except Exception as exc:  # noqa
                    print('  %-42s FAIL %s' % (name, str(exc).splitlines()[0][:70]))
            s.save(tmp)
    finally:
        try:
            s.app.Quit()
        except Exception:
            pass


if __name__ == '__main__':
    main()
