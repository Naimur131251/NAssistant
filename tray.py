"""Optional Windows tray icon for NAssistant (Phase 5), stdlib ctypes only.

Off by default (config tray.enabled). Everything is guarded: any
failure returns False and NAssistant keeps running without a tray icon.
Menu: Open NAssistant / Emergency Stop / Resume / Exit NAssistant.
Exit stops the whole NAssistant process (same as Ctrl+C in its window).
"""
import ctypes
import os
import sys
import threading
import webbrowser

IS_WINDOWS = sys.platform.startswith("win")

WM_TRAY = 0x0400 + 1          # WM_USER + 1
WM_RBUTTONUP = 0x0205
WM_LBUTTONDBLCLK = 0x0203
NIM_ADD, NIM_DELETE = 0x0, 0x2
NIF_MESSAGE, NIF_ICON, NIF_TIP = 0x1, 0x2, 0x4
IDI_APPLICATION = 32512
MENU_OPEN, MENU_STOP, MENU_RESUME, MENU_EXIT = 1001, 1002, 1003, 1004


class _NotifyIconData(ctypes.Structure):
    _fields_ = [
        ("cbSize", ctypes.c_ulong),
        ("hWnd", ctypes.c_void_p),
        ("uID", ctypes.c_uint),
        ("uFlags", ctypes.c_uint),
        ("uCallbackMessage", ctypes.c_uint),
        ("hIcon", ctypes.c_void_p),
        ("szTip", ctypes.c_wchar * 128),
        ("dwState", ctypes.c_ulong),
        ("dwStateMask", ctypes.c_ulong),
        ("szInfo", ctypes.c_wchar * 256),
        ("uTimeoutOrVersion", ctypes.c_uint),
        ("szInfoTitle", ctypes.c_wchar * 64),
        ("dwInfoFlags", ctypes.c_ulong),
        ("guidItem", ctypes.c_byte * 16),
        ("hBalloonIcon", ctypes.c_void_p),
    ]


def start_tray(core, url="http://127.0.0.1:8765"):
    """Start tray icon in a daemon thread. False if unavailable."""
    if not IS_WINDOWS:
        return False
    try:
        thread = threading.Thread(
            target=_tray_loop, args=(core, url), daemon=True,
            name="jarvis-tray")
        thread.start()
        return True
    except Exception:
        return False


def _tray_loop(core, url):
    try:
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        shell32 = ctypes.windll.shell32
        hinstance = kernel32.GetModuleHandleW(None)

        # Message-only window to receive tray callbacks.
        hwnd = user32.CreateWindowExW(
            0, "STATIC", "JarvisTray", 0, 0, 0, 0, 0,
            ctypes.c_void_p(-3),  # HWND_MESSAGE
            None, hinstance, None)
        if not hwnd:
            return

        nid = _NotifyIconData()
        nid.cbSize = ctypes.sizeof(_NotifyIconData)
        nid.hWnd = hwnd
        nid.uID = 1
        nid.uFlags = NIF_MESSAGE | NIF_ICON | NIF_TIP
        nid.uCallbackMessage = WM_TRAY
        nid.hIcon = user32.LoadIconW(None, ctypes.c_void_p(IDI_APPLICATION))
        nid.szTip = "NAssistant — তোমার নিজের assistant"
        if not shell32.Shell_NotifyIconW(NIM_ADD, ctypes.byref(nid)):
            return

        class Point(ctypes.Structure):
            _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

        class Msg(ctypes.Structure):
            _fields_ = [
                ("hwnd", ctypes.c_void_p), ("message", ctypes.c_uint),
                ("wParam", ctypes.c_void_p), ("lParam", ctypes.c_void_p),
                ("time", ctypes.c_ulong), ("pt", Point),
            ]

        msg = Msg()
        try:
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                if msg.message == WM_TRAY:
                    event = msg.lParam & 0xFFFF
                    if event == WM_LBUTTONDBLCLK:
                        webbrowser.open(url)
                    elif event == WM_RBUTTONUP:
                        menu = user32.CreatePopupMenu()
                        user32.AppendMenuW(menu, 0, MENU_OPEN, "NAssistant খোলো")
                        user32.AppendMenuW(menu, 0, MENU_STOP,
                                           "⛔ Emergency Stop")
                        user32.AppendMenuW(menu, 0, MENU_RESUME,
                                           "▶ আবার চালু করো")
                        user32.AppendMenuW(menu, 0x800, 0, None)  # separator
                        user32.AppendMenuW(menu, 0, MENU_EXIT,
                                           "NAssistant বন্ধ করো")
                        point = Point()
                        user32.GetCursorPos(ctypes.byref(point))
                        user32.SetForegroundWindow(hwnd)
                        choice = user32.TrackPopupMenu(
                            menu, 0x0100 | 0x0002,  # RETURNCMD | RIGHTBUTTON
                            point.x, point.y, 0, hwnd, None)
                        user32.DestroyMenu(menu)
                        if choice == MENU_OPEN:
                            webbrowser.open(url)
                        elif choice == MENU_STOP:
                            core.stop()
                        elif choice == MENU_RESUME:
                            core.handle("resume")
                        elif choice == MENU_EXIT:
                            shell32.Shell_NotifyIconW(
                                NIM_DELETE, ctypes.byref(nid))
                            os._exit(0)
                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))
        finally:
            shell32.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(nid))
    except Exception:
        return  # tray trouble must never break NAssistant
