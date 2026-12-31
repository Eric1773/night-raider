import json

import pytest

from cocfarm import config
from cocfarm.accounts import Accounts
from cocfarm.history import History, by_account


def test_an_account_that_counted_twice_becomes_one_again(tmp_path):
    """Its level had been read with a digit too many. The one that was used last is the first in the file."""
    def saved(number, level, name, **settings):
        return {"number": number, "level": level, "name": name, "settings": settings or None}

    path = tmp_path / "accounts.json"
    path.write_text(json.dumps([saved(5, 623, "Mr. Moss", min_gold=500_000), saved(1, 174, "Mr. Moss", min_gold=1_000_000),
                                saved(2, 61, "Mr Moss", min_gold=250_000), saved(3, 187, "Somebody")]))
    accounts = Accounts(path)
    assert [(a.number, a.level, a.settings and a.settings["min_gold"]) for a in accounts.all] == \
        [(2, 62, 500_000), (1, 174, 1_000_000), (3, 187, None)]
    assert accounts.same == {5: 2} and accounts.expected().number == 2
    assert accounts.meet((63, "Mr. Moss")).number == 2 and accounts.settings(accounts.open).min_gold == 500_000
    assert accounts.meet((19, "Mr. Moss")).number == 6                  # 5 is in the log already
    again = Accounts(path)                                              # it stays so
    assert again.same == {5: 2} and [a.number for a in again.all] == [6, 2, 1, 3]
    log = tmp_path / "log.txt"
    log.write_text("2026-12-23 01:00:00  Started, version 1.12.0.\n2026-12-23 01:00:05  Account 5, level 623\n"
                   "2026-12-23 01:10:00  Battle 1 over: 400,000 gold, 300,000 elixir, bonus included.\n")
    history = History(log, again.same)
    history.read()
    assert list(by_account(history.runs)) == [2]


def test_the_level_of_an_account_is_misread_now_and_then(tmp_path):
    """Seen: 62, 623 and 1623 for the same account, and 74 for 174."""
    path = tmp_path / "accounts.json"
    path.write_text(json.dumps([{"number": n, "level": level, "name": name, "settings": {"min_gold": gold}} for n, level, name, gold in (
        (5, 623, "Q.Z", 500_000), (6, 1623, "Q.Z", 7), (2, 62, "Q.Z", 380_000), (1, 174, "Mr. Moss", 1_000_000))]))
    accounts = Accounts(path)
    assert [(a.number, a.level, a.also, a.settings["min_gold"]) for a in accounts.all] == [(2, 62, [5, 6], 500_000), (1, 174, [], 1_000_000)]
    accounts.window = "Somebody"
    assert accounts.meet((62, "Q.Z")).number == 2
    assert accounts.meet((623, "Q.Z")).number == 2 and accounts.meet((6, "Q.Z")).number == 2 and accounts.meet((62, "Q.Z")).number == 2
    beside = accounts.beside()                                          # the other window, of another player
    beside.window = "Somebody else"
    assert beside.meet((174, "Mr. Moss")).number == 1 and beside.meet((74, "Mr. Moss")).number == 1
    assert beside.meet((90, "Another")).number == 7                     # that is really another one
    assert beside.meet((62, "Q.Z")).number == 2 and accounts.open.number == 2


def test_a_new_account_never_takes_a_number_that_is_in_the_log(tmp_path):
    path = tmp_path / "accounts.json"
    path.write_text(json.dumps([{"number": 3, "level": 311, "name": "x", "settings": None},
                                {"number": 1, "level": 31, "name": "Mr. Moss", "settings": None}]))
    assert Accounts(path).meet((187, "Somebody")).number == 4


def test_whose_window_it_probably_is(tmp_path):
    path = tmp_path / "accounts.json"
    path.write_text(json.dumps([{"number": 2, "level": 96, "name": "Luna", "window": "B"},
                                {"number": 1, "level": 42, "name": "Raven", "window": "A"}]))
    accounts = Accounts(path)
    beside = accounts.beside()
    assert accounts.open is None and accounts.expected().number == 2 and beside.expected() is None      # no title says it
    accounts.window, beside.window = "A", "B"
    assert (accounts.expected().number, beside.expected().number) == (1, 2)
    accounts.window = "C"
    assert accounts.expected(accounts.all[0]) is None                                                   # somebody new


def test_the_player_can_go_back_to_this_version(tmp_path):
    """A later one may have saved more than this one knows. Nothing else gets lost for that."""
    saved = {"number": 2, "level": 96, "name": "Luna", "settings": {"min_gold": 700_000, "from_later": 1}, "from_later": [1, 2]}
    (tmp_path / "accounts.json").write_text(json.dumps([saved]))
    accounts = Accounts(tmp_path / "accounts.json")
    assert accounts.all[0].name == "Luna" and accounts.settings(accounts.all[0]).min_gold == 700_000
    (tmp_path / "app.json").write_text(json.dumps({"place": [1, 2, 3, 4], "from_later": True}))
    assert config.App.load(tmp_path / "app.json") == (config.App(place=[1, 2, 3, 4]), {})


def test_the_old_file_stays_until_the_new_one_is_whole(tmp_path, monkeypatch):
    path = tmp_path / "app.json"
    config.App(place=[1, 2, 3, 4]).save(path)
    monkeypatch.setattr(config.os, "fsync", lambda number: 1 / 0)               # the PC is shut down in the middle of it
    with pytest.raises(ZeroDivisionError):
        config.App(place=[5, 6, 7, 8]).save(path)
    assert config.App.load(path)[0].place == [1, 2, 3, 4]
    monkeypatch.undo()
    monkeypatch.setattr(config.Path, "replace", lambda *_: open(tmp_path / "missing" / "file"))     # as Windows refuses it
    config.App(place=[5, 6, 7, 8]).save(path)
    assert config.App.load(path)[0].place == [5, 6, 7, 8]


def test_an_account_with_a_new_name_keeps_its_settings():
    accounts = Accounts()
    accounts.window = "one"
    account = accounts.meet((50, "n-one"))
    accounts.keep(account, config.Config(auto=True))
    assert accounts.meet((51, "Quite Different")) is account and account.name == "Quite Different"
    assert accounts.settings(account).auto and accounts.meet((70, "Another")) is not account
    accounts.window = "two"
    assert accounts.meet((51, "zzzz")) is not account
