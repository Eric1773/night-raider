"""One request to a server. Windows itself sends it (WinINet): it knows the proxy and the certificates of this PC, and so
the app needs no encryption library of its own."""
import ctypes
import http.client
import json
import sys
import threading
import urllib.error
import urllib.request
from collections.abc import Iterator
from contextlib import contextmanager
from ctypes import wintypes
from urllib.parse import urlsplit

from . import NAME, VERSION

AGENT = f"{NAME.replace(' ', '')}/{VERSION}"
TIMEOUT = 20                                # seconds to connect, to send and to receive
PATIENCE, TRIES = 30, 2                     # seconds in which more of a file has to come, and how often it asks for one
SILENCE = 120                               # seconds without a new line until a connection counts as lost
HTTP, STATUS_AS_NUMBER = 3, 19 | 0x20000000
QUIET = 0x80000000 | 0x04000000 | 0x00080000 | 0x00000200       # no cache, cookies or windows
STAY = 0x00200000                           # no redirects
SECURE = 0x00800000
TIMEOUTS = 2, 5, 6                          # the options of WinINet for connecting, sending and receiving


def request(method: str, address: str, data: dict) -> tuple[int, dict]:
    """Sends data as JSON. Returns the status and the answer. An OSError says that there is no connection."""
    with _open(method, address, json.dumps(data).encode(), TIMEOUT) as (status, pieces):
        answer = b"".join(pieces)
    try:
        return status, json.loads(answer or b"{}")
    except ValueError:
        return status, {}


def lines(address: str) -> Iterator[str]:
    """The lines of an answer that goes on and on, each one as soon as it is there. An OSError says that the connection is
    lost, or that the server refuses."""
    with _open("GET", address, None, SILENCE) as (status, pieces):
        if status != 200:
            raise OSError(f"the server answered with {status}")
        rest = b""
        for piece in pieces:
            *whole, rest = (rest + piece).split(b"\n")
            yield from (line.decode("utf-8", "replace") for line in whole if line.strip())


def get(address: str, most: int, follow: bool = False) -> bytes:
    """A file of no more than so many bytes. An OSError says why there is none. `follow`: the server may send me on to another
    one, which is only fine for a file whose checksum I know. Windows can wait for ever although it was told how long, so nobody
    waits for it longer than PATIENCE, and there is a second try."""
    for _ in range(TRIES):
        whole, ended, there = bytearray(), [], -1

        def ask(whole=whole, ended=ended):
            try:
                with _open("GET", address, None, TIMEOUT, follow) as (status, pieces):
                    if status != 200:
                        raise OSError(f"the server answered with {status}")
                    for piece in pieces:
                        whole.extend(piece)
                        if len(whole) > most:
                            raise OSError("the file is too large")
                ended.append(None)
            except Exception as problem:
                ended.append(problem)

        asking = threading.Thread(target=ask, daemon=True)
        asking.start()
        while asking.is_alive() and len(whole) > there:         # as long as more of it comes
            there = len(whole)
            asking.join(PATIENCE)
        if ended:
            if ended[0]:
                raise ended[0]
            return bytes(whole)
    raise OSError("the server did not answer in time")


@contextmanager
def _open(method, address, body, timeout, follow=False):
    """(the status, what comes piece by piece)"""
    if sys.platform == "win32":
        with _windows(method, address, body, timeout, follow) as reply:
            yield reply
        return
    ask = urllib.request.Request(address, body, {"Content-Type": "application/json", "User-Agent": AGENT}, method=method)
    try:
        reply = urllib.request.urlopen(ask, timeout=timeout)
    except urllib.error.HTTPError as refused:
        reply = refused
    try:
        with reply:
            yield reply.status, iter(lambda: reply.read1(8192), b"")
    except http.client.HTTPException as lost:
        raise OSError("the connection was lost") from lost


@contextmanager
def _windows(method, address, body, timeout, follow):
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
            ("InternetQueryDataAvailable", wintypes.BOOL, (handle, any_, number, any_)),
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
            net.InternetSetOptionW(handles[0], option, ctypes.byref(number(timeout * 1000)), 4)
        port = parts.port or (443 if secure else 80)
        handles.append(sure(net.InternetConnectW(handles[0], parts.hostname, port, None, None, HTTP, 0, None)))
        path = parts.path + "?" * bool(parts.query) + parts.query
        handles.append(sure(net.HttpOpenRequestW(handles[1], method, path, None, None, None, QUIET | SECURE * secure | STAY * (not follow), None)))
        kind = "Content-Type: application/json\r\n"
        sure(net.HttpSendRequestW(handles[2], kind, len(kind), body, len(body or b"")))
        status, size = number(), number(4)
        sure(net.HttpQueryInfoW(handles[2], STATUS_AS_NUMBER, ctypes.byref(status), ctypes.byref(size), None))

        def pieces():
            room, there, got = ctypes.create_string_buffer(8192), number(), number()
            while sure(net.InternetQueryDataAvailable(handles[2], ctypes.byref(there), 0, None)) and there.value and sure(
                    net.InternetReadFile(handles[2], room, min(there.value, len(room)), ctypes.byref(got))) and got.value:
                yield room.raw[:got.value]
        yield status.value, pieces()
    finally:
        for each in reversed(handles):
            net.InternetCloseHandle(each)
