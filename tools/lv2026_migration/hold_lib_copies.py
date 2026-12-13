# -*- coding: utf-8 -*-
"""把所有 HMC码.xctl 占位副本临时改名，验证 2026 是否按名字解析到了错误的库。"""
import os, sys, shutil
sys.stdout.reconfigure(encoding='utf-8')

KEEP = r'C:\Users\heiyashi\AppData\Local\Temp\lvread\hmc_saveas2\out3\HMC码 文件夹'
ROOTS = [
    r'C:\Users\heiyashi\AppData\Local\Temp\lvread',
    r'C:\Users\heiyashi\Desktop\161\产品测控软件\产品测控软件 - 2026',
]
SUFFIX = '.HOLD'

mode = sys.argv[1] if len(sys.argv) > 1 else 'hold'


def targets():
    for root in ROOTS:
        for dirpath, dirnames, filenames in os.walk(root):
            if os.path.abspath(dirpath).lower() == os.path.abspath(KEEP).lower():
                continue
            for fn in filenames:
                if fn == 'HMC码.xctl':
                    yield os.path.join(dirpath, fn)


if mode == 'hold':
    n = 0
    for p in list(targets()):
        if p.endswith(SUFFIX):
            continue
        os.rename(p, p + SUFFIX)
        n += 1
        print('hold ', p)
    print('共移开', n)
else:
    n = 0
    for root in ROOTS:
        for dirpath, dirnames, filenames in os.walk(root):
            for fn in filenames:
                if fn.endswith(SUFFIX) and fn.startswith('HMC码'):
                    p = os.path.join(dirpath, fn)
                    os.rename(p, p[:-len(SUFFIX)])
                    n += 1
    print('恢复', n)
