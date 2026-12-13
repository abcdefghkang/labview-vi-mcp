# -*- coding: utf-8 -*-
"""在文件头部搜索 .xctl 记录，打印所属库文件名（GB18030）。"""
import sys, os

for p in sys.argv[1:]:
    with open(p, 'rb') as f:
        head = f.read(128)
    i = head.find(b'.xctl')
    if i < 0:
        print('%-40s no .xctl record; head=%s' % (os.path.basename(p), head[:48].hex(' ')))
        continue
    # 向前找记录起点：长度为前 4 字节小端，起点 = i+5-len
    txt = head[max(0, i - 20):i + 5]
    try:
        s = txt.decode('gb18030', errors='replace')
    except Exception:
        s = repr(txt)
    print('%-40s size=%-7d .xctl@%d  nearby=%r' % (os.path.basename(p), os.path.getsize(p), i, s))
