# -*- coding: utf-8 -*-
"""穷举矩形编码：多种排列 + int16/32 + 是否压缩。"""
import struct
import sys
import zlib

sys.stdout.reconfigure(encoding='utf-8')
VI = r'C:\Users\heiyashi\AppData\Local\Temp\lvread\objidx\Rebuild_calib_v2.vi'
data = open(VI, 'rb').read()
print('file', len(data))

# 找 FPHb 标签位置（块头通常 ASCII 4 字节）
for tag in (b'FPHb', b'FPHP', b'BDHb', b'LIvi'):
    i = data.find(tag)
    print(tag, '->', i)

SAMPLES = [(476, 580, 629, 723), (816, 538, 931, 580), (825, 529, 940, 573)]
for l, t, r, b in SAMPLES:
    found = []
    for order, vals in (('l,t', (l, t)), ('t,l', (t, l)), ('r,b', (r, b))):
        for fmt, name in (('<hh', 'i16le'), ('>hh', 'i16be'), ('<ii', 'i32le'), ('>ii', 'i32be'),
                          ('<HH', 'u16le'), ('>HH', 'u16be')):
            pat = struct.pack(fmt, *vals)
            j = data.find(pat)
            if j >= 0:
                found.append('%s/%s@%d' % (order, name, j))
    for order, vals in (('l,t,r,b', (l, t, r, b)), ('t,l,b,r', (t, l, b, r)),
                        ('l,t,w,h', (l, t, r - l, b - t)), ('x,y,w,h', (l, t, r - l, b - t))):
        for fmt, name in (('<hhhh', 'i16le'), ('>hhhh', 'i16be'), ('<iiii', 'i32le')):
            pat = struct.pack(fmt, *vals)
            j = data.find(pat)
            if j >= 0:
                found.append('%s/%s@%d' % (order, name, j))
    print((l, t, r, b), '->', found or 'NONE')

# 尝试在文件里找 zlib 流
for i in range(len(data) - 2):
    if data[i] == 0x78 and data[i + 1] in (0x01, 0x9C, 0xDA):
        try:
            out = zlib.decompress(data[i:])
        except Exception:
            continue
        print('zlib stream @%d -> %d bytes' % (i, len(out)))
        for l, t, r, b in SAMPLES:
            for fmt in ('<hhhh', '>hhhh'):
                if struct.pack(fmt, l, t, r, b) in out:
                    print('   HIT in zlib', fmt)
        break
