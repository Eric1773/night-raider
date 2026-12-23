"""Reports in Discord. A made-up Discord takes them here, and it can also behave badly."""
import http.server
import json
import threading
import time
from types import SimpleNamespace

import pytest

from cocfarm import history, reports, web

ADDRESS = "https://discord.com/api/webhooks/123456789012345678/" + "aB3_-" * 13
BOT = SimpleNamespace(gold=34_936_394, elixir=36_103_115, dark=238_788, attacks=33, skipped=1, walls_built=6,
                      upgrades_started=2, idle=0, stored=(20_604_244, 21_735_412), account=SimpleNamespace(level=174))


class Discord:
    """Keeps the messages of a channel. `answers`: what it says instead of taking the next messages."""

    def __init__(self, *answers):
        self.messages, self.asked, self.answers = {}, [], list(answers)

    def send(self, method, address, data):
        self.asked.append((method, address.removeprefix(ADDRESS)))
        if self.answers and (answer := self.answers.pop(0)):
            if isinstance(answer, Exception):
                raise answer
            return answer
        if method == "POST":
            number = str(len(self.asked))
            self.messages[number] = data
            return (200, {"id": number}) if address.endswith("wait=true") else (204, {})
        number = address.rsplit("/", 1)[1]
        if number not in self.messages:
            return 404, {"code": 10008, "message": "Unknown Message"}
        self.messages[number] = data
        return 200, {"id": number}


def until(condition):
    end = time.time() + 5
    while not condition() and time.time() < end:
        time.sleep(0.01)
    assert condition()


def start(discord, log=lambda text: None):
    return reports.Reports(ADDRESS, log, discord.send, pause=0.01, again=0.02)


def said(message):
    return message.get("content") or message["embeds"][0]["description"]


def test_only_takes_the_address_of_a_webhook():
    assert reports.clean(f" {ADDRESS}/\n") == ADDRESS
    assert reports.clean(ADDRESS.replace("discord.com/api", "ptb.discordapp.com/api/v10")) == ADDRESS
    for wrong in ("", "https://discord.com/channels/1/2", ADDRESS[:80], ADDRESS.replace("discord.com", "discord.com.evil.net"),
                  ADDRESS.replace("https", "http"), ADDRESS + "?thread_id=1"):
        assert reports.clean(wrong) == ""


def test_one_message_is_kept_up_to_date_and_a_call_is_a_new_one():
    discord = Discord()
    sent = start(discord)
    sent.show(reports.card(BOT, 0, "Attacking.", 5))
    until(lambda: discord.messages)
    sent.show(reports.card(BOT, 0, "Battle 33 over.", 9))
    until(lambda: "Battle 33" in said(discord.messages["1"]))
    sent.call("Reached the time limit.")
    sent.show(reports.card(BOT, 0, "Reached the time limit.", 12, reports.STOPPED))
    sent.end()
    sent.worker.join(5)
    assert not sent.worker.is_alive() and len(discord.messages) == 2
    kept, called = discord.messages.values()
    assert kept["embeds"][0]["title"] == "Stopped, level 174" and called["content"] == "Reached the time limit."
    text = said(kept)
    assert "**34,936,394** gold" in text and "\n**238,788** dark elixir\n" in text
    assert "33 attacks, 1 base skipped, 6 walls upgraded, 2 other upgrades" in text and "<t:12:R>" in text
    assert "20,604,244 gold, 21,735,412 elixir" in text and kept["allowed_mentions"] == {"parse": []}


def test_goes_on_after_a_broken_connection_and_says_so_once():
    discord, log = Discord(OSError("no connection (error 12029)"), OSError("no connection (error 12029)"), (500, {})), []
    sent = start(discord, log.append)
    sent.call("The game window is minimized.")
    until(lambda: discord.messages)
    assert len(log) == 1 and "12029" in log[0]


def test_writes_a_new_message_when_the_player_deleted_it_and_slows_down_when_asked():
    discord = Discord()
    sent = start(discord)
    sent.show(reports.card(BOT, 0, "One.", 1))
    until(lambda: discord.messages)
    discord.messages.clear()
    discord.answers = [None, (429, {"retry_after": 0.02})]
    sent.show(reports.card(BOT, 0, "Two.", 2))
    until(lambda: discord.messages)
    assert "Two." in said(*discord.messages.values())


def test_gives_up_when_the_webhook_is_gone():
    discord, log = Discord((404, {"code": 10015})), []
    sent = start(discord, log.append)
    sent.call("One.")
    sent.worker.join(5)
    assert not sent.worker.is_alive() and log == ["No more reports: Discord does not know this address any more."]


@pytest.fixture
def server():
    asked = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            asked.append((self.command, self.path, self.headers["Content-Type"], self.headers["User-Agent"],
                          json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
            answer = b'{"id": "7"}' if "missing" not in self.path else b'{"code": 10008}'
            self.send_response(200 if "missing" not in self.path else 404)
            self.send_header("Content-Length", str(len(answer)))
            self.end_headers()
            self.wfile.write(answer)

        do_PATCH = do_POST

        def log_message(self, *_):
            pass

    made = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=made.serve_forever, daemon=True).start()
    made.asked, made.address = asked, f"http://127.0.0.1:{made.server_port}"
    yield made
    made.shutdown()


def test_asks_a_server(server):
    assert web.request("POST", server.address + "/a?wait=true", {"content": "Gold: 5 – ok"}) == (200, {"id": "7"})
    assert web.request("PATCH", server.address + "/missing", {}) == (404, {"code": 10008})
    first, second = server.asked
    assert first == ("POST", "/a?wait=true", "application/json", web.AGENT, {"content": "Gold: 5 – ok"})
    assert second[:2] == ("PATCH", "/missing")
    server.shutdown()
    server.server_close()
    with pytest.raises(OSError):
        web.request("POST", server.address, {})


def test_the_last_report_has_the_sums_of_all_runs():
    ever = history.Sum(gold=1_500_000_000, elixir=990_000_000, attacks=1_383, walls=412)
    text = reports.card(BOT, 0, "Reached the time limit.", 12, reports.STOPPED, ever)["embeds"][0]["description"]
    assert "In all runs: 2.49 billion loot, 1,383 attacks, 412 walls upgraded" in text
    first = history.Sum(attacks=BOT.attacks)                    # this was the first run: they would be the same numbers
    assert "In all runs" not in reports.card(BOT, 0, "Stopped by you.", 12, reports.STOPPED, first)["embeds"][0]["description"]


def test_the_loot_an_hour_comes_after_ten_minutes(monkeypatch):
    def text(now):
        return said(reports.card(BOT, 0, "Attacking.", now))

    assert "Loot an hour: 53.3 million" in text(4800) and "an hour" not in text(500)
    monkeypatch.setattr(BOT, "idle", 3600)                      # it took a break because the storages were full
    assert "Loot an hour: 53.3 million" in text(4800 + 3600) and "an hour" not in text(3600 + 500)
