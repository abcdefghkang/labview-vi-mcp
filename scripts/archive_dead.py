# -*- coding: utf-8 -*-
"""把「精简候选」从工程里移出到归档目录（不删除），并做引用体检。

取舍原则：
  1) 移动前先全工程字节扫描：任何剩余文件里出现该 VI 的文件名（GBK/UTF-8/Latin-1/UTF-16LE
     四种编码）即视为仍有引用 → 跳过，不移动。
  2) 只移动，不删除；写 manifest.csv（含 sha256 + 原路径）可一键还原。
  3) 归档目录在工程树之外，避免 LabVIEW 的「查找缺失文件」把它自动找回来。

用法：
  python archive_dead.py --plan data/refactor_candidates.csv --proj <工程根> \
      --archive <归档根>/batch1 --cats A1_废弃备份,A4_字节级重复 --dry-run
"""
import argparse, collections, csv, hashlib, os, shutil, sys, time

csv.field_size_limit(10 ** 9)
SCAN_EXT = ('.vi', '.ctl', '.lvproj', '.lvlib', '.xctl', '.lvclass', '.aliases', '.ini',
            '.llb', '.lvz', '.rtm', '.mnu', '.vit', '.ctt')
ENCODINGS = ('gbk', 'utf-8', 'latin-1', 'utf-16-le')


def enc_variants(text):
    out = set()
    for e in ENCODINGS:
        try:
            out.add(text.encode(e))
        except Exception:
            pass
    return {b for b in out if len(b) >= 3}          # 3 字节起，别把 "429GV" 这种短名漏掉


def scan_refs(proj, keys, skip):
    """返回 {小写文件名: [引用者]}。二进制里名字大小写不定，统一按 ASCII 小写比对
    （GBK 多字节的高位字节不受影响，安全）。"""
    hits = collections.defaultdict(list)
    pats = {}
    for k in keys:
        stem = os.path.splitext(k)[0].lower()
        pats[k.lower()] = enc_variants(stem)
    for root, _, files in os.walk(proj):
        for fn in files:
            if not fn.lower().endswith(SCAN_EXT):
                continue
            fp = os.path.join(root, fn)
            rel = os.path.relpath(fp, proj)
            if skip(rel):
                continue
            try:
                data = open(fp, 'rb').read().lower()
            except OSError:
                continue
            for k, ps in pats.items():
                if k == fn.lower():
                    continue
                if any(p in data for p in ps):
                    hits[k].append(rel)
    return hits


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--plan', required=True)
    ap.add_argument('--proj', required=True)
    ap.add_argument('--archive', required=True)
    ap.add_argument('--cats', default='A1_废弃备份,A4_字节级重复')
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--force', action='store_true', help='跳过引用体检（仅用于名字与在役副本重名的备份目录）')
    ap.add_argument('--only-prefix', default='', help='只处理该前缀下的候选（如 上位机程序）')
    a = ap.parse_args()

    cats = set(a.cats.split(','))
    rows = [r for r in csv.DictReader(open(a.plan, encoding='utf-8-sig')) if r['类别'] in cats]
    if a.only_prefix:
        rows = [r for r in rows if r['相对路径'].lower().startswith(a.only_prefix.lower())]
    if a.limit:
        rows = rows[:a.limit]
    print(f'候选 {len(rows)} 个（类别 {sorted(cats)}）')

    keys = {os.path.basename(r['相对路径']).lower() for r in rows}
    moved = set(os.path.basename(r['相对路径']).lower() for r in rows)
    hits = scan_refs(a.proj, keys, lambda rel: os.path.basename(rel).lower() in moved)
    unsafe = {k: v for k, v in hits.items() if v}
    if a.force:
        print('--force：忽略引用体检结果')
        unsafe = {}
    print(f'字节扫描：仍被引用的候选 {len(unsafe)} 个')
    for k, v in list(unsafe.items())[:15]:
        print(f'   保留 {k}  ← {v[:2]}')

    manifest = os.path.join(a.archive, 'manifest.csv')
    ok = [r for r in rows if os.path.basename(r['相对路径']).lower() not in unsafe]
    print(f'可移动 {len(ok)} 个 / {len(rows)}')
    if a.dry_run:
        for r in ok[:20]:
            print('   ', r['相对路径'])
        return

    os.makedirs(a.archive, exist_ok=True)
    writer = None
    fh = None
    if not os.path.exists(manifest):
        fh = open(manifest, 'w', encoding='utf-8-sig', newline='')
        writer = csv.writer(fh)
        writer.writerow(['批次', '原相对路径', '归档相对路径', '类别', '理由', 'sha256', '大小KB'])
    else:
        fh = open(manifest, 'a', encoding='utf-8-sig', newline='')
        writer = csv.writer(fh)
    batch = os.path.basename(a.archive)
    n = 0
    for r in ok:
        src = os.path.join(a.proj, r['相对路径'])
        if not os.path.exists(src):
            print('   跳过（不存在）', r['相对路径'])
            continue
        dst = os.path.join(a.archive, 'files', r['相对路径'])
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.move(src, dst)
        writer.writerow([batch, r['相对路径'], os.path.relpath(dst, a.archive), r.get('类别', ''),
                         r.get('理由', ''), sha256(dst), r.get('大小KB', '')])
        n += 1
    fh.close()
    print(f'已移动 {n} 个 → {a.archive}')
    print(f'清单 {manifest}')


if __name__ == '__main__':
    main()
