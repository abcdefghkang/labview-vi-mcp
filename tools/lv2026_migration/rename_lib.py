# -*- coding: utf-8 -*-
"""在 LabVIEW 里打开 XControl 库并执行『另存为 → 重命名』。
用法: rename_lib.py <源 .xctl 全路径> <新文件名(含 .xctl)>
"""
import os, sys, time
import win32gui
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fg, gui

SRC = sys.argv[1]
NEWNAME = sys.argv[2]
HERE = os.path.dirname(os.path.abspath(__file__))


def lv_windows():
    out = []
    def cb(h, _):
        if win32gui.IsWindowVisible(h):
            c = win32gui.GetClassName(h)
            t = win32gui.GetWindowText(h)
            if c in ('LVDChild', 'LVFrame', '#32770') and t:
                out.append((h, c, t, win32gui.GetWindowRect(h)))
        return True
    win32gui.EnumWindows(cb, None)
    return out


def find(pred, timeout=30):
    end = time.time() + timeout
    while time.time() < end:
        for h, c, t, r in lv_windows():
            if pred(c, t):
                return h, c, t, r
        time.sleep(0.5)
    return None


def main():
    main_win = find(lambda c, t: c == 'LVDChild' and t == 'LabVIEW', 40)
    if not main_win:
        print('找不到主窗口')
        return 1
    fg.force_fg(main_win[0])
    gui.key('esc')
    time.sleep(0.5)
    gui.key('ctrl+o')
    dlg = find(lambda c, t: c == '#32770' and '打开' in t, 20)
    if not dlg:
        print('打开对话框没出现')
        return 2
    fg.force_fg(dlg[0])
    fg.click(700, 751)
    gui.key('end')
    for _ in range(300):
        gui.key('backspace')
    gui.paste(SRC)
    gui.key('enter')
    lib = find(lambda c, t: c == 'LVDChild' and '位于主应用程序实例' in t, 40)
    if not lib:
        print('库窗口没出现（可能崩溃）')
        gui.shot(os.path.join(HERE, 'err_open.png'))
        return 3
    print('已打开', lib[2])
    time.sleep(1.5)
    fg.force_fg(lib[0])
    gui.key('alt+f')
    time.sleep(0.8)
    gui.shot(os.path.join(HERE, 'r_menu.png'))
    fg.click(420, 348)
    sa = find(lambda c, t: c == 'LVDChild' and '另存为' in t, 20)
    if not sa:
        print('另存为对话框没出现')
        gui.shot(os.path.join(HERE, 'r_err1.png'))
        return 4
    print('另存为对话框', sa[0], sa[3])
    time.sleep(0.8)
    fg.force_fg(sa[0])
    gui.shot(os.path.join(HERE, 'r_sa.png'))
    # 点“重命名”单选（2018 实测坐标）
    x0, y0 = sa[3][0], sa[3][1]
    fg.click(x0 + 26, y0 + 286)
    time.sleep(0.6)
    gui.shot(os.path.join(HERE, 'r_sa2.png'))
    fg.click(x0 + 347, y0 + 379)       # 继续
    time.sleep(2.5)
    nat = find(lambda c, t: c == '#32770' and '另存为' in t, 20)
    if not nat:
        print('原生另存为对话框没出现')
        gui.shot(os.path.join(HERE, 'r_err2.png'))
        return 5
    print('原生对话框', nat[0], nat[3])
    fg.force_fg(nat[0])
    # 文件名编辑框
    edits = []

    def cb(h, _):
        if win32gui.GetClassName(h) == 'Edit':
            edits.append((h, win32gui.GetWindowRect(h)))
        return True
    win32gui.EnumChildWindows(nat[0], cb, None)
    print('edits', edits)
    if not edits:
        return 6
    eh, er = max(edits, key=lambda e: e[1][2] - e[1][0])
    cx = (er[0] + er[2]) // 2
    cy = (er[1] + er[3]) // 2
    fg.click(cx, cy)
    gui.key('end')
    for _ in range(120):
        gui.key('backspace')
    gui.paste(NEWNAME)
    time.sleep(0.4)
    gui.shot(os.path.join(HERE, 'r_named.png'))
    gui.key('enter')
    time.sleep(3)
    gui.shot(os.path.join(HERE, 'r_done.png'))
    print('完成')
    return 0


if __name__ == '__main__':
    sys.exit(main())
