# -*- coding: utf-8 -*-
"""按 manifest 把归档的 VI 原样搬回工程（回滚）。

用法：
  python restore.py --proj <工程根> --manifest <归档目录>/manifest.csv [--batch batch2_死代码] [--all]
"""
import argparse, csv, os, shutil


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--proj', required=True)
    ap.add_argument('--manifest', required=True)
    ap.add_argument('--batch', default='')
    ap.add_argument('--all', action='store_true')
    ap.add_argument('--list', action='store_true')
    a = ap.parse_args()

    rows = list(csv.DictReader(open(a.manifest, encoding='utf-8-sig')))
    if a.batch:
        rows = [r for r in rows if r['批次'] == a.batch]
    if a.list:
        for r in rows:
            print(f"{r['批次']:<18} {r['原相对路径']}")
        print(f'共 {len(rows)} 条')
        return
    base = os.path.dirname(a.manifest)
    n = 0
    for r in rows:
        src = os.path.join(base, r['归档相对路径'])
        dst = os.path.join(a.proj, r['原相对路径'])
        if not os.path.exists(src):
            print('缺归档文件', src)
            continue
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.move(src, dst)
        n += 1
    print(f'已还原 {n} 个')


if __name__ == '__main__':
    main()
