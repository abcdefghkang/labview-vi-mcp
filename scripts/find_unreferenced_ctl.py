# -*- coding: utf-8 -*-
"""零引用 `.ctl`（typedef）扫描：补上 find_unreferenced.py 只覆盖 `.vi` 的缺口。

判据与 `.vi` 那套完全一致：某个 `.ctl` 的主名在**其余所有**工程文件
（`.vi/.ctl/.lvproj/.lvlib/.xctl/.lvclass/.llb/...`）的原始字节里一次都不出现
（四种编码：gbk/utf-8/latin-1/utf-16-le，比较前把文件内容整体小写），
并且 `主名.ctl` 与 `主名.vi` 两种后缀都试过 ⇒ 没有任何东西能指向它。

为什么两种后缀都要试：typedef 会被 VI 链接（`X.ctl`），同名 VI 也可能在语境里带上这个名字。

用法：
  python scripts/find_unreferenced_ctl.py --proj <工程根> --out data/unreferenced_ctl.csv
"""
import argparse, collections, csv, os

SCAN_EXT = ('.vi', '.ctl', '.lvproj', '.lvlib', '.xctl', '.lvclass', '.aliases', '.ini',
            '.llb', '.lvz', '.rtm', '.mnu', '.vit', '.ctt')
ENCODINGS = ('gbk', 'utf-8', 'latin-1', 'utf-16-le')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--proj', default=r'c:\Users\heiyashi\Desktop\161\产品测控软件\产品测控软件 - 副本')
    ap.add_argument('--out', default='data/unreferenced_ctl.csv')
    a = ap.parse_args()

    targets = []
    for root, _, fns in os.walk(a.proj):
        for fn in fns:
            if fn.lower().endswith('.ctl'):
                targets.append(os.path.join(root, fn))

    pats = {}
    for p in targets:
        stem = os.path.splitext(os.path.basename(p))[0].lower()
        ps = []
        for ext in ('.ctl', '.vi'):
            for enc in ENCODINGS:
                try:
                    ps.append((stem + ext).encode(enc))
                except Exception:
                    pass
        pats[p] = ps

    hits = collections.defaultdict(set)
    for root, _, fns in os.walk(a.proj):
        for fn in fns:
            if not fn.lower().endswith(SCAN_EXT):
                continue
            fp = os.path.join(root, fn)
            try:
                low = open(fp, 'rb').read().lower()
            except OSError:
                continue
            for p, ps in pats.items():
                if os.path.abspath(fp) == os.path.abspath(p):
                    continue
                if any(q in low for q in ps):
                    hits[p].add(os.path.relpath(fp, a.proj))

    rows = [{'相对路径': os.path.relpath(p, a.proj),
             '大小KB': round(os.path.getsize(p) / 1024, 1)} for p in targets if not hits[p]]
    rows.sort(key=lambda r: -r['大小KB'])
    os.makedirs(os.path.dirname(a.out) or '.', exist_ok=True)
    with open(a.out, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=['相对路径', '大小KB'])
        w.writeheader()
        w.writerows(rows)
    print(f'.ctl 总数 {len(targets)}，零引用 {len(rows)} 个 / '
          f'{sum(r["大小KB"] for r in rows) / 1024:.2f} MB')
    for r in rows:
        print('   %6.1fKB  %s' % (r['大小KB'], r['相对路径']))
    print('写出', a.out)


if __name__ == '__main__':
    main()
