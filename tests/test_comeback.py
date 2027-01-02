"""An account that plays by itself: when it comes back, and what it does then."""
import json
import time
from dataclasses import replace

import pytest

from cocfarm import VERSION, comeback, planner, schedule
from cocfarm.accounts import Accounts
from cocfarm.comeback import UNDER_WAY, Visit
from cocfarm.config import Config
from cocfarm.farm import Farm
from cocfarm.schedule import BUILDER, HOME, Pace
from cocfarm.upgrades import Upgrades
from tests.fake_builder import BuilderGame
from tests.fake_game import FakeGame
from tests.fake_menu import ARMY, VILLAGE, Item
from tests.playing import RICH, play

HOUR, NOW = 3600, 1_800_000_000
ALONE = dict(auto=True, lab=True, buildings=True)


def note(jobs, stored=(0, 0), most=(0, 0), at=NOW, problem=False):
    return {"at": at, "jobs": jobs, "stored": list(stored), "most": list(most), "problem": problem, "by": VERSION}


def test_comes_back_before_the_next_upgrade_is_done():
    cfg = Config(auto=True, lab=True, buildings=True, builder_lab=True)
    notes = {HOME: note([("Cannon", NOW + 10 * HOUR), ("Yeti", NOW + 30 * HOUR)]), BUILDER: note([("Bomber", NOW + 5 * HOUR)])}
    made = comeback.visits(notes, cfg, {}, NOW)
    assert made == [Visit(NOW + 4 * HOUR, NOW + 5 * HOUR, BUILDER, "Bomber"), Visit(NOW + 9 * HOUR, NOW + 10 * HOUR, HOME, "Cannon"),
                    Visit(NOW + 29 * HOUR, NOW + 30 * HOUR, HOME, "Yeti")]
    assert [one.base for one in comeback.visits(notes, replace(cfg, builder_lab=False), {}, NOW)] == [HOME, HOME]
    assert comeback.visits({}, cfg, {}, NOW) == [Visit(NOW, 0, HOME, ""), Visit(NOW, 0, BUILDER, "")]        # it looks at once
    assert comeback.visits({HOME: note([])}, Config(lab=True), {}, NOW)[0].start == NOW + 24 * HOUR
    assert comeback.visits({HOME: note([], problem=True)}, Config(lab=True), {}, NOW)[0].start == NOW + 3 * HOUR


def test_the_time_it_takes_to_fill_the_storages():
    filled = lambda missing, loot: comeback.lead(note([], (10_000_000 - missing, 10_000_000), (10_000_000, 10_000_000)), Pace(loot)) / 60
    assert filled(5_000_000, 5_000_000) == pytest.approx(69) and filled(10_000_000, 5_000_000) == pytest.approx(138)
    assert filled(400_000, 5_000_000) == 30 and filled(200_000, 5_000_000) == 0 and filled(10_000_000, 1_000_000) == 180          # never less, never more
    one_kind = note([], (10_000_000, 4_000_000), (10_000_000, 10_000_000))      # only elixir is missing, and it comes more slowly
    assert comeback.lead(one_kind, Pace(8_000_000, gold=5_000_000, elixir=3_000_000)) == pytest.approx(2 * HOUR * 1.15)
    assert comeback.lead(note([], (0, 0), (9, 9)), None) == HOUR                        # nobody knows how fast it farms


def test_a_storage_that_was_never_full_is_not_taken_for_full():
    pace = Pace(2_000_000)
    seen = comeback.written(None, {}, (700_000, 1_300_000), NOW)
    assert comeback.lead(seen, pace) == 0                                               # as far as it knows
    known = comeback.written(seen, {}, (700_000, 1_300_000), NOW, holds=(3_000_000, 3_000_000))
    assert known["most"] == [3_000_000, 3_000_000] and comeback.lead(known, pace) == pytest.approx(4_000_000 / 2_000_000 * HOUR * 1.15)
    assert comeback.written(known, {}, (0, 5), NOW)["most"] == [3_000_000, 3_000_000]
    assert comeback.written(known, {}, (3_100_000, 5), NOW, holds=(3_050_000, 0))["most"] == [3_100_000, 3_000_000]


def test_its_bar_says_how_much_a_storage_holds(monkeypatch):
    accounts = Accounts()
    account = accounts.meet((50, "n-one"))
    game = FakeGame([RICH], menu={VILLAGE: [Item("Cannon", {"gold": 1_000_000})]}, builders=2, players=[(50, "n-one")],
                    storages=(6_000_000, 3_000_000))
    play(game, accounts=accounts, visit=0.0, max_attacks=1, **ALONE)
    assert account.notes[HOME]["most"] == pytest.approx([24_000_000] * 2, rel=0.03)


def test_a_look_that_loses_the_hours_does_not_count():
    done, now = NOW + 3 * HOUR + 180, NOW + 0.75 * HOUR
    see = lambda jobs, unread=(), before=done: comeback.steady(jobs, unread, {"Cannon": before}, now)
    assert see({"Cannon": now + 18 * 60}) == {"Cannon": done} == see({}, {"Cannon"})
    assert see({"Cannon": now + 40 * 60}) == {"Cannon": now + 40 * 60}                  # somebody has made it faster
    assert see({"Cannon": done - HOUR + 20}) == {"Cannon": done}                       # a 6 that looked like a 5
    assert see({"Cannon": done + 30}) == {"Cannon": done + 30} and see({}) == {}
    assert see({"Cannon": done + 240 * HOUR}) == {"Cannon": done}                       # 1d that looked like 11d
    days = now + 27.5 * HOUR
    assert see({"Cannon": now + 3 * HOUR}, before=days) == {"Cannon": days}
    assert see({"Cannon": now + 9 * HOUR}, before=days) == {"Cannon": now + 9 * HOUR}


def test_notes_what_is_under_way_after_the_window_of_the_goblin(monkeypatch, capsys):
    """Seen: the menu was still open behind it, and the bot looked three times at the picture from before."""
    looks, seen = [], Upgrades.under_way
    monkeypatch.setattr(Upgrades, "under_way", lambda self: looks.append(seen(self)) or looks[-1])
    accounts = Accounts()
    account = accounts.meet((50, "n-one"))
    page = [Item("Cannon", {"gold": 1_000_000}, busy=True, takes=7200), Item("Mortar", {"gold": 1_100_000})]
    game = FakeGame([RICH], menu={VILLAGE: page}, builders=0, storages=(6_000_000, 6_000_000), players=[(50, "n-one")])
    game.helper = True
    play(game, accounts=accounts, visit=0.0, max_attacks=1, **ALONE | dict(lab=False, builders_free=0))
    assert game.goblins == 1 and [what for what, _ in account.notes[HOME]["jobs"]] == ["Cannon"]
    assert "Buildings: I stopped here" in capsys.readouterr().out and looks and None not in looks


@pytest.mark.parametrize("bad, left", [(1, 0), (99, 1)])
def test_a_look_that_shows_nothing_does_not_count_as_nothing_under_way(monkeypatch, bad, left):
    """Seen: a window was in front of the Build menu, and the village was to be looked at a day later only."""
    accounts, looks = Accounts(), [0]
    account = accounts.meet((50, "n-one"))
    accounts.note(account, HOME, comeback.written(None, {"Yeti": time.time() + 9000}, (0, 0), time.time()))
    seen = Upgrades.under_way

    def under_way(self):
        looks[0] += 1
        return None if looks[0] <= bad else seen(self)
    monkeypatch.setattr(Upgrades, "under_way", under_way)
    game = FakeGame([RICH], menu={VILLAGE: [Item("Cannon", {"gold": 1_000_000}, busy=True, takes=7200)]}, builders=0, players=[(50, "n-one")])
    play(game, accounts=accounts, visit=0.0, max_attacks=2, **ALONE)
    note = account.notes[HOME]
    assert [what for what, _ in note["jobs"]] == (["Yeti"] if left else ["Cannon"]) and note["problem"] == bool(left) and looks[0] <= 4


def test_remembers_it_for_the_next_run(tmp_path):
    accounts = Accounts(tmp_path / "accounts.json")
    account = accounts.meet((50, "n-one"))
    accounts.note(account, HOME, comeback.written(None, {"Yeti": NOW + 9.0, "Cannon": NOW + 5.0}, (5, 7), NOW))
    accounts.note(account, HOME, comeback.written(account.notes[HOME], {"Yeti": NOW + 9.0}, (6, 2), NOW + 1))
    known = Accounts(tmp_path / "accounts.json").all[0]
    assert known.notes == {HOME: note([("Yeti", NOW + 9.0)], (6, 2), (6, 7), NOW + 1)}
    saved = json.loads((tmp_path / "accounts.json").read_text())
    saved[0]["notes"] = {HOME: {"at": "never"}, BUILDER: 5}
    (tmp_path / "accounts.json").write_text(json.dumps(saved))
    assert Accounts(tmp_path / "accounts.json").all[0].notes == {}


def alone(monkeypatch, game, visit, **settings):
    """A run that has come back for an upgrade, with the clock of the pretend game."""
    monkeypatch.setattr(time, "time", lambda: NOW + game.now)
    accounts = Accounts()
    bot, reason = play(game, accounts=accounts, visit=visit, max_minutes=20, builder_minutes=20, **{**ALONE, **settings})
    return bot, reason, accounts.all[0].notes


def menu():
    return {VILLAGE: [Item("Archer Tower", busy=True, locked=True, takes=2 * HOUR), Item("Cannon", {"gold": 1_600_000}), Item("Bomb", {"gold": 900_000}),
                      Item("Wall x 30", {"gold": 200_000})],
            ARMY: [Item("Yeti", busy=True, locked=True, takes=9 * HOUR)]}


def test_starts_what_can_begin_and_leaves(monkeypatch, capsys):
    game = FakeGame([RICH], players=[(50, "n-one")], alone=True, menu=menu(), builders=2, lab=0, storages=(2_000_000, 500_000), walls=[[200_000, 30]])
    bot, reason, notes = alone(monkeypatch, game, 0, walls=True)
    assert reason == UNDER_WAY and [name for name, _ in game.started] == ["Cannon"] and not game.attacked
    assert game.builders == 1
    jobs = dict(notes[HOME]["jobs"])
    assert jobs["Archer Tower"] == pytest.approx(NOW + 2 * HOUR, abs=200) and jobs["Yeti"] == pytest.approx(NOW + 9 * HOUR, abs=200)
    assert "Cannon" in jobs and notes[HOME]["most"][0] >= 300_000


def test_fills_the_storages_until_the_upgrade_is_done(monkeypatch, capsys):
    monkeypatch.setattr(comeback, "WAITS", HOUR)
    those = menu()
    game = FakeGame([RICH], players=[(50, "n-one")], alone=True, menu=those, builders=1, lab=0, storages=(200_000, 200_000), walls=[[200_000, 30]], most=3_000_000)
    those[VILLAGE][0].takes = HOUR
    bot, reason, notes = alone(monkeypatch, game, NOW + HOUR, walls=True)
    out = capsys.readouterr().out
    assert reason == UNDER_WAY and game.attacked and [name for name, _ in game.started] == ["Cannon"]
    assert "Both storages are full, ready for the next upgrade." in out
    assert "wall" not in out[:out.index("Started the upgrade of Cannon")].replace("Walls", "").lower()      # nothing for walls before that


@pytest.mark.parametrize("auto", [True, False])
def test_a_run_of_the_player_moves_on_with_full_storages(monkeypatch, auto):
    """All builders are busy: what more battles bring is lost."""
    game = FakeGame([RICH], players=[(50, "n-one")], alone=True, menu=menu(), builders=0, lab=0, storages=(200_000, 200_000), walls=[[200_000, 30]], most=2_000_000)
    bot, reason, notes = alone(monkeypatch, game, None, walls=True, auto=auto, max_attacks=12)
    assert not game.started and (reason == UNDER_WAY) == auto and (len(game.attacked) < 12) == auto
    assert not auto or "Archer Tower" in dict(notes[HOME]["jobs"]) and notes[HOME]["stored"] == [2_000_000, 2_000_000]


def test_knows_at_once_that_the_storages_are_full(monkeypatch, tmp_path):
    """It learns how much they hold, and the next run does not need any battles to see that they are full, also without their bars."""
    monkeypatch.setattr("cocfarm.screen.night_bars", lambda image: (None, None))
    monkeypatch.setattr(time, "time", lambda: NOW + game.now)
    path, fought = tmp_path / "a.json", []
    for most, stored in ((2_000_000, 200_000), (2_000_000, 1_985_000), (2_400_000, 2_100_000)):         # then a storage was upgraded
        game = FakeGame([RICH], players=[(50, "n-one")], alone=True, menu=menu(), builders=0, lab=0, storages=(stored, stored), most=most)
        _, reason = play(game, accounts=Accounts(path), max_attacks=12, **ALONE)
        assert reason == UNDER_WAY
        fought.append(len(game.attacked))
    assert fought[0] >= 3 and fought[1] == 0 and fought[2] >= 3
    assert Accounts(path).all[0].room == {"gold": 2_400_000, "elixir": 2_400_000}


def test_the_bars_say_that_the_storages_are_full(monkeypatch):
    monkeypatch.setattr("cocfarm.screen.night_bars", lambda image: (0.99, 1.0))
    game = FakeGame([RICH], players=[(50, "n-one")], alone=True, menu=menu(), builders=0, lab=0, storages=(2_000_000, 2_000_000), most=2_000_000)
    _, reason, _ = alone(monkeypatch, game, None)
    assert reason == UNDER_WAY and not game.attacked


@pytest.mark.parametrize("walls", [True, False])
def test_the_last_builder_works_at_once_if_no_wall_is_left(monkeypatch, walls):
    those = {VILLAGE: menu()[VILLAGE][:3], ARMY: menu()[ARMY]}
    game = FakeGame([RICH], players=[(50, "n-one")], alone=True, menu=those, builders=1, lab=0, storages=(2_000_000, 500_000), most=2_000_000)
    monkeypatch.setattr(time, "time", lambda: NOW + game.now)
    accounts = Accounts()
    account = accounts.meet((50, "n-one"))
    accounts.keep(account, Config(walls=walls, **ALONE))
    accounts.no_wall_left(account, 300_000)
    _, reason = play(game, accounts=accounts, visit=0, max_minutes=20, walls=walls, **ALONE)
    assert reason == UNDER_WAY and [name for name, _ in game.started] == ["Cannon"] and len(game.attacked) <= 1


def test_the_same_run_in_the_builder_base(monkeypatch):
    there = {VILLAGE: [Item("Archer Tower", busy=True, locked=True, takes=5 * HOUR), Item("Crusher", {"gold": 450_000})],
             ARMY: [Item("Bomber", busy=True, locked=True, takes=8 * HOUR)]}
    game = BuilderGame([RICH], players=[(50, "n-one")], day=(8, 8), hides=True, icons=True, night_menu=there, night_builders=1)
    game.most, game.most_gold = 1_300_000, 700_000
    bot, reason, notes = alone(monkeypatch, game, None, builder="only", builder_buildings=True, builder_lab=True, builder_cart=True, builder_walls=True)
    assert reason == UNDER_WAY and [name for name, _ in game.hall.started] == ["Crusher"] and {"Archer Tower", "Bomber"} <= set(dict(notes[BUILDER]["jobs"]))


@pytest.mark.parametrize("day, most, fights", [((3, 8), 9_000_000, True), ((8, 8), 9_000_000, False), ((3, 8), 700_000, False)])
def test_finishes_the_bonus_of_the_day_before_it_goes(monkeypatch, day, most, fights):
    """On Dec 31, it left with 7 of 8 stars. With full storages the bonus would be lost."""
    there = {VILLAGE: [Item("Archer Tower", busy=True, locked=True, takes=5 * HOUR)], ARMY: [Item("Bomber", busy=True, locked=True, takes=8 * HOUR)]}
    game = BuilderGame([RICH], players=[(50, "n-one")], day=day, hides=True, icons=True, night_menu=there, night_builders=0)
    game.most = game.most_gold = most
    game.night_gold = game.night_elixir = 700_000
    bot, reason, _ = alone(monkeypatch, game, 0, builder="only", builder_buildings=True, builder_lab=True)
    assert reason == UNDER_WAY and bool(game.battles) == fights and (game.day[0] == 8 or not fights) and len(game.battles) <= 8


def test_looks_again_after_an_update():
    """The laboratory of the other base stood free, because an older version could not open its page."""
    cfg = Config(auto=True, builder_lab=True)
    old = comeback.understood({BUILDER: {**note([("Builder Hall", NOW + 9 * HOUR)]), "by": "2.17.8"}})
    assert [(one.start, one.until) for one in comeback.visits(old, cfg, {}, NOW + 60)] == [(NOW, 0)]
    new = comeback.understood({BUILDER: comeback.written(old[BUILDER], {"Builder Hall": NOW + 9 * HOUR}, (0, 0), NOW)})
    assert [one.what for one in comeback.visits(new, cfg, {}, NOW + 60)] == ["Builder Hall"]


def test_the_last_builder_starts_before_the_next_battle(monkeypatch):
    """No wall was left in the last run. One look at the list confirms that, and then nobody waits for a battle."""
    monkeypatch.setattr(time, "time", lambda: NOW + game.now)
    accounts = Accounts()
    accounts.no_wall_left(accounts.meet((50, "n-one")), 500_000)
    there = {VILLAGE: [Item("Cannon", {"gold": 1_600_000}), Item("Bomb", {"gold": 900_000})], ARMY: [Item("Yeti", busy=True, locked=True, takes=9 * HOUR)]}
    game = FakeGame([RICH], players=[(50, "n-one")], alone=True, menu=there, builders=1, lab=0, storages=(9_000_000, 9_000_000), most=9_000_000)
    bot, reason = play(game, accounts=accounts, visit=NOW, max_minutes=60, **{**ALONE, "walls": True})
    assert reason == UNDER_WAY and [name for name, _ in game.started] == ["Cannon"] and not game.attacked


def test_goes_on_while_the_schedule_says_so(monkeypatch):
    game = FakeGame([RICH], players=[(50, "n-one")], alone=True, menu=menu(), builders=1, lab=0, storages=(200_000, 200_000), walls=[[200_000, 30]])
    bot, reason, _ = alone(monkeypatch, game, 0, max_attacks=3, plan=((schedule.WEEK, 0, 0, HOME),))
    assert reason == "Reached the attack limit." and len(game.attacked) == 3


@pytest.mark.parametrize("wait", [0, HOUR])
def test_the_same_in_the_builder_base(monkeypatch, wait, capsys):
    monkeypatch.setattr(comeback, "WAITS", HOUR)
    there = {VILLAGE: [Item("Archer Tower", busy=True, locked=True, takes=wait or 5 * HOUR), Item("Crusher", {"gold": 450_000})],
             ARMY: [Item("Bomber", busy=True, locked=True, takes=8 * HOUR)]}
    game = BuilderGame([RICH], players=[(50, "n-one")], day=(8, 8), hides=True, icons=True, night_menu=there, night_builders=1 if wait else 2)
    game.most, game.most_gold = 1_300_000, 700_000
    bot, reason, notes = alone(monkeypatch, game, wait and NOW + wait, builder="only", builder_buildings=True, builder_lab=True, builder_cart=True)
    out = capsys.readouterr().out
    assert reason == UNDER_WAY and [name for name, _ in game.hall.started] == ["Crusher"]
    assert set(dict(notes[BUILDER]["jobs"])) >= {"Bomber", "Crusher"} and HOME not in notes
    assert ("I wait until" in out) == bool(wait)


def test_leaves_if_the_storages_are_full_long_before_that(monkeypatch):
    """The other base can use the time. It comes back when the upgrade is done, and not before."""
    those = menu()
    those[VILLAGE][0].takes = 2 * HOUR
    game = FakeGame([RICH], players=[(50, "n-one")], alone=True, menu=those, builders=1, lab=0, storages=(200_000, 200_000), walls=[[200_000, 30]], most=2_000_000)
    bot, reason, notes = alone(monkeypatch, game, NOW + 2 * HOUR)
    assert reason == UNDER_WAY and game.attacked and not game.started and game.now < HOUR and not notes[HOME]["problem"]
    first = comeback.visits(notes, Config(lab=True, buildings=True), {}, NOW + game.now)[0]
    assert first.what == "Archer Tower" and first.start == first.until


@pytest.mark.parametrize("visit", [0, None])
def test_never_fights_twice_for_nothing(monkeypatch, visit):
    """Both storages are full and nothing is bought, for a reason that it does not know: here it cannot see who is free."""
    monkeypatch.setattr("cocfarm.upgrades.Upgrades._free", lambda self, step: None)
    game = FakeGame([RICH], players=[(50, "n-one")], alone=True, menu=menu(), builders=0, lab=0, storages=(1_990_000, 1_990_000), most=2_000_000)
    monkeypatch.setattr("cocfarm.screen.night_bars", lambda image: (1.0, 1.0))
    bot, reason, notes = alone(monkeypatch, game, visit)
    assert reason == UNDER_WAY and len(game.attacked) == 1 and notes[HOME]["problem"]


def test_there_is_room_again_after_a_wall(monkeypatch):
    monkeypatch.setattr("cocfarm.screen.night_bars", lambda image: (game.have["gold"] / 2_000_000, game.have["elixir"] / 2_000_000))
    game = FakeGame([RICH], players=[(50, "n-one")], alone=True, menu=menu(), builders=1, lab=0, storages=(2_000_000, 2_000_000), walls=[[200_000, 30]], most=2_000_000)
    bot, reason, _ = alone(monkeypatch, game, None, walls=True, max_attacks=2)
    assert reason == "Reached the attack limit." and game.upgraded and not bot.upgrades.all_full


def test_a_start_goes_where_there_is_something_to_do():
    cfg = Config(auto=True, lab=True, builder_lab=True)
    soon, late = note([("Yeti", NOW + 60)]), note([("Yeti", NOW + 90 * HOUR)], (99, 99), (100, 100))
    empty = note([("Yeti", NOW + 90 * HOUR)], (5, 5), (100, 100))
    best = lambda home, there, cfg=cfg: comeback.best({HOME: home, BUILDER: there}, cfg, NOW)
    assert best(late, soon) == best(late, empty) == BUILDER and best(empty, late) == best(late, late) == best(soon, soon) == HOME
    assert best(late, soon, replace(cfg, builder_lab=False)) == HOME and comeback.best({HOME: late}, cfg, NOW) == BUILDER


# --- the app ----------------------------------------------------------------------------------------------------------
class Quiet:
    """A session that only notes when it is started."""
    def __init__(self, accounts):
        self.accounts, self.busy, self.bot, self.number, self.title = accounts, False, None, 1, ""
        self.mode, self.until, self.address, self.reason, self.started, self.ended = "idle", None, "", "", 0.0, 0.0
        self.runs, self.said, self.lines, self.last_one = [], [], [], False

    def start(self, cfg, on_time, spent, visit):
        self.runs.append((cfg.builder, visit))
        self.busy, self.mode, self.started = True, "running", time.time()

    def log(self, message):
        self.said.append(message)

    def over(self, reason, problem=False):
        self.ended = time.time()
        self.busy, self.mode, self.reason, self.bot = False, "idle", reason, type("Bot", (), {"problem": problem, "account": None})()


@pytest.fixture
def farm(monkeypatch):
    clock = [NOW]
    monkeypatch.setattr(time, "time", lambda: clock[0])
    accounts = Accounts()
    account = accounts.meet((50, "n-one"))
    accounts.keep(account, Config())
    made = Farm(Quiet(accounts), Config())
    made.clock = clock
    return made


def test_the_app_starts_it_for_each_upgrade(farm):
    farm.on_time()
    assert not farm.session.runs and farm.next_start() is None
    farm.use(auto=True)
    assert all(getattr(farm.cfg, name) for name in comeback.ALL_OF_IT)      # it does all there is to do
    farm.use(pets=False)
    assert farm.cfg.auto and not farm.cfg.pets                              # but for what the player switches off again
    farm.on_time()
    assert not farm.session.runs                                            # a moment later, so that nobody is surprised
    farm.clock[0] += 61
    farm.on_time()
    assert farm.session.runs == [("never", 0)]
    farm.session.accounts.note(farm.account, HOME, note([("Cannon", farm.clock[0] + 10 * HOUR)]))
    farm.session.over(UNDER_WAY)
    farm.on_time()
    farm.clock[0] += 61
    farm.on_time()
    assert farm.session.runs[1:] == [("only", 0)]                           # then the Builder Base
    farm.session.accounts.note(farm.account, BUILDER, note([("Crusher", farm.clock[0] + 30 * HOUR)]))
    farm.session.over(UNDER_WAY)
    farm.on_time()
    assert "Cannon is done" in farm.session.said[-1] and "I come back" in farm.session.said[-1]
    assert farm.next_start() == (NOW + 61 + 9 * HOUR, HOME) and farm.comes().startswith("Next run")
    farm.clock[0] = NOW + 61 + 9 * HOUR - 5
    farm.on_time()
    assert len(farm.session.runs) == 2
    farm.clock[0] += 10
    farm.on_time()
    assert farm.session.runs[2:] == [("never", NOW + 61 + 10 * HOUR)]


def test_goes_on_in_the_other_base_with_a_clock_that_moves(farm, monkeypatch):
    """Each look at the clock is a little later than the last one."""
    def later():
        farm.clock[0] += 1e-6
        return farm.clock[0]
    monkeypatch.setattr(time, "time", later)
    farm.use(auto=True)
    farm.start()
    farm.on_time()
    farm.session.accounts.note(farm.account, HOME, note([("Cannon", farm.clock[0] + 90 * HOUR)], at=farm.clock[0]))
    farm.session.over(UNDER_WAY)
    farm.on_time()
    assert farm.cfg.builder == "only"                                       # a press on "Start" goes there, too
    farm.clock[0] += 61
    farm.on_time()
    assert farm.session.runs == [("never", None), ("only", 0)]


@pytest.mark.parametrize("reason, problem, hours", [("Stopped by you.", False, 1), ("I do not recognise this screen, so I stopped.", True, 3)])
def test_does_not_come_back_at_once_after_a_stop(farm, reason, problem, hours):
    farm.use(auto=True, **dict.fromkeys(("builder_lab", "builder_buildings"), False))
    farm.clock[0] += 61
    farm.on_time()
    farm.session.over(reason, problem)
    farm.on_time()
    assert farm.next_start()[0] == farm.clock[0] + hours * HOUR


@pytest.mark.parametrize("reason", ["Stopped by you.", "Stopped after the battle, as you wished."])
def test_a_stop_counts_for_a_run_that_the_player_has_started(farm, reason):
    farm.use(auto=True)
    farm.start()
    farm.on_time()
    farm.session.over(reason)
    farm.on_time()
    farm.clock[0] += HOUR - 10
    farm.on_time()
    assert len(farm.session.runs) == 1
    again = Farm(farm.session, farm.cfg)                                    # also after the app was closed
    farm.clock[0] -= HOUR - 100
    again.on_time()
    assert again.account is farm.account and len(farm.session.runs) == 1
    farm.clock[0] += HOUR
    farm.on_time()
    assert len(farm.session.runs) == 2


def test_a_new_version_of_the_app_is_no_stop_by_the_player(farm):
    farm.use(auto=True)
    farm.start()
    farm.on_time()
    farm.renews = True
    farm.session.over("Stopped after the battle, as you wished.")
    farm.on_time()
    farm.clock[0] += 61
    farm.on_time()
    assert len(farm.session.runs) == 2 and not farm.renews


def test_the_schedule_comes_first(farm):
    """It is there late, as the app was closed. Then the player stops it, and it does not come back in that time."""
    farm.use(auto=True, plan=((schedule.WEEK, 0, 0, BUILDER),))
    farm.on_time()
    assert not farm.session.runs
    farm.clock[0] += 61
    farm.on_time()
    assert farm.session.runs == [("only", None)]
    farm.on_time()
    farm.session.over("Stopped by you.")
    farm.on_time()
    end = schedule.on(farm.cfg.plan, farm.clock[0]).end
    farm.clock[0] = end - 5
    farm.on_time()
    assert len(farm.session.runs) == 1 and farm.next_start()[0] >= end - 1
    farm.clock[0] = end + 5
    farm.on_time()
    assert len(farm.session.runs) == 2


def test_in_a_time_of_the_schedule_it_stays_in_that_base(farm):
    farm.use(auto=True, plan=((schedule.WEEK, 0, 0, BUILDER),))
    farm.clock[0] += 61
    farm.times = farm.clock[0] - 50, farm.clock[0] - 5                      # it has farmed since then
    farm.session.accounts.note(farm.account, BUILDER, note([("Crusher", farm.clock[0] + 90 * HOUR)]))
    farm.on_time()
    assert not farm.session.runs                                            # the village would be next, but not now
    farm.session.accounts.note(farm.account, BUILDER, note([("Crusher", farm.clock[0] + 60)]))
    farm.on_time()
    assert farm.session.runs == [("only", farm.clock[0] + 60)]


def test_without_playing_by_itself_a_missed_time_stays_missed(farm):
    farm.use(plan=((schedule.WEEK, 0, 0, BUILDER),))
    farm.clock[0] += 61
    farm.on_time()
    assert not farm.session.runs


def test_the_week_shows_when_it_comes_back(farm):
    week = schedule.monday(NOW)
    one = Visit(week + 30 * HOUR, week + 31 * HOUR, HOME, "Cannon")
    bar, = schedule.bars([], 1, (), week, week + HOUR, [one, Visit(NOW, 0, BUILDER, "")])
    assert (bar.day, bar.left, bar.what, bar.played) == (1, 0.25, "Cannon", False) and "Cannon is done" in planner.about(bar)
