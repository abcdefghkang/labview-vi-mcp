# -*- coding: utf-8 -*-
"""直接向窗口 PostMessage 鼠标消息（客户端坐标），用于自绘对话框。
用法: postclick.py <hwnd> <x_screen> <y_screen>
"""
import sys, time
import win32gui, win32con

hwnd = int(sys.argv[1])
x = int(sys.argv[2]); y = int(sys.argv[3])
cx, cy = win32gui.ScreenToClient(hwnd, (x, y))
print('client', cx, cy)
lp = (cy << 16) | (cx & 0xFFFF)
win32gui.PostMessage(hwnd, win32con.WM_MOUSEMOVE, 0, lp)
time.sleep(0.1)
win32gui.PostMessage(hwnd, win32con.WM_LBUTTONDOWN, win32con.MK_LBUTTON, lp)
time.sleep(0.08)
win32gui.PostMessage(hwnd, win32con.WM_LBUTTONUP, 0, lp)
print('posted')
