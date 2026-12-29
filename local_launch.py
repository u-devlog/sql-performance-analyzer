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
    if windows.GetForegroundWindow() == window or windows.SetForegroundWindow(window):
        return True
    # Windows can deny keyboard focus to a background process. Raise the window without it.
    top = 0  # HWND_TOP
    keep_layout_without_activating = 0x0001 | 0x0002 | 0x0010  # NOSIZE | NOMOVE | NOACTIVATE
    raised = windows.SetWindowPos(window, top, 0, 0, 0, 0, keep_layout_without_activating)
    windows.FlashWindow(window, True)
    return bool(raised)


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
