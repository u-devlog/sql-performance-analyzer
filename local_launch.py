"""Launch either local interface with the current Python environment."""

import ctypes
import subprocess
import sys
from ctypes import wintypes
from pathlib import Path
from time import monotonic, sleep


WEB_PORT = 8765
WEB_URL = f"http://127.0.0.1:{WEB_PORT}/"
DESKTOP_TITLE = "SQL Performance Analyzer"
DESKTOP_START_TIMEOUT = 5


def launch(script):
    directory = Path(__file__).resolve().parent
    return subprocess.Popen(
        [sys.executable, str(directory / script)],
        cwd=directory,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
    )


def desktop_window_api():
    if sys.platform != "win32":
        raise OSError("데스크톱 창 실행은 Windows에서 지원됩니다.")
    windows = ctypes.WinDLL("user32")
    windows.FindWindowW.argtypes = (wintypes.LPCWSTR, wintypes.LPCWSTR)
    windows.FindWindowW.restype = wintypes.HWND
    windows.IsWindowVisible.argtypes = (wintypes.HWND,)
    windows.IsIconic.argtypes = (wintypes.HWND,)
    windows.ShowWindowAsync.argtypes = (wintypes.HWND, wintypes.INT)
    windows.SetForegroundWindow.argtypes = (wintypes.HWND,)
    windows.GetForegroundWindow.restype = wintypes.HWND
    windows.GetWindow.argtypes = (wintypes.HWND, wintypes.UINT)
    windows.GetWindow.restype = wintypes.HWND
    windows.GetWindowLongW.argtypes = (wintypes.HWND, wintypes.INT)
    windows.GetWindowLongW.restype = wintypes.LONG
    windows.SetWindowPos.argtypes = (
        wintypes.HWND, wintypes.HWND, wintypes.INT, wintypes.INT,
        wintypes.INT, wintypes.INT, wintypes.UINT,
    )
    windows.FlashWindow.argtypes = (wintypes.HWND, wintypes.BOOL)
    return windows


def find_desktop_window(windows):
    window = windows.FindWindowW("TkTopLevel", DESKTOP_TITLE)
    return window if window and windows.IsWindowVisible(window) else None


def raise_desktop_window(windows, window):
    if windows.IsIconic(window):
        restore = 9  # SW_RESTORE
        windows.ShowWindowAsync(window, restore)
        deadline = monotonic() + 0.5
        while windows.IsIconic(window) and monotonic() < deadline:
            sleep(0.02)
        if windows.IsIconic(window):
            windows.FlashWindow(window, True)
            return False
    if windows.GetForegroundWindow() != window:
        windows.SetForegroundWindow(window)
    if windows.GetForegroundWindow() == window:
        return True

    # Reorder the window when Windows keeps keyboard focus in the browser.
    topmost, not_topmost = -1, -2  # HWND_TOPMOST, HWND_NOTOPMOST
    extended_style, topmost_style = -20, 0x00000008  # GWL_EXSTYLE, WS_EX_TOPMOST
    keep_layout_without_activating = 0x0001 | 0x0002 | 0x0010  # NOSIZE | NOMOVE | NOACTIVATE
    was_topmost = bool(windows.GetWindowLongW(window, extended_style) & topmost_style)
    promoted = windows.SetWindowPos(window, topmost, 0, 0, 0, 0, keep_layout_without_activating)
    if promoted and not was_topmost:
        windows.SetWindowPos(window, not_topmost, 0, 0, 0, 0, keep_layout_without_activating)

    foreground = windows.GetForegroundWindow()
    previous_window = 3  # GW_HWNDPREV
    visited = set()
    while foreground and foreground not in visited:
        if foreground == window:
            return True
        visited.add(foreground)
        foreground = windows.GetWindow(foreground, previous_window)
    windows.FlashWindow(window, True)
    return False


def open_desktop_window():
    windows = desktop_window_api()
    window = find_desktop_window(windows)
    if window:
        if raise_desktop_window(windows, window):
            return "기존 데스크톱 창을 앞으로 가져왔습니다."
        return "기존 데스크톱 창이 열려 있습니다. 작업 표시줄에서 확인하세요."

    process = launch("main.py")
    deadline = monotonic() + DESKTOP_START_TIMEOUT
    while monotonic() < deadline:
        if process.poll() is not None:
            raise OSError("데스크톱 앱이 창을 열기 전에 종료됐습니다.")
        window = find_desktop_window(windows)
        if window:
            if raise_desktop_window(windows, window):
                return "데스크톱 앱을 열었습니다."
            return "데스크톱 창이 열렸습니다. 작업 표시줄에서 확인하세요."
        sleep(0.1)
    raise OSError("제한 시간 안에 데스크톱 창을 확인하지 못했습니다.")
