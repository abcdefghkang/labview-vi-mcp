# -*- coding: utf-8 -*-
"""2026 校验：自动发现库目录下的成员并逐个体检。

用法: health_state.py <库目录>
输出每个成员的 VI.Exec.State（1=健康，0=断链），用于验证 XControl 库能否被 2026 解析。
依赖 lvscript（LVPATCH_RELAX_HOME=1 的 2026 会话）。
"""
import os, sys, time, subprocess, glob
sys.stdout.reconfigure(encoding='utf-8')
os.environ['LABVIEW_VERSION'] = '2026'
os.environ['LABVIEW_HOME'] = r'C:\Program Files (x86)\National Instruments\LabVIEW 2026'
os.environ['LVPATCH_RELAX_HOME'] = '1'
sys.path.insert(0, r'C:\Users\heiyashi\AppData\Local\Temp\lvread\lvgen\tools')

if len(sys.argv) < 2:
    print(__doc__)
    raise SystemExit(2)
D = sys.argv[1]
FILES = []
for p in sorted(glob.glob(os.path.join(D, '*'))):
    if os.path.isfile(p) and p.lower().endswith(('.vi', '.ctl')):
        FILES.append(p)
for p in sorted(glob.glob(os.path.join(D, '*', '*.vi'))):
    FILES.append(p)
print('目录:', D, flush=True)
for p in glob.glob(os.path.join(D, '*.xctl')):
    print('xctl:', os.path.basename(p), os.path.getsize(p), flush=True)


def lv_pids():
    out = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq LabVIEW.exe', '/FO', 'CSV', '/NH'],
                         capture_output=True, text=True).stdout
    return [l.split('","')[1].strip('"') for l in out.splitlines() if l.count('","') > 0]


for pid in lv_pids():
    subprocess.run(['taskkill', '/F', '/PID', pid], capture_output=True)
time.sleep(3)

import lvscript
s = lvscript.Session()
print('2026 connected', s.version_info['actual_version'], flush=True)
for p in FILES:
    f = os.path.relpath(p, D)
    try:
        ref = s.vi(p, fresh=True)
        print('  %-30s state=%s' % (f, int(s.prop_get('VI', 'Exec.State', ref))), flush=True)
    except Exception as e:
        print('  %-30s FAIL %s' % (f, str(e).replace('\n', ' ')[:140]), flush=True)
print('--- r32 done ---', flush=True)
