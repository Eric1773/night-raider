import http.client
import json
import os
import threading
import time
from contextlib import nullcontext
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest
from PySide6.QtCore import QRect, Qt, QTime
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPushButton

from cocfarm import anywhere, config, farm, fields, history, look, online, phone, plots, remote, schedule, session, ui, update, web
from cocfarm.accounts import Accounts
from cocfarm.board import free_quarter
from cocfarm.config import App, Config
from cocfarm.dates import time_of
from cocfarm.screen import Word
from cocfarm.stop import Unseen
from cocfarm.ui import Window, create_app

WEBHOOK = "https://discord.com/api/webhooks/123456789012345678/" + "aB3_-" * 13


class StillGame:
    """Always the village; only counts taps."""
    taps, turn = 0, nullcontext()

    def grab(self):
        return np.zeros((90, 160, 3), np.uint8)

    def wake(self):
        pass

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
def folder(tmp_path, monkeypatch):
    """Where the app keeps its files."""
    monkeypatch.setattr(App.save, "__defaults__", (tmp_path / "app.json",))
    monkeypatch.setattr(session, "DATA", tmp_path)
    monkeypatch.setattr(ui, "DATA", tmp_path)
    return tmp_path


@pytest.fixture
def window(app, folder):
    game = StillGame()
    made = Window(session.Session(lambda find: (game, lambda: False), HomeReader), Config(walls=False, collect=False, keep_trying=False))
    made.game = game
    made.go(made.farm)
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


def put(field, value):
    """The player types it, and goes on to something else."""
    field.setValue(value)
    field.editingFinished.emit()


def saved(folder, number=1):
    """The settings of an account in the file."""
    accounts = json.loads((folder / "accounts.json").read_text(encoding="utf-8"))
    return Config(**next(one["settings"] for one in accounts if one["number"] == number))


def rows(table):
    return [[table.item(row, column).text() for column in range(table.columnCount())] for row in range(table.rowCount())]


NIGHTLY = ("0123456", 22 * 60, 7 * 60, "home"),


# --- one account -------------------------------------------------------------------------------------------------------
def test_start_and_new_settings_count_at_once(window, folder):
    village = window.village
    put(village.fields["min_gold"], 750_000)
    village.start.click()
    until(window, lambda: window.game.taps > 0)
    assert saved(folder).min_gold == 750_000 and village.start.text() == "Stop"
    put(village.fields["min_gold"], 1_250_000)
    village.fields["heroes"].click()
    village.fields["deploy"].buttons()[0].click()
    cfg = window.farm.session.bot.cfg
    assert (cfg.min_gold, cfg.min_elixir, cfg.heroes, cfg.deploy) == (1_250_000, 1_250_000, True, "all_sides") and saved(folder) == cfg == window.farm.cfg
    village.start.click()
    until(window, lambda: not window.farm.session.busy)
    assert village.start.text() == "Start farming" and "Stopped by you." in village.activity.toPlainText()


def test_stops_after_the_battle(window):
    village, bot = window.village, lambda: window.farm.session.bot
    assert village.soon.isHidden() and not village.check.isHidden()
    village.start.click()
    until(window, lambda: window.game.taps > 0)
    assert not village.soon.isHidden() and village.check.isHidden() and village.status.text() == "Level 42 \u00b7 Farming"
    village.soon.click()
    window.refresh()
    assert village.soon.isChecked() and village.status.text().endswith("Farming, until this battle is over")
    village.soon.click()                                # the player thinks again
    window.refresh()
    assert not village.soon.isChecked() and not bot().enough
    village.soon.click()                                # nothing is attacked here, so it is as if the battle was over
    until(window, lambda: not window.farm.session.busy)
    assert "Stopped after the battle, as you wished." in village.activity.toPlainText() and not village.soon.isChecked()


def test_starts_by_itself_at_its_time(window, folder, monkeypatch):
    day, clock, real = 86400, [time.mktime((2026, 12, 23, 21, 30, 0, 0, 0, -1))], time.time
    monkeypatch.setattr(farm.time, "time", lambda: clock[0] + real() - began)
    began = real()
    village = window.village
    window.farm.session.accounts.meet((42, "Night Raider"))
    window.refresh()
    times, comes = village.plans[False]
    assert window.farm.due is None and times.text() == "This account plays only when you press Start." and comes.isHidden()
    window.farm.use(plan=NIGHTLY)
    window.refresh()
    assert times.text() == "Every day, 10:00 PM to 7:00 AM, Home village"
    assert comes.text() == "Next run at 10:00 PM, in your home village. Leave the app and the game open."
    window.farm.use(plan=((schedule.WEEK, 21 * 60, 7 * 60, "home"),))       # that is over for today
    window.refresh()
    assert comes.text().startswith("Next run tomorrow at 9:00 PM") and not window.farm.session.busy
    assert saved(folder).plan == ((schedule.WEEK, 21 * 60, 7 * 60, "home"),)
    clock[0] += day                                     # half past nine: the PC was asleep for a while
    until(window, lambda: window.game.taps > 0)
    assert "It is time, so I start by myself." in village.activity.toPlainText()
    assert comes.text().endswith("Next run tomorrow at 9:00 PM, in your home village.")
    clock[0] += day                                     # it still farms: nothing new begins
    window.refresh()
    village.start.click()
    until(window, lambda: not window.farm.session.busy)
    clock[0] += day + 3600                              # too late for that day
    window.refresh()
    assert village.activity.toPlainText().count("I start by myself") == 1
    assert comes.text().startswith("Next run tomorrow at 9:00 PM") and window.farm.due == time.mktime((2026, 12, 27, 21, 0, 0, 0, 0, -1))


def test_stops_by_itself_at_its_time(window, monkeypatch):
    clock, real, began = [time.mktime((2026, 12, 23, 23, 30, 0, 0, 0, -1))], time.time, time.time()
    monkeypatch.setattr(farm.time, "time", lambda: clock[0] + real() - began)
    village = window.village
    village.start.click()
    until(window, lambda: window.farm.session.mode == "running")
    window.farm.use(plan=NIGHTLY)
    window.refresh()
    assert village.plans[False][1].text() == ("This run stops on Dec 24, 7:00 AM, after the battle that is on. "
                                              "Next run tomorrow at 10:00 PM, in your home village.")
    clock[0] += 7.6 * 3600
    until(window, lambda: not window.farm.session.busy)
    assert "It is time to stop, as you have set. Attacks: 0." in village.activity.toPlainText()


def test_goes_to_the_other_base_when_it_is_time_for_it(window, monkeypatch):
    clock, real, began = [time.mktime((2026, 12, 23, 21, 59, 58, 0, 0, -1))], time.time, time.time()
    monkeypatch.setattr(farm.time, "time", lambda: clock[0] + real() - began)
    one, said = window.farm, window.village.activity.toPlainText
    one.use(plan=((schedule.WEEK, 22 * 60, 90, "builder"), (schedule.WEEK, 90, 180, "home")), max_minutes=0)
    one.start()
    until(window, lambda: one.session.mode == "running")
    first = one.session.bot
    clock[0] += 5
    until(window, lambda: one.session.bot not in (first, None) and one.session.mode == "running")
    assert "It is time for the Builder Base. I go there after this battle." in said() and one.cfg.builder == "only" and one.there
    second = one.session.bot
    assert one.session.until == one.due == time.mktime((2026, 12, 24, 1, 30, 0, 0, 0, -1))
    clock[0] += 3.5 * 3600                              # then it is time for the village
    until(window, lambda: one.session.bot not in (second, None) and one.session.mode == "running")
    assert one.cfg.builder == "never" and one.session.until == time.mktime((2026, 12, 24, 3, 0, 0, 0, 0, -1))


def test_a_run_from_the_afternoon_goes_on_as_the_daily_one(window, monkeypatch):
    clock, real, began = [time.mktime((2026, 12, 23, 21, 30, 0, 0, 0, -1))], time.time, time.time()
    monkeypatch.setattr(farm.time, "time", lambda: clock[0] + real() - began)
    one, said = window.farm, window.village.activity.toPlainText
    left = lambda: round(one.ends()[1] / 60)
    one.use(plan=NIGHTLY, max_attacks=50, max_minutes=620)
    one.start(spent=(40, 600 * 60))                     # since half past eleven in the morning
    until(window, lambda: window.game.taps > 0)
    assert left() == 20                                 # that is before ten o'clock
    one.use(max_minutes=720)
    assert left() == 30 + 9 * 60                        # at ten, its limits count anew, and it goes on until seven in the morning
    first = one.session.bot
    first.attacks = 3
    clock[0] += 1801
    until(window, lambda: "It is time by your schedule, so I farm on." in said())
    assert one.session.bot is first and one.spent[0] == 0 and first.clock() - first.started + first.spent[1] < 60
    assert one.due == time.mktime((2026, 12, 24, 22, 0, 0, 0, 0, -1))
    first.attacks = 5
    assert one.spent[0] == 2 and one.session.busy
    one.use(max_minutes=5)
    first.started -= 3600                               # its limit is over, but not the time until the daily stop
    taps = window.game.taps
    until(window, lambda: window.game.taps > taps)
    assert left() == 9 * 60 and one.session.busy
    one.use(plan=((schedule.WEEK, 22 * 60, 22 * 60, "home"),), max_minutes=720)
    clock[0] += 86400 - 1                               # a day later, the player wants it to stop after its battle
    first.enough = True
    until(window, lambda: one.session.bot not in (first, None))
    assert "Stopped after the battle, as you wished." in said() and said().count("It is time, so I start by myself.") == 1


def test_says_on_the_phone_that_it_could_not_start_by_itself(window, monkeypatch):
    sent = []
    monkeypatch.setattr(web, "request", lambda method, address, data: (sent.append(data["content"]), (200, {"id": "7"}))[1])

    def missing(find):
        raise RuntimeError("Clash of Clans is not open.")
    window.farm.session._connect = missing
    window.app.discord = WEBHOOK
    window.farm.start(on_time=True)
    until(window, lambda: sent)
    assert sent == ["I wanted to start farming, but: Clash of Clans is not open."]


def test_says_which_limits_would_bring_more(window, folder):
    def base(n):                                        # every fourth base is a rich one
        gold, at = 1_500_000 if n % 4 == 0 else 300_000, f"2026-12-23 {20 + n // 30}:{n % 30 * 2:02}"
        return (f"{at}:00  Attacking: {gold:,} gold, 200,000 elixir.\n"
                f"{at}:30  Battle {n + 1} over: {gold // 2:,} gold, 100,000 elixir, bonus included.\n")

    village = window.village
    put(village.fields["min_gold"], 250_000)
    window.refresh()
    assert village.advice.isHidden() and village.better.isHidden()             # nothing is known yet
    window.farm.session.accounts.meet((187, "Somebody"))
    start = "2026-12-23 20:00:00  Started, version 1.10.0.\n2026-12-23 20:00:00  Account 1, level 187\n"
    (folder / "log.txt").write_text(start + "".join(map(base, range(60))))
    window.refresh()
    window.refresh()
    assert village.advice.text().startswith("By the last 60 bases, this brings about ") and not village.better.isHidden()
    assert village.better.text() == "Set it to 350,000"
    village.better.click()
    window.refresh()
    assert village.fields["min_gold"].value() == window.farm.cfg.min_elixir == 350_000 and village.better.isHidden()
    assert "It fits well." in village.advice.text() and saved(folder).min_gold == 350_000


def test_each_account_has_its_own_settings(window, folder, monkeypatch):
    """The player opens another account in the same window of the game."""
    village, accounts = window.village, window.farm.session.accounts
    keep = village.fields["walls_keep"]

    def switch(level, name):
        monkeypatch.setattr(HomeReader, "player", (level, name))
        window.farm.session.look_who()
        until(window, lambda: window.farm.account and window.farm.account.level == int(level))

    put(keep, 300_000)                                  # before anybody knows which account it is
    switch("42", "Night Raider")
    assert keep.value() == 300_000 and saved(folder).walls_keep == 300_000
    put(keep, 0)
    window.farm.use(plan=NIGHTLY)
    switch("187", "Some<b>body")                        # new: it begins with the standard settings, not with those of another
    assert keep.value() == Config().walls_keep == 100_000 and not window.farm.cfg.plan
    assert village.title.text() == "SOME<B>BODY" and village.status.text().startswith("Level 187")
    put(keep, 18_000_000)
    switch("42", "Night Raider")
    assert keep.value() == 0 and window.farm.cfg.plan == NIGHTLY
    window.farm.use(plan=NIGHTLY)
    village.start.click()                               # opened while the bot farms: it changes the settings too
    until(window, lambda: window.game.taps > 0)
    monkeypatch.setattr(HomeReader, "player", ("187", "Some<b>body"))
    window.farm.session.bot.looks = 8                   # as after a battle
    until(window, lambda: window.farm.session.bot.cfg.walls_keep == 18_000_000)
    assert keep.value() == 18_000_000
    put(keep, 17_000_000)
    assert window.farm.session.bot.cfg.walls_keep == 17_000_000
    village.start.click()
    until(window, lambda: not window.farm.session.busy)
    assert "The account with level 187 is open. I use its own settings." in village.activity.toPlainText()
    assert "body" not in (folder / "log.txt").read_text(encoding="utf-8")
    again = session.Session(lambda find: (window.game, lambda: False), HomeReader)
    assert [(a.number, a.level, a.name, a.settings["walls_keep"]) for a in again.accounts.all] == \
        [(2, 187, "Some<b>body", 17_000_000), (1, 42, "Night Raider", 0)] and again.accounts.expected() is again.accounts.all[0]
    window.go(ui.APP)                                   # the player does not need that one any more
    window.refresh()
    forget, = [button for button in window.about.findChildren(ui.Button) if button.text() == "Forget"]
    forget.click()
    assert [account.number for account in accounts.all] == [2] and len(json.loads((folder / "accounts.json").read_text())) == 1


def test_check_never_clicks(window):
    window.village.check.click()
    until(window, lambda: "Checked: Your village." in window.village.activity.toPlainText())
    assert window.game.taps == 0


def test_a_problem_leaves_a_picture(window, folder):
    class Blocked:
        def words(self, image):
            return [Word("Your account is suspended", 0.5, 0.5)]
    window.farm.session._reader = Blocked()
    window.village.start.click()
    until(window, lambda: "log folder" in window.village.activity.toPlainText())
    assert (folder / "last_problem.png").stat().st_size > 0


def test_problem_is_shown_to_the_player(window):
    def missing(find):
        raise RuntimeError("Clash of Clans is not open")
    window.farm.session._connect = missing
    window.village.start.click()
    until(window, lambda: "not open" in window.village.activity.toPlainText() and not window.farm.session.busy)
    assert window.village.start.text() == "Start farming"


def test_keeps_a_table_of_the_attacks(window, folder):
    window.farm.session.keep_record({"league": 21, "gold won": 5})
    window.farm.session.keep_record({"league": "", "gold won": 7})
    window.farm.session.keep_record({"league": 3, "gold won": 9, "dark elixir won": 1})         # by a newer version
    names, *lines = (folder / "attacks.csv").read_text().splitlines()
    assert names == "time,league,gold won,dark elixir won"
    assert [line.partition(",")[2] for line in lines] == ["21,5", ",7", "3,9,1"]


def test_reports_in_discord(window, folder, monkeypatch):
    sent = []

    def request(method, address, data):
        sent.append((method, address.removeprefix(WEBHOOK), data))
        return 200, {"id": "7"}
    monkeypatch.setattr(web, "request", request)
    window.go(ui.REPORTS)
    window.discord.setText("https://example.com/webhook")
    window.refresh()
    assert "not the address" in window.tested.text() and not window.test.isEnabled()
    window.discord.setText(WEBHOOK)
    window.refresh()
    window.test.click()
    until(window, lambda: "Look into your channel" in window.tested.text())
    assert sent.pop()[:2] == ("POST", "") and App.load(folder / "app.json")[0].discord == WEBHOOK
    window.go(window.farm)
    window.village.start.click()
    until(window, lambda: sent)
    assert sent[0][:2] == ("POST", "?wait=true") and sent[0][2]["embeds"][0]["title"] == "Farming"
    window.village.start.click()
    until(window, lambda: sent[-1][2].get("embeds", [{}])[0].get("title", "").startswith("Stopped"))
    assert sent[-1][:2] == ("PATCH", "/messages/7")             # no new message: the player stopped it, and knows
    many = len(sent)
    window.report_switches[window.farm].click()                 # not this account any more
    assert not window.farm.cfg.reports and window.farm.session.address == ""
    window.village.start.click()
    until(window, lambda: window.game.taps > 1)
    window.village.start.click()
    until(window, lambda: not window.farm.session.busy)
    assert len(sent) == many


def test_what_comes_along_from_older_versions(app, folder):
    """Up to 1.12, config.json had the settings of the account shown last with those of the app, and all accounts had the same
    times of the day."""
    before = dict(vars(Config(min_gold=900_000, daily=True, daily_at=600)), discord=WEBHOOK)
    del before["reports"]
    (folder / "config.json").write_text(json.dumps(before))
    own = {"min_gold": 1_000_000, "walls_keep": 5}
    (folder / "accounts.json").write_text(json.dumps([{"number": 1, "level": 42, "name": "Night Raider", "settings": own},
                                                      {"number": 2, "level": 187, "name": "Somebody", "settings": None}]))
    kept, old = App.load(folder / "app.json", folder / "config.json")
    assert kept.discord == WEBHOOK and old["min_gold"] == 900_000 and "discord" not in old
    made = session.Session(lambda find: (StillGame(), lambda: False), HomeReader)
    window = Window(made, made.accounts.bring_along(old), kept)
    assert window.farm.name == "Night Raider" and window.farm.cfg == Config(
        min_gold=1_000_000, min_elixir=1_000_000, walls_keep=5, plan=((schedule.WEEK, 600, 660, "home"),))     # its hour is over
    assert made.accounts.settings(made.accounts.all[1]) is None
    window.close()
    assert App.load(folder / "app.json", folder / "config.json") == (kept, {})      # only once
    assert Accounts().bring_along(old).min_gold == 900_000              # no account yet: they are for the first one
    assert Accounts().bring_along({"nonsense": 1}) == Config()


def test_the_settings_of_the_old_name_come_along(tmp_path):
    old, new = tmp_path / "ClashFarmBot", tmp_path / "NightRaider"
    config.bring_along(old, new)
    assert not new.exists()                                     # there was no old one
    old.mkdir()
    (old / "config.json").write_text('{"min_gold": 900000}')
    (old / "log.txt").write_text("a night")
    config.bring_along(old, new)
    assert App.load(new / "app.json", new / "config.json")[1] == {"min_gold": 900_000} and (new / "log.txt").read_text() == "a night"
    (old / "config.json").write_text('{"min_gold": 1}')
    config.bring_along(old, new)                                # only once
    assert App.load(new / "app.json", new / "config.json")[1] == {"min_gold": 900_000} and (old / "log.txt").exists()


def test_fewer_settings_go_on_as_before():
    """Up to 2.15, there were three times as many."""
    simple = config.simple
    assert simple(Config()) == Config()
    mine = Config(min_gold=1_000_000, min_elixir=1_000_000, deploy="all_sides", max_minutes=0, resume_minutes=1, walls_keep=18_000_000,
                  heroes=True, equipment=True, plan=((schedule.WEEK, 960, 570, "home"),), stop_walls=True, builder_minutes=0,
                  builder_stop_walls=True, goal=5e9, reports=False)
    assert simple(mine) == mine
    assert simple(Config(builder="only", daily=True, daily_stop=True, daily_at=1320, daily_until=90)).plan == ((schedule.WEEK, 1320, 90, "builder"),)
    odd = simple(Config(min_gold=600_000, min_elixir=300_000, loot_rule="both", deploy="one_side", spells=False, max_attacks=20, max_skips=5,
                        order="walls heroes lab buildings pets", first="archer", resume_minutes=30, request_minutes=60, stop_at_gold=5,
                        builder_stop_gold=7, builder_stop_elixir=9, keep_trying=False))
    assert odd == Config(min_gold=600_000, min_elixir=600_000, resume_minutes=1, request_minutes=config.ASK, builder_stop_gold=9,
                         builder_stop_elixir=9)
    there = simple(Config(builder="only", max_minutes=60, builder_minutes=0, stop_walls=True, builder_walls=True, builder_walls_keep=5))
    assert there == Config(builder="only", max_minutes=0, builder_minutes=0, builder_walls=True, builder_walls_keep=5)
    late = simple(Config(daily=True, daily_at=22 * 60, max_minutes=600))
    assert late.plan == ((schedule.WEEK, 22 * 60, 8 * 60, "home"),) and not late.daily and config.simple(late) == late


# --- the fields --------------------------------------------------------------------------------------------------------
def test_what_the_player_can_type():
    number_of, shown = fields.number_of, fields.shown
    assert [number_of(text) for text in ("1,250,000", "1 250 000", "1.25m", "800K", "0", "", "m", "12 cows", "-3")] == \
        [1_250_000, 1_250_000, 1_250_000, 800_000, 0, None, None, None, None]
    assert [number_of(text, " min") for text in ("90", "6h", "6 h 30 min", "1.5h", "45m", "45 min", "h", "")] == \
        [90, 360, 390, 90, 45, 45, None, None]
    assert number_of("12 s", " s") == 12 and number_of("1.5m", " min") is None
    assert [shown(value, " min") for value in (45, 60, 377, 60_000)] == ["45 min", "1 h", "6 h 17 min", "1,000 h"]
    assert shown(12, " s") == "12 s" and shown(1_000_000) == "1,000,000"
    for value in (0, 1, 59, 60, 61, 377, 480, 10_000):
        assert number_of(shown(value, " min"), " min") == value


def test_a_field_takes_only_what_it_understands(window):
    gold, minutes = window.village.fields["min_gold"], window.village.fields["max_minutes"]
    for text, shows in (("1.5m", "1,500,000"), ("cows", "1,500,000"), ("999m", "20,000,000"), ("0", "0")):
        gold.setText(text)
        gold.editingFinished.emit()
        assert gold.text() == shows
    for text, shows in (("6h", "6 h"), ("none", "No limit"), ("6 h 5 min", "6 h 5 min")):
        minutes.setText(text)
        minutes.editingFinished.emit()
        assert minutes.text() == shows
    assert window.farm.cfg.max_minutes == 365 and window.farm.cfg.min_gold == 0


# --- what all runs have brought ----------------------------------------------------------------------------------------
def line(hours_ago, text):
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() - hours_ago * 3600)) + f"  {text}\n"


def test_the_history_page(window, folder):
    (folder / "log.txt").write_text(
        line(80, "Started, version 1.8.0.") + line(79.9, "Attacking: 900,000 gold, 900,000 elixir.")
        + line(79.8, "Battle 1 over: 800,000 gold, 700,000 elixir, bonus included.")
        + line(3, "Started, version 1.8.0.") + line(2.9, "Attacking: 900,000 gold, 900,000 elixir.")
        + line(2.5, "Battle 1 over: 1,000,000 gold, 500,000 elixir, 7,236 dark elixir, bonus included.")
        + line(2.4, "Upgraded 12 walls for 1,200,000 gold.")
        + line(1, "Reached the time limit. Attacks: 1. Loot taken: about 1,000,000 gold, 500,000 elixir. Walls upgraded: 12."))
    page = window.past
    window.go(ui.HISTORY)
    window.refresh()
    assert [row[1:] for row in rows(page.runs)] == [
        ["", "2:00:00", "1", "1.0 M", "500,000", "7,236", "12", "750,000", "Reached the time limit."]]
    assert page.runs.item(0, 4).toolTip() == "1,000,000"
    assert [page.sums[name].text() for name in ("gold", "dark", "walls")] == ["1,000,000", "7,236", "12"]
    said = "".join(map(page.chart.says, range(24)))
    assert len(page.chart.bars) == 24 and "1,000,000 gold<br>500,000 elixir<br>7,236 dark elixir<br>1 attack" in said
    page.period.buttons()[1].click()
    window.refresh()
    assert [(row[6], row[-1]) for row in rows(page.runs)] == [
        ("7,236", "Reached the time limit."), ("", "The app or the PC was shut down.")]
    assert page.sums["gold"].text() == "1,800,000" and len(page.chart.bars) == 7
    assert "Before version 1.9.1</b> &nbsp;2 attacks in " in page.words.text() and "It bought 12 walls for 1.2 million." in page.words.text()
    window.farm.start()
    until(window, lambda: page.runs.rowCount() == 3 and rows(page.runs)[0][1])
    assert rows(page.runs)[0][1] == "Night Raider" and rows(page.runs)[0][-1] == "It is still farming."
    window.farm.stop()
    until(window, lambda: rows(page.runs)[0][-1] == "Stopped by you.")
    page.whose.setCurrentIndex(1)
    page.whose.activated.emit(1)
    window.refresh()
    assert page.whose.currentText() == "Night Raider, level 42" and [row[-1] for row in rows(page.runs)] == ["Stopped by you."]
    assert page.words.text().count("<b") == 1 and ">Night Raider</b>" in page.words.text() and "Before" not in page.words.text()
    window.grab()


def test_only_the_runs_of_one_account(tmp_path):
    (tmp_path / "log.txt").write_text(LIFE, encoding="utf-8")
    past = history.History(tmp_path / "log.txt")
    past.read()
    assert [len(history.only(past.runs, number)) for number in (None, 1, 2, 3)] == [1, 1, 1, 0]
    first, second = history.only(past.runs, 1)[0], history.only(past.runs, 2)[0]
    assert first.whole is second.whole is past.runs[1] and first.end == second.start
    assert (history.total([first]).loot, history.total([first]).walls, history.total([second]).loot) == (1_400_000, 12, 3_000_000)
    assert history.total([first]).seconds == 3600 and history.total([second]).seconds == 5400 and not second.mines


def test_the_lifetime_page(window, folder):
    page = window.life
    window.go(ui.LIFETIME)
    window.refresh()
    assert page.ever.text() == "0" and page.villages.rowCount() == 0 and page.records["day"][0].text() == "None yet"
    window.grab()
    (folder / "log.txt").write_text(LIFE, encoding="utf-8")
    for player in ((187, "Some<b>body"), (43, "Night Raider")):
        window.farm.session.accounts.meet(player)
    window.refresh()
    assert page.ever.text() == "5,400,000" and page.since.text() == "Loot since Dec 20, 2026"
    assert (page.kinds["gold"].text(), page.kinds["elixir"].text()) == ("2,400,000 gold", "3,000,000 elixir")
    assert {name: value.text() for name, value in page.all_time.items()} == {
        "attacks": "3", "walls": "12", "skipped": "1", "time": "3:30:00", "an_attack": "1.8 M", "an_hour": "1.5 M",
        "dark": "5,100", "mined": "11,000"}
    assert {name: value.text() for name, value in page.spent.items() if value.text() != "0"} == {"walls": "1.2 M"}
    assert {name: (when.text(), value.text()) for name, (when, value) in page.records.items()} == {
        "attack": ("Dec 23, 9:30 PM", "3.0 M"), "hour": ("Dec 23, 9 PM to 10 PM", "3.0 M"),
        "day": ("Dec 23", "4.4 M"), "walls": ("Dec 23", "12"), "run": ("Dec 23, 8:00 PM", "2:30:00")}
    assert [row[:2] + row[-1:] for row in rows(page.villages)] == [
        ["Night Raider, level 43", "1", "Dec 23"], ["Some<b>body, level 187", "1", "Dec 23"], ["Before version 1.9.1", "1", "Dec 20"]]
    assert page.curve.names()[0][1] == "Dec 21" and "1,000,000 gold" in page.curve.says(page.curve.times[1])
    assert page.curve.at(0) == page.curve.times[0] and page.curve.until(page.curve.at(0.999)) == (2_400_000, 3_000_000)
    page.curve.over = page.curve.at(0.5)
    window.grab()
    page.whose.setCurrentIndex(page.whose.findData(1))
    page.whose.activated.emit(0)
    window.refresh()
    assert page.whose.currentText() == "Some<b>body, level 187" and page.ever.text() == "1,400,000" and page.villages.rowCount() == 3


def test_the_goal_of_an_account(window, folder, monkeypatch):
    monkeypatch.setattr(farm.time, "time", lambda: time.mktime((2026, 12, 24, 20, 0, 0, 0, 0, -1)))
    page = window.life
    (folder / "log.txt").write_text(LIFE, encoding="utf-8")
    for player in ((187, "Some<b>body"), (43, "Night Raider")):
        window.farm.session.accounts.meet(player)
        window.refresh()
    window.go(ui.LIFETIME)
    window.refresh()
    assert page.goal.isHidden() and page.so_far.text().startswith("Each account has a goal of its own.")
    page.whose.setCurrentIndex(page.whose.findData(1))          # it is not open any more
    page.whose.activated.emit(0)
    window.refresh()
    assert not page.goal.isHidden() and page.way.isHidden() and page.to_go.text() == ""
    put(page.goal, 7e6)
    window.refresh()
    assert page.so_far.text() == "0 since Dec 24, 0%" and saved(folder, 1).goal == 7e6 and saved(folder, 2).goal == 0
    # that account brought 1,400,000 in its hour of the last week, and the first run was four days ago
    assert page.to_go.text() == "5 hours of farming to go, at the pace of the last days: about Jan 13"

    def since_yesterday():
        account = window._known()[-1]
        cfg = window._settings_of(account)
        cfg.goal_since = time.mktime((2026, 12, 23, 0, 0, 0, 0, 0, -1))
        window.farm.session.accounts.keep(account, cfg)
        window._again()
        window.refresh()
    since_yesterday()
    assert page.so_far.text() == "1,411,000 since Dec 23, 20%" and page.way.done == pytest.approx(0.2016, abs=1e-3)
    put(page.goal, 1e6)
    since_yesterday()
    assert page.to_go.text() == "You have it all." and "100%" in page.so_far.text()
    window.grab()
    page.whose.setCurrentIndex(page.whose.findData(2))          # the one that is open
    page.whose.activated.emit(0)
    window.refresh()
    put(page.goal, 3e6)
    assert window.farm.cfg.goal == 3e6 == saved(folder, 2).goal and saved(folder, 1).goal == 1e6


LIFE = """\
2026-12-20 20:00:00  Started, version 1.6.0.
2026-12-20 20:30:00  Battle 1 over: 1,000,000 gold, 0 elixir, bonus included.
2026-12-20 21:00:00  Stopped by you. Attacks: 1. Loot taken: about 1,000,000 gold, 0 elixir.
2026-12-23 20:00:00  Started, version 1.9.1.
2026-12-23 20:00:09  Account 1, level 187
2026-12-23 20:00:12  Emptied your mines and collectors: 9,835 gold, 1,165 elixir.
2026-12-23 20:07:00  Skipping: 100,000 gold, 90,000 elixir.
2026-12-23 20:30:00  Battle 1 over: 400,000 gold, 1,000,000 elixir, 5,100 dark elixir, bonus included.
2026-12-23 20:31:00  Upgraded 12 walls for 1,200,000 gold.
2026-12-23 21:00:00  Account 2, level 42
2026-12-23 21:30:00  Battle 2 over: 1,000,000 gold, 2,000,000 elixir, bonus included.
2026-12-23 22:30:00  Reached the time limit. Attacks: 2. Loot taken: about 1,400,000 gold, 3,000,000 elixir. Walls upgraded: 12.
"""


def test_amounts_and_the_grid_of_the_chart(app):
    assert [plots.short(n) for n in (0, 912_345, 41_240_000, 2_480_000_000)] == ["0", "912,345", "41.2 M", "2.48 B"]
    chart = plots.Chart()
    for most, grid in ((0, (1e6, 2e5)), (59_000_000, (60_000_000, 20_000_000)), (640_000_000, (800_000_000, 200_000_000))):
        chart.show_bars([("", "", history.Sum(gold=most))])
        assert chart.scale() == pytest.approx(grid)


def test_lists_the_upgrades_so_far(window, folder):
    village = window.village
    window.refresh()
    assert village.did.isHidden()
    (folder / "log.txt").write_text(
        "2026-12-20 22:00:00  Started, version 1.11.0.\n"
        "2026-12-20 22:20:00  Upgraded the equipment Fire Heart for 840 shiny ore and 100 glowy ore.\n"
        + line(0, "Started the upgrade of Archer Queen for 112,000 dark elixir."), encoding="utf-8")
    window.refresh()
    last, first = rows(village.upgraded)
    assert first == ["Dec 20", "Fire Heart", "840 shiny ore and 100 glowy ore"] and not village.did.isHidden()
    assert last[0].endswith("M") and last[1:] == ["Archer Queen", "112,000 dark elixir"]


# --- several accounts --------------------------------------------------------------------------------------------------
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


class ReaderOfAll(HomeReader):
    PLAYERS = {1: ("42", "Night Raider"), 2: ("187", "Somebody"), 3: ("96", "Luna"), 4: ("118", "Storm"), 5: ("74", "Echo")}

    def words(self, image):
        self.player = self.PLAYERS[int(image[0, 0, 0])]
        return super().words(image)


NAMES = {1: "First", 2: "Second", 3: "Third", 4: "Fourth", 5: "Fifth"}


@pytest.fixture
def several(app, folder, monkeypatch, request):
    """The app with several windows of the game, with another account in each: two of them, or as many as the test says."""
    many = getattr(request, "param", 2)
    monkeypatch.setattr(ui, "SEARCH", 0)
    monkeypatch.setattr(GameIn, "open", {n: f"Clash of Clans - {NAMES[n]}" for n in range(1, many + 1)})
    games = []

    def connect(find):
        games.append(GameIn(find))
        return games[-1], lambda: False
    made = Window(session.Session(connect, ReaderOfAll), Config(walls=False, collect=False, keep_trying=False),
                  windows=lambda: dict(GameIn.open))
    made.games = games
    until(made, lambda: len(made.farms) == many and all(one.account for one in made.farms))
    for one in made.farms:
        one.use(walls=False, collect=False, keep_trying=False)
    yield made
    made.close()


def farming(window, one):
    return lambda: one.session.bot and one.session.busy and any(
        game.taps and game.window == one.session.window for game in window.games)


def test_the_pc_stays_awake_for_an_account_that_plays_by_itself(several, monkeypatch):
    """Seen: it has no set times, the PC went to sleep between two visits, and nobody played for 15 hours."""
    _, second = several.farms
    asked = []
    monkeypatch.setattr(ui, "stay_awake", asked.append)
    several.awake = None
    for auto in (False, True, True, False):
        second.use(auto=auto)
        several.refresh()
        several.refresh()
    assert asked == [False, True, False]


def test_each_window_of_the_game_has_its_own_settings_start_and_stop(several, folder):
    first, second = several.farms
    one, two = several.villages[first], several.villages[second]
    assert [several.ways[farm].text() for farm in several.farms] == \
        ["Night Raider, level 42\nNot farming", "Somebody, level 187\nNot farming"]
    several.go(first)
    put(one.fields["min_gold"], 500_000)
    several.ways[second].click()
    several.refresh()
    assert several.farm is second and several.pages.currentWidget() is two and two.title.text() == "SOMEBODY"
    put(two.fields["min_gold"], 2_000_000)
    two.start.click()
    until(several, farming(several, second))
    assert two.start.text() == "Stop" and several.ways[second].text() == "Somebody, level 187\nFarming" and not first.session.busy
    several.ways[first].click()
    several.refresh()
    assert one.fields["min_gold"].value() == 500_000 and one.start.text() == "Start farming" and one.status.text() == "Level 42 \u00b7 Not farming"
    assert "Started" not in one.activity.toPlainText() and "Started" in two.activity.toPlainText()
    one.start.click()
    until(several, farming(several, first))
    put(one.fields["min_gold"], 750_000)
    first.use(plan=NIGHTLY)                                 # nothing of this is for the other one
    assert [farm.session.bot.cfg.min_gold for farm in several.farms] == [750_000, 2_000_000]
    assert first.cfg.plan and not second.cfg.plan and first.due and not second.due
    assert [saved(folder, n).plan for n in (first.account.number, second.account.number)] == [NIGHTLY, ()]
    one.start.click()
    until(several, lambda: not first.session.busy)
    assert second.session.busy and second.session.mode == "running" and "Stopped by you" not in two.activity.toPlainText()
    several.go(ui.HISTORY)
    until(several, lambda: several.past.runs.rowCount() == 2)
    assert sorted((row[1], row[9]) for row in rows(several.past.runs)) == \
        [("Night Raider", "Stopped by you."), ("Somebody", "It is still farming.")]
    second.stop()
    until(several, lambda: not second.session.busy)
    lines = (folder / "log.txt").read_text(encoding="utf-8").splitlines()
    assert sum(" Started, version" in line for line in lines) == 2 and sum("  [2] Started" in line for line in lines) == 1
    assert not any("First" in line or "Somebody" in line for line in lines)


def test_each_window_has_the_right_account_from_the_start(several):
    """Seen: until the first look at the game, both windows had the name and the settings of the account that was used last."""
    first, second = several.farms
    first.use(min_gold=1, min_elixir=1)
    second.use(min_gold=2, min_elixir=2)
    second.session.accounts.meet((187, "Somebody"))         # the last one that was used

    def not_yet(find):
        raise RuntimeError("The game is not to be seen yet.")
    again = Window(session.Session(not_yet, ReaderOfAll), Config(), windows=lambda: dict(GameIn.open))
    again.refresh()
    assert [(farm.name, farm.cfg.min_gold) for farm in again.farms] == [("Night Raider", 1), ("Somebody", 2)]
    again.close()


@pytest.mark.parametrize("several", [4], indirect=True)
def test_four_accounts_at_once(several, folder):
    control, farms = several.control, several.farms
    several.resize(950, 848)
    several.show()
    several.refresh()
    assert len(farms) == 4 and list(control.cards) == farms and control.status.text() == "4 accounts are open, none is farming"
    assert control.start.text() == "Start all" and control.stop.isHidden() and control.frame.isHidden()     # no room for the list
    assert {farm.name for farm in farms} == {"Night Raider", "Somebody", "Luna", "Storm"}
    for n, farm in enumerate(farms):
        farm.use(min_gold=100_000 * (n + 1), min_elixir=100_000 * (n + 1))
    control.start.click()
    until(several, lambda: all(farming(several, farm)() for farm in farms))
    assert [farm.session.bot.cfg.min_gold for farm in farms] == [100_000, 200_000, 300_000, 400_000]
    assert control.status.text() == "4 accounts are open, 4 farming" and control.start.isHidden() and not control.stop.isHidden()
    for n, farm in enumerate(farms):
        farm.session.bot.gold, farm.session.bot.attacks = 1_000_000 * (n + 1), n
    several.refresh()
    assert control.sums["gold"].text() == "10.0 M" and control.sums["attacks"].text() == "6"
    assert control.cards[farms[3]].stats["gold"].text() == "4.0 M" and several.ways[farms[3]].loot == "4.0 M"
    until(several, lambda: all(card.view.image for card in control.cards.values()))
    assert [card.view.image.pixelColor(5, 5).red() for card in control.cards.values()] == [farm.session.window for farm in farms]
    farms[1].session.bot.resting = "Open on another device"
    several.refresh()
    assert control.status.text() == "4 accounts are open, 3 farming, 1 waiting"
    assert "Open on another device" in control.cards[farms[1]].status.text()
    control.cards[farms[0]].start.click()                   # only this one
    until(several, lambda: not farms[0].session.busy)
    assert [farm.session.busy for farm in farms] == [False, True, True, True] and control.start.text() == "Start the others"
    control.start.click()
    until(several, lambda: all(farm.mode == "running" for farm in farms))
    control.soon.click()                                    # nothing is attacked here, so it is as if the battle was over
    until(several, lambda: not any(farm.session.busy for farm in farms))
    assert all("Stopped after the battle, as you wished." in several.villages[farm].activity.toPlainText() for farm in farms)
    assert control.start.text() == "Start all" and len([game for game in several.games if game.taps]) >= 4
    several.resize(1100, 1300)
    QApplication.processEvents()
    assert not control.frame.isHidden() and "Somebody" in control.feed.toPlainText()
    GameIn.open[5] = "Clash of Clans - Fifth"               # more than four are too many
    several.refresh()
    assert len(several.farms) == 4
    several.grab()


def test_one_table_with_all_settings(several, folder):
    first, second = several.farms
    table = several.table
    assert not several.ways[ui.EVERY].isHidden()
    several.go(ui.EVERY)
    several.refresh()
    cell = lambda farm, name: table.cells[farm, name]
    first.use(min_gold=1_000_000, min_elixir=1_000_000, heroes=True, deploy="all_sides", resume_minutes=1)
    second.use(min_gold=500_000, min_elixir=500_000)
    several.refresh()
    assert (cell(first, "min_gold").text(), cell(second, "min_gold").text(), table.all["min_gold"].text()) == ("1,000,000", "500,000", "")
    assert table.all["min_gold"].placeholderText() == "mixed" and table.all["heroes"].mixed and table.all["walls_keep"].text() == "100,000"
    assert table.all["deploy"].currentIndex() == -1 and cell(first, "deploy").currentText() == "All around"
    assert cell(first, "resume_minutes").isChecked() and not cell(second, "resume_minutes").isChecked()
    put(cell(first, "walls_keep"), 700_000)                 # only this one
    assert (first.cfg.walls_keep, second.cfg.walls_keep) == (700_000, 100_000) and table.all["walls_keep"].get() is None
    table.all["heroes"].click()                             # for both, on purpose
    assert first.cfg.heroes and second.cfg.heroes and not table.all["heroes"].mixed and cell(second, "heroes").isChecked()
    put(table.all["min_gold"], 800_000)
    assert first.cfg.min_elixir == second.cfg.min_gold == 800_000 and saved(folder, second.account.number).min_elixir == 800_000
    assert several.villages[second].fields["min_gold"].value() == 800_000
    table.all["deploy"].setCurrentIndex(1)
    table.all["deploy"].activated.emit(1)
    assert first.cfg.deploy == second.cfg.deploy == "loot_side"
    first.use(walls_keep=5_000_000, goal=9e9, plan=NIGHTLY)
    several.refresh()
    names = table.head.findChildren(ui.Button)
    assert [button.text() for button in names] == [first.name, second.name]
    copy, standard = names[0].menu_of.actions()
    assert copy.text() == f"Copy these settings to {second.title}"
    copy.trigger()
    assert second.cfg.walls_keep == 5_000_000 and second.cfg.plan and second.cfg.goal == 0
    standard.trigger()                                      # it has not changed the other one
    assert first.cfg == Config(goal=9e9) and second.cfg.walls_keep == 5_000_000
    several.grab()


def test_says_on_its_line_why_it_waits(several):
    first = several.farms[0]
    first.start()
    until(several, farming(several, first))
    first.session.bot.resting = "Open on another device"
    several.refresh()
    assert several.ways[first].text() == "Night Raider, level 42\nOpen on another device"
    assert several.ways[first].light.name == farm.WAITS
    first.session.bot.attacks, first.session.bot.gold = 2, 3_000_000
    several.refresh()
    assert several.ways[first].text().endswith("Open on another device, 2 attacks, 3.0 million loot")
    first.session.bot.resting, first.session.bot.upgrades.same = "", {"gold": 3, "elixir": 9, "dark elixir": 0}
    several.go(ui.CONTROL)
    walls = several.control.cards[first].walls
    first.use(walls=True)
    several.refresh()
    assert walls.text() == several.villages[first].walls.text() == ""
    first.session.bot.walls.counts, first.session.started = {4_000_000: 140, 8_000_000: 9}, time.time() - 180
    several.refresh()
    assert several.ways[first].text().endswith("Farming, storages full, 2 attacks, 3.0 million loot")
    assert walls.text() == "140 walls left at 4 million"        # after three minutes it cannot tell more
    first.session.started, first.session.bot.gold = time.time() - 3600, 100_000_000
    several.refresh()
    assert walls.text() == "140 walls left at 4 million, about 5 h 36 min"
    first.session.bot.walls.none, first.session.bot.walls.pause = 2, 40
    several.refresh()
    assert walls.text() == "No wall is left to upgrade"
    first.session.bot.list.jobs = {"archer queen": time.time() + 79_980, "laboratory": time.time() + 15_630, "cannon": time.time() - 5}
    several.refresh()
    assert walls.text() == "No wall is left to upgrade, next builder in 4 h 20 min"
    several.go(first)
    several.refresh()
    assert several.villages[first].jobs.text() == "The builders work on: Laboratory 4 h 20 min, Archer Queen 22 h"
    first.stop()
    until(several, lambda: "\nNot farming. " in several.ways[first].text() and several.ways[first].light.name == farm.IDLE)
    assert several.ways[first].text().endswith(": 2 attacks, 100.0 million loot") and several.ways[first].says == "Not farming"


def test_a_window_that_is_closed_and_opened_again(several):
    first, second = several.farms
    several.go(second)
    second.start()
    until(several, farming(several, second))
    del GameIn.open[2]                                      # the bot waits for it, and takes no other one
    until(several, lambda: "The game window was closed." in several.villages[second].activity.toPlainText())
    assert several.farms == [first, second] and second.session.window is None and second.session.busy
    GameIn.open[3] = "Clash of Clans - Third"
    until(several, lambda: len(several.farms) == 3)
    assert several.farms[2].number == 3 and several.farms[2].name in ("Third", "Luna")
    del GameIn.open[3]                                      # nothing goes on there, so its pages go away
    until(several, lambda: several.farms == [first, second])
    GameIn.open[2] = "Clash of Clans - Second"
    until(several, lambda: "I can see the game again." in several.villages[second].activity.toPlainText())
    assert second.session.window == 2
    second.stop()
    until(several, lambda: not second.session.busy)
    del GameIn.open[2]                                      # the one that is shown goes away: the control page takes its place
    until(several, lambda: several.farms == [first])
    assert several.farm is first and several.pages.currentWidget() is several.control and list(several.control.cards) == [first]
    GameIn.open.clear()                                     # the last one stays, and takes the next window
    several.refresh()
    assert several.farms == [first] and first.session.window is None
    first.start()
    until(several, lambda: "Clash of Clans is not open" in several.villages[first].activity.toPlainText())
    GameIn.open[2] = "Clash of Clans"
    until(several, lambda: first.session.window == 2)


def test_each_account_starts_and_stops_at_its_own_time(several, monkeypatch):
    clock, real, began = [time.mktime((2026, 12, 23, 21, 59, 58, 0, 0, -1))], time.time, time.time()
    monkeypatch.setattr(farm.time, "time", lambda: clock[0] + real() - began)
    first, second = several.farms
    texts = lambda one: several.villages[one].activity.toPlainText()
    first.use(plan=NIGHTLY, max_minutes=0)
    second.use(plan=((schedule.WEEK, 23 * 60, 8 * 60, "home"),), max_minutes=0)
    clock[0] += 5
    until(several, farming(several, first))
    assert not second.session.busy
    clock[0] += 3600
    until(several, farming(several, second))
    assert all("It is time, so I start by myself." in texts(one) for one in (first, second))
    for one in (first, second):
        one.session.bot.attacks = 1                         # as when a battle is over
    clock[0] += 8.1 * 3600                                  # past seven in the morning
    until(several, lambda: not first.session.busy)
    assert second.session.busy and "It is time to stop, as you have set." in texts(first)
    clock[0] += 3600
    until(several, lambda: not second.session.busy)
    assert "It is time to stop, as you have set." in texts(second)
    assert first.due and second.due == first.due + 3600 and second.session.until == first.session.until + 3600


def test_shows_the_game_live(several):
    first, second = several.farms

    def shown(one):
        several.refresh()
        view = several.villages[one].view
        return view.image and view.image.pixelColor(5, 5).red()

    assert first.session.live is None and shown(first) is None
    several.show()
    until(several, lambda: all(farm.session.live is not None for farm in several.farms))    # both on the control page
    several.go(first)
    until(several, lambda: shown(first) == 1)               # nobody has pressed Start or Check
    several.go(second)
    until(several, lambda: shown(second) == 2)
    until(several, lambda: first.session.live is None)
    del GameIn.open[2], GameIn.open[1]
    until(several, lambda: several.farms and shown(several.farm) is None)
    GameIn.open[2] = "Clash of Clans"
    until(several, lambda: several.go(several.farm) or shown(several.farm) == 2)
    several.village.open_tab("Settings")                      # nobody sees it there
    until(several, lambda: not any(farm.session._watcher and farm.session._watcher.is_alive() for farm in several.farms))
    several.village.open_tab("Live")
    until(several, lambda: shown(several.farm) == 2)
    several.go(ui.HISTORY)
    until(several, lambda: not any(farm.session._watcher and farm.session._watcher.is_alive() for farm in several.farms))
    assert all(farm.session.live is None for farm in several.farms)


def test_the_numbers_go_on_after_an_update(several, folder, monkeypatch):
    """Also after a short pause, and when the app was opened again. After a longer one, the next night begins."""
    first, control = several.farms[0], several.control
    several.refresh()
    assert control.sums["since"].text() == "\u2013" and control.cards[first].left.text() == "" and first.tells() == "Not farming"
    whose = f"Account {first.account.number}, level 42"
    (folder / "log.txt").write_text("".join([
        line(9, "Started, version 2.5."), line(9, whose), line(8, "Battle 1 over: 9,000,000 gold, 9 elixir, bonus included."),
        line(7, "Stopped by you. Attacks: 1."),
        line(5, "Started, version 2.5."), line(5, whose), line(4.9, "[2] Started, version 2.5."),
        line(4.8, "Battle 1 over: 1,000,000 gold, 900,000 elixir, bonus included."), line(4.4, "Upgraded 3 walls for 9 gold."),
        line(4, "Stopped after the battle, as you wished. Attacks: 1."),
        line(3, "Started, version 2.6."), line(3, whose), line(2, "Started the upgrade of Archer Tower for 5 gold."),
        line(1, "Battle 1 over: 2,000,000 gold, 100,000 elixir, bonus included."), line(0.5, "Stopped by you. Attacks: 1.")]))
    several.refresh()
    now, began = first.results(), first.times[0]
    assert [now[name] for name in ("gold", "elixir", "attacks", "walls_built", "upgrades_started")] == [3_000_000, 1_000_000, 2, 3, 1]
    assert now["seconds"] == pytest.approx(3.5 * 3600, abs=3) and time.time() - began == pytest.approx(5 * 3600, abs=30)
    assert control.sums["since"].text() == time_of(began) and control.sums["attacks"].text() == "2"
    assert control.cards[first].left.text() == first.period() == f"{time_of(began)} to {time_of(first.times[1])}"
    brought = "2 attacks, 4.0 million loot, 3 walls, 1 other upgrade"
    assert first.tells() == f"Not farming. {first.period()}: {brought}"
    first.start()
    until(several, farming(several, first))
    assert first.tells() == f"Farming, {brought}" and first.times[0] == began
    first.session.bot.gold, first.session.bot.attacks = 500_000, 1
    several.refresh()
    assert control.cards[first].stats["gold"].text() == "3.5 M" and control.cards[first].stats["attacks"].text() == "3"
    first.stop()
    until(several, lambda: not first.session.busy)
    monkeypatch.setattr(history, "NIGHT", 60)
    several.refresh()
    assert first.results()["gold"] == 500_000 and first.times[0] == first.session.started


def test_the_battles_of_the_last_hour(several, folder):
    """One bar for each on the control page, in the colour of its account. The mouse says what it was."""
    first, second = several.farms
    pulse, page = several.control.pulse, several.control
    several.refresh()
    assert pulse.battles == [] and pulse.at(0.5) is None
    (folder / "log.txt").write_text("".join([
        line(5, "Started, version 2.0."), line(5, f"Account {first.account.number}, level 42"),
        line(1.2, "Battle 1 over: 1,000,000 gold, 900,000 elixir, bonus included."),
        line(0.75, "[2] Started, version 2.0."), line(0.75, f"[2] Account {second.account.number}, level 187"),
        line(0.5, "Battle 2 over: 1,200,000 gold, 800,000 elixir, bonus included."),
        line(0.25, "[2] Battle 1 over: 500,000 gold, 400,000 elixir, bonus included."),
        line(0.2, "[2] Account 9, level 71"), line(0.1, "[2] Battle 2 over: 700,000 gold, 1 elixir, bonus included.")]), encoding="utf-8")
    several.refresh()
    assert [(name, *loot) for _, name, _, *loot in pulse.battles] == [("Night Raider", 1_200_000, 800_000), ("Somebody", 500_000, 400_000)]
    assert len({colour for _, _, colour, *_ in pulse.battles}) == 2 and pulse.scale() == pytest.approx((2_000_000, 500_000))
    assert all(name in page.names.text() for name in ("Night Raider", "Somebody"))
    page.resize(720, 900)
    pulse.resize(680, 100)
    assert pulse.at(0.25) is None and pulse.at(0.5) is pulse.battles[0] and pulse.at(0.752) is pulse.battles[1]
    assert pulse.says(pulse.at(0.5)).startswith("<b>Night Raider, ") and "1,200,000 gold<br>800,000 elixir" in pulse.says(pulse.at(0.5))
    pulse.over = pulse.at(0.5)
    assert not pulse.grab().isNull()
    several.refresh()                                       # it stays on what is under the mouse
    assert pulse.over == pulse.battles[0]


def test_the_window_opens_where_it_was(window, folder):
    window.app.place = [40, 30, 1100, 700]
    window.place()
    assert window.geometry().getRect() == (40, 30, 1100, 700)
    window.show()
    window.close()
    assert App.load(folder / "app.json")[0].place == [40, 30, 1100, 700]
    window.app.place = [9000, 30, 1100, 700]                # that screen is gone
    window.place()
    assert window.geometry().getRect() == (40, 30, 1100, 700)
    window.app.place = ["nonsense"]
    window.place()


def test_the_window_fills_the_screen_again(window, folder):
    window.app.place = [40, 30, 1100, 700]
    window.place()
    window.showMaximized()
    QApplication.processEvents()
    window.close()
    saved = App.load(folder / "app.json")[0]
    assert saved.full and saved.place == [*window.geometry().getRect()] != [40, 30, 1100, 700]
    window.showNormal()
    assert not window.isMaximized()
    window.app = saved
    window.place()
    assert window.isMaximized()
    window.showNormal()
    window.close()
    assert not App.load(folder / "app.json")[0].full


def test_a_small_window_with_big_numbers(several, folder, monkeypatch):
    monkeypatch.setattr(ui, "areas", lambda windows: [(0, 0, 400, 400), (400, 0, 400, 400)])     # the screen has 800x800 here
    several.app.place = [30, 40, 1000, 700]
    several.place()
    several.show()
    before, board, first = several.geometry().getRect(), several.board, several.farms[0]
    next(button for button in several.findChildren(QPushButton) if button.text() == "Small window").click()
    assert board.isVisible() and not several.pages.isVisible() and several.app.small
    assert several.frameGeometry().topLeft().toTuple() == (0, 400) and several.frameGeometry().height() == 400
    assert several.width() == 480                           # not smaller than this
    first.start()
    until(several, farming(several, first))
    first.session.bot.gold, first.session.bot.elixir, first.session.bot.attacks = 1_500_000, 700_000, 2
    several.refresh()
    assert f"{first.name}: Farming" in board.accessibleName() and "2.2 M loot" in board.accessibleName()
    assert "Not farming" in board.accessibleName() and board.sums["attacks"] == 2
    first.session.log("Battle 2 over")
    until(several, lambda: board.news[:2] == (first.name, "Battle 2 over"))
    first.stop()
    until(several, lambda: not first.session.busy)
    for size in ((480, 260), (960, 1032), (700, 420)):
        board.resize(*size)
        board.grab()
    several.setGeometry(33, 44, 500, 300)
    several.close()
    again = App.load(folder / "app.json")[0]
    assert again.small and again.small_place == [33, 44, 500, 300] and again.place == [*before]
    several.show()
    QTest.keyClick(board, Qt.Key.Key_Escape)
    assert not board.isVisible() and several.pages.isVisible() and several.geometry().getRect() == before
    assert not App.load(folder / "app.json")[0].small


def test_an_account_that_is_to_start_while_its_game_is_closed(several, folder, monkeypatch):
    second = several.farms[1]
    minute = time.localtime().tm_hour * 60 + time.localtime().tm_min
    second.use(plan=((schedule.WEEK, (minute + 60) % 1440, (minute + 180) % 1440, "home"),))
    account, due = second.account, second.due
    waiting = several.control.waiting
    several.refresh()
    assert not waiting.text()
    monkeypatch.setattr(GameIn, "open", {1: GameIn.open[1]})
    until(several, lambda: len(several.farms) == 1)
    several.refresh()
    assert waiting.text() == f"{account.name} is to start at {time_of(due)}. Its game has to be open then."
    begin = time.localtime(time.time() - 120)                   # that was two minutes ago
    several._keep_plan(account.number, ((schedule.WEEK, begin.tm_hour * 60 + begin.tm_min, (minute + 180) % 1440, "home"),))
    several.dues[account.number] = time.mktime((*begin[:5], 0, 0, 0, -1))
    several.refresh()
    several.refresh()
    assert (folder / "log.txt").read_text("utf-8").count("but its game is not open") == 1 and "Open it until" in waiting.text() and several.late == waiting.text()
    monkeypatch.setattr(GameIn, "open", {**GameIn.open, 2: "Clash of Clans - Second"})
    until(several, lambda: len(several.farms) == 2)
    until(several, lambda: several.farms[1].session.busy)       # as soon as its village has shown up
    assert not waiting.text() and several.farms[1].due > time.time() + 60
    several.farms[1].stop()
    until(several, lambda: not several.farms[1].session.busy)


def test_the_page_with_the_schedule(several, folder, monkeypatch):
    first, second = several.farms
    page, one, two = several.planner, first.account.number, second.account.number
    several.go(ui.PLAN)
    several.refresh()
    assert rows(page.table)[0][1] == "No time set" and page.editor.isHidden()
    page.add.click()
    editor = page.editor
    assert editor.block() == (schedule.WEEK, 1320, 120, "home") and not editor.isHidden() and page.coming.isHidden()
    editor.whose.setCurrentIndex(editor.whose.findData(two))
    editor.base.put("builder")
    for button in editor.days.buttons[5:]:
        button.click()
    editor.end.put(90)
    editor.tell()
    assert editor.long.text() == "3 h 30 min each time, until the next day."
    editor.keep.click()
    assert second.cfg.plan == (("01234", 1320, 90, "builder"),) == saved(folder, two).plan and not first.cfg.plan and editor.isHidden()
    several.refresh()
    line = next(cells for cells in rows(page.table) if cells[0] == second.name)
    assert line[1].endswith("Builder Base") and line[2] == "17.5" and second.due
    # the same through the picture of the week: a press on a bar opens it, one beside it begins a new time there
    page.turn(1)
    assert "next week" in page.which.text() and len(page.week.bars[two]) == 10
    n, bar = [one.key for one in page.week.players].index(two), page.week.bars[two][0]
    press = lambda area: QTest.mouseClick(page.week, Qt.MouseButton.LeftButton, pos=area.center().toPoint())
    page.week.resize(700, 500)
    page.week.grab()
    press(page.week._area(n, bar))
    assert editor.old == (two, second.cfg.plan[0]) and not editor.remove.isHidden()
    press(page.week._area(n, bar._replace(left=0.5, right=0.52)))
    assert editor.old is None and editor.block() == ("0", 720, 960, "never" != second.cfg.builder and "builder" or "home")
    editor.start.put(1330)
    editor.keep.click()
    assert "would play at two times at once" in editor.wrong.text() and len(second.cfg.plan) == 1
    # an account whose game is not open has a schedule, too
    monkeypatch.setattr(GameIn, "open", {1: GameIn.open[1]})
    until(several, lambda: len(several.farms) == 1)
    page.pick((two, page.week.bars[two][0].start))
    editor.remove.click()
    assert saved(folder, two).plan == () and saved(folder, two).walls is False


def test_the_schedule_in_the_browser(several, folder):
    first, second = several.farms
    desk, one = several.desk, first.account.number
    made = desk({"does": "plan", "ahead": 1, "key": one, "old": None, "block": ["0123456", 600, 660, "home"]})
    assert first.cfg.plan == ((schedule.WEEK, 600, 660, "home"),) and "next week" in made["which"] and made["today"] < 0
    mine = next(account for account in made["accounts"] if account["key"] == one)
    assert len(mine["bars"]) == 7 and mine["plan"] == [["0123456", 600, 660, "home", "Every day, 10:00 AM to 11:00 AM, Home village"]]
    json.dumps(made)
    again = json.loads(json.dumps(mine["bars"][0]))[6]
    desk({"does": "plan", "ahead": 0, "key": one, "old": [one, *again], "block": ["0", 600, 720, "builder"]})
    assert first.cfg.plan == (("0", 600, 720, "builder"),)
    for wrong in ({"block": ["0", 650, 700, "home"], "key": one}, {"block": ["0", 5, 9, "moon"], "key": one}, {"block": ["0", 5, 9, "home"], "key": 77},
                  {"block": 5, "key": one}, {}, {"block": ["0", 5, 9, "home"], "key": one, "ahead": 99}, {"old": [one], "key": one}):
        with pytest.raises(anywhere.Refused):
            desk({"does": "plan", "ahead": 0, **wrong})
    desk({"does": "plan", "ahead": 0, "old": [one, "0", 600, 720, "builder"], "block": None})
    assert first.cfg.plan == ()


def test_a_new_account_takes_the_settings_of_another(several):
    first, second = several.farms
    first.copy_from(Config(min_gold=900_000, deploy="all_sides", max_attacks=0))
    second.copy_from(Config())
    page = several.villages[second]
    several.go(second, "Settings")
    several.refresh()
    assert [name for name, _ in second.models()] == [first.name] and not page.offer.isHidden() and not first.models()
    several.go(ui.CONTROL)
    several.refresh()
    assert several.control.cards[second].walls.text().startswith("New here.")
    several.go(second, "Settings")
    next(button for button in page.offer.findChildren(QPushButton) if button.text() == first.name).click()
    assert (second.cfg.min_gold, second.cfg.deploy, second.cfg.max_attacks) == (900_000, "all_sides", 0)
    several.refresh()
    assert page.offer.isHidden() and not second.models()


def test_the_quarter_beside_the_games():
    left, right = QRect(-1920, 0, 1920, 1032), QRect(0, 0, 1920, 1032)
    games = [QRect(-1920, 0, 960, 516), QRect(-960, 0, 960, 516), QRect(-960, 516, 960, 516)]
    assert free_quarter([left, right], games) == QRect(-1920, 516, 960, 516)
    assert free_quarter([right, left], games[1:]) == QRect(-1920, 0, 960, 516)
    assert free_quarter([right, left], [QRect(-1000, 0, 1000, 1032)]) == QRect(-1920, 0, 960, 516)
    assert free_quarter([left, right], [left]) is None and free_quarter([left, right], []) is None
    assert free_quarter([left], [QRect(0, 0, 0, 0)]) is None        # minimized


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


def test_the_phone_of_the_player(several, folder, service):
    page, first = several.remote, several.farms[0]
    several.go(ui.PHONE)
    assert several.phone is None and page.state.text() == remote.OFF and not page.on.isChecked()
    page.on.click()
    channel = App.load(folder / "app.json")[0].channel
    assert phone.clean(channel) and several.app.phone_on
    until(several, lambda: page.state.text() == "Listening.")
    assert page.code.pixmap().isNull() and page.show_code.text() == "Show the code"
    page.show_code.click()                                  # only then can somebody see it who looks at the screen
    assert page.code.pixmap().width() == phone.code(phone.address(channel)).shape[1] * remote.SQUARE

    service.add(channel, "status")
    until(several, lambda: service.answers(1, 0))
    assert service.answers()[0]["message"] == f"1. Night Raider, level 42\nNot farming.\n\n2. {several.farms[1].title}\nNot farming."
    service.add(channel, "start night raider")
    until(several, farming(several, first))
    assert several.farms[1].mode == "idle" and "Your phone says: start." in several.villages[first].activity.toPlainText()
    service.add(channel, "stop")
    until(several, lambda: first.session.last_one)
    until(several, lambda: not first.session.busy)
    until(several, lambda: any("Stopped after the battle" in m["message"] for m in service.answers(1, 0)))     # it says that by itself

    old = several.phone
    [new] = [button for button in page.findChildren(QPushButton) if button.text() == "New link"]
    new.click()
    assert old.over.is_set() and several.app.channel != channel == old.channel and several.phone.channel == several.app.channel
    page.on.click()
    assert several.phone is None and several.app.channel and not App.load(folder / "app.json")[0].phone_on


class Way:
    """The connection to the internet, without one."""
    made = []

    def __init__(self, folder):
        self.address, self.state, self.ended = "https://night-raid.trycloudflare.com", "Connected.", ""
        self.made.append(self)

    def leave(self):
        self.ended = "goes on"

    def end(self):
        self.ended = "ended"


@pytest.fixture
def abroad(several, monkeypatch):
    """Another device, whose browser has the page open."""
    monkeypatch.setattr(anywhere, "PORT", 0)
    monkeypatch.setattr(anywhere, "Tunnel", Way)
    monkeypatch.setattr(anywhere.Server.__init__, "__defaults__", (0,))
    several.go(ui.WEB)
    several.online.on.click()

    def ask(**question):
        """(the status, the answer)"""
        def job():
            line = http.client.HTTPConnection("127.0.0.1", several.server.port, timeout=10)
            line.request("POST", "/ask", json.dumps(question), {"X-Key": several.app.web_key})
            reply = line.getresponse()
            body = reply.read()
            got.append((reply.status, json.loads(body) if reply.getheader("Content-Type") == "application/json" else body))
            line.close()
        got, worker = [], threading.Thread(target=job)
        worker.start()
        until(several, lambda: got)
        return got[0]
    several.ask = ask
    return several


def test_the_page_web(several, abroad, folder):
    page = several.online
    several.refresh()
    link = page.link
    assert link == f"https://night-raid.trycloudflare.com/#{several.app.web_key}" and App.load(folder / "app.json")[0].web_on
    assert page.state.text() == "Connected." and page.code.pixmap().isNull()
    page.show_code.click()
    assert page.code.pixmap().width() == phone.code(link).shape[1] * remote.SQUARE
    page.copy.click()
    assert QApplication.clipboard().text() == link
    [new] = [button for button in page.findChildren(QPushButton) if button.text() == "New key"]
    server, way = several.server, several.tunnel
    new.click()
    several.refresh()
    assert page.link != link and several.server is server and server.key == several.app.web_key and several.tunnel is way
    page.on.click()
    assert several.server is several.tunnel is None and way.ended == "ended" and not App.load(folder / "app.json")[0].web_on
    several.refresh()
    assert page.state.text() == online.OFF and not page.link and not page.steps.isVisibleTo(page)


def test_an_account_from_another_device(abroad):
    first, second = abroad.farms
    status, told = abroad.ask(does="look")
    assert status == 200 and [one["number"] for one in told["accounts"]] == [1, 2] and told["one"]["name"] == "Night Raider"
    me = {"number": 1, "whose": told["one"]["whose"]}
    assert abroad.ask(does="set", name="min_gold", value=750_000, **me)[1]["one"]["settings"]["min_gold"] == 750_000
    assert first.cfg.min_gold == 750_000 != second.cfg.min_gold and abroad.villages[first].fields["min_gold"].value() == 750_000
    assert abroad.ask(does="set", name="min_gold", value=-5, **me) == (409, {
        "problem": "\u201cAttack a base with this much gold or elixir\u201d cannot be set to that."})
    status, told = abroad.ask(does="start", number=1, whose=77)         # somebody has opened another account there
    assert status == 409 and told["problem"] == anywhere.OTHER and first.mode == "idle"

    assert abroad.ask(does="start", base="home", **me)[0] == 200
    until(abroad, farming(abroad, first))
    assert second.mode == "idle" and first.cfg.builder == "never"
    status, picture = abroad.ask(does="picture", **me)
    assert status == 200 and picture.startswith(b"\xff\xd8")
    assert abroad.ask(does="stop", **me)[1]["one"]["last_one"] and first.session.last_one
    assert not abroad.ask(**{"does": "go on"}, **me)[1]["one"]["last_one"]
    assert abroad.ask(**{"does": "stop now"}, **me)[0] == 200
    until(abroad, lambda: not first.session.busy)
    news = [line[1] for line in abroad.ask(does="look", number=1)[1]["one"]["news"]]
    assert "From your browser: start." in news and "From your browser: stop now." in news


def test_a_picture_for_a_browser_while_the_small_window_is_open(abroad):
    first = abroad.farms[0]
    abroad.change_size(True)
    assert not first.session._watched
    abroad.ask(does="picture", number=1)
    abroad.refresh()
    assert first.session._watched and not abroad.farms[1].session._watched
    abroad.desk.looked[1] -= anywhere.WATCHED
    abroad.refresh()
    assert not first.session._watched


def test_the_address_stays_when_a_new_version_comes(abroad):
    way = abroad.tunnel
    abroad.changing = True
    abroad.close()
    assert way.ended == "goes on" and abroad.server is None


def test_another_program_has_the_port(several, monkeypatch):
    def taken(*_):
        raise OSError("[WinError 10048]")
    monkeypatch.setattr(anywhere, "Server", taken)
    several.go(ui.WEB)
    several.online.on.click()
    several.refresh()
    assert several.online.state.text() == "It does not work here: [WinError 10048]."
    monkeypatch.setattr(anywhere, "Server", lambda *_: SimpleNamespace(work=lambda: None, end=lambda: None))
    monkeypatch.setattr(anywhere, "Tunnel", Way)
    several.refresh()
    assert several.server is None
    several.opened -= ui.AGAIN
    several.refresh()
    several.refresh()
    assert several.online.state.text() == "Connected."                  # that one is gone


# --- new versions ------------------------------------------------------------------------------------------------------
class Updates(update.Updater):
    """A new version is there as soon as the app looks for it. The helper is not started: it is tested on its own."""
    changes = ()

    def __init__(self, folder):
        super().__init__(folder, self.told, ["app"])

    def told(self, address, most):
        assert address == update.NEWEST
        return json.dumps({"version": "99.1", "commit": "c" * 40, "checksum": "d" * 64, "libraries": update.LIBRARIES,
                           "says": "More <b>loot</b>."}).encode()

    def _fetch(self):
        self.new, self.says = self.folder / "cocfarm", "99.1 is ready."

    def change(self, farming):
        self.changes, self.new = [*self.changes, farming], None
        return True


@pytest.fixture
def updates(several, folder):
    made = several.updater = several.about.updater = Updates(folder / "update")
    return made


def test_installs_a_new_version_between_two_battles(several, updates):
    page, (first, second) = several.about, several.farms
    several.show()
    several.go(ui.APP)
    assert page.says.text().startswith("This is version") and page.button.text() == "Look for a new version"
    page.button.click()
    until(several, lambda: updates.newer)
    assert page.says.text() == "99.1 is there. More <b>loot</b>." and page.button.text() == "Install 99.1" and not updates.new
    first.use(max_attacks=0, max_minutes=60)
    first.start(spent=(7, 600))                             # it has farmed for 10 minutes before
    until(several, farming(several, first))
    assert 2990 < first.ends()[1] < 3000 and first.comes() == "50 min left"
    page.button.click()
    until(several, lambda: not first.session.busy and updates.changes)
    [going] = updates.changes
    assert list(going) == [first.account.number]        # whichever number it got first
    [(attacks, seconds)] = going.values()
    assert attacks == 7 and 600 < seconds < 660
    assert not several.isVisible() and second.mode == "idle"        # the app has closed itself, and one account did not farm


def test_after_the_change_all_go_on(several, updates, service, monkeypatch):
    first, second = several.farms
    several.settle()                                        # an ordinary start of the app
    assert several.going == {}
    updates.folder.mkdir()
    (updates.folder / "change.json").write_text(json.dumps({"at": time.time(), "to": ui.VERSION, "farming": {"2": [3, 1200], "9": [1, 1]}}))
    second.use(max_attacks=20, max_minutes=60)
    several.settle()
    until(several, farming(several, second))
    assert second.spent[0] == 3 and 2390 < second.ends()[1] < 2400 and first.mode == "idle" and list(several.going) == [9]
    assert f"{ui.VERSION} is installed." in several.villages[several.farm].activity.toPlainText()
    second.stop()
    until(several, lambda: not second.session.busy)
    several.refresh()
    assert second.mode == "idle"                            # it goes on only once


def test_new_versions_by_themselves_and_by_phone(several, updates, folder, service, monkeypatch):
    first, second = several.farms
    several.refresh()
    assert updates.worker is None                           # the app does not look unless the player wants that
    for one in (first, second):
        one.start()
        until(several, farming(several, one))
    several.about.by_itself.click()
    assert App.load(folder / "app.json")[0].updates
    until(several, lambda: updates.new and first.session.last_one and second.session.last_one or updates.changes)
    second.session.stop_after_battle(False)                 # the player wants this one to go on
    until(several, lambda: not first.session.busy or updates.changes)
    if second.session.busy:
        several.refresh()
        assert not updates.changes and not second.session.last_one
        second.stop()
    until(several, lambda: updates.changes)

    channel = phone.new_channel()
    several.app.channel, several.app.phone_on, several.app.updates = channel, True, False
    several._listen()
    until(several, lambda: several.phone.connected)
    service.add(channel, "report")
    until(several, lambda: any(" in 0 minutes brought " in m["message"] or "It has just begun." in m["message"]
                               or "It did not farm" in m["message"] for m in service.answers(1, 0)))
    service.add(channel, "update")
    until(several, lambda: any(m["message"] == "99.1 is ready." for m in service.answers(1, 0)))
    until(several, lambda: len(updates.changes) == 2)


def test_no_new_version_just_before_an_account_starts_by_itself(several, updates):
    first = several.farms[0]
    several.show()
    updates.look(install=True)
    updates.worker.join()
    first.due = time.time() + 60
    several.refresh()
    assert updates.new and not updates.changes and several.isVisible()
    first.due = time.time() + 3600
    several.refresh()
    assert updates.changes == [{}] and not several.isVisible()


def test_the_builder_base_has_its_own_colours_and_dashboard(several, folder):
    first, second = several.farms
    several.go(first)
    several.show()
    page = several.villages[first]
    assert several.root.look is look.HOME and page.pages.currentWidget() is page.leaves[False, "Live"]
    put_there = [(300, "Started, version 2.12.0."), (299, f"Account {first.account.number}, level 42")]
    put_there += [(290 - 60 * n, text) for n in range(3) for text in (
        f"Builder Base: attack {n + 1} over, {(200, 150, 100)[n]}% destroyed, {(6, 4, 3)[n]} stars, both halves.",
        "The Builder Base paid 100,000 builder gold.", "The elixir cart had 50,000 builder elixir.")]
    now = time.time()
    (folder / "log.txt").write_text("".join(time.strftime("%Y-%m-%d %H:%M:%S  ", time.localtime(now - ago)) + text + "\n"
                                            for ago, text in put_there))
    first.use(builder="only")
    several.refresh()
    several.refresh()
    # the page went along, and the whole window with it
    assert page.pages.currentWidget() is page.dashboard and several.root.look is look.FORGE
    said = {name: value.text() for name, value in page.dashboard.stats.items()}
    assert (said["attacks"], said["percent"], said["stars"], said["perfect"]) == ("3", "150%", "4.3", "1")
    assert (said["gold"], said["elixir"]) == ("300,000", "150,000")
    assert several.ways[first].look is look.FORGE and several.ways[second].look is look.HOME
    # on the other pages only what belongs to this account is orange
    several.go(ui.CONTROL)
    several.refresh()
    assert several.root.look is look.HOME and several.control.top.look is look.HOME
    assert several.control.cards[first].look is look.FORGE and several.control.cards[second].look is look.HOME
    # the player looks at the other base, and the page stays there
    several.go(first)
    page.bases.home.click()
    several.refresh()
    assert several.root.look is look.HOME and page.pages.currentWidget() is page.leaves[False, "Live"]
    page.open_tab("Settings", builder=True)
    several.refresh()
    assert several.root.look is look.FORGE and page.pages.currentWidget() is page.leaves[True, "Settings"]
    first.use(builder="never")                              # while the player sets something, the page does not jump away
    several.refresh()
    assert page.pages.currentWidget() is page.leaves[True, "Settings"] and not first.there
    second.use(builder="only")
    first.use(builder="only")
    several.go(ui.CONTROL)
    several.refresh()
    assert several.control.top.look is look.FORGE and several.control.nights["attacks"].text() == "3"


def test_start_farms_in_the_base_that_is_shown(several, folder):
    first, second = several.farms
    several.go(first)
    page, begun = several.villages[first], []
    first.start = lambda *_: begun.append(first.cfg.builder)
    page.open_tab("Settings", builder=True)
    page.start.click()
    assert begun == ["only"] and first.there and second.cfg.builder == "never"
    page.open_tab("Settings", builder=False)
    page.start.click()
    assert begun == ["only", "never"] and not first.there
    # both bases show the schedule of the account, and the same field on the other page goes along
    there = {name: one for name, one in page.shared if one is not page.fields[name]}
    there["stop_walls"].click()
    assert first.cfg.stop_walls and page.fields["stop_walls"].isChecked()
    page.fields["stop_walls"].click()
    assert not first.cfg.stop_walls and not there["stop_walls"].isChecked()
    first.use(plan=NIGHTLY)
    several.refresh()
    assert page.plans[True][0].text() == page.plans[False][0].text() == "Every day, 10:00 PM to 7:00 AM, Home village"
    # each base has its own time limit
    first.use(builder="only", max_minutes=60, builder_minutes=120)
    assert first.cfg.longest == 120 and Config(max_minutes=60, builder_minutes=120).longest == 60
    first.use(builder="between")                            # an older version could be set to that
    assert first.cfg.builder == "never"
