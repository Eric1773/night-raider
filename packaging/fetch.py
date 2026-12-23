"""Downloads the libraries of the app while the small installer runs.

    python fetch.py PARTS.json FOLDER

PARTS.json (written by parts.py) says where on the Python package server each file is and which SHA-256 it has. A file
that is already there and right stays as it is: after a broken download the installer goes on where it was, and an
update downloads only what is new. It prints plain lines, which the installer shows."""
import contextlib
import ctypes
import hashlib
import json
import os
import pathlib
import sys
import time
import zlib
from ctypes import wintypes

TRIES = 4                                    # in a row without a byte
GAP = 300_000                                # so much that nobody needs is cheaper than one more request
PIECE = 1 << 18
MB = 1_000_000


class Reply:
    """The answer of a server. Windows itself asks for it (WinINet): it knows the proxy and the certificates of this PC,
    and so the installer needs no encryption library of its own."""
    net = session = None
    QUIET = 0x80000000 | 0x04000000 | 0x00400000 | 0x00080000 | 0x00000200    # no cache, no cookies, no windows

    def __init__(self, url, first, last):
        if not Reply.session:
            Reply.start()
        ask = f'Range: bytes={first}-{last}'
        self.handle = self.sure(self.net.InternetOpenUrlW(self.session, url, ask, len(ask), self.QUIET, None))
        status, size = wintypes.DWORD(), wintypes.DWORD(4)
        try:
            self.sure(self.net.HttpQueryInfoW(self.handle, 19 | 0x20000000, ctypes.byref(status), ctypes.byref(size), None))
            if status.value not in (200, 206):
                raise OSError(f'the server answered with {status.value}')
        except OSError:
            self.close()
            raise
        self.status, self.room = status.value, ctypes.create_string_buffer(PIECE)

    @classmethod
    def start(cls):
        cls.net = net = ctypes.WinDLL('wininet', use_last_error=True)
        handle, text, number, any_ = wintypes.HANDLE, wintypes.LPCWSTR, wintypes.DWORD, ctypes.c_void_p
        for name, gives, takes in (('InternetOpenW', handle, (text, number, text, text, number)),
                                   ('InternetSetOptionW', wintypes.BOOL, (handle, number, any_, number)),
                                   ('InternetOpenUrlW', handle, (handle, text, text, number, number, any_)),
                                   ('HttpQueryInfoW', wintypes.BOOL, (handle, number, any_, any_, any_)),
                                   ('InternetReadFile', wintypes.BOOL, (handle, any_, number, any_)),
                                   ('InternetCloseHandle', wintypes.BOOL, (handle,))):
            getattr(net, name).restype, getattr(net, name).argtypes = gives, takes
        cls.session = cls.sure(net.InternetOpenW('NightRaider-Setup', 0, None, None, 0))
        for option in 2, 5, 6:                             # half a minute to connect, to send and to receive
            net.InternetSetOptionW(cls.session, option, ctypes.byref(number(30_000)), 4)

    @staticmethod
    def sure(result):
        if not result:
            raise OSError(f'Windows could not reach the server (error {ctypes.get_last_error()})')
        return result

    def read(self, most):
        got = wintypes.DWORD()
        self.sure(self.net.InternetReadFile(self.handle, self.room, min(most, PIECE), ctypes.byref(got)))
        return ctypes.string_at(self.room, got.value)

    def close(self):
        self.net.InternetCloseHandle(self.handle)


class Bytes:
    """The bytes from start to end of a file on the server. When the connection breaks it goes on where it was."""

    def __init__(self, url, start, end):
        self.url, self.at, self.end = url, start, end
        self.reply, self.failed = None, 0

    def close(self):
        if self.reply:
            self.reply.close()
            self.reply = None

    def connect(self):
        self.reply = Reply(self.url, self.at, self.end - 1)
        if self.reply.status != 206:                       # it sends the whole file: leave out what comes before
            left = self.at
            while left:
                piece = self.reply.read(min(left, PIECE))
                if not piece:
                    raise ConnectionError('the connection ended')
                left -= len(piece)

    def read(self, most):
        """The next bytes, at least one."""
        while True:
            try:
                if self.reply is None:
                    self.connect()
                piece = self.reply.read(min(most, PIECE, self.end - self.at))
                if not piece:
                    raise ConnectionError('the connection ended')
                self.at, self.failed = self.at + len(piece), 0
                return piece
            except OSError as problem:
                self.close()
                self.failed += 1
                if self.failed == TRIES:
                    raise
                print(f'Trying again: {problem}', flush=True)
                time.sleep(2 ** self.failed)

    def skip(self, to):
        while self.at < to:
            self.read(to - self.at)


def digest(path):
    with open(path, 'rb') as file:
        return hashlib.file_digest(file, 'sha256').hexdigest()


def there(path, size, sha):
    return path.is_file() and path.stat().st_size == size and digest(path) == sha


def put(new, path):
    """Moves a finished file to its place. For a moment Windows may still be looking through it for viruses."""
    for left in range(20, -1, -1):
        try:
            return os.replace(new, path)
        except PermissionError:
            if not left:
                raise
            time.sleep(0.5)


def save(source, path, packed, method, sha, count):
    """Unpacks the next file and puts it in its place once it is complete and right."""
    path.parent.mkdir(parents=True, exist_ok=True)
    new = path.with_name(path.name + '.new')
    seen, unpack = hashlib.sha256(), zlib.decompressobj(-15) if method else None
    end = source.at + packed
    with open(new, 'wb') as file:
        while source.at < end:
            piece = source.read(end - source.at)
            count(len(piece))
            piece = unpack.decompress(piece) if unpack else piece
            seen.update(piece)
            file.write(piece)
        if unpack:
            rest = unpack.flush()
            seen.update(rest)
            file.write(rest)
    if seen.hexdigest() != sha:
        new.unlink()
        raise ValueError(f'{path.name} did not arrive as it should')
    put(new, path)


def fetch(packages, folder, say=lambda text: print(text, flush=True)):
    missing = [(p, [f for f in p['files'] if not there(folder / f[0], f[4], f[5])]) for p in packages]
    total = sum(f[2] for _, files in missing for f in files)
    if not any(files for _, files in missing):
        return say('All parts are already on this PC.')
    say(f'Downloading {total / MB:.0f} MB from the Python package server')
    done = told = 0

    def count(new):
        nonlocal done, told
        done += new
        if done - told >= total / 20 or done == total:
            told = done
            say(f'{done / MB:.0f} of {total / MB:.0f} MB')

    for package, files in missing:
        while files:
            near, end = 0, files[0][1]                     # files that lie close together come with one request
            while near < len(files) and files[near][1] - end <= GAP:
                end = files[near][1] + files[near][2]
                near += 1
            with contextlib.closing(Bytes(package['url'], files[0][1], end)) as source:
                for name, start, packed, method, _, sha in files[:near]:
                    source.skip(start)
                    save(source, folder / name, packed, method, sha, count)
            files = files[near:]


def tidy(packages, folder):
    """Removes what an older version of the app needed and this one does not."""
    names = {folder / f[0] for p in packages for f in p['files']}
    for path in folder.rglob('*'):
        if path.is_file() and path not in names and '__pycache__' not in path.parts and folder / 'cocfarm' not in path.parents:
            path.unlink()


def main():
    sys.stdout.reconfigure(errors='replace')               # Windows may explain a problem in any language
    parts, folder = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
    try:
        packages = json.loads(parts.read_text('utf-8'))['packages']
        fetch(packages, folder)
        tidy(packages, folder)
    except (OSError, ValueError, zlib.error) as problem:
        print(f'This did not work: {problem}', flush=True)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
