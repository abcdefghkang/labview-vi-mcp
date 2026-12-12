# -*- coding: utf-8 -*-
import os, subprocess, glob, json, sys
ROOT = r"C:/Users/heiyashi/Desktop/161/产品测控软件/产品测控软件 - 副本"
PY = r"C:/Users/heiyashi/labview-mcp/bin/pylabview/python.exe"
OUT = r"C:/Users/heiyashi/Desktop/161/产品测控软件/CSharpRewrite/协议提取/ctl_xml"
os.makedirs(OUT, exist_ok=True)
ctls = []
for dirpath, _, files in os.walk(ROOT):
    for f in files:
        if f.lower().endswith('.ctl'):
            ctls.append(os.path.join(dirpath, f))
print('ctls', len(ctls))
ok = 0
for p in ctls:
    name = os.path.splitext(os.path.basename(p))[0]
    safe = ''.join(ch if ch.isalnum() or ch in '-_()' else '_' for ch in name)
    dst = os.path.join(OUT, safe + '.xml')
    if os.path.exists(os.path.join(OUT, safe + '_FPHb.xml')):
        ok += 1; continue
    try:
        r = subprocess.run([PY, '-m', 'pylabview.readRSRC', '-i', p, '-x', '-m', dst],
                           capture_output=True, timeout=120)
        if os.path.exists(os.path.join(OUT, safe + '_FPHb.xml')):
            ok += 1
    except Exception as e:
        print('ERR', name, e)
print('decompiled', ok)
