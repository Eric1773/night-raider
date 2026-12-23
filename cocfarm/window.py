"""The Google Play Games window: take its picture, send it clicks and keys (Windows only).

Works in the background: the picture comes from PrintWindow and input is posted to the window, so your own mouse
stays free. The window may be covered by others, but not minimized. It may have any shape: the game keeps its own, with
black bars around it, and `frame.py` leaves those out.

Play Games draws a frame with a title bar, and the game sits in child windows inside it. Which window takes the input
depends on the Play Games version, so there is a list of ways to send it, and switch_input() moves to the next.
"""
import ctypes
import time
from ctypes import wintypes

import numpy as np

from . import frame
from .stop import Unseen

user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

TITLE, PROCESS = "clash of clans", "crosvm.exe"
GAME_CLASSES = ("CROSVM_", "subWin")         # child windows that hold the game: how their class names begin
WM_ACTIVATE = 0x0006
WM_KEYDOWN, WM_KEYUP = 0x0100, 0x0101
WM_MOUSEMOVE, WM_LBUTTONDOWN, WM_LBUTTONUP, WM_MOUSEWHEEL = 0x0200, 0x0201, 0x0202, 0x020A
PW_RENDERFULLCONTENT = 2
ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 1
VK_ESCAPE, VK_F8 = 0x1B, 0x77
BACK = "back"                                # for GameWindow.key: the back key of Android

WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
_PROTOTYPES = {
    user32: {
        "EnumWindows": ([WNDENUMPROC, wintypes.LPARAM], wintypes.BOOL),
        "EnumChildWindows": ([wintypes.HWND, WNDENUMPROC, wintypes.LPARAM], wintypes.BOOL),
        "GetClassNameW": ([wintypes.HWND, wintypes.LPWSTR, ctypes.c_int], ctypes.c_int),
        "IsWindowVisible": ([wintypes.HWND], wintypes.BOOL),
        "IsIconic": ([wintypes.HWND], wintypes.BOOL),
        "IsWindow": ([wintypes.HWND], wintypes.BOOL),
        "GetWindowTextW": ([wintypes.HWND, wintypes.LPWSTR, ctypes.c_int], ctypes.c_int),
        "GetWindowThreadProcessId": ([wintypes.HWND, ctypes.POINTER(wintypes.DWORD)], wintypes.DWORD),
        "GetClientRect": ([wintypes.HWND, ctypes.POINTER(wintypes.RECT)], wintypes.BOOL),
        "GetWindowRect": ([wintypes.HWND, ctypes.POINTER(wintypes.RECT)], wintypes.BOOL),
        "ClientToScreen": ([wintypes.HWND, ctypes.POINTER(wintypes.POINT)], wintypes.BOOL),
        "GetWindowDC": ([wintypes.HWND], wintypes.HDC),
        "ReleaseDC": ([wintypes.HWND, wintypes.HDC], ctypes.c_int),
        "PrintWindow": ([wintypes.HWND, wintypes.HDC, wintypes.UINT], wintypes.BOOL),
        "PostMessageW": ([wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM], wintypes.BOOL),
        "MapVirtualKeyW": ([wintypes.UINT, wintypes.UINT], wintypes.UINT),
        "GetAsyncKeyState": ([ctypes.c_int], ctypes.c_short),
    },
    gdi32: {
        "CreateCompatibleDC": ([wintypes.HDC], wintypes.HDC),
        "CreateCompatibleBitmap": ([wintypes.HDC, ctypes.c_int, ctypes.c_int], wintypes.HBITMAP),
        "SelectObject": ([wintypes.HDC, wintypes.HGDIOBJ], wintypes.HGDIOBJ),
        "DeleteObject": ([wintypes.HGDIOBJ], wintypes.BOOL),
        "DeleteDC": ([wintypes.HDC], wintypes.BOOL),
        "GetDIBits": ([wintypes.HDC, wintypes.HBITMAP, wintypes.UINT, wintypes.UINT, ctypes.c_void_p,
                       ctypes.c_void_p, wintypes.UINT], ctypes.c_int),
    },
    kernel32: {
        "SetThreadExecutionState": ([wintypes.DWORD], wintypes.DWORD),
        "OpenProcess": ([wintypes.DWORD, wintypes.BOOL, wintypes.DWORD], wintypes.HANDLE),
        "CloseHandle": ([wintypes.HANDLE], wintypes.BOOL),
        "QueryFullProcessImageNameW": ([wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                                        ctypes.POINTER(wintypes.DWORD)], wintypes.BOOL),
    },
}
for _dll, _functions in _PROTOTYPES.items():
    for _name, (_args, _result) in _functions.items():
        getattr(_dll, _name).argtypes, getattr(_dll, _name).restype = _args, _result

try:        # real pixels, also on a scaled display
    ctypes.WinDLL("shcore").SetProcessDpiAwareness(2)
except OSError:
    user32.SetProcessDPIAware()


class WindowError(RuntimeError):
    """The game window cannot be used; the message says what to do."""


class BitmapInfoHeader(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("width", wintypes.LONG), ("height", wintypes.LONG),
                ("planes", wintypes.WORD), ("bits", wintypes.WORD), ("compression", wintypes.DWORD),
                ("image_size", wintypes.DWORD), ("xppm", wintypes.LONG), ("yppm", wintypes.LONG),
                ("used", wintypes.DWORD), ("important", wintypes.DWORD)]


def _process_name(hwnd) -> str:
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    handle = kernel32.OpenProcess(0x1000, False, pid.value)     # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return ""
    try:
        size = wintypes.DWORD(1024)
        buf = ctypes.create_unicode_buffer(size.value)
        ok = kernel32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size))
        return buf.value.rsplit("\\", 1)[-1].lower() if ok else ""
    finally:
        kernel32.CloseHandle(handle)


def find_window() -> int:
    found = []

    def each(hwnd, _):
        buf = ctypes.create_unicode_buffer(256)
        user32.GetWindowTextW(hwnd, buf, 256)
        if user32.IsWindowVisible(hwnd) and TITLE in buf.value.lower() and _process_name(hwnd) == PROCESS:
            found.append(hwnd)
        return True

    user32.EnumWindows(WNDENUMPROC(each), 0)
    if not found:
        raise WindowError("Clash of Clans is not open in Google Play Games. Open it and try again.")
    if len(found) > 1:
        raise WindowError("More than one Clash of Clans window is open. Keep only one.")
    return found[0]


def game_children(hwnd) -> list[int]:
    """The windows inside the frame that hold the game, in the order of GAME_CLASSES."""
    found = {}

    def each(child, _):
        buf = ctypes.create_unicode_buffer(256)
        user32.GetClassNameW(child, buf, 256)
        kind = next((c for c in GAME_CLASSES if buf.value.startswith(c)), None)
        if kind and user32.IsWindowVisible(child):
            found.setdefault(kind, child)
        return True

    user32.EnumChildWindows(hwnd, WNDENUMPROC(each), 0)
    return [found[kind] for kind in GAME_CLASSES if kind in found]


def keep_awake(yes: bool = True) -> None:
    """The PC does not go to sleep by itself for as long as the thread that called this runs, or until it calls this with
    `yes` = False. The screen may turn off."""
    kernel32.SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED * yes)


def stop_key_pressed() -> bool:
    return bool(user32.GetAsyncKeyState(VK_F8) & 0x8000)


def _pack(x: int, y: int) -> int:
    return ((y & 0xFFFF) << 16) | (x & 0xFFFF)


class GameWindow:
    def __init__(self):
        self.barred = False                     # the last picture had black bars around the game
        self._attach()

    def _attach(self) -> None:
        self.hwnd = find_window()
        children = game_children(self.hwnd)
        self.view = children[0] if children else self.hwnd      # its client area is exactly the game
        targets = [*children, self.hwnd]
        self.inputs = [(t, False) for t in targets] + [(t, True) for t in targets]    # (window, activate first)

    def switch_input(self) -> None:
        """The game does not react: try the next way of sending input."""
        self.inputs.append(self.inputs.pop(0))

    def back(self) -> bool:
        """The game can be seen again after an Unseen. Closed and opened again, it has a new window, and a moment later
        the window inside it."""
        try:
            if not user32.IsWindow(self.view) or self.view == self.hwnd:
                self._attach()
            return self.view != self.hwnd and bool(self._grab_once().any())
        except (Unseen, WindowError):
            return False

    def _client(self) -> tuple[int, int, int, int]:
        """The window of the game on the screen, without its frame: left, top, width, height."""
        if user32.IsIconic(self.hwnd):
            raise Unseen("The game window is minimized.")
        r, p = wintypes.RECT(), wintypes.POINT(0, 0)
        if not user32.GetClientRect(self.view, ctypes.byref(r)) or r.right <= 0 or r.bottom <= 0:
            raise Unseen("The game window was closed.")
        user32.ClientToScreen(self.view, ctypes.byref(p))
        return p.x, p.y, r.right, r.bottom

    def grab(self) -> np.ndarray:
        """BGR picture of the game, without the black bars that a window of another shape has."""
        for _ in range(4):
            image = self._grab_once()
            if image.any():
                self.barred = frame.barred(image)
                x, y, w, h = frame.inside(image.shape[1], image.shape[0], self.barred)
                return np.ascontiguousarray(image[y:y + h, x:x + w])
            time.sleep(0.25)
        raise Unseen("The game window shows only black.")

    def _grab_once(self) -> np.ndarray:
        left, top, cw, ch = self._client()
        r = wintypes.RECT()
        user32.GetWindowRect(self.hwnd, ctypes.byref(r))
        w, h = r.right - r.left, r.bottom - r.top
        dc = user32.GetWindowDC(self.hwnd)
        mem = gdi32.CreateCompatibleDC(dc)
        bmp = gdi32.CreateCompatibleBitmap(dc, w, h)
        old = gdi32.SelectObject(mem, bmp)
        try:
            drawn = user32.PrintWindow(self.hwnd, mem, PW_RENDERFULLCONTENT)
            gdi32.SelectObject(mem, old)            # GetDIBits needs the bitmap deselected
            header = BitmapInfoHeader(ctypes.sizeof(BitmapInfoHeader), w, -h, 1, 32, 0, 0, 0, 0, 0, 0)
            buf = np.zeros((h, w, 4), np.uint8)
            if drawn:
                gdi32.GetDIBits(mem, bmp, 0, h, buf.ctypes.data, ctypes.byref(header), 0)
        finally:
            gdi32.DeleteObject(bmp)
            gdi32.DeleteDC(mem)
            user32.ReleaseDC(self.hwnd, dc)
        x, y = max(0, left - r.left), max(0, top - r.top)   # the game can stick out of the frame by a pixel or two
        return buf[y:y + ch, x:x + cw, :3]

    def _post(self, message: int, wparam: int, lparam: int) -> None:
        if not user32.PostMessageW(self.inputs[0][0], message, wparam, lparam):
            raise WindowError("Windows refused the input to the game window. Was the game closed?")

    def _point(self, x: float, y: float) -> tuple[int, int]:
        """Fraction of the picture of the game -> client pixel of the window that takes the input."""
        left, top, w, h = self._client()
        bar_x, bar_y, w, h = frame.inside(w, h, self.barred)
        p = wintypes.POINT(0, 0)
        user32.ClientToScreen(self.inputs[0][0], ctypes.byref(p))
        return left - p.x + bar_x + round(x * w), top - p.y + bar_y + round(y * h)

    def _activate(self) -> None:
        """Tell the window it is active, without taking the keyboard focus from the player."""
        if self.inputs[0][1]:
            user32.PostMessageW(self.hwnd, WM_ACTIVATE, 1, 0)
            self._post(WM_ACTIVATE, 1, 0)

    def tap(self, x: float, y: float, hold: float = 0.05) -> None:
        px, py = self._point(x, y)
        self._activate()
        # The emulator ignores a press when the pointer has not moved since the last one, so arrive from beside it.
        self._post(WM_MOUSEMOVE, 0, _pack(px + 5, py))
        time.sleep(0.015)
        self._post(WM_MOUSEMOVE, 0, _pack(px, py))
        time.sleep(0.015)
        self._post(WM_LBUTTONDOWN, 1, _pack(px, py))
        time.sleep(hold)
        self._post(WM_LBUTTONUP, 0, _pack(px, py))

    def key(self, key: str) -> None:
        self._client()                              # or it is minimized
        self._activate()
        vk = VK_ESCAPE if key == BACK else ord(key.upper())
        down = 1 | (user32.MapVirtualKeyW(vk, 0) << 16)
        self._post(WM_KEYDOWN, vk, down)
        time.sleep(0.05)
        self._post(WM_KEYUP, vk, down | 0xC0000000)

    def drag(self, start, end, steps: int = 20) -> None:
        """Hold the button from one point to the other: scrolls a list."""
        (x0, y0), (x1, y1) = start, end
        points = [_pack(*self._point(x0 + (x1 - x0) * i / steps, y0 + (y1 - y0) * i / steps))
                  for i in range(steps + 1)]
        self._activate()
        self._post(WM_MOUSEMOVE, 0, points[0])
        time.sleep(0.02)
        self._post(WM_LBUTTONDOWN, 1, points[0])
        for point in points[1:]:
            time.sleep(0.02)
            self._post(WM_MOUSEMOVE, 1, point)
        time.sleep(0.15)                            # let go at rest, or the list keeps rolling
        self._post(WM_LBUTTONUP, 0, points[-1])

    def zoom_out(self) -> None:
        left, top, w, h = self._client()
        at = _pack(left + w // 2, top + h // 2)     # the wheel message uses screen coordinates
        for _ in range(15):
            self._post(WM_MOUSEWHEEL, (-120 & 0xFFFF) << 16, at)
            time.sleep(0.06)
