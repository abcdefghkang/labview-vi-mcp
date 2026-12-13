# -*- coding: utf-8 -*-
"""把指定 hwnd 提到前台并可选点击。用法:
  fg.py fg <hwnd>
  fg.py click <hwnd> <x> <y>
"""
import sys, time
import win32gui, win32api, win32con, win32process


def force_fg(hwnd):
    cur = win32gui.GetForegroundWindow()
    if cur == hwnd:
        return True
    t1 = win32process.GetWindowThreadProcessId(hwnd)[0]
    t2 = win32process.GetWindowThreadProcessId(cur)[0] if cur else 0
    # 先解锁前台锁定
    win32api.keybd_event(win32con.VK_MENU, 0, 0, 0)
    win32api.keybd_event(win32con.VK_MENU, 0, win32con.KEYEVENTF_KEYUP, 0)
    attached = False
    try:
        if t1 != t2:
            win32process.AttachThreadInput(t2, t1, True)
            attached = True
    except Exception as e:
        print('attach fail', e)
    try:
        win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
        win32gui.BringWindowToTop(hwnd)
        win32gui.SetForegroundWindow(hwnd)
    except Exception as e:
        print('setfg fail', e)
    time.sleep(0.25)
    if attached:
        try:
            win32process.AttachThreadInput(t2, t1, False)
        except Exception:
            pass
    time.sleep(0.2)
    return win32gui.GetForegroundWindow() == hwnd


def click(x, y, dbl=False):
    win32api.SetCursorPos((int(x), int(y)))
    time.sleep(0.2)
    win32api.mouse_event(win32con.MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
    time.sleep(0.06)
    win32api.mouse_event(win32con.MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
    if dbl:
        time.sleep(0.08)
        win32api.mouse_event(win32con.MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
        time.sleep(0.06)
        win32api.mouse_event(win32con.MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
    time.sleep(0.35)


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'fg':
        hwnd = int(sys.argv[2])
        print('fg ok' if force_fg(hwnd) else 'fg fail')
    elif cmd == 'click':
        hwnd = int(sys.argv[2])
        print('fg ok' if force_fg(hwnd) else 'fg fail')
        click(int(sys.argv[3]), int(sys.argv[4]), len(sys.argv) > 5 and sys.argv[5] == 'dbl')
        print('clicked', sys.argv[3], sys.argv[4])
