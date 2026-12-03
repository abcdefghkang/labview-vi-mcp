#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
把 2034 详细协议 docx（逐 bit 定义）转成 J4900 式段定义 CSV。
输出：新协议_429信号位定义_2034.csv
列：标号(OCT),信号名称,数位,字段说明,数据类型,值/LSB-MSB,单位
"""
import zipfile, re, html, csv, os
from collections import OrderedDict

SRC = os.environ.get('DOCX_2034', '全电台试验台改造-通讯协议-发厂家.docx')
# 默认读同目录的 docx；也可用环境变量 DOCX_2034 指定原始协议文档路径
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '新协议_429信号位定义_2034.csv')


def extract_tables(path):
    z = zipfile.ZipFile(path)
    x = z.read('word/document.xml').decode('utf-8', errors='replace')
    tables = []
    for tm in re.finditer(r'<w:tbl(?:\s[^>]*)?>.*?</w:tbl>', x, re.S):
        rows = []
        for rm in re.finditer(r'<w:tr(?:\s[^>]*)?>.*?</w:tr>', tm.group(), re.S):
            c = []
            for cm in re.finditer(r'<w:tc(?:\s[^>]*)?>(.*?)</w:tc>', rm.group(), re.S):
                ts = re.findall(r'<w:t(?:\s[^>]*)?>(.*?)</w:t>', cm.group(1), re.S)
                c.append(html.unescape(''.join(ts)).strip())
            if c: rows.append(c)
        tables.append(rows)
    return tables


def parse_bits_desc(table):
    """返回 {bit: desc}，bit 1-32。左列1-16，右列17-32。"""
    d = {}
    for r in table[9:25]:
        if len(r) >= 3 and r[1] and r[1].isdigit():
            b = int(r[1])
            if 1 <= b <= 32: d[b] = r[2]
        if len(r) >= 5 and r[3] and r[3].isdigit():
            b = int(r[3])
            if 1 <= b <= 32: d[b] = r[4]
    return d


def field_name_from_desc(desc, sig_name):
    """从说明提取字段名；'数据位，15位为LSB，28位为MSB' -> 信号名"""
    s = re.sub(r'[,，]?\s*\d+位为LSB.*$', '', desc).strip()
    if s in ('', '数据位'):
        return sig_name
    s = s.replace(' ', '').replace('/', '_')
    return s[:16]


def build_segments(table):
    name = table[1][2] if len(table) > 1 and len(table[1]) > 2 else ''
    lbl_raw = table[2][2] if len(table) > 2 and len(table[2]) > 2 else ''
    m = re.search(r'0?c?(\d+)', lbl_raw)
    lbl = m.group(1) if m else lbl_raw
    reso = table[7][4] if len(table) > 7 and len(table[7]) > 4 else ''
    unit = table[4][4] if len(table) > 4 and len(table[4]) > 4 else ''
    mm = re.search(r'([\d.]+)', reso)
    lsb = float(mm.group(1)) if mm else 1.0
    bd = parse_bits_desc(table)

    segs = []
    # LABEL / SDI 固定段
    segs.append(('8-1', '标号', 'LABEL', '', unit))
    segs.append(('10-9', 'SDI', 'SDI', '', unit))

    # 数据域 bit11-28：识别带 LSB/MSB 的说明块
    spans = {}   # (lo,hi) -> (字段名, 说明)
    covered = set()
    for b in range(11, 29):
        desc = bd.get(b, '')
        if 'LSB' in desc and 'MSB' in desc:
            nums = re.findall(r'(\d+)位为(?:LSB|MSB)', desc)
            if len(nums) >= 2:
                lo, hi = sorted(int(n) for n in nums[:2])
                lo, hi = max(11, lo), min(28, hi)
                key = (lo, hi)
                if key not in spans:
                    spans[key] = (field_name_from_desc(desc, name), desc)
                covered.update(range(lo, hi + 1))

    # 按位序输出数据段：先放带 LSB/MSB 的段，剩余位按说明/空生成
    events = []
    for (lo, hi), (fname, desc) in spans.items():
        events.append((lo, hi, fname, 'BNR', f'LSB = {lsb}MSB = {hi}'))
    for b in range(11, 29):
        if b in covered:
            continue
        desc = bd.get(b, '').strip()
        if not desc or desc == '0':
            events.append((b, b, '填充', 'Pad', ''))
        elif desc == 'SDI':
            continue
        else:
            fname = desc.replace(' ', '').replace('/', '_')[:16]
            events.append((b, b, fname, 'BOOL', desc))
    events.sort(key=lambda e: e[0])

    # 连续 Pad 合并
    merged = []
    for lo, hi, fname, dtype, val in events:
        if dtype == 'Pad' and merged and merged[-1][3] == 'Pad' and lo == merged[-1][1] + 1:
            prev = merged[-1]
            merged[-1] = (prev[0], hi, prev[2], 'Pad', prev[4])
        else:
            merged.append((lo, hi, fname, dtype, val))

    for lo, hi, fname, dtype, val in merged:
        segs.append((f'{hi}-{lo}', fname, dtype, val, unit))

    # 符号位 / SSM / 奇校验
    segs.append(('29', '符号位', 'BOOL', '0为正1为负', unit))
    segs.append(('31-30', 'SSM', 'ENUM', '', unit))
    segs.append(('32', '奇校验位', '0/1', '', unit))
    return lbl, name, segs


def main():
    tables = extract_tables(SRC)
    seen = OrderedDict()
    for t in tables:
        if len(t) < 9: continue
        lbl, name, segs = build_segments(t)
        if not lbl: continue
        if lbl not in seen:
            seen[lbl] = (name, segs)
    with open(OUT, 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f)
        w.writerow(['标号(OCT)', '信号名称', '数位', '字段说明', '数据类型', '值/LSB-MSB', '单位'])
        for lbl, (name, segs) in seen.items():
            for bits, desc, dtype, val, unit in segs:
                w.writerow([lbl, name, bits, desc, dtype, val, unit])
    print('labels', len(seen), 'rows', sum(len(v[1]) for v in seen.values()), '->', OUT)
    for lbl in ['074', '075', '022', '125']:
        if lbl in seen:
            print(lbl, seen[lbl][0], [(s[1], s[0], s[2]) for s in seen[lbl][1]])


if __name__ == '__main__':
    main()