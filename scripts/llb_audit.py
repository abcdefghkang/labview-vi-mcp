# -*- coding: utf-8 -*-
"""llb 成员体检：外部引用数 + 内部依赖图 + 可达性，找出「只被自己家族引用」的死成员。

背景：`.llb` 是二进制容器，VI Scripting 没有「删除 llb 成员」的 API；
2018 上 `GetVIReference('x.llb/m.vi')` 与 `'x.llb\\m.vi'` 都报 0x7。
所以本脚本只做**判定**，删除动作交给人在 LLB Manager 里做（或后续更强的工具）。

判定口径（两层，缺一不可）：
  1) 外部引用：工程里**除该 llb 之外**的文件字节中出现 `成员名.vi` / `成员名.ctl`
     （四种编码：gbk/utf-8/latin-1/utf-16-le，比较前整体小写）。
  2) 内部依赖：把 llb 成员导出成独立 .vi 后，逐成员扫其它成员名 —— 这一步同时覆盖
     子 VI 调用边和 typedef（.ctl）依赖边，比只看 AIXML 的 `<Call target>` 完整。
     只有 AIXML 时，typedef 依赖看不见，因此 `--aixml` 模式会把无框图成员一律当在役。
  3) 从「有外部引用的成员」出发 BFS，走不到的成员 = 死成员。

用法：
  python scripts/llb_audit.py --llb 上位机程序\\系统支持.llb --extracted <导出目录>
  python scripts/llb_audit.py --llb 上位机程序\\系统支持.llb --aixml  <成员 AIXML 目录>
"""
import argparse, collections, csv, os, re

SCAN_EXT = ('.vi', '.ctl', '.lvproj', '.lvlib', '.xctl', '.lvclass', '.aliases', '.ini',
            '.llb', '.lvz', '.rtm', '.mnu', '.vit', '.ctt')
ENCODINGS = ('gbk', 'utf-8', 'latin-1', 'utf-16-le')


def patterns(name):
    out = []
    for ext in ('.vi', '.ctl'):
        for enc in ENCODINGS:
            try:
                out.append((name + ext).lower().encode(enc))
            except Exception:
                pass
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--proj', default=r'c:\Users\heiyashi\Desktop\161\产品测控软件\产品测控软件 - 副本')
    ap.add_argument('--llb', default=r'上位机程序\系统支持.llb')
    ap.add_argument('--extracted', default='', help='llb 成员导出成独立 .vi 的目录（首选）')
    ap.add_argument('--aixml', default='', help='成员 AIXML 目录（次选，typedef 依赖不可见）')
    ap.add_argument('--out', default='data/llb_members.csv')
    a = ap.parse_args()

    llb = a.llb if os.path.isabs(a.llb) else os.path.join(a.proj, a.llb)
    if a.extracted:
        members = {os.path.splitext(f)[0]: os.path.join(a.extracted, f)
                   for f in os.listdir(a.extracted) if f.lower().endswith('.vi')}
    elif a.aixml:
        members = {os.path.splitext(f)[0]: os.path.join(a.aixml, f)
                   for f in os.listdir(a.aixml) if f.lower().endswith('.xml')}
    else:
        raise SystemExit('需要 --extracted 或 --aixml')
    pats = {m: patterns(m) for m in members}
    print(f'成员 {len(members)} 个，llb={llb}')

    external = collections.defaultdict(set)
    for root, _, files in os.walk(a.proj):
        for fn in files:
            if not fn.lower().endswith(SCAN_EXT):
                continue
            fp = os.path.join(root, fn)
            if os.path.abspath(fp) == os.path.abspath(llb):
                continue
            try:
                low = open(fp, 'rb').read().lower()
            except OSError:
                continue
            for m, ps in pats.items():
                if any(p in low for p in ps):
                    external[m].add(os.path.relpath(fp, a.proj))

    edges = collections.defaultdict(set)
    typedefts = set()
    for m, path in members.items():
        if path.lower().endswith('.xml'):
            xml = open(path, encoding='utf-8', errors='replace').read()
            for t in re.findall(r'<Call[^>]*target="([^"]+)"', xml):
                stem = os.path.splitext(os.path.basename(t))[0]
                if stem in pats and stem != m:
                    edges[m].add(stem)
            if len(xml) < 2000:          # 纯 typedef 成员，AIXML 几乎为空 → 保守当在役
                typedefts.add(m)
        else:
            low = open(path, 'rb').read().lower()
            for other, ps in pats.items():
                if other != m and any(p in low for p in ps):
                    edges[m].add(other)

    roots = {m for m in members if external[m]}
    seen, queue = set(roots), list(roots)
    while queue:
        cur = queue.pop()
        for nxt in edges[cur]:
            if nxt not in seen:
                seen.add(nxt)
                queue.append(nxt)
    dead = [m for m in members if m not in seen and m not in typedefts]

    callers = collections.defaultdict(set)
    for k, vs in edges.items():
        for v in vs:
            callers[v].add(k)

    rows = [{'成员': m, '外部引用数': len(external[m]),
             '内部调用者': ';'.join(sorted(callers[m])),
             '内部依赖': ';'.join(sorted(edges[m])),
             '判定': '死成员' if m in dead else '在役'} for m in sorted(members)]
    os.makedirs(os.path.dirname(a.out) or '.', exist_ok=True)
    with open(a.out, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=['成员', '外部引用数', '内部调用者', '内部依赖', '判定'])
        w.writeheader()
        w.writerows(rows)
    print(f'外部根 {len(roots)}，可达 {len(seen)}，死成员 {len(dead)}'
          + (f'（另有 {len(typedefts)} 个 typedef 保守留用）' if typedefts else ''))
    for m in dead:
        print('   死成员:', m)
    print('写出', a.out)


if __name__ == '__main__':
    main()
