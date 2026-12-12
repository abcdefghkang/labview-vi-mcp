# -*- coding: utf-8 -*-
"""对一组常用原生对象实测端子名（连线索引）。"""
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

OUT = r'C:\Users\heiyashi\AppData\Local\Temp\lvread\objidx\native_terminals_common.csv'
TMP = r'C:\Users\heiyashi\AppData\Local\Temp\lvread\objidx\term_probe.vi'
DIAGRAM = [
    'Add', 'Subtract', 'Multiply', 'Divide', 'Quotient & Remainder', 'Absolute Value',
    'Increment', 'Decrement', 'Square Root', 'Select', 'Greater?', 'Equal?',
    'Split 1D Array', 'Build Array', 'Array Subset', 'Delete From Array', 'Index Array',
    'Array Size', 'Initialize Array', 'Bundle By Name', 'Unbundle By Name', 'Bundle', 'Unbundle',
    'For Loop', 'While Loop #1', 'Case Structure', 'Formula Node', 'Event Structure',
    'String Length', 'Concatenate Strings', 'Number To Decimal String', 'To More Specific Class',
    'Property Node', 'Invoke Node', 'Local Variable', 'Not', 'And',
]
PANEL = ['Numeric Control (modern)', 'Numeric Indicator (modern)', 'Boolean Control (modern)',
         'Boolean Indicator (modern)', 'String Control (modern)', 'String Indicator (modern)']

s = lvscript.Session()
rows = []
try:
    for p in (TMP,):
        if os.path.exists(p):
            os.remove(p)
    s.new_vi(TMP)
    d = s.diagram(TMP)
    p = s.prop_get('VI', 'Panel', s.vi(TMP))
    for i, name in enumerate(DIAGRAM + PANEL):
        owner = p if name in PANEL else d
        try:
            ref = s.new_object(owner, name, (40 + (i % 6) * 150, 40 + (i // 6) * 90))
            terms = list(s._terminals(ref))
            print('%-34s OK  %s' % (name, terms[:8]))
            rows.append({'name': name, 'owner': 'panel' if owner is p else 'diagram',
                         'terminals': '|'.join(terms)})
        except Exception as exc:  # noqa
            print('%-34s FAIL %s' % (name, str(exc).splitlines()[0][:70]))
            rows.append({'name': name, 'owner': 'panel' if owner is p else 'diagram',
                         'terminals': 'ERR: ' + str(exc).splitlines()[0][:80]})
    s.save(TMP)
finally:
    try:
        s.app.Quit()
    except Exception:
        pass

with io.open(OUT, 'w', encoding='utf-8-sig', newline='') as fh:
    w = csv.DictWriter(fh, fieldnames=['name', 'owner', 'terminals'])
    w.writeheader()
    w.writerows(rows)
print('written', OUT, len(rows), 'rows')
