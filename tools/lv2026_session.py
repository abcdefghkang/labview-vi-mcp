# -*- coding: utf-8 -*-
"""LabVIEW 2026 会话适配：把 lvscript 的三处硬编码补丁成可连 26，并提供探针。

背景：lvscript 的版本白名单是 (18, 21)，且安装校验与 locale 加载都只认 18。
本脚本在导入前幂等地修补这三处，然后提供 probe / open 两个命令。

用法：
    set LVPATCH_RELAX_HOME=1
    python lv2026_session.py probe
    python lv2026_session.py open <某.vi>
"""
import io
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')
HERE = os.path.dirname(os.path.abspath(__file__))
LVSCRIPT = os.path.join(HERE, 'lvscript.py')


def ensure_patched(path=LVSCRIPT):
    """三处补丁，幂等。返回是否有改动。"""
    with io.open(path, encoding='utf-8') as fh:
        text = fh.read()
    orig = text
    if 'SUPPORTED = (18, 21, 26)' not in text:
        text = text.replace('SUPPORTED = (18, 21)', 'SUPPORTED = (18, 21, 26)')
    if 'LVPATCH_RELAX_HOME' not in text:
        text = text.replace(
            'def _installation_missing(home):\n    required = (',
            "def _installation_missing(home):\n"
            "    if os.environ.get('LVPATCH_RELAX_HOME'):\n"
            "        # 2026 把部分 .llb 变成目录形态，is_file() 会误判\n"
            "        return [] if (home / 'LabVIEW.exe').is_file() else ['LabVIEW.exe']\n"
            '    required = (')
    if "identity['major'] in (18, 26)" not in text:
        text = text.replace(
            "if identity['major'] == 18 else None",
            "if identity['major'] in (18, 26) else None")
        text = text.replace(
            "_localized_names(LV) if identity['major'] == 18 else {}",
            "_localized_names(LV) if identity['major'] in (18, 26) else {}")
    if text != orig:
        with io.open(path, 'w', encoding='utf-8', newline='\n') as fh:
            fh.write(text)
    return text != orig


def session(year='2026'):
    ensure_patched()
    sys.path.insert(0, HERE)
    os.environ['LABVIEW_VERSION'] = year
    os.environ['LABVIEW_HOME'] = r'C:\Program Files\National Instruments\LabVIEW %s' % year
    os.environ.setdefault('LVPATCH_RELAX_HOME', '1')
    import lvscript
    return lvscript


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'probe'
    lv = session()
    s = lv.Session()
    try:
        print('identity:', lv._installation_identity(lv.LV))
        try:
            print('styles  :', s.search_styles('', limit=3)['total'])
        except Exception as exc:  # noqa
            print('styles  : N/A ->', str(exc).splitlines()[0][:90])
        if cmd == 'open' and len(sys.argv) > 2:
            path = os.path.abspath(sys.argv[2])
            ref = s.vi(path)
            print('open    : %.2fs  size=%d B' % (0.0, os.path.getsize(path)))
            for name in ('Panel', 'FrontPanel', 'Diagram', 'ConnectorPane', 'Name', 'Path'):
                try:
                    print('  %-14s %s' % (name, str(s.prop_get('VI', name, ref))[:70]))
                except Exception as exc:  # noqa
                    print('  %-14s FAIL %s' % (name, str(exc).splitlines()[0][:80]))
            print('  nodes         %d' % len(s.find(path, 'Node')))
    finally:
        try:
            s.app.Quit()
        except Exception:
            pass


if __name__ == '__main__':
    main()
