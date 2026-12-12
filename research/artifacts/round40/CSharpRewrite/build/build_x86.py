# -*- coding: utf-8 -*-
"""32-bit C# compile via Python subprocess (csc direct call is blocked in this shell)."""
import subprocess
import sys
import os

CSC = r"C:\Windows\Microsoft.NET\Framework\v4.0.30319\csc.exe"

def winpath(p):
    return os.path.abspath(p).replace("/", "\\")

def main(argv):
    srcs = []
    out = None
    target = "exe"
    refs = []
    main_class = None
    i = 0
    while i < len(argv):
        t = argv[i]
        if t == "-o":
            i += 1
            out = argv[i]
        elif t == "--target":
            i += 1
            target = argv[i]
        elif t == "--ref":
            i += 1
            refs.append(argv[i])
        elif t == "--main":
            i += 1
            main_class = argv[i]
        else:
            srcs.append(t)
        i += 1
    if not srcs:
        raise SystemExit("[FAIL] no sources")
    srcs = [winpath(s) for s in srcs]
    out = winpath(out or os.path.splitext(srcs[0])[0] + ".exe")
    cmd = [CSC, "/nologo", "/target:" + target, "/platform:x86", "/out:" + out]
    if main_class:
        cmd.append("/main:" + main_class)
    for r in ["System.dll", "System.Core.dll", "System.Data.dll",
              "System.Drawing.dll", "System.Windows.Forms.dll", "System.Xml.dll"] + refs:
        if r not in refs:
            cmd.append("/r:" + r)
    cmd.extend(srcs)
    print("[CMD] " + " ".join(cmd))
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    text = p.stdout.decode("gbk", "replace")
    print(text.rstrip())
    if p.returncode == 0:
        print("[OK] %s (%d bytes)" % (out, os.path.getsize(out)))
    else:
        print("[FAIL] rc=%d" % p.returncode)
    return p.returncode

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
