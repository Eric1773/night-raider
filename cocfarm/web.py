"""One request to a server. Windows itself sends it (WinINet): it knows the proxy and the certificates of this PC, and so
the app needs no encryption library of its own."""
import ctypes
import json
import sys
import urllib.error
import urllib.request
from ctypes import wintypes
from urllib.parse import urlsplit

from . import NAME, VERSION

AGENT = f"{NAME.replace(' ', '')}/{VERSION}"
TIMEOUT = 20                                # seconds to connect, to send and to receive
HTTP, STATUS_AS_NUMBER = 3, 19 | 0x20000000
QUIET = 0x80000000 | 0x04000000 | 0x00200000 | 0x00080000 | 0x00000200      # no cache, redirects, cookies or windows
SECURE = 0x00800000
TIMEOUTS = 2, 5, 6                          # the options of WinINet for connecting, sending and receiving


def request(method: str, address: str, data: dict) -> tuple[int, dict]:
    """Sends data as JSON. Returns the status and the answer. An OSError says that there is no connection."""
    status, answer = (_windows if sys.platform == "win32" else _python)(method, address, json.dumps(data).encode())
    try:
        return status, json.loads(answer or b"{}")
    except ValueError:
        return status, {}


def _python(method, address, body):
    ask = urllib.request.Request(address, body, {"Content-Type": "application/json", "User-Agent": AGENT}, method=method)
    try:
        with urllib.request.urlopen(ask, timeout=TIMEOUT) as reply:
            return reply.status, reply.read()
    except urllib.error.HTTPError as refused:
        return refused.code, refused.read()


def _windows(method, address, body):
    parts, handles = urlsplit(address), []
    secure = parts.scheme == "https"
    net = ctypes.WinDLL("wininet", use_last_error=True)
    handle, text, number, any_ = wintypes.HANDLE, wintypes.LPCWSTR, wintypes.DWORD, ctypes.c_void_p
    for name, gives, takes in (
            ("InternetOpenW", handle, (text, number, text, text, number)),
            ("InternetSetOptionW", wintypes.BOOL, (handle, number, any_, number)),
            ("InternetConnectW", handle, (handle, text, wintypes.WORD, text, text, number, number, any_)),
            ("HttpOpenRequestW", handle, (handle, text, text, text, text, any_, number, any_)),
            ("HttpSendRequestW", wintypes.BOOL, (handle, text, number, ctypes.c_char_p, number)),
            ("HttpQueryInfoW", wintypes.BOOL, (handle, number, any_, any_, any_)),
            ("InternetReadFile", wintypes.BOOL, (handle, any_, number, any_)),
            ("InternetCloseHandle", wintypes.BOOL, (handle,))):
        getattr(net, name).restype, getattr(net, name).argtypes = gives, takes

    def sure(result):
        if not result:
            raise OSError(f"no connection (error {ctypes.get_last_error()})")
        return result

    try:
        handles.append(sure(net.InternetOpenW(AGENT, 0, None, None, 0)))
        for option in TIMEOUTS:
            net.InternetSetOptionW(handles[0], option, ctypes.byref(number(TIMEOUT * 1000)), 4)
        port = parts.port or (443 if secure else 80)
        handles.append(sure(net.InternetConnectW(handles[0], parts.hostname, port, None, None, HTTP, 0, None)))
        path = parts.path + "?" * bool(parts.query) + parts.query
        handles.append(sure(net.HttpOpenRequestW(handles[1], method, path, None, None, None, QUIET | SECURE * secure, None)))
        kind = "Content-Type: application/json\r\n"
        sure(net.HttpSendRequestW(handles[2], kind, len(kind), body, len(body)))
        status, size, got = number(), number(4), number()
        sure(net.HttpQueryInfoW(handles[2], STATUS_AS_NUMBER, ctypes.byref(status), ctypes.byref(size), None))
        answer, room = b"", ctypes.create_string_buffer(8192)
        while sure(net.InternetReadFile(handles[2], room, len(room), ctypes.byref(got))) and got.value:
            answer += room.raw[:got.value]
        return status.value, answer
    finally:
        for each in reversed(handles):
            net.InternetCloseHandle(each)
