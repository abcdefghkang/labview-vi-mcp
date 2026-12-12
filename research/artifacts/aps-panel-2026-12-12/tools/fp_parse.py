# -*- coding: utf-8 -*-
"""解析 LabVIEW FPHb 前面板（ElementTree 版）：导出顶层控件 bounds + 标签。
坐标变换：X=top, Y=left, W=bottom-top, H=right-left（原面板为竖排坐标）。"""
import re, json, sys
import xml.etree.ElementTree as ET

def decode_label(t):
    if not t:
        return ''
    if any('\u4e00' <= ch <= '\u9fff' for ch in t):
        return t
    try:
        return t.encode('mac_roman').decode('gbk')
    except Exception:
        pass
    out = bytearray()
    for ch in t:
        try:
            out += ch.encode('mac_roman')
        except Exception:
            out += b'?'
    return out.decode('gbk', 'replace')

def first_bounds(e):
    b = e.find('bounds')
    if b is None or not b.text:
        return None
    nums = [int(x) for x in re.findall(r'-?\d+', b.text)]
    return nums if len(nums) == 4 else None

def label_text(e):
    for te in e.iter('text'):
        if te.text:
            t = te.text.strip()
            if t.startswith('"') and t.endswith('"'):
                t = t[1:-1]
            if t:
                return decode_label(t)
    return ''

def parse(path):
    root = ET.parse(path).getroot()
    ctrls = []
    for e in root.iter():
        if e.get('class') != 'fPDCO':
            continue
        ddo = None
        for ch in e:
            if ch.tag == 'ddo':
                ddo = ch
                break
        if ddo is None:
            continue
        bd = first_bounds(ddo)
        if not bd:
            continue
        l, t, r, bo = bd
        ctrls.append(dict(cls=ddo.get('class'), uid=ddo.get('uid'),
                          l=l, t=t, r=r, b=bo,
                          text=label_text(ddo)))
    return ctrls

if __name__ == '__main__':
    path = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else 'manifest.json'
    cs = parse(path)
    for c in cs:
        c['x'] = c['t']; c['y'] = c['l']; c['w'] = c['b'] - c['t']; c['h'] = c['r'] - c['l']
    json.dump(cs, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('controls', len(cs), '->', out)
    for c in sorted(cs, key=lambda z: (z['y'], z['x']))[:100]:
        print('%4d %4d %4d %4d %-10s %s' % (c['x'], c['y'], c['w'], c['h'], c['cls'], c['text'][:32]))
