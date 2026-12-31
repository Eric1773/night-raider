"""A file from a server that does not always answer."""
import http.server
import threading
import time

import pytest

from cocfarm import web


@pytest.fixture
def server():
    class Slow(http.server.BaseHTTPRequestHandler):
        asked, hangs = 0, 0

        def do_GET(self):
            Slow.asked += 1
            if Slow.asked <= Slow.hangs:
                time.sleep(2)
                return
            self.send_response(200 if self.path == "/there" else 404)
            self.end_headers()
            for _ in range(4):                              # longer than PATIENCE all in all, but it goes on
                self.wfile.write(b"abc")
                self.wfile.flush()
                time.sleep(0.2)

        def log_message(self, *_):
            pass
    one = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Slow)
    threading.Thread(target=one.serve_forever, daemon=True).start()
    yield Slow, f"http://127.0.0.1:{one.server_port}"
    one.shutdown()


@pytest.mark.parametrize("hangs", [0, 1])
def test_a_server_that_hangs_gets_a_second_try(server, monkeypatch, hangs):
    monkeypatch.setattr(web, "PATIENCE", 0.5)
    slow, address = server
    slow.hangs = hangs
    assert web.get(address + "/there", 100) == b"abc" * 4 and slow.asked == hangs + 1


def test_says_why_there_is_no_file(server, monkeypatch):
    """Seen: Windows waited for ever, and no version could be installed until the app was closed."""
    monkeypatch.setattr(web, "PATIENCE", 0.5)
    slow, address = server
    with pytest.raises(OSError, match="404"):
        web.get(address + "/gone", 100)
    with pytest.raises(OSError, match="too large"):
        web.get(address + "/there", 5)
    slow.asked, slow.hangs = 0, 9
    with pytest.raises(OSError, match="in time"):
        web.get(address + "/there", 100)
