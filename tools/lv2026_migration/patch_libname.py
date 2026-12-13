# -*- coding: utf-8 -*-
"""等长替换：把库引用 HMC码.xctl 改成 HMC1B.xctl（必须同为 10 字节），并重命名 .xctl 文件。
用法: patchlib.py <库目录> [新库名]
"""
import os, sys, glob, shutil
sys.stdout.reconfigure(encoding='utf-8')

OLD = 'HMC码.xctl'.encode('gb18030')
NEW = (sys.argv[2] if len(sys.argv) > 2 else 'HMC1B') .encode('gb18030') + b'.xctl'
assert len(OLD) == len(NEW), (len(OLD), len(NEW))

d = sys.argv[1]
for p in glob.glob(os.path.join(d, '*.vi')) + glob.glob(os.path.join(d, '*.ctl')) + glob.glob(os.path.join(d, '*', '*.vi')):
    b = open(p, 'rb').read()
    n = b.count(OLD)
    if n:
        open(p, 'wb').write(b.replace(OLD, NEW))
    print('%-30s 替换 %d 处' % (os.path.basename(p), n))

old_x = os.path.join(d, 'HMC码.xctl')
if os.path.exists(old_x):
    new_x = os.path.join(d, NEW.decode('gb18030'))
    os.rename(old_x, new_x)
    print('库文件改名 ->', os.path.basename(new_x))
