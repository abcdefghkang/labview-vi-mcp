#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
通用中文帧内版 429 解析器生成器（支持 J4900 / 2034）。

中文写入原理：中文 -> GBK字节 -> latin-1字符串 -> AIXML value
             -> 生成器按 cp1252 编码回 GBK -> VI 正确显示中文。

变体 = 簇{ Names: 中文名称数组, Values: 值数组 }，名称数组常量放每个 Case 帧内。
用法: python gen_cnframe.py J4900 | python gen_cnframe.py 2034
"""
import csv, os, re, sys, json
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))

# 段名 -> 中文（两份协议通用）
FIELD_CN = {
    '标号': '标号', 'LABEL': '标号', 'Label': '标号',
    'SDI': '目的标识', 'SSM': '状态字', 'Parity': '奇校验', '奇偶校验位': '奇校验',
    '奇校验位': '奇校验', 'Sign': '符号位', '符号位': '符号位',
    'Pad': '填充', 'Spare': '填充', '填充': '填充',
}


def gbk_latin(s):
    return s.encode('gbk').decode('latin-1')


def normalize_cn(name):
    if name in FIELD_CN: return FIELD_CN[name]
    if name.startswith('填充预留'): return '填充' + name[len('填充预留'):]
    if name.startswith('Pad'): return '填充' + name[3:]
    return name


def oct_digits(lbl_dec):
    return int(oct(lbl_dec)[2:])


def load_segments_generic(proto):
    """返回 {label十进制: [段]}，段={cn,lo,hi,lsb,bnr}"""
    src = os.path.join(HERE, f'新协议_429信号位定义_{proto}.csv')
    rows = [r for r in list(csv.reader(open(src, encoding='utf-8-sig')))[1:]
            if r and r[0].strip().isdigit()]
    from collections import defaultdict
    by = defaultdict(list)
    for r in rows:
        if len(r) < 5: continue
        by[r[0]].append(r)
    out = {}
    for octlabel, rs in by.items():
        segs = []
        for r in rs:
            bits, desc, dtype, val = r[2].strip(), r[3].strip(), r[4].strip(), (r[5] if len(r) > 5 else '')
            if dtype == 'LABEL' or not bits: continue
            bits_parts = sorted(int(x) for x in bits.split('-')) if '-' in bits else [int(bits)]
            lo, hi = bits_parts[0], bits_parts[-1]
            m = re.search(r'LSB\s*=\s*([\d.]+)', val)
            lsb = float(m.group(1)) if m else 1.0
            cn = normalize_cn(desc)
            if cn == '填充' and segs and segs[-1]['cn'] == '填充' and lo == segs[-1]['hi'] + 1:
                segs[-1]['hi'] = hi
                continue
            segs.append({'cn': cn, 'lo': lo, 'hi': hi, 'lsb': lsb, 'bnr': dtype == 'BNR'})
        out[int(octlabel, 8)] = segs
    return out


def load_j4900_cn():
    # 中文名表随仓库一起交付（j4900_cn_names.csv），不依赖任何临时文件
    path = os.path.join(HERE, 'j4900_cn_names.csv')
    out = {}
    with open(path, encoding='utf-8-sig') as f:
        for row in list(csv.reader(f))[1:]:
            if len(row) < 2: continue
            out[int(row[0])] = [normalize_cn(x.strip()) for x in row[1].strip('[]').split(',')]
    return out


def gen(proto):
    segs_by_label = load_segments_generic(proto)
    j4900_cn = load_j4900_cn() if proto == 'J4900' else None
    labels = sorted(segs_by_label)
    vi_name = f'Parse429_CNFrame_{proto}.vi'
    out_xml = os.path.join(HERE, f'Parse429_CNFrame_{proto}.xml')

    L = [
        f'<VI _name="{vi_name}" description="{proto} 429 parser: label case -> variant(Chinese names + values). Names array inside each frame." utf8="true">',
        '  <Control _name="Word" conIdx="0" connection="recommended" type="int32" value="1713750496" uid="10" uid_parent="root" outputs="value:10.value"/>',
        '  <Constant _name="LabelMask" type="int32" value="255" uid="43" uid_parent="root" outputs="value:43.v"/>',
        '  <Node _name="And" inputs="x:10.value,y:43.v" outputs="x .and. y?:100.label" uid="100" uid_parent="root"/>',
        '  <Structure _name="Case Structure" selectin="100.label" uid="500" uid_parent="root">',
        '    <Tunnel _id="In1" inputs="value:10.value" uid="510" uid_parent="500"/>',
    ]

    for i, lbl in enumerate(labels):
        base = 1000 + i * 3000
        segs = segs_by_label[lbl]
        if proto == 'J4900':
            cn_names = j4900_cn[lbl]
        else:
            cn_names = [s['cn'] for s in segs]
        names_cn = ['标号'] + cn_names
        names_literal = '[' + ','.join(gbk_latin(n) for n in names_cn) + ']'

        body, valnets = [], []
        uid = base + 10
        lblval_uid = base + 8
        body.append(f'      <Constant _name="LblVal" type="double" value="{oct_digits(lbl)}" uid="{lblval_uid}" uid_parent="{base}" outputs="value:{lblval_uid}.v"/>')
        valnets.append(f'{lblval_uid}.v')

        for s in segs:
            lo, hi = s['lo'], s['hi']
            width = hi - lo + 1
            if lo == 32:
                mask = -2147483648
                body.append(f'      <Constant _name="M" type="int32" value="{mask}" uid="{uid}" uid_parent="{base}" outputs="value:{uid}.v"/>')
                body.append(f'      <Constant _name="Zero" type="int32" value="0" uid="{uid+1}" uid_parent="{base}" outputs="value:{uid+1}.v"/>')
                body.append(f'      <Constant _name="One" type="int32" value="1" uid="{uid+2}" uid_parent="{base}" outputs="value:{uid+2}.v"/>')
                body.append(f'      <Node _name="And" inputs="x:{base}.w,y:{uid}.v" outputs="x .and. y?:{uid+3}.a" uid="{uid+3}" uid_parent="{base}"/>')
                body.append(f'      <Node _name="Not Equal?" inputs="x:{uid+3}.a,y:{uid+1}.v" outputs="x != y?:{uid+4}.b" uid="{uid+4}" uid_parent="{base}"/>')
                body.append(f'      <Node _name="Select" inputs="t:{uid+2}.v,s:{uid+4}.b,f:{uid+1}.v" outputs="s? t\\3Af:{uid+5}.seg" uid="{uid+5}" uid_parent="{base}"/>')
                valnets.append(f'{uid+5}.seg')
            else:
                mask = ((1 << width) - 1) << (lo - 1)
                if mask > 2147483647: mask -= (1 << 32)
                div = 1 << (lo - 1)
                body.append(f'      <Constant _name="M" type="int32" value="{mask}" uid="{uid}" uid_parent="{base}" outputs="value:{uid}.v"/>')
                body.append(f'      <Constant _name="D" type="int32" value="{div}" uid="{uid+1}" uid_parent="{base}" outputs="value:{uid+1}.v"/>')
                body.append(f'      <Node _name="And" inputs="x:{base}.w,y:{uid}.v" outputs="x .and. y?:{uid+2}.a" uid="{uid+2}" uid_parent="{base}"/>')
                if lo > 1:
                    body.append(f'      <Node _name="Quotient &amp; Remainder" inputs="x:{uid+2}.a,y:{uid+1}.v" outputs="floor(x/y):{uid+3}.seg" uid="{uid+3}" uid_parent="{base}"/>')
                    segnet = f'{uid+3}.seg'
                else:
                    segnet = f'{uid+2}.a'
                if s['bnr'] and s['lsb'] != 1.0:
                    body.append(f'      <Constant _name="LSB" type="double" value="{s["lsb"]:.12f}" uid="{uid+4}" uid_parent="{base}" outputs="value:{uid+4}.v"/>')
                    body.append(f'      <Node _name="Multiply" inputs="x:{segnet},y:{uid+4}.v" outputs="x*y:{uid+5}.eng" uid="{uid+5}" uid_parent="{base}"/>')
                    segnet = f'{uid+5}.eng'
                valnets.append(segnet)
            uid += 8

        seed_s = base + 2200
        body.append(f'      <Constant _name="Names_{lbl}" type="array{{string}}" value="{names_literal}" uid="{seed_s}" uid_parent="{base}" outputs="value:{seed_s}.a"/>')
        seed_d = base + 2300
        body.append(f'      <Constant _name="SeedD" type="array{{double.Value}}" value="[]" uid="{seed_d}" uid_parent="{base}" outputs="value:{seed_d}.a"/>')
        vin = f'array:{seed_d}.a' + ''.join(f',element:{v}' for v in valnets)
        body.append(f'      <Node _name="Build Array" concat="true" inputs="{vin}" outputs="appended array:{seed_d+1}.a" uid="{seed_d+1}" uid_parent="{base}"/>')
        seed_c = base + 2400
        body.append(f'      <Constant _name="SeedC" type="cluster{{array{{string}}.Names,array{{double}}.Values}}" value="[[],[]]" uid="{seed_c}" uid_parent="{base}" outputs="value:{seed_c}.c"/>')
        body.append(f'      <Node _name="Bundle By Name" fields="Names,Values" inputs="Names:{seed_s}.a,Values:{seed_d+1}.a,input cluster:{seed_c}.c" outputs="output cluster:{seed_c+1}.c" uid="{seed_c+1}" uid_parent="{base}"/>')
        body.append(f'      <Node _name="To Variant" inputs="anything:{seed_c+1}.c" outputs="Variant:{seed_c+2}.v" uid="{seed_c+2}" uid_parent="{base}"/>')

        L.append(f'    <CaseFrame selector="{lbl}" selectout="" uid="{base}" uid_parent="500">')
        L.append(f'      <Tunnel _id="In1" outputs="value:{base}.w" uid="{base+1}" uid_parent="{base}"/>')
        L.extend(body)
        L.append(f'      <Tunnel _id="Out1" inputs="value:{seed_c+2}.v" uid="{seed_c+3}" uid_parent="{base}"/>')
        L.append('    </CaseFrame>')

    d = 300000
    L.append(f'    <CaseFrame selector="Default" selectout="" uid="{d}" uid_parent="500">')
    L.append(f'      <Tunnel _id="In1" outputs="value:{d}.w" uid="{d+1}" uid_parent="{d}"/>')
    L.append(f'      <Constant _name="SeedS" type="array{{string}}" value="[]" uid="{d+10}" uid_parent="{d}" outputs="value:{d+10}.a"/>')
    L.append(f'      <Constant _name="SeedD" type="array{{double.Value}}" value="[]" uid="{d+11}" uid_parent="{d}" outputs="value:{d+11}.a"/>')
    L.append(f'      <Constant _name="SeedC" type="cluster{{array{{string}}.Names,array{{double}}.Values}}" value="[[],[]]" uid="{d+12}" uid_parent="{d}" outputs="value:{d+12}.c"/>')
    L.append(f'      <Node _name="Bundle By Name" fields="Names,Values" inputs="Names:{d+10}.a,Values:{d+11}.a,input cluster:{d+12}.c" outputs="output cluster:{d+13}.c" uid="{d+13}" uid_parent="{d}"/>')
    L.append(f'      <Node _name="To Variant" inputs="anything:{d+13}.c" outputs="Variant:{d+14}.v" uid="{d+14}" uid_parent="{d}"/>')
    L.append(f'      <Tunnel _id="Out1" inputs="value:{d+14}.v" uid="{d+15}" uid_parent="{d}"/>')
    L.append('    </CaseFrame>')

    L.append('    <Tunnel _id="Out1" outputs="value:500.out" uid="520" uid_parent="500"/>')
    L.append('  </Structure>')
    L.append('  <Indicator _name="Decoded" conIdx="1" connection="recommended" inputs="value:500.out" type="variant" value="" uid="50" uid_parent="root"/>')
    L.append('  <Indicator _name="Label" conIdx="2" connection="recommended" inputs="value:100.label" type="int32" value="0" uid="51" uid_parent="root"/>')
    L.append('</VI>')

    text = '\n'.join(L)
    open(out_xml, 'w', encoding='utf-8').write(text)
    ids = re.findall(r'uid="(\d+)"', text)
    dups = [(k, v) for k, v in Counter(ids).items() if v > 1]
    print(proto, out_xml, 'labels', len(labels), 'lines', len(L), 'dups', dups[:5])
    for lbl in (labels[:2] + ([labels[len(labels)//2]] if labels else [])):
        cn = j4900_cn[lbl] if proto == 'J4900' else [s['cn'] for s in segs_by_label[lbl]]
        print(' ', lbl, 'oct', oct_digits(lbl), ['标号'] + cn)


if __name__ == '__main__':
    for p in (sys.argv[1:] or ['J4900', '2034']):
        gen(p)