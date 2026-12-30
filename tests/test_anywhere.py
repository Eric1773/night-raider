"""The page for the browser of other devices: who gets in, what they can do, and the way there from the internet."""
import gzip
import hashlib
import http.client
import json
import re
import socket
import threading
import time
from pathlib import Path

import numpy as np
import pytest

from cocfarm import anywhere, farm, web
from cocfarm.anywhere import Desk, Refused, Server, Tunnel, right
from cocfarm.config import Config
from cocfarm.fields import SETTINGS

from .test_phone import until

KEY, PROGRAM = anywhere.new_key(), Path(__file__).with_name("fake_cloudflared.py")


class Working:
    """The app, which answers from a thread of its own."""

    def __init__(self, answer):
        self.server, self.over = Server(KEY, answer, 0), False
        self.thread = threading.Thread(target=self._work, daemon=True)
        self.thread.start()

    def _work(self):
        while not self.over:
            self.server.work()
            time.sleep(0.01)

    def ask(self, method="POST", path="/ask", body=b"{}", **headers):
        line = http.client.HTTPConnection("127.0.0.1", self.server.port, timeout=5)
        line.request(method, path, body, {"X-Key": KEY} | {name.replace("_", "-"): value for name, value in headers.items()})
        reply = line.getresponse()
        answer = reply.status, dict(reply.getheaders()), reply.read()
        line.close()
        return answer


@pytest.fixture
def working():
    heard = []

    def answer(asked):
        heard.append(asked)
        if asked.get("does") == "refuse":
            raise Refused("Not now.")
        return np.zeros((1080, 1920, 3), np.uint8) if asked.get("does") == "picture" else {"says": "well " * 200} | {1 / asked["zero"]: 0} \
            if "zero" in asked else {"says": "well " * 200}
    made = Working(answer)
    made.heard = heard
    yield made
    made.over = True
    made.server.end()


# --- who gets in ------------------------------------------------------------------------------------------------------
def test_nothing_without_the_key(working):
    for key in ("", KEY[:-1], KEY.swapcase(), "x" * 32, "\xe9"):
        status, _, told = working.ask(body=b'{"does": "stop all"}', X_Key=key)
        assert (status, json.loads(told)) == (401, {"problem": "This link does not work any more."})
    assert working.heard == []
    status, headers, page = working.ask("GET", "/")
    assert status == 200 and headers["Content-Type"].startswith("text/html") and KEY.encode() not in page
    assert "frame-ancestors 'none'" in headers["Content-Security-Policy"] and headers["X-Robots-Tag"].startswith("noindex")


def test_a_new_key_locks_out_the_old_one(working):
    assert working.ask()[0] == 200
    working.server.key = anywhere.new_key()
    assert working.ask()[0] == 401


@pytest.mark.parametrize("path", ["/config.json", "/../config.py", "/fonts/OFL.txt", "/%2e%2e/config.py", "//etc/passwd", "/ask"])
def test_gives_no_other_files(working, path):
    assert working.ask("GET", path)[0] == 404


def test_only_this_pc_reaches_the_server(working):
    assert working.server.http.server_address[0] == "127.0.0.1"


def test_the_key_cannot_be_guessed():
    made = {anywhere.new_key() for _ in range(50)}
    assert len(made) == 50 and all(anywhere.clean(one) == one for one in made)
    assert anywhere.clean("short") == anywhere.clean(None) == anywhere.clean("x" * 31 + "/") == ""


# --- questions and answers --------------------------------------------------------------------------------------------
def test_answers_the_page(working):
    status, headers, told = working.ask(body=b'{"does": "look", "number": 1}', Accept_Encoding="gzip")
    assert status == 200 and headers["Cache-Control"] == "no-store" and headers["Content-Encoding"] == "gzip"
    assert json.loads(gzip.decompress(told))["says"].startswith("well") and working.heard == [{"does": "look", "number": 1}]


def test_sends_a_small_picture(working):
    import cv2
    status, headers, picture = working.ask(body=b'{"does": "picture"}')
    assert status == 200 and headers["Content-Type"] == "image/jpeg"
    assert cv2.imdecode(np.frombuffer(picture, np.uint8), 1).shape == (540, 960, 3)


def test_survives_what_it_does_not_understand(working):
    assert working.ask(body=b"nonsense")[0] == 400
    assert working.ask(body=b"[1, 2]")[0] == 200                    # no question at all
    assert working.ask(body=b"")[0] == 404 and working.ask(body=b"x" * 20_000)[0] == 404
    assert json.loads(working.ask(body=b'{"does": "refuse"}')[2]) == {"problem": "Not now."}
    status, _, told = working.ask(body=b'{"zero": 0}')
    assert status == 409 and "ZeroDivisionError" in json.loads(told)["problem"]
    assert working.ask()[0] == 200


def test_does_nothing_that_the_page_has_given_up(monkeypatch):
    monkeypatch.setattr(anywhere, "ANSWERS", 0.1)
    heard = []
    server = Server(KEY, heard.append, 0)
    with pytest.raises(Refused, match="busy"):
        server.ask({"does": "start"})
    time.sleep(0.05)
    server.work()
    server.end()
    assert heard == []


# --- settings ---------------------------------------------------------------------------------------------------------
def test_every_setting_goes_through_as_it_is():
    plain = Config()
    for name, one in SETTINGS.items():
        assert right(name, one.of(plain))[name] == getattr(plain, name)
    assert right("min_gold", 700_000) == {"min_gold": 700_000, "min_elixir": 700_000}
    assert right("resume_minutes", True) == {"resume_minutes": 1} and right("resume_minutes", False) == {"resume_minutes": 0}
    json.dumps(anywhere.settings())


@pytest.mark.parametrize("name, value", [
    ("min_gold", -1), ("min_gold", 10 ** 9), ("min_gold", "5"), ("min_gold", True), ("min_gold", None), ("min_gold", float("nan")),
    ("walls", 1), ("deploy", "nowhere"), ("plan", []), ("daily", True), ("order", "walls"), ("spells", True),
    ("deploy", "one_side"), ("resume_minutes", 5), ("builder", "only"), ("goal", 5), ("discord", "x"), (None, 1), ("__class__", 1)])
def test_refuses_what_no_field_would_take(name, value):
    with pytest.raises(Refused):
        right(name, value)


# --- the way there ----------------------------------------------------------------------------------------------------
@pytest.fixture
def port():
    """Two free ones, one after the other."""
    while True:
        with socket.socket() as first, socket.socket() as second:
            first.bind(("127.0.0.1", 0))
            try:
                second.bind(("127.0.0.1", first.getsockname()[1] + 1))
                return first.getsockname()[1]
            except (OSError, OverflowError):
                pass


@pytest.fixture
def quick(monkeypatch):
    monkeypatch.setattr(Tunnel, "CHECKSUM", hashlib.sha256(PROGRAM.read_bytes()).hexdigest())
    monkeypatch.setattr(Tunnel, "LOOKS", (0.05, 0.05))
    monkeypatch.setattr(Tunnel, "PAUSES", (0.05,))


def program(asked):
    def get(address, most, follow=False):
        asked.append((address, follow))
        return PROGRAM.read_bytes()
    return get


def test_gets_an_address_and_keeps_it_over_an_update(tmp_path, port, quick):
    asked = []
    first = Tunnel(tmp_path, port, program(asked))
    until(lambda: first.address)
    assert re.fullmatch(r"https://night-raid-\d+\.trycloudflare\.com", first.address) and first.state == "Connected."
    assert asked == [(Tunnel.SOURCE, True)]
    first.leave()                                                   # the app closes for a new version
    second = Tunnel(tmp_path, port, program(asked))
    until(lambda: second.address)
    assert second.address == first.address and second.process is None and len(asked) == 1
    second.end()                                                    # the player has switched it off
    until(lambda: first.process.poll() is not None)
    assert second.address == ""


def test_starts_again_when_the_program_ends(tmp_path, port, quick):
    tunnel = Tunnel(tmp_path, port, program([]))
    until(lambda: tunnel.address)
    before = tunnel.address
    tunnel.process.kill()
    until(lambda: tunnel.address not in ("", before))
    process = tunnel.process
    tunnel.end()
    assert process.poll() is not None


def test_does_not_run_another_program(tmp_path, port, quick):
    tunnel = Tunnel(tmp_path, port, lambda *_, **__: b"#!/bin/sh\necho no")
    until(lambda: tunnel.problem)
    assert "wrong checksum" in tunnel.state and tunnel.process is None and not tunnel.program.exists()
    tunnel.end()


def test_says_when_there_is_no_connection(tmp_path, port, quick):
    def get(*_, **__):
        raise OSError("no connection (error 12007)")
    tunnel = Tunnel(tmp_path, port, get)
    until(lambda: tunnel.problem)
    assert tunnel.state == "No connection: no connection (error 12007). I try again." or "error 12007" in tunnel.state
    tunnel.end()


def test_a_download_may_be_sent_on_only_when_asked():
    assert "follow" in web.get.__code__.co_varnames and web.STAY == 0x00200000


# --- accounts ---------------------------------------------------------------------------------------------------------
def test_an_account_that_is_gone():
    desk = Desk([])
    with pytest.raises(Refused, match="not open any more"):
        desk({"does": "start", "number": 3})
    assert farm and not desk.looked
