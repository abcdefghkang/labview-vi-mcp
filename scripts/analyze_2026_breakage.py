# -*- coding: utf-8 -*-
"""2026 断开根因分析（纯静态，不启动 LabVIEW）。

思路：断开 VI 里绝大多数是「级联」——它引用的子 VI/ctl 自己就断开了。
用 VI 二进制里记录的静态依赖名做反查，剥离级联后剩下的才是根因。
再对根因按 32 位 DLL / DAQmx / XControl / 坏链 分类。
"""
import io, json, os, re, sys, collections

sys.stdout.reconfigure(encoding='utf-8')
PROJ = r'c:\Users\heiyashi\Desktop\161\产品测控软件\产品测控软件 - 2026'
SCAN = r'C:\Users\heiyashi\AppData\Local\Temp\lvread\mig2026_scan_full.json'
OUT = r'C:\Users\heiyashi\AppData\Local\Temp\lvread\mig2026_roots.json'

DEP = re.compile(rb'[^\x00-\x1f\x7f]{2,120}?\.(?:vi|ctl|llb)', re.I)
STR = re.compile(rb'[\x20-\x7E]{5,120}')


def deps_of(path):
    try:
        b = open(path, 'rb').read()
    except OSError:
        return set(), set()
    d = set()
    for m in DEP.finditer(b):
        s = m.group(0).decode('latin-1')
        s = s.replace('\\', '/').split('/')[-1]
        d.add(s.lower())
    dlls = set()
    for m in STR.finditer(b):
        s = m.group(0).decode('latin-1')
        if s.lower().endswith('.dll'):
            dlls.add(s.lower())
    return d, dlls


def main():
    data = json.load(io.open(SCAN, encoding='utf-8'))
    broken = set(x.replace('/', '\\') for x in data['broken'])
    unopen = set(r['rel'] for r in data['unopen'])
    badset = broken | unopen
    allfiles = {}
    for root, _, files in os.walk(PROJ):
        for fn in files:
            if fn.lower().endswith(('.vi', '.ctl')):
                allfiles[fn.lower()] = os.path.join(root, fn)
    print(f'断开 {len(broken)} 打不开 {len(unopen)} 合计 {len(badset)} / 全库 {len(allfiles)}')

    depmap, dllmap = {}, {}
    for name, p in allfiles.items():
        depmap[name], dllmap[name] = deps_of(p)

    # 一个文件是否「因依赖而断开」：它引用的某个 .vi/.ctl 自身也在断开集里
    badbase = set(os.path.basename(r).lower() for r in badset)
    roots, casc = [], []
    for rel in sorted(badset):
        base = os.path.basename(rel).lower()
        sub = depmap.get(base, set()) - {base}
        hit = sorted(sub & badbase)
        if hit:
            casc.append((rel, hit))
        else:
            roots.append((rel, sorted(dllmap.get(base, set()))))

    print(f'\n级联断开 {len(casc)} / 根因 {len(roots)}')
    print('\n=== 根因清单 ===')
    for rel, dlls in roots:
        tags = []
        if dlls:
            tags.append('DLL:' + ','.join(dlls))
        if rel.startswith('下位机程序'):
            tags.append('RT/DAQmx')
        if '复合数值显示' in rel or 'XControl' in rel:
            tags.append('XControl')
        print(f'  [{";".join(tags) or "-"}] {rel}')

    print('\n=== 级联样例（前 15） ===')
    for rel, hit in casc[:15]:
        print(f'  {rel}  <- {",".join(hit[:3])}')

    json.dump({'roots': roots, 'cascade': casc}, io.open(OUT, 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print('\n写出', OUT)


if __name__ == '__main__':
    main()
