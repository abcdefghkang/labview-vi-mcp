# -*- coding: utf-8 -*-
"""重构范围分析（只读）：静态调用图 + 动态按名加载证据 → 精简候选清单。

判定链：
  1) 调用边：02_调用关系.csv 的路径边（可靠）+ 同名边（补 llb 成员/拷贝歧义）
  2) 动态证据：全部 AIXML 里的字符串/路径常量（按名 Open VI Reference、子面板装配）
  3) 入口：事件驱动 VI / 打开即运行 / 被动态加载的 VI / 下位机 MainVI / 系统初始化
  4) 死代码候选 = 0 入度 且 不是入口 且 名字未在任何常量里出现（含片段匹配）

输出 data/refactor_candidates.csv（含证据列，供人工复核与回滚定位）。
"""
import argparse, collections, csv, hashlib, json, os, re

csv.field_size_limit(10 ** 9)
CONST_RE = re.compile(r'<Constant\b([^>]*)/?>')
ATTR_RE = re.compile(r'(\w+)="([^"]*)"')
CALL_RE = re.compile(r'<Call\b[^>]*\btarget="([^"]*)"')
VARIANT_RE = re.compile(r'\((Acq|APSC|Dev|The|THE)\)', re.I)
TRASH_HINT = ('备份', '副本', 'backup', '_bak', '旧版', '临时', '_old')


def fix(s):
    try:
        return s.encode('latin-1').decode('gbk')
    except Exception:
        return s


def read_csv(p):
    with open(p, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def short(k):
    return k.split('__')[-1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--xml', default=r'C:\Users\heiyashi\AppData\Local\Temp\lvread\aixml_all')
    ap.add_argument('--llb-xml', default=r'C:\Users\heiyashi\AppData\Local\Temp\lvread\llb_aixml')
    ap.add_argument('--data', default=r'c:\Users\heiyashi\Desktop\161\产品测控软件\原工程还原_数据')
    ap.add_argument('--proj', default=r'c:\Users\heiyashi\Desktop\161\产品测控软件\产品测控软件 - 副本')
    ap.add_argument('--repo', default=os.path.join(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))), 'data'))
    a = ap.parse_args()

    vis = read_csv(os.path.join(a.data, '01_VI清单.csv'))
    paths = {v['相对路径'].lower(): v for v in vis}
    byname = collections.defaultdict(set)
    for v in vis:
        byname[v['名称'].lower()].add(v['相对路径'].lower())
    size = {r['相对路径'].replace('/', '\\').lower(): int(r['大小'] or 0)
            for r in read_csv(os.path.join(a.data, '00_文件清单.csv'))}
    events = {r['VI'].lower() for r in read_csv(os.path.join(a.data, '04_事件清单.csv'))}
    runnable = {v['相对路径'].lower() for v in vis if v['打开即运行'].strip() == '1'}

    # ---- 1. 静态边 ----
    edges = collections.defaultdict(set)
    unresolved = collections.Counter()
    for e in read_csv(os.path.join(a.data, '02_调用关系.csv')):
        s = e['调用方VI'].lower()
        if s not in paths:
            continue
        p = e['被调路径'].strip().lower()
        if p and p in paths:
            edges[s].add(p)
            continue
        name = e['被调VI名'].strip()
        if ':' in name:                     # AEC429D6.lvlib:Reset.vi -> Reset.vi
            name = name.rsplit(':', 1)[-1]
        tgt = byname.get(name.lower())
        if tgt:
            edges[s] |= tgt
        else:
            unresolved[e['被调VI名'].strip()] += 1

    # ---- 2. 动态按名加载 ----
    consts = collections.defaultdict(list)          # 源 VI -> [值]
    dyn_names = collections.Counter()               # 值（去重计数）
    xml = {}
    llb_callees = set()                             # llb 成员调到的工程 VI（外面看不见的边）
    for fn in sorted(os.listdir(a.xml)):
        if not fn.endswith('.xml') or fn.startswith('_'):
            continue
        src = fn[:-4].replace('__', '\\').lower()
        txt = open(os.path.join(a.xml, fn), encoding='utf-8', errors='replace').read()
        xml[src] = txt
        for m in CONST_RE.finditer(txt):
            v = fix(dict(ATTR_RE.findall(m.group(1))).get('value', ''))
            if len(v) >= 3:
                consts[src].append(v)
                dyn_names[v] += 1
        if '__' not in fn:                          # llb 成员（系统支持.llb 抽出来的）
            for t in CALL_RE.findall(txt):
                t = t.rsplit(':', 1)[-1].lower()
                llb_callees |= byname.get(t, set())

    llb_dir = getattr(a, 'llb_xml', None)
    if llb_dir and os.path.isdir(llb_dir):
        for fn in os.listdir(llb_dir):
            if not fn.endswith('.xml'):
                continue
            txt = open(os.path.join(llb_dir, fn), encoding='utf-8', errors='replace').read()
            for t in CALL_RE.findall(txt):
                t = t.rsplit(':', 1)[-1].lower()
                llb_callees |= byname.get(t, set())

    dyn_pool = [v.lower() for v in dyn_names]
    dyn_hits = collections.defaultdict(list)        # VI 路径 -> 命中常量

    def frag_hit(name):
        """名字片段是否出现在某个常量里（>=4 字符，去掉 .vi 与常见构造词）。"""
        base = name.lower()
        if base.endswith('.vi'):
            base = base[:-3]
        out = []
        for v in dyn_pool:
            if len(v) < 3:
                continue
            core = v[:-3] if v.endswith('.vi') else v
            if len(core) >= 6 and (core in base or (len(base) >= 6 and base in v)):
                out.append(v)
        return out

    for p, v in paths.items():
        if p in events or p in runnable:
            continue
        hits = frag_hit(v['名称'])
        if hits:
            dyn_hits[p] = sorted(set(hits))[:3]

    # ---- 3. 入口与可达性 ----
    entries = set(events) | set(runnable)
    for p in dyn_hits:
        entries.add(p)
    for p, v in paths.items():
        if v['名称'].lower() in ('mainvi.vi', '系统初始化.vi', 'start up vi.vi'):
            entries.add(p)
    seen, stack = set(entries) | llb_callees, list(entries) + list(llb_callees)
    while stack:
        n = stack.pop()
        for d in edges.get(n, ()):
            if d not in seen:
                seen.add(d)
                stack.append(d)
    dyn_closures = set()
    for p in dyn_hits:
        dyn_closures.add(p)
        for d in edges.get(p, ()):
            dyn_closures.add(d)

    # ---- 4. 分类 ----
    md5 = collections.defaultdict(list)
    for p in paths:
        fp = os.path.join(a.proj, p)
        if os.path.exists(fp):
            md5[hashlib.md5(open(fp, 'rb').read()).hexdigest()].append(p)

    rows = []

    # XControl / 类成员：调用者是容器运行时，静态图上必然 0 入度，禁止当死代码
    protected = set()

    def is_container_member(p):
        """XControl/类/库成员：所在目录链里出现 .xctl/.lvclass/.lvlib 容器即为成员，禁止当死代码。"""
        parts = p.split('\\')
        for i, seg in enumerate(parts[:-1]):
            if seg.lower().endswith(('.xctl', '.lvclass', '.lvlib')):
                return True
            d = os.path.join(a.proj, *parts[:i + 1])
            try:
                entries = os.listdir(d)
            except OSError:
                continue
            if any(e.lower().endswith('.xctl') for e in entries):
                return True
        return False

    for p in paths:
        if is_container_member(p):
            protected.add(p)

    def add(cat, p, reason, gain, conf):
        v = paths[p]
        rows.append({
            '类别': cat, '置信度': conf, '相对路径': v['相对路径'], '大小KB': round(size.get(p, 0) / 1024, 1),
            '入度': len([1 for s, ds in edges.items() if p in ds]), '出度': len(edges.get(p, ())),
            '可达': int(p in seen), '动态命中': '|'.join(dyn_hits.get(p, [])),
            '理由': reason, '可省KB': round(gain / 1024, 1)})

    indeg = collections.Counter()
    for s, ds in edges.items():
        for d in ds:
            indeg[d] += 1

    for p, v in sorted(paths.items()):
        if p in events:
            continue
        low = p.lower()
        if any(h in low for h in TRASH_HINT):
            add('A1_废弃备份', p, '路径含备份/副本/临时标记', size.get(p, 0), '高')
            continue
        if p in protected:
            continue
        if indeg[p] == 0 and p not in seen and p not in dyn_hits:
            cat = 'A2_死代码候选' if not edges.get(p) else 'A2_死枝候选(有下游)'
            add(cat, p, f'0 调用者 / 不可达 / 无常量引用', size.get(p, 0), '中')
            continue
        if indeg[p] == 1 and len(edges.get(p, ())) <= 1 and size.get(p, 0) <= 20480:
            add('B1_薄封装可内联', p, f'1 调用者 / {len(edges.get(p, ()))} 下游 / 小体积',
                size.get(p, 0), '中')
        if VARIANT_RE.search(v['名称']):
            add('B2_同功能多版本', p, 'Acq/APSC/Dev/The 四份', 0, '低')

    for h, lst in md5.items():
        for p in lst[1:]:
            add('A4_字节级重复', p, f'与 {lst[0]} 完全相同', size.get(p, 0), '高')

    os.makedirs(a.repo, exist_ok=True)
    dst = os.path.join(a.repo, 'refactor_candidates.csv')
    order = ['A1_废弃备份', 'A4_字节级重复', 'A2_死代码候选', 'A2_死枝候选(有下游)',
             'B1_薄封装可内联', 'B2_同功能多版本']
    rows.sort(key=lambda r: (order.index(r['类别']), -r['可省KB']))
    with open(dst, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    # ---- 汇总 ----
    print(f'VI {len(paths)}  边 {sum(len(v) for v in edges.values())}  '
          f'入口 {len(entries)}  可达 {len(seen)}  容器成员(保护) {len(protected)}')
    print(f'动态按名加载命中 {len(dyn_hits)} 个 VI；未解析被调名 {len(unresolved)} 种')
    tot = collections.Counter()
    kb = collections.Counter()
    for r in rows:
        tot[r['类别']] += 1
        kb[r['类别']] += r['可省KB']
    for cat in order:
        if tot[cat]:
            print(f'  {cat:<18} {tot[cat]:>4} 个  {kb[cat]:>8.0f} KB')
    print('动态加载清单:', ', '.join(sorted({os.path.basename(k) for k in dyn_hits})[:12]))
    print('写出', dst)


if __name__ == '__main__':
    main()
