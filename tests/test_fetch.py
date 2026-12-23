"""The small installer gets the libraries from a server: here a made-up one that can also behave badly."""
import hashlib
import http.client
import http.server
import importlib.util
import io
import json
import pathlib
import sys
import threading
import urllib.request
import zipfile

import pytest

spec = importlib.util.spec_from_file_location('fetch', pathlib.Path(__file__).parents[1] / 'packaging' / 'fetch.py')
fetch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fetch)


class Reply:
    """Stands in for the one that asks through Windows, where there is no Windows."""

    def __init__(self, url, first, last):
        self.reply = urllib.request.urlopen(urllib.request.Request(url, headers={'Range': f'bytes={first}-{last}'}), timeout=5)
        self.status, self.close = self.reply.status, self.reply.close

    def read(self, most):
        try:
            return self.reply.read(most)
        except http.client.HTTPException as problem:
            raise OSError(problem) from problem


if sys.platform != 'win32':
    fetch.Reply = Reply

FILES = {'lib/one.py': b'one = 1\n' * 50, 'lib/empty.py': b'', 'lib/large.dll': bytes(range(256)) * 4000,
         'lib/unused.dll': bytes(range(255, -1, -1)) * 3000, 'other/two.py': b'two = 2\n' * 9000}


@pytest.fixture
def server(monkeypatch):
    """A package with FILES on a server, and the list that parts.py would write for it."""
    packed = io.BytesIO()
    with zipfile.ZipFile(packed, 'w', zipfile.ZIP_DEFLATED) as z:
        for name, data in FILES.items():
            z.writestr(name, data, zipfile.ZIP_STORED if name.endswith('unused.dll') else zipfile.ZIP_DEFLATED)
    data = packed.getvalue()
    files = []
    for info in zipfile.ZipFile(packed).infolist():
        if 'unused' not in info.filename:
            start = info.header_offset + 30 + len(info.filename)
            files.append([info.filename, start, info.compress_size, info.compress_type, info.file_size,
                          hashlib.sha256(FILES[info.filename]).hexdigest()])
    asked, manners = [], {'ranges': True, 'break after': None}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            asked.append(self.headers['Range'])
            first, last = (int(n) for n in self.headers['Range'][6:].split('-'))
            body = data[first:last + 1] if manners['ranges'] else data
            self.send_response(206 if manners['ranges'] else 200)
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body[:manners['break after']])
            self.close_connection = True

        def log_message(self, *_):
            pass

    monkeypatch.setattr(fetch.time, 'sleep', lambda _: None)
    monkeypatch.setattr(fetch, 'GAP', 1000)
    with http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler) as httpd:
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        yield [{'name': 'lib 1.0', 'url': f'http://127.0.0.1:{httpd.server_port}/lib.whl', 'files': files}], asked, manners
        httpd.shutdown()


def get(packages, folder):
    lines = []
    fetch.fetch(packages, folder, lines.append)
    return lines


def complete(folder):
    return all((folder / n).read_bytes() == d for n, d in FILES.items() if 'unused' not in n) and not list(folder.rglob('*.new'))


def test_downloads_only_what_is_missing(server, tmp_path):
    packages, asked, _ = server
    lines = get(packages, tmp_path)
    assert complete(tmp_path) and not (tmp_path / 'lib/unused.dll').exists()
    assert len(asked) == 2                                   # one before the file that nobody needs and one behind it
    assert lines[0].startswith('Downloading') and 'of' in lines[-1]
    asked.clear()
    assert get(packages, tmp_path) == ['All parts are already on this PC.'] and not asked
    (tmp_path / 'other/two.py').write_bytes(b'something else')
    get(packages, tmp_path)
    assert complete(tmp_path) and len(asked) == 1


def test_goes_on_when_the_connection_breaks(server, tmp_path):
    packages, asked, manners = server
    manners['break after'] = 700
    get(packages, tmp_path)
    assert complete(tmp_path) and len(asked) > 3


def test_works_with_a_server_that_sends_everything(server, tmp_path):
    packages, _, manners = server
    manners['ranges'] = False
    get(packages, tmp_path)
    assert complete(tmp_path)


def test_gives_up_without_a_connection(server, tmp_path, monkeypatch, capsys):
    packages, asked, manners = server
    manners['break after'] = 0
    (tmp_path / 'parts.json').write_text(json.dumps({'packages': packages}))
    monkeypatch.setattr(sys, 'argv', ['fetch.py', str(tmp_path / 'parts.json'), str(tmp_path / 'app')])
    assert fetch.main() == 1
    assert len(asked) == fetch.TRIES and 'This did not work' in capsys.readouterr().out


def test_keeps_no_file_with_other_contents(server, tmp_path):
    packages, _, _ = server
    packages[0]['files'][0][5] = '0' * 64
    with pytest.raises(ValueError):
        get(packages, tmp_path)
    assert not list(tmp_path.rglob('*.*'))


def test_waits_for_a_file_that_windows_holds(server, tmp_path, monkeypatch):
    packages, _, _ = server
    replace, refused = fetch.os.replace, []

    def held(new, path):
        if len(refused) < 3:
            refused.append(path)
            raise PermissionError(13, 'The process cannot access the file')
        replace(new, path)

    monkeypatch.setattr(fetch.os, 'replace', held)
    get(packages, tmp_path)
    assert complete(tmp_path) and len(refused) == 3


def test_removes_what_an_older_version_left(server, tmp_path):
    packages, _, _ = server
    get(packages, tmp_path)
    for name in 'lib/gone.py', 'cocfarm/bot.py', 'lib/__pycache__/one.pyc':
        (tmp_path / name).parent.mkdir(exist_ok=True)
        (tmp_path / name).write_text('x')
    fetch.tidy(packages, tmp_path)
    assert complete(tmp_path) and not (tmp_path / 'lib/gone.py').exists()
    assert (tmp_path / 'cocfarm/bot.py').exists() and (tmp_path / 'lib/__pycache__/one.pyc').exists()
