# -*- coding: utf-8 -*-
"""全工程「谁都不引用」扫描：比调用图更硬的一次判定。

原理：LabVIEW 存链接、动态按名加载、XControl 装配，都会把目标 VI 的名字以字符串形式
写进某个文件里（子 VI 链接路径 / 字符串常量 / .lvproj 条目 / .lvlib 成员表）。所以
「某个 .vi 的主名在其余所有文件里一次都不出现」= 没有任何东西能指向它。

排除项（永远保留）：事件驱动 VI、打开即运行 VI、容器成员（XControl/类/库）、
工程入口（MainVI / 系统初始化 / Start up VI），以及名字出现在常量里的动态加载目标。

用法：python find_unreferenced.py --proj <工程根> --out data/unreferenced.csv
"""
import argparse, collections, csv, os, re, sys

SCAN_EXT = ('.vi', '.ctl', '.lvproj', '.lvlib', '.xctl', '.lvclass', '.aliases', '.ini',
            '.llb', '.lvz', '.rtm', '.mnu', '.vit', '.ctt')
ENCODINGS = ('gbk', 'utf-8', 'latin-1', 'utf-16-le')
ENTRY_NAMES = {'mainvi.vi', '系统初始化.vi', 'start up vi.vi'}


def read_csv(p):
    with open(p, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--proj', default=r'c:\Users\heiyashi\Desktop\161\产品测控软件\产品测控软件 - 副本')
    ap.add_argument('--data', default=r'c:\Users\heiyashi\Desktop\161\产品测控软件\原工程还原_数据')
    ap.add_argument('--repo', default=os.path.join(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))), 'data'))
    a = ap.parse_args()

    targets = []                                    # (rel, stem_lower, abs)
    for root, _, files in os.walk(a.proj):
        for fn in files:
            if fn.lower().endswith('.vi'):
                rel = os.path.relpath(os.path.join(root, fn), a.proj)
                targets.append((rel, os.path.splitext(fn)[0].lower(), os.path.join(root, fn)))

    # 保护名单
    events = {r['VI'].lower() for r in read_csv(os.path.join(a.data, '04_事件清单.csv'))}
    runnable = {v['相对路径'].lower() for v in read_csv(os.path.join(a.data, '01_VI清单.csv'))
                if v['打开即运行'].strip() == '1'}
    protected = set()
    for rel, stem, _ in targets:
        low = rel.lower()
        if low in events or low in runnable:
            protected.add(stem)
        if os.path.basename(low) in ENTRY_NAMES:
            protected.add(stem)
        # XControl 成员：只看**所在目录**，且只在主名与同目录 .xctl 主名有前缀关系时豁免。
        # （Round 48 修正：旧写法沿祖先目录找 .xctl，会把「上位机程序\测试操作\支持文件\**」
        #   这种父目录里恰好放着一个 .xctl 的整棵子树全部豁免，藏掉了 69 个真正零引用的 VI。
        #   而且 .xctl 自己会写出成员名，成员本来就会被字节扫描命中，不需要额外豁免。）
        d = os.path.dirname(os.path.join(a.proj, rel))
        try:
            xstems = [os.path.splitext(e)[0].lower() for e in os.listdir(d)
                      if e.lower().endswith('.xctl')]
        except OSError:
            xstems = []
        if any(stem.startswith(x) or x.startswith(stem) for x in xstems):
            protected.add(stem)
        if any(seg.lower().endswith(('.lvclass', '.lvlib')) for seg in rel.split('\\')[:-1]):
            protected.add(stem)

    stems = {stem for _, stem, _ in targets}
    print(f'工程内 .vi {len(targets)}，待查主名 {len(stems)}，保护 {len(protected)}')

    # 一次扫描：每个文件里出现了哪些「主名.vi」
    # 注意：GBK 双字节的低位可能是 0x5C，拼进正则会被当转义，所以用纯 bytes.find
    hstr = collections.defaultdict(list)
    pats = []
    for s in stems:
        for enc in ENCODINGS:
            try:
                pats.append((enc, s, (s + '.vi').encode(enc)))
            except Exception:
                continue
    print(f'编码模式 {len(pats)} 条')
    pending = pats
    for root, _, files in os.walk(a.proj):
        for fn in files:
            if not fn.lower().endswith(SCAN_EXT):
                continue
            fp = os.path.join(root, fn)
            rel = os.path.relpath(fp, a.proj)
            try:
                low = open(fp, 'rb').read().lower()
            except OSError:
                continue
            selfstem = (os.path.splitext(fn)[0].lower()
                        if fn.lower().endswith('.vi') else None)
            keep = []
            for enc, s, pat in pending:
                if selfstem and s == selfstem:
                    keep.append((enc, s, pat))
                    continue
                if pat in low:
                    hstr[s].append(rel)          # 记一次就够，后面不再查这条
                else:
                    keep.append((enc, s, pat))
            pending = keep
    hits = hstr
    print(f'命中主名 {len(hits)}')

    rows = []
    for rel, stem, _ in targets:
        if stem in protected or stem in hits:
            continue
        rows.append({'相对路径': rel, '主名': stem, '大小KB': round(os.path.getsize(
            os.path.join(a.proj, rel)) / 1024, 1), '判定': '无任何引用'})

    rows.sort(key=lambda r: -r['大小KB'])
    os.makedirs(a.repo, exist_ok=True)
    dst = os.path.join(a.repo, 'unreferenced.csv')
    with open(dst, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=['相对路径', '主名', '大小KB', '判定'])
        w.writeheader()
        w.writerows(rows)
    print(f'\n无引用 VI {len(rows)} 个，合计 {sum(r["大小KB"] for r in rows) / 1024:.1f} MB')
    for r in rows[:25]:
        print(f'   {r["大小KB"]:>7.1f}KB  {r["相对路径"]}')
    print('写出', dst)


def _ok(s, enc):
    try:
        s.encode(enc)
        return True
    except Exception:
        return False


if __name__ == '__main__':
    main()
