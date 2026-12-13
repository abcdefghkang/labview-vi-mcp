# -*- coding: utf-8 -*-
"""在 LabVIEW 2018 里对 XControl 库执行『另存为 → 副本』。
用法: saveas.py <源 .xctl 全路径> <目标目录> <新库名(不含 .xctl)>

前提：LabVIEW 2018 已启动，尚未打开任何文件。
流程：Ctrl+O 打开源 .xctl → Alt+F 另存为 → 副本 → 改名称 → 继续 → 选目录 → 保存
"""
import os, sys, time, subprocess
import win32gui
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fg, gui

SRC = sys.argv[1]
DSTDIR = sys.argv[2]
NAME = sys.argv[3]
TAG = os.path.splitext(os.path.basename(SRC))[0]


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


def find(pred, timeout=25):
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
        print('找不到 LabVIEW 主窗口')
        return 1
    hwnd = main_win[0]
    fg.force_fg(hwnd)
    gui.key('esc')
    time.sleep(0.5)
    gui.key('ctrl+o')
    dlg = find(lambda c, t: c == '#32770' and '打开' in t, 15)
    if not dlg:
        print('打开对话框没出现')
        return 2
    dh = dlg[0]
    fg.force_fg(dh)
    fg.click(700, 751)
    gui.key('end')
    for _ in range(300):
        gui.key('backspace')
    gui.paste(SRC)
    gui.key('enter')
    lib = find(lambda c, t: c == 'LVDChild' and t.endswith('位于主应用程序实例'), 30)
    if not lib:
        print('库窗口没出现')
        gui.shot(os.path.join(os.path.dirname(__file__), 'err_open.png'))
        return 3
    print('已打开库', lib[2])
    lh = lib[0]
    time.sleep(1.5)
    fg.force_fg(lh)
    gui.key('alt+f')
    time.sleep(0.8)
    fg.click(420, 348)
    sa = find(lambda c, t: c == 'LVDChild' and '另存为' in t, 15)
    if not sa:
        print('另存为对话框没出现')
        return 4
    sh = sa[0]
    time.sleep(0.8)
    fg.force_fg(sh)
    # 副本默认选中；改名称框
    fg.click(650, 555)
    gui.key('end')
    for _ in range(60):
        gui.key('backspace')
    gui.paste(NAME)
    time.sleep(0.4)
    gui.shot(os.path.join(os.path.dirname(__file__), 'sa_named.png'))
    fg.click(670, 697)          # 继续
    dirdlg = find(lambda c, t: c == '#32770' and '选择目录' in t, 15)
    if not dirdlg:
        print('选择目录对话框没出现')
        gui.shot(os.path.join(os.path.dirname(__file__), 'err_dir.png'))
        return 5
    dd = dirdlg[0]
    fg.force_fg(dd)
    fg.click(700, 751)
    gui.key('end')
    for _ in range(300):
        gui.key('backspace')
    gui.paste(os.path.join(DSTDIR, NAME + ' 文件夹'))
    time.sleep(0.4)
    fg.click(1106, 784)         # 保存
    time.sleep(3)
    gui.shot(os.path.join(os.path.dirname(__file__), 'sa_saved.png'))
    print('完成')
    return 0


if __name__ == '__main__':
    sys.exit(main())
