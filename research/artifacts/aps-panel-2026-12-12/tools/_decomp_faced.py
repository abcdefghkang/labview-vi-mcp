# -*- coding: utf-8 -*-
import os, subprocess, glob
ROOT = r"C:/Users/heiyashi/Desktop/161/产品测控软件/产品测控软件 - 副本/上位机程序/协议控制/XControl"
PY = r"C:/Users/heiyashi/labview-mcp/bin/pylabview/python.exe"
OUT = r"C:/Users/heiyashi/Desktop/161/产品测控软件/CSharpRewrite/协议提取/faced_xml"
os.makedirs(OUT, exist_ok=True)
vis = glob.glob(os.path.join(ROOT, '**', '*Faced*.vi'), recursive=True)
print('faced vis', len(vis))
ok=0
for p in vis:
    name=os.path.splitext(os.path.basename(p))[0]
    safe=''.join(ch if ch.isalnum() or ch in '-_()' else '_' for ch in name)
    dst=os.path.join(OUT, safe+'.xml')
    if os.path.exists(os.path.join(OUT,safe+'_FPHb.xml')): ok+=1; continue
    try:
        subprocess.run([PY,'-m','pylabview.readRSRC','-i',p,'-x','-m',dst],capture_output=True,timeout=180)
        if os.path.exists(os.path.join(OUT,safe+'_FPHb.xml')): ok+=1
    except Exception as e: print('ERR',name,e)
print('ok',ok)
