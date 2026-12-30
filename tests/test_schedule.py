"""The weekly schedule: what comes out of the times that the player sets."""
import os
import time

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from cocfarm import planner, schedule
from cocfarm.config import Config
from cocfarm.history import Run
from cocfarm.planner import Player
from cocfarm.schedule import BUILDER, HOME, WEEK, Block, blocks, clash, ends, following, monday, on, times


def at(day, hour=0, minute=0, month=12, year=2026):
    return time.mktime((year, month, day, hour, minute, 0, 0, 0, -1))


NIGHT, NOON = Block(WEEK, 22 * 60, 90, BUILDER), Block("01234", 12 * 60, 14 * 60, HOME)
PLAN = blocks([NIGHT, NOON])                    # 2026-12-23 is a Wednesday


def test_puts_them_in_order_and_refuses_nonsense():
    assert PLAN == (NOON, NIGHT) and blocks([["320", 5, 6, "home"]]) == (Block("023", 5, 6, HOME),)
    for wrong in (("", 1, 2, HOME), ("7", 1, 2, HOME), ("0", -1, 2, HOME), ("0", 1, 1440, HOME), ("0", 1.5, 2, HOME), ("0", True, 2, HOME),
                  ("0", 1, 2, "moon"), (0, 1, 2, HOME)):
        with pytest.raises(ValueError):
            blocks([wrong])
    with pytest.raises(ValueError):
        blocks([(WEEK, n, n + 1, HOME) for n in range(21)])


@pytest.mark.parametrize("those, both", [
    ([NIGHT, NOON], False), ([NIGHT, Block("2", 60, 120)], True), ([NIGHT, Block("2", 90, 120)], False),
    ([Block("6", 23 * 60, 60), Block("0", 30, 90)], True),                  # from Sunday into Monday
    ([Block(WEEK, 60, 60)], False), ([Block(WEEK, 60, 60), Block("0", 70, 80)], True), ([], False)])
def test_finds_two_at_the_same_time(those, both):
    assert bool(clash(those)) == both


def test_what_is_on_and_what_comes():
    assert on(PLAN, at(23, 1)) == (at(22, 22), at(23, 1, 30), BUILDER) and on(PLAN, at(23, 1, 30)) is None
    assert on(PLAN, at(23, 12)).base == HOME
    assert following(PLAN, at(23, 12)) == (at(23, 22), at(24, 1, 30), BUILDER)
    assert following(PLAN, at(25, 13)).start == at(25, 22) and following(PLAN, at(26, 1)).start == at(26, 22)      # no noon on a Saturday
    assert following((), at(23)) is None and len(times(PLAN, at(21), at(28))) == 7 + 5 + 1
    assert schedule.hours(PLAN) == 7 * 3.5 + 10


def test_when_a_run_ends():
    assert ends(PLAN, at(23, 23), BUILDER) == at(24, 1, 30)
    assert ends(PLAN, at(23, 23), HOME) == at(24, 12) + 2 * 3600        # it was started there by hand
    assert ends(PLAN, at(23, 13), BUILDER) == at(24, 1, 30)
    assert ends(PLAN, at(23, 9), BUILDER) == at(23, 12)                 # then it is time for the other base
    one_after_the_other = blocks([("0123456", 600, 660, HOME), ("0123456", 660, 720, HOME), ("0123456", 720, 780, BUILDER)])
    assert ends(one_after_the_other, at(23, 10, 5), HOME) == at(23, 12)
    assert ends(blocks([(WEEK, 60, 60, HOME)]), at(23), HOME) is None and ends((), at(23), HOME) is None


def test_the_time_of_day_stays_when_the_clocks_change(monkeypatch):
    monkeypatch.setenv("TZ", "America/New_York")
    time.tzset()
    try:
        week = monday(at(2, 12, month=11))
        assert [time.localtime(one.start).tm_hour for one in times([Block(WEEK, 4 * 60, 300)], monday(week, -1), monday(week, 1))] == [4] * 14
        assert monday(week, -1) != week - 7 * 86400
    finally:
        monkeypatch.undo()
        time.tzset()


def test_a_week_with_what_was_played_and_what_comes():
    runs = [Run(at(22, 22, 5), at(23, 0, 30), accounts=[(at(22, 22, 5), 1, 50)], raids=[(at(22, 23), 150, 4, 100)], nights=[(at(22, 23), 1, 4, 100, 20)],
                night_walls=[(at(22, 23), 2, 50)]),
            Run(at(23, 0, 33), at(23, 1, 30), accounts=[(at(23, 0, 33), 1, 50)], raids=[(at(23, 1), 100, 3, 80)])]
    made = schedule.bars(runs, 1, PLAN, monday(at(23)), at(23, 13))
    played, coming = [one for one in made if one.played], [one for one in made if not one.played]
    assert [(one.day, one.base) for one in played] == [(1, BUILDER), (2, BUILDER)] and played[1].left == 0 and played[1].end == at(23, 1, 30)
    assert coming[0].day == 2 and coming[0].left == 13 / 24 and coming[0].start == at(23, 12) and {one.day for one in coming} == {2, 3, 4, 5, 6}
    assert schedule.bars(runs, 2, (), monday(at(23)), at(23, 13)) == []
    assert not any(one.played for one in schedule.bars(runs, 1, PLAN, monday(at(23), 1), at(23, 13)))
    paces = schedule.paces(runs, 1)
    assert set(paces) == {BUILDER} and round(paces[BUILDER].loot * (145 + 57) / 60) == 120
    assert schedule.brings(PLAN, paces, 7) is None                      # it has not played in the village yet
    assert round(schedule.brings([NIGHT], paces, 30).walls) == round(2 / (202 / 60) * 3.5 * 30)


def test_changes_of_the_player():
    kept, players = {}, [Player(1, "One", Config(plan=PLAN)), Player(-2, "Two", Config())]
    keep = lambda key, plan: kept.__setitem__(key, blocks(plan))
    change = lambda *what: planner.change(players, keep, *what)
    assert "One would play at two times at once" in change(None, 1, Block("0", 0, 60, HOME)) and not kept
    assert change((1, NIGHT), 1, Block(WEEK, 22 * 60, 120, HOME)) == "" and kept == {1: (NOON, Block(WEEK, 22 * 60, 120, HOME))}
    assert change((1, NIGHT), -2, NIGHT) == "" and kept == {1: (NOON,), -2: (NIGHT,)}           # for another account
    assert change((1, NOON), None, None) == "" and kept[1] == (NIGHT,)
    assert planner.says(NIGHT) == "Every day, 10:00 PM to 1:30 AM, Builder Base" and planner.says(NOON).startswith("Mon to Fri, 12:00 PM")
    assert schedule.days_of("06") == "Mon, Sun" and schedule.days_of("012") == "Mon to Wed"
