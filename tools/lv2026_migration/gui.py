# -*- coding: utf-8 -*-
"""基于真实鼠标/键盘事件的 GUI 驱动小工具（win32api）。
用法:
  gui.py shot <out.png>
  gui.py focus <pid>
  gui.py click <x> <y> [dbl]
  gui.py key <combo>          e.g. ctrl+shift+s
  gui.py type <text>          （走剪贴板 + ctrl+v，支持中文）
"""
import sys, time
import win32gui
import win32api
import win32con
import win32clipboard


def shot(path):
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.windll.user32
    gdi32 = ctypes.windll.gdi32
    w = user32.GetSystemMetrics(0)
    h = user32.GetSystemMetrics(1)
    hdc = user32.GetDC(0)
    memdc = gdi32.CreateCompatibleDC(hdc)
    bmp = gdi32.CreateCompatibleBitmap(hdc, w, h)
    gdi32.SelectObject(memdc, bmp)
    gdi32.BitBlt(memdc, 0, 0, w, h, hdc, 0, 0, 0x00CC0020)
    class BITMAPINFOHEADER(ctypes.Structure):
        _fields_ = [('biSize', wintypes.DWORD), ('biWidth', wintypes.LONG),
                    ('biHeight', wintypes.LONG), ('biPlanes', wintypes.WORD),
                    ('biBitCount', wintypes.WORD), ('biCompression', wintypes.DWORD),
                    ('biSizeImage', wintypes.DWORD), ('biXPelsPerMeter', wintypes.LONG),
                    ('biYPelsPerMeter', wintypes.LONG), ('biClrUsed', wintypes.DWORD),
                    ('biClrImportant', wintypes.DWORD)]
    bi = BITMAPINFOHEADER()
    bi.biSize = ctypes.sizeof(BITMAPINFOHEADER)
    bi.biWidth = w
    bi.biHeight = -h
    bi.biPlanes = 1
    bi.biBitCount = 24
    bi.biCompression = 0
    buf = ctypes.create_string_buffer(w * h * 3)
    gdi32.GetDIBits(memdc, bmp, 0, h, buf, ctypes.byref(bi), 0)
    gdi32.DeleteObject(bmp)
    gdi32.DeleteDC(memdc)
    user32.ReleaseDC(0, hdc)
    import struct, zlib
    rows = []
    stride = w * 3
    for y in range(h):
        row = buf.raw[y * stride:(y + 1) * stride]
        bgr = bytearray(row)
        for i in range(0, len(bgr), 3):
            bgr[i], bgr[i + 2] = bgr[i + 2], bgr[i]
        rows.append(b'\x00' + bytes(bgr))

    def chunk(tag, data):
        return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)
    png = b'\x89PNG\r\n\x1a\n'
    png += chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0))
    png += chunk(b'IDAT', zlib.compress(b''.join(rows), 6))
    png += chunk(b'IEND', b'')
    open(path, 'wb').write(png)
    print('shot', path, w, h)


def find_windows(pid):
    out = []

    def cb(hwnd, _):
        if win32gui.IsWindowVisible(hwnd):
            import win32process
            _, p = win32process.GetWindowThreadProcessId(hwnd)
            if p == pid:
                out.append((hwnd, win32gui.GetWindowText(hwnd), win32gui.GetClassName(hwnd)))
        return True
    win32gui.EnumWindows(cb, None)
    return out


def focus(pid):
    ws = find_windows(pid)
    main = None
    for hwnd, title, cls in ws:
        if win32gui.GetWindowRect(hwnd)[2] - win32gui.GetWindowRect(hwnd)[0] > 400:
            main = hwnd
            break
    if not main and ws:
        main = ws[0][0]
    if not main:
        print('no window for pid', pid)
        return
    win32gui.ShowWindow(main, win32con.SW_RESTORE)
    try:
        win32gui.SetForegroundWindow(main)
    except Exception as e:
        print('foreground fail', e)
    time.sleep(0.4)
    for hwnd, title, cls in ws:
        print('  win', hwnd, repr(title), cls)


def click(x, y, dbl=False):
    win32api.SetCursorPos((int(x), int(y)))
    time.sleep(0.15)
    win32api.mouse_event(win32con.MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
    time.sleep(0.05)
    win32api.mouse_event(win32con.MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
    if dbl:
        time.sleep(0.08)
        win32api.mouse_event(win32con.MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
        time.sleep(0.05)
        win32api.mouse_event(win32con.MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
    time.sleep(0.3)


VK = {'ctrl': 0x11, 'shift': 0x10, 'alt': 0x12, 'esc': 0x1B, 'enter': 0x0D,
      'tab': 0x09, 'space': 0x20, 'del': 0x2E, 'backspace': 0x08,
      'end': 0x23, 'home': 0x24, 'left': 0x25, 'up': 0x26, 'right': 0x27,
      'down': 0x28, 'delete': 0x2E, 'insert': 0x2D}


def key(combo):
    parts = [p.strip().lower() for p in combo.split('+')]
    downs = []
    for p in parts:
        vk = VK.get(p)
        if vk is None:
            vk = ord(p.upper())
        win32api.keybd_event(vk, 0, 0, 0)
        downs.append(vk)
        time.sleep(0.05)
    for vk in reversed(downs):
        win32api.keybd_event(vk, 0, win32con.KEYEVENTF_KEYUP, 0)
        time.sleep(0.05)
    time.sleep(0.3)


def paste(text):
    win32clipboard.OpenClipboard()
    win32clipboard.EmptyClipboard()
    win32clipboard.SetClipboardData(win32clipboard.CF_UNICODETEXT, text)
    win32clipboard.CloseClipboard()
    time.sleep(0.3)
    key('ctrl+v')
    time.sleep(0.4)


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'shot':
        shot(sys.argv[2])
    elif cmd == 'focus':
        focus(int(sys.argv[2]))
    elif cmd == 'click':
        click(int(sys.argv[2]), int(sys.argv[3]), len(sys.argv) > 4 and sys.argv[4] == 'dbl')
    elif cmd == 'key':
        key(sys.argv[2])
    elif cmd == 'type':
        paste(sys.argv[2])
    elif cmd == 'wins':
        for hwnd, title, cls in find_windows(int(sys.argv[2])):
            r = win32gui.GetWindowRect(hwnd)
            print(hwnd, repr(title), cls, r)
