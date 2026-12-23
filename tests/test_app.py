import os
import time
from contextlib import nullcontext
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest

from cocfarm import config, session, ui, web
from cocfarm.screen import Word
from cocfarm.stop import Unseen
from cocfarm.ui import Window, create_app


class StillGame:
    """Always the village; only counts taps."""
    taps, turn = 0, nullcontext()

    def grab(self):
        return np.zeros((90, 160, 3), np.uint8)

    def switch_input(self):
        pass

    def tap(self, x, y):
        self.taps += 1


class HomeReader:
    """The village of the account that is open, with its storages. Its parts are read on their own."""
    player = "42", "Night Raider"

    def words(self, image):
        level, name = self.player
        if image.shape[0] < 20:                         # the corner with the player
            return [Word(level, 0.08, 0.3), Word(name, 0.4, 0.5, 0.3), Word("Our Clan", 0.4, 0.68, 0.3)]
        return [Word("Battle", 0.07, 0.9), Word("1 000", 0.5, 0.1), Word("2 000", 0.5, 0.2)]

    def line(self, image, sure=0.8):
        """The storages are at the right, the level of the player at the left."""
        return self.player[0] if image.shape[1] < 60 else "1 000"


@pytest.fixture(scope="module")
def app():
    return create_app()


@pytest.fixture
def window(app, tmp_path, monkeypatch):
    monkeypatch.setattr(config.Config.save, "__defaults__", (tmp_path / "config.json",))
    monkeypatch.setattr(session, "DATA", tmp_path)
    monkeypatch.setattr(ui, "DATA", tmp_path)
    game = StillGame()
    made = Window(session.Session(lambda find: (game, lambda: False), HomeReader), config.Config(walls=False, collect=False, keep_trying=False))
    made.game = game
    yield made
    made.close()


def until(window, condition):
    end = time.time() + 5
    window.refresh()
    while not condition() and time.time() < end:
        time.sleep(0.02)
        window.refresh()
    assert condition()
    window.refresh()


def test_start_saves_the_settings_and_new_ones_count_at_once(window, tmp_path):
    gold = window.fields["min_gold"]
    gold.setValue(750_000)
    window.start.click()
    until(window, lambda: window.game.taps > 0)
    assert config.Config.load(tmp_path / "config.json").min_gold == 750_000 and window.start.text() == "Stop"
    gold.setValue(1_250_000)
    gold.editingFinished.emit()                         # as when the player goes on to something else
    window.fields["spells"].click()
    window.fields["loot_rule"].buttons()[1].click()
    cfg = window.session.bot.cfg
    assert (cfg.min_gold, cfg.spells, cfg.loot_rule) == (1_250_000, False, "both")
    assert config.Config.load(tmp_path / "config.json") == cfg
    window.start.click()
    until(window, lambda: not window.session.busy)
    assert window.start.text() == "Start farming" and "Stopped by you." in window.activity.toPlainText()


def test_stops_after_the_battle(window):
    assert window.soon.isHidden() and not window.check.isHidden()
    window.start.click()
    until(window, lambda: window.game.taps > 0)
    assert not window.soon.isHidden() and window.check.isHidden() and window.status.text() == "Farming"
    window.soon.click()
    window.refresh()
    assert window.soon.isChecked() and window.status.text() == "Farming, until this battle is over"
    window.soon.click()                                 # the player thinks again
    window.refresh()
    assert not window.soon.isChecked() and not window.session.bot.enough
    window.soon.click()                                 # nothing is attacked here, so it is as if the battle was over
    until(window, lambda: not window.session.busy)
    assert "Stopped after the battle, as you wished." in window.activity.toPlainText() and not window.soon.isChecked()


def test_starts_by_itself_at_its_time(window, tmp_path, monkeypatch):
    day, clock, real = 86400, [time.mktime((2026, 12, 23, 21, 30, 0, 0, 0, -1))], time.time
    monkeypatch.setattr(ui.time, "time", lambda: clock[0] + real() - began)
    began = real()
    assert window.due is None and window.plan.isHidden()
    window.fields["daily"].click()
    window.refresh()
    assert window.plan.text() == "Next run: Dec 23, 10:00 PM. Leave the app and the game open."
    window.fields["daily_at"].setTime(ui.QTime(21, 0))
    window.fields["daily_at"].editingFinished.emit()    # that is over for today
    window.refresh()
    assert window.plan.text().startswith("Next run: Dec 24, 9:00 PM.") and not window.session.busy
    assert config.Config.load(tmp_path / "config.json").daily_at == 21 * 60
    clock[0] += day                                     # half past nine: the PC was asleep for a while
    until(window, lambda: window.game.taps > 0)
    assert "It is time, so I start by myself." in window.activity.toPlainText()
    assert window.plan.text().endswith("Next run on Dec 25, 9:00 PM.")
    clock[0] += day                                     # it still farms: nothing new begins
    window.refresh()
    window.start.click()
    until(window, lambda: not window.session.busy)
    clock[0] += day + 3600                              # too late for that day
    window.refresh()
    assert window.activity.toPlainText().count("I start by myself") == 1
    assert window.plan.text().startswith("Next run: Dec 27, 9:00 PM.")


def test_stops_by_itself_at_its_time(window, monkeypatch):
    clock, real, began = [time.mktime((2026, 12, 23, 23, 30, 0, 0, 0, -1))], time.time, time.time()
    monkeypatch.setattr(ui.time, "time", lambda: clock[0] + real() - began)
    window.fields["daily_stop"].click()
    window.refresh()
    assert window.plan.text() == "If it is farming then, it stops after the battle that is on."
    window.start.click()
    until(window, lambda: window.session.mode == "running")
    assert window.plan.text() == "Stops on Dec 24, 7:00 AM, after the battle that is on."
    window.fields["daily"].click()
    window.refresh()
    assert window.plan.text() == "Stops on Dec 24, 7:00 AM, after the battle that is on. Next run on Dec 24, 10:00 PM."
    clock[0] += 7.6 * 3600
    until(window, lambda: not window.session.busy)
    window.refresh()
    assert "It is time to stop, as you have set. Attacks: 0." in window.activity.toPlainText()
    window.fields["max_minutes"].setValue(480)          # an hour less than from the start to the stop
    window.fields["max_minutes"].editingFinished.emit()
    window.refresh()
    assert window.plan.text() == ("Next run: Dec 24, 10:00 PM to Dec 25, 7:00 AM. Leave the app and the game open. "
                                  "The time limit above ends it earlier.")


def test_says_on_the_phone_that_it_could_not_start_by_itself(window, monkeypatch):
    sent, webhook = [], "https://discord.com/api/webhooks/123456789012345678/" + "aB3_-" * 13
    monkeypatch.setattr(web, "request", lambda method, address, data: (sent.append(data["content"]), (200, {"id": "7"}))[1])

    def missing(find):
        raise RuntimeError("Clash of Clans is not open.")
    window.session._connect = missing
    window.session.start(config.Config(discord=webhook), on_time=True)
    until(window, lambda: sent)
    assert sent == ["I wanted to start farming, but: Clash of Clans is not open."]


def test_says_which_limits_would_bring_more(window, tmp_path):
    def base(n):                                        # every fourth base is a rich one
        gold, at = 1_500_000 if n % 4 == 0 else 300_000, f"2026-12-23 {20 + n // 30}:{n % 30 * 2:02}"
        return (f"{at}:00  Attacking: {gold:,} gold, 200,000 elixir.\n"
                f"{at}:30  Battle {n + 1} over: {gold // 2:,} gold, 100,000 elixir, bonus included.\n")

    window.fields["min_gold"].setValue(250_000)
    window.refresh()
    assert window.advice.isHidden() and window.use.isHidden()                   # nothing is known yet
    window.session.accounts.meet((187, "Somebody"))
    start = "2026-12-23 20:00:00  Started, version 1.10.0.\n2026-12-23 20:00:00  Account 1, level 187\n"
    (tmp_path / "log.txt").write_text(start + "".join(map(base, range(60))))
    window.refresh()
    assert window.advice.text().startswith("By your last 60 bases, this brings about ") and not window.use.isHidden()
    assert window.use.text() == "Set both to 350,000"
    window.use.click()
    window.refresh()
    assert window.fields["min_gold"].value() == window.fields["min_elixir"].value() == 350_000 and window.use.isHidden()
    assert "It fits well." in window.advice.text() and config.Config.load(tmp_path / "config.json").min_gold == 350_000


def test_each_account_has_its_own_settings(window, tmp_path, monkeypatch):
    keep = window.fields["walls_keep"]

    def switch(level, name):
        monkeypatch.setattr(HomeReader, "player", (level, name))
        window.session.look_who()
        until(window, lambda: window.account and window.account.level == int(level))

    switch("42", "Night Raider")
    keep.setValue(0)
    switch("187", "Some<b>body")                        # new: it begins with the settings of the last one
    assert keep.value() == 0 and "Some&lt;b&gt;body" in window.whose.text() and "level 187" in window.whose.text()
    keep.setValue(18_000_000)
    switch("42", "Night Raider")
    assert keep.value() == 0
    window.start.click()                                # opened while the bot farms: it changes the settings too
    until(window, lambda: window.game.taps > 0)
    monkeypatch.setattr(HomeReader, "player", ("187", "Some<b>body"))
    window.session.bot.looks = 8                        # as after a battle
    until(window, lambda: window.session.bot.cfg.walls_keep == 18_000_000)
    assert keep.value() == 18_000_000
    keep.setValue(17_000_000)
    keep.editingFinished.emit()
    assert window.session.bot.cfg.walls_keep == 17_000_000
    window.start.click()
    until(window, lambda: not window.session.busy)
    assert "The account with level 187 is open. I use its own settings." in window.activity.toPlainText()
    assert "body" not in (tmp_path / "log.txt").read_text(encoding="utf-8")
    window.save()                                       # as when the app closes
    again = session.Session(lambda find: (window.game, lambda: False), HomeReader)
    assert [(a.number, a.level, a.name, a.settings["walls_keep"]) for a in again.accounts.all] == \
        [(2, 187, "Some<b>body", 17_000_000), (1, 42, "Night Raider", 0)] and again.accounts.open is again.accounts.all[0]


def test_check_never_clicks(window):
    window.check.click()
    until(window, lambda: "Your village" in window.seen.text())
    assert window.game.taps == 0


def test_a_problem_leaves_a_picture(window, tmp_path):
    class Blocked:
        def words(self, image):
            return [Word("Your account is suspended", 0.5, 0.5)]
    window.session._reader = Blocked()
    window.start.click()
    until(window, lambda: "log folder" in window.activity.toPlainText())
    assert (tmp_path / "last_problem.png").stat().st_size > 0


def test_problem_is_shown_to_the_player(window):
    def missing(find):
        raise RuntimeError("Clash of Clans is not open")
    window.session._connect = missing
    window.start.click()
    until(window, lambda: "not open" in window.activity.toPlainText() and not window.session.busy)
    assert window.start.text() == "Start farming"


def test_keeps_a_table_of_the_attacks(window, tmp_path):
    window.session.keep_record({"league": 21, "gold won": 5})
    window.session.keep_record({"league": "", "gold won": 7})
    lines = (tmp_path / "attacks.csv").read_text().splitlines()
    assert lines[0] == "time,league,gold won" and lines[1].endswith(",21,5") and lines[2].endswith(",,7")


def test_reports_in_discord(window, tmp_path, monkeypatch):
    sent, webhook = [], "https://discord.com/api/webhooks/123456789012345678/" + "aB3_-" * 13

    def request(method, address, data):
        sent.append((method, address.removeprefix(webhook), data))
        return 200, {"id": "7"}
    monkeypatch.setattr(web, "request", request)
    window.fields["discord"].setText("https://example.com/webhook")
    window.refresh()
    assert "not the address" in window.tested.text() and not window.test.isEnabled()
    window.fields["discord"].setText(webhook)
    window.refresh()
    window.test.click()
    until(window, lambda: "Look into your channel" in window.tested.text())
    assert sent.pop()[:2] == ("POST", "") and config.Config.load(tmp_path / "config.json").discord == webhook
    window.start.click()
    until(window, lambda: sent)
    assert sent[0][:2] == ("POST", "?wait=true") and sent[0][2]["embeds"][0]["title"] == "Farming"
    window.start.click()
    until(window, lambda: sent[-1][2].get("embeds", [{}])[0].get("title", "").startswith("Stopped"))
    assert sent[-1][:2] == ("PATCH", "/messages/7")             # no new message: the player stopped it, and knows


def test_the_settings_of_the_old_name_come_along(tmp_path):
    old, new = tmp_path / "ClashFarmBot", tmp_path / "NightRaider"
    config.bring_along(old, new)
    assert not new.exists()                                     # there was no old one
    config.Config(min_gold=900_000).save(old / "config.json")
    (old / "log.txt").write_text("a night")
    config.bring_along(old, new)
    assert config.Config.load(new / "config.json").min_gold == 900_000 and (new / "log.txt").read_text() == "a night"
    config.Config(min_gold=1).save(old / "config.json")
    config.bring_along(old, new)                                # only once
    assert config.Config.load(new / "config.json").min_gold == 900_000 and (old / "log.txt").exists()


def test_the_history_page(window, tmp_path):
    def line(hours_ago, text):
        return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() - hours_ago * 3600)) + f"  {text}\n"

    (tmp_path / "log.txt").write_text(
        line(80, "Started, version 1.8.0.") + line(79.9, "Attacking: 900,000 gold, 900,000 elixir.")
        + line(79.8, "Battle 1 over: 800,000 gold, 700,000 elixir, bonus included.")
        + line(3, "Started, version 1.8.0.") + line(2.9, "Attacking: 900,000 gold, 900,000 elixir.")
        + line(2.5, "Battle 1 over: 1,000,000 gold, 500,000 elixir, bonus included.")
        + line(2.4, "Upgraded 12 walls for 1,200,000 gold.")
        + line(1, "Reached the time limit. Attacks: 1. Loot taken: about 1,000,000 gold, 500,000 elixir. Walls upgraded: 12."))
    window.header.buttons()[ui.PAGES.index("History")].click()
    window.refresh()

    def rows():
        return [[window.runs.item(r, c).text() for c in range(window.runs.columnCount())] for r in range(window.runs.rowCount())]

    assert [row[1:] for row in rows()] == [["", "2:00:00", "1", "1,000,000", "500,000", "12", "750,000", "Reached the time limit."]]
    assert window.sums["gold"].text() == "1,000,000" and window.sums["walls"].text() == "12"
    assert len(window.chart.bars) == 24 and "1,000,000 gold" in "".join(map(window.chart.says, range(24)))
    window.period.buttons()[1].click()
    assert [row[-1] for row in rows()] == ["Reached the time limit.", "The app or the PC was shut down."]
    assert window.sums["gold"].text() == "1,800,000" and len(window.chart.bars) == 7
    window.start.click()
    until(window, lambda: window.runs.rowCount() == 3)
    assert rows()[0][-1] == "It is still farming."
    window.start.click()
    until(window, lambda: rows()[0][-1] == "Stopped by you.")
    window.grab()


def test_the_lifetime_page(window, tmp_path):
    window.header.buttons()[ui.PAGES.index("Lifetime")].click()
    window.refresh()
    assert window.ever.text() == "0" and window.villages.rowCount() == 0 and window.records["day"][0].text() == "None yet"
    window.grab()
    (tmp_path / "log.txt").write_text(LIFE, encoding="utf-8")
    for player in ((187, "Some<b>body"), (43, "Night Raider")):
        window.session.accounts.meet(player)
    window.refresh()
    assert window.ever.text() == "5,400,000" and window.since.text() == "Loot since Dec 20, 2026"
    assert (window.kinds["gold"].text(), window.kinds["elixir"].text()) == ("2,400,000 gold", "3,000,000 elixir")
    assert {name: value.text() for name, value in window.all_time.items()} == {
        "attacks": "3", "walls": "12", "skipped": "1", "time": "3:30:00", "an_attack": "1.8 million", "an_hour": "1.5 million",
        "mined": "11,000", "paid": "1.2 million"}
    assert {name: (when.text(), value.text()) for name, (when, value) in window.records.items()} == {
        "attack": ("Dec 23, 9:30 PM", "3.0 million"), "hour": ("Dec 23, 9 PM to 10 PM", "3.0 million"),
        "day": ("Dec 23", "4.4 million"), "walls": ("Dec 23", "12"), "run": ("Dec 23, 8:00 PM", "2:30:00")}
    rows = [[window.villages.item(r, c).text() for c in range(window.villages.columnCount())]
            for r in range(window.villages.rowCount())]
    assert [row[:2] + row[-1:] for row in rows] == [["Night Raider, level 43", "1", "Dec 23"], ["Some<b>body, level 187", "1", "Dec 23"],
                                                    ["Before version 1.9.1", "1", "Dec 20"]]
    assert window.curve.names()[0][1] == "Dec 21" and "1,000,000 gold" in window.curve.says(window.curve.times[1])
    assert window.curve.at(0) == window.curve.times[0] and window.curve.until(window.curve.at(0.999)) == (2_400_000, 3_000_000)
    window.curve.over = window.curve.at(0.5)
    window.grab()


def test_the_goal(window, tmp_path, monkeypatch):
    monkeypatch.setattr(ui.time, "time", lambda: time.mktime((2026, 12, 24, 20, 0, 0, 0, 0, -1)))
    (tmp_path / "log.txt").write_text(LIFE, encoding="utf-8")
    window.session.accounts.meet((187, "Some<b>body"))
    window.header.buttons()[ui.PAGES.index("Lifetime")].click()
    window.refresh()
    assert window.way.isHidden() and window.to_go.text() == ""
    window.fields["goal"].setValue(7e6)
    window.fields["goal"].editingFinished.emit()
    window.refresh()
    assert window.so_far.text() == "0 since Dec 24, 0%" and config.Config.load(tmp_path / "config.json").goal == 7e6
    # that account brought 1,400,000 in its hour of the last week, and the first run was four days ago
    assert window.to_go.text() == "5 hours of farming to go, at the pace of the last days: about Jan 13"
    window.kept["goal_since"] = time.mktime((2026, 12, 23, 0, 0, 0, 0, 0, -1))
    window.save()
    window.told = None
    window.refresh()
    assert window.so_far.text() == "1,411,000 since Dec 23, 20%" and window.way.done == pytest.approx(0.2016, abs=1e-3)
    window.fields["goal"].setValue(1e6)
    window.kept["goal_since"] = time.mktime((2026, 12, 23, 0, 0, 0, 0, 0, -1))
    window.save()
    window.told = None
    window.refresh()
    assert window.to_go.text() == "You have it all." and "100%" in window.so_far.text()
    window.grab()
    assert window.session.accounts.all[0].settings["goal"] == 1e6


LIFE = """\
2026-12-20 20:00:00  Started, version 1.6.0.
2026-12-20 20:30:00  Battle 1 over: 1,000,000 gold, 0 elixir, bonus included.
2026-12-20 21:00:00  Stopped by you. Attacks: 1. Loot taken: about 1,000,000 gold, 0 elixir.
2026-12-23 20:00:00  Started, version 1.9.1.
2026-12-23 20:00:09  Account 1, level 187
2026-12-23 20:00:12  Emptied your mines and collectors: 9,835 gold, 1,165 elixir.
2026-12-23 20:07:00  Skipping: 100,000 gold, 90,000 elixir.
2026-12-23 20:30:00  Battle 1 over: 400,000 gold, 1,000,000 elixir, bonus included.
2026-12-23 20:31:00  Upgraded 12 walls for 1,200,000 gold.
2026-12-23 21:00:00  Account 2, level 42
2026-12-23 21:30:00  Battle 2 over: 1,000,000 gold, 2,000,000 elixir, bonus included.
2026-12-23 22:30:00  Reached the time limit. Attacks: 2. Loot taken: about 1,400,000 gold, 3,000,000 elixir. Walls upgraded: 12.
"""


def test_amounts_and_the_grid_of_the_chart(app):
    assert [ui.amount(n) for n in (0, 912_345, 41_240_000, 2_480_000_000)] == ["0", "912,345", "41.2 million", "2.48 billion"]
    chart = ui.Chart()
    for most, grid in ((0, (1e6, 2e5)), (59_000_000, (60_000_000, 20_000_000)), (640_000_000, (800_000_000, 200_000_000))):
        chart.show_bars([("", "", ui.history.Sum(gold=most))])
        assert chart.scale() == pytest.approx(grid)


def test_the_player_says_what_comes_first(window, tmp_path):
    order, rows = window.fields["order"], window.fields["order"].rows
    assert window.settings().order == "heroes lab buildings walls pets" and not rows["heroes"][2][0].isEnabled()
    window.fields["heroes"].click()
    rows["walls"][2][0].click()                         # one up
    rows["pets"][2][0].click()
    rows["heroes"][2][1].click()                        # one down
    saved = config.Config.load(tmp_path / "config.json")
    assert saved.order == order.value() == "lab heroes walls pets buildings" and saved.heroes and not saved.lab
    assert not rows["lab"][2][0].isEnabled() and not rows["buildings"][2][1].isEnabled()


def test_lists_the_upgrades_so_far(window, tmp_path):
    window.pages.setCurrentIndex(1)
    window.refresh()
    assert window.upgraded.isHidden() and not window.none_yet.isHidden()
    (tmp_path / "log.txt").write_text(
        "2026-12-23 22:00:00  Started, version 1.11.0.\n"
        "2026-12-23 22:10:00  Started the upgrade of Archer Queen for 112,000 dark elixir.\n"
        "2026-12-23 22:20:00  Upgraded the equipment Fire Heart for 840 shiny ore and 100 glowy ore.\n", encoding="utf-8")
    window.refresh()
    shown = [[window.upgraded.item(row, column).text() for column in range(3)] for row in range(window.upgraded.rowCount())]
    assert shown == [["Dec 23, 10:20 PM", "Fire Heart", "840 shiny ore and 100 glowy ore"],
                     ["Dec 23, 10:10 PM", "Archer Queen", "112,000 dark elixir"]] and window.none_yet.isHidden()


# --- several windows of the game ---------------------------------------------------------------------------------------
class GameIn(StillGame):
    """The village in one of several windows. Its picture has only the number of the window, so that a reader knows it."""
    open = {}                                               # window -> title

    def __init__(self, find):
        self.find, self.window, self.taps = find, find(), []

    def grab(self):
        if self.window not in self.open:
            raise Unseen("The game window was closed.")
        return np.full((90, 160, 3), self.window, np.uint8)

    def back(self):
        try:
            self.window = self.find()
        except RuntimeError:
            return False
        return True

    def tap(self, x, y):
        self.taps.append(self.window)


class ReaderOfTwo(HomeReader):
    PLAYERS = {1: ("42", "Night Raider"), 2: ("187", "Somebody"), 3: ("42", "Night Raider")}

    def words(self, image):
        self.player = self.PLAYERS[int(image[0, 0, 0])]
        return super().words(image)


@pytest.fixture
def two(app, tmp_path, monkeypatch):
    """The app with two windows of the game, with another account in each."""
    monkeypatch.setattr(config.Config.save, "__defaults__", (tmp_path / "config.json",))
    monkeypatch.setattr(session, "DATA", tmp_path)
    monkeypatch.setattr(ui, "DATA", tmp_path)
    monkeypatch.setattr(ui, "SEARCH", 0)
    monkeypatch.setattr(GameIn, "open", {1: "Clash of Clans - First", 2: "Clash of Clans - Second"})
    games = []

    def connect(find):
        games.append(GameIn(find))
        return games[-1], lambda: False
    made = Window(session.Session(connect, ReaderOfTwo), config.Config(walls=False, collect=False, keep_trying=False),
                  windows=lambda: dict(GameIn.open))
    made.games = games
    until(made, lambda: all(farm.account for farm in made.farms))
    yield made
    made.close()


def farming(window, farm):
    return lambda: farm.session.bot and farm.session.busy and any(
        game.taps and game.window == farm.session.window for game in window.games)


def test_each_window_of_the_game_has_its_own_settings_start_and_stop(two, tmp_path):
    first, second = two.farms
    assert not two.tabs.isHidden() and two.farm is first and [farm.tab.text() for farm in two.farms] == \
        ["Night Raider, level 42\nNot farming", "Somebody, level 187\nNot farming"]
    gold = two.fields["min_gold"]
    gold.setValue(500_000)
    gold.editingFinished.emit()
    second.tab.click()
    assert "level 187" in two.whose.text() and second.tab.isChecked() and not first.tab.isChecked()
    gold.setValue(2_000_000)
    two.start.click()
    until(two, farming(two, second))
    assert two.start.text() == "Stop" and second.tab.text() == "Somebody, level 187\nFarming" and not first.session.busy
    first.tab.click()
    assert gold.value() == 500_000 and two.start.text() == "Start farming" and two.status.text() == "Not running"
    assert "Started" not in two.activity.toPlainText() and "Started" in second.activity.toPlainText()
    two.start.click()
    until(two, farming(two, first))
    assert [farm.session.bot.cfg.min_gold for farm in two.farms] == [500_000, 2_000_000]
    gold.setValue(750_000)
    gold.editingFinished.emit()                             # it only counts for this one,
    two.fields["daily"].click()                             # but the time of day for all
    assert [farm.session.bot.cfg.min_gold for farm in two.farms] == [750_000, 2_000_000]
    assert first.cfg.daily and second.cfg.daily and second.cfg.min_gold == 2_000_000
    two.start.click()
    until(two, lambda: not first.session.busy)
    assert second.session.busy and second.session.mode == "running" and "Stopped by you" not in second.activity.toPlainText()
    second.tab.click()
    assert two.fields["daily"].isChecked() and gold.value() == 2_000_000 and two.start.text() == "Stop"
    two.header.buttons()[ui.PAGES.index("History")].click()
    until(two, lambda: two.runs.rowCount() == 2)
    assert [[two.runs.item(row, column).text() for column in (1, 8)] for row in (0, 1)] == \
        [["42", "Stopped by you."], ["187", "It is still farming."]]
    two.start.click()
    until(two, lambda: not second.session.busy)
    lines = (tmp_path / "log.txt").read_text(encoding="utf-8").splitlines()
    assert sum(" Started, version" in line for line in lines) == 2 and sum("  [2] Started" in line for line in lines) == 1
    assert not any("First" in line or "Somebody" in line for line in lines)


def test_says_on_the_tab_why_it_waits(two):
    first = two.farms[0]
    two.start.click()
    until(two, farming(two, first))
    first.session.bot.resting = "Open on another device"
    two.refresh()
    assert first.tab.text() == "Night Raider, level 42\nOpen on another device"
    first.session.bot.attacks, first.session.bot.gold = 2, 3_000_000
    two.refresh()
    assert first.tab.text().endswith("Open on another device, 2 attacks, 3.0 million loot")
    two.start.click()
    until(two, lambda: first.tab.text().endswith("Not farming"))


def test_a_window_that_is_closed_and_opened_again(two):
    first, second = two.farms
    second.tab.click()
    two.start.click()
    until(two, farming(two, second))
    del GameIn.open[2]                                      # the bot waits for it, and takes no other one
    until(two, lambda: "The game window was closed." in second.activity.toPlainText())
    assert two.farms == [first, second] and second.session.window is None and second.session.busy
    GameIn.open[3] = "Clash of Clans - Third"
    until(two, lambda: len(two.farms) == 3)
    assert two.farms[2].session.number == 3 and two.farms[2].name in ("Third", "Night Raider, level 42")
    del GameIn.open[3]                                      # nothing goes on there, so its tab goes away
    until(two, lambda: two.farms == [first, second])
    GameIn.open[2] = "Clash of Clans - Second"
    until(two, lambda: "I can see the game again." in second.activity.toPlainText())
    assert second.session.window == 2
    two.start.click()
    until(two, lambda: not second.session.busy)
    del GameIn.open[2]                                      # the chosen one goes away: the other one is shown
    until(two, lambda: two.farms == [first])
    assert two.farm is first and two.tabs.isHidden() and first.tab.isChecked() and "level 42" in two.whose.text()
    GameIn.open.clear()                                     # the last one stays, and takes the next window
    two.refresh()
    assert two.farms == [first] and first.session.window is None
    two.start.click()
    until(two, lambda: "Clash of Clans is not open" in two.activity.toPlainText())
    GameIn.open[2] = "Clash of Clans"
    until(two, lambda: first.session.window == 2)


def test_starts_in_all_windows_at_the_time_of_day(two, monkeypatch):
    clock, real, began = [time.mktime((2026, 12, 23, 21, 59, 58, 0, 0, -1))], time.time, time.time()
    monkeypatch.setattr(ui.time, "time", lambda: clock[0] + real() - began)
    two.fields["daily"].click()
    two.fields["daily_stop"].click()
    first, second = two.farms
    assert not first.session.busy and not second.session.busy
    clock[0] += 5
    until(two, lambda: farming(two, first)() and farming(two, second)())
    assert all("It is time, so I start by myself." in farm.activity.toPlainText() for farm in two.farms)
    clock[0] += 9 * 3600                                    # past seven in the morning
    for farm in two.farms:
        farm.session.bot.attacks = 1                        # as when a battle is over
    until(two, lambda: not first.session.busy and not second.session.busy)
    assert all("It is time to stop, as you have set." in farm.activity.toPlainText() for farm in two.farms)
    assert first.session.until == second.session.until > time.time() and two.due > time.time()


def test_shows_the_game_live(two):
    def shown():
        two.refresh()
        return two.view.image and two.view.image.pixelColor(5, 5).red()

    assert two.session.live is None and shown() is None
    two.show()
    until(two, lambda: shown() == 1)                        # nobody has pressed Start or Check
    two.farms[1].tab.click()
    until(two, lambda: shown() == 2)
    assert two.farms[0].session.live is None or not two.farms[0].session._watched
    del GameIn.open[2], GameIn.open[1]
    until(two, lambda: shown() is None)
    GameIn.open[2] = "Clash of Clans"
    until(two, lambda: shown() == 2)
    two.header.buttons()[ui.PAGES.index("History")].click()
    until(two, lambda: not any(farm.session._watcher and farm.session._watcher.is_alive() for farm in two.farms))
    assert all(farm.session.live is None for farm in two.farms)


def test_whose_window_is_whose():
    def farm(window=None, title="", busy=False):
        return SimpleNamespace(window=window, title=title, busy=busy)

    one = farm()
    assert session.hand_out([one], {7: "Clash of Clans"}) == [] and (one.window, one.title) == (7, "Clash of Clans")
    assert session.hand_out([one], {7: "Clash of Clans - A", 9: "Clash of Clans - B"}) == [9]
    assert (one.window, one.title) == (7, "Clash of Clans - A")
    a, b = farm(7, "Clash of Clans - A", busy=True), farm(9, "Clash of Clans - B")
    assert session.hand_out([a, b], {4: "Clash of Clans - B", 5: "Clash of Clans - A"}) == []    # both opened again
    assert (a.window, b.window) == (5, 4)
    assert session.hand_out([a], {8: "Clash of Clans - C"}) == [8] and a.window is None         # somebody else
    assert session.hand_out([a], {8: "Clash of Clans"}) == [] and a.window == 8                 # it cannot tell
    idle = farm(3, "Clash of Clans - A")
    assert session.hand_out([idle], {8: "Clash of Clans - C"}) == [] and idle.window == 8
    assert session.hand_out([idle], {}) == [] and idle.window is None
