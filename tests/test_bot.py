import random
import json
import re
from dataclasses import replace
from math import atan2, degrees
from types import SimpleNamespace

import cv2
import numpy as np
import pytest

from cocfarm import screen, walls
from cocfarm.accounts import Accounts
from cocfarm.battle import LOWEST, NEARER, SIDES, TILE, TRAIL, Armies, Battle, along, around, tiles
from cocfarm.bot import Bot
from cocfarm.config import Config
from cocfarm.screen import (
    BLOCKED, MENU, RESULTS, SCOUT, Word, bar_counts, classify, loot, reward, wall_rows)
from cocfarm.stop import Problem, Stop
from tests.fake_builder import BuilderGame
from tests.fake_game import BONUS, IN_MINE, FakeGame, H, QuickReader
from tests.playing import POOR, RICH, play


def test_full_cycle_skips_poor_and_attacks_rich(reader):
    game = FakeGame([POOR, RICH], trickle=0.02)
    bot, reason = play(game, reader, max_attacks=2)
    assert reason == "Reached the attack limit." and not bot.problem
    assert game.attacked == [RICH, RICH]
    assert game.troops == game.spells == [0, 0] and game.heroes == set("QWER") and game.abilities >= 4
    assert bot.gold == pytest.approx(2 * (0.8 * RICH[0] + BONUS[0]), rel=0.01)
    assert bot.elixir == pytest.approx(2 * (0.8 * RICH[1] + BONUS[1]), rel=0.01) and bot.dark == 2 * 7236


@pytest.mark.parametrize("lag, slides, seconds", [(0.1, 0, 30), (0.4, 0.5, 40), (1.2, 0.6, 50)])
def test_goes_on_as_soon_as_the_next_page_is_there(lag, slides, seconds):
    """And while the game is slow, it does not press a button twice: the second time would be for the page that comes."""
    game, ends = FakeGame([POOR, RICH], lag=lag, slides=slides), []
    bot, reason = play(game, max_attacks=3, keep_record=lambda row: ends.append((game.now, row["seconds"])))
    assert reason == "Reached the attack limit." and not game.hasty and game.attacked == [RICH] * 3
    between = [end - lasted - before for (before, _), (end, lasted) in zip(ends, ends[1:])]
    print(between)
    assert max(between) < seconds


def test_writes_down_the_course_of_a_battle():
    lines = []
    play(FakeGame([RICH]), max_attacks=1, trace=lines.append)
    course = next(line for line in lines if line.startswith("The course of this battle: "))
    times, loot, percent = (list(map(int, column)) for column in zip(*re.findall(r"(-?\d+) s (\d+)k (\d+)%", course)))
    assert len(times) > 5 and all(b - a >= 5 for a, b in zip(times, times[1:-1]))
    assert loot == sorted(loot) and loot[-1] == 0.8 * sum(RICH) / 1000 and percent == sorted(percent)


def test_tries_another_side_when_nothing_lands(monkeypatch):
    monkeypatch.setattr("random.shuffle", lambda sides: None)       # starts at the blocked side
    game = FakeGame([RICH], blocked="side")
    play(game, max_attacks=1)
    assert game.troops == [0, 0]


def test_starts_from_a_random_side(monkeypatch):
    monkeypatch.setattr("random.shuffle", lambda sides: sides.reverse())
    game = FakeGame([RICH])
    play(game, max_attacks=1)
    first = next((x, y) for state, x, y in game.taps if state == "scout" and x < 0.8)
    assert first[0] < 0.3 and first[1] > 0.45                       # bottom left, the last one in the list


def test_stops_when_troops_never_land():
    bot, reason = play(FakeGame([RICH], blocked="all"), keep_trying=False)
    assert "do not land" in reason and bot.problem and bot.attacks == 0


def test_finds_the_input_that_works():
    game = FakeGame([RICH], deaf=2)
    _, reason = play(game, max_attacks=1)
    assert reason == "Reached the attack limit." and game.deaf == 0


def test_all_sides():
    game = FakeGame([RICH])
    play(game, max_attacks=1, deploy="all_sides")
    drops = [t for t in game.taps if t[0] == "battle"]
    assert any(x < 0.4 for _, x, _ in drops) and any(x > 0.6 for _, x, _ in drops)


def angles(places):
    """The directions of these places, seen from the middle of the base, in degrees and in order."""
    return sorted(degrees(atan2((y - 0.47) / TILE[1], (x - 0.5) / TILE[0])) % 360 for x, y in places)


@pytest.mark.parametrize("troops", [(21,), (16, 9), (4, 30, 1)])
def test_troops_land_all_the_way_around_the_base(troops):
    """The lower end of the base is behind the troop bar."""
    game, log = FakeGame([RICH], troops=troops, trickle=0.004), []
    drag = game.drag
    game.drag = lambda *way: (drag(*way), game.state == "battle" and log.append(round(game.camera, 2)))
    play(game, max_attacks=1, deploy="all_sides")
    assert game.troops == [0] * len(troops) and game.heroes == set("QWER") and game.spells == [0, 0]
    assert log == [-0.36, 0]                                        # moved up to its end, and back again
    seen = angles(game.dropped)
    gaps = [b - a for a, b in zip(seen, seen[1:] + [seen[0] + 360])]
    assert len(seen) == sum(troops) and max(gaps) < 80                # at its top is the clock of the battle
    assert sum(y > 0.75 for _, y in game.dropped) == pytest.approx(0.32 * sum(troops), abs=2)


def test_troops_land_on_other_places_each_time():
    """Still on every side, never on the buttons, and never far inside."""
    far = lambda at: min(tiles(at, on) for on in TRAIL)
    draws = [(around(11), around(5, 1.04)) for _ in range(400)]
    for upper, lower in draws:
        assert len(upper) == 11 and len(lower) == 5
        assert all(0.05 < y <= LOWEST for _, y in upper) and all(LOWEST - 0.03 < y <= 1.04 for _, y in lower)
        assert all(far(at) <= NEARER + 0.2 for at in upper + lower)
        seen = angles(upper + lower)
        assert max(b - a for a, b in zip(seen, seen[1:] + [seen[0] + 360])) < 90
        assert all(min(tiles(at, on) for at in upper) < 26 for side in SIDES for on in along(side, 3)[1:2])
    assert len({upper[0] for upper, _ in draws}) > 300 and len(around(1)) == len(around(1, 1.04)) == 1


def test_an_army_is_known_from_the_battles_before():
    """Seen on 2026-12-23: the 11 of the spells was read as 1, or not at all, and x16 not in most battles."""
    armies, read = Armies(), []
    for bar in ({0.205: 16, 0.412: 11}, {0.412: 1}, {0.204: 16, 0.413: 11}, {}, {0.205: 16}, {0.411: 1}):
        read.append(list(armies.whole(1, bar).values()))
    assert read == [[16, 11], [1], [16, 11], [16, 11], [16, 11], [16, 11]]
    assert armies.whole(2, {0.2: 21}) == {0.2: 21}                  # another account has another army
    for _ in range(5):
        assert max(armies.whole(1, {0.205: 9, 0.412: 4}).values()) <= 16
    assert list(armies.whole(1, {0.205: 9, 0.412: 4}).values()) == [9, 4]


@pytest.mark.parametrize("lost", ["x16", "x11", "x16 x11"])
def test_everything_is_dropped_and_cast_although_a_counter_is_seldom_read(lost):
    game = FakeGame([RICH], troops=(16,), spells=(11,), trickle=0.004)
    quick, there = QuickReader(game), []

    class Unsure:
        """It reads these counters in the first two battles only."""
        def _sees(self, text): return len(game.attacked) + (game.state == "scout") < 3 or text not in lost.split()

        def words(self, image): return [w for w in quick.words(image) if self._sees(w.text)]

        def line(self, image, sure=0.8): return text if self._sees(text := quick.line(image, sure)) else ""

    find = game.find
    game.find = lambda: (there.append((game.troops, game.spells)) if game.base >= 0 else None, find())
    play(game, Unsure(), max_attacks=4, deploy="all_sides")
    assert there[2:] == [([0], [0])] or there == [([0], [0])] * 3
    assert game.troops == [0] and game.spells == [0]


@pytest.mark.parametrize("troops, spells", [((18,), (11,)), ((12, 7), (4, 1))])
@pytest.mark.parametrize("deploy", ["all_sides", "one_side"])
def test_takes_no_spells_for_troops(deploy, troops, spells):
    """Seen on 2026-12-23: with a single card between them, it tried to drop the spells for 45 seconds."""
    game, tapped, said = FakeGame([RICH], troops=troops, spells=spells, between=1, trickle=0.004), [], []
    drop, find = game.drop, game.find
    game.drop = lambda x, y: (tapped.append(game.selected) if len(game.heroes) < 4 else None, drop(x, y))
    game.find = lambda: (tapped.append("new"), find())
    play(game, max_attacks=3, deploy=deploy, trace=said.append)
    assert game.troops == [0] * len(troops) and game.spells == [0, 0][:len(spells)] and game.heroes == set("QWER")
    counts = [len(taps.split()) for taps in " ".join(map(str, tapped)).split("new")[1:]]
    assert counts[2] <= counts[0] < sum(troops) + 70 and counts[2] < sum(troops) + 40
    assert not any("Spells 1/3" in line and "[4, 4, 4, 4]" in line for line in said)        # it knows how many there are


def test_a_map_that_cannot_be_moved_takes_all_troops_on_the_part_that_is_seen():
    game = FakeGame([RICH], troops=(21,), reach=0)
    play(game, max_attacks=1, deploy="all_sides")
    assert game.troops == [0] and game.heroes == set("QWER") and all(y < 0.75 for _, y in game.dropped)


def test_troops_that_do_not_land_on_one_side_go_to_another():
    game = FakeGame([RICH], troops=(21,), blocked="side")
    play(game, max_attacks=1, deploy="all_sides")
    assert game.troops == [0]


def test_drops_every_troop_when_a_counter_is_not_read_at_first(reader):
    game, missed = FakeGame([RICH], troops=(9, 6, 8)), set()

    class Forgetful:
        def words(self, image):
            seen = reader.words(image)
            if "words" not in missed and any(w.text == "x6" for w in seen):
                missed.add("words")
                seen = [w for w in seen if w.text != "x6"]
            return seen

        def line(self, image, sure=0.8):
            text = reader.line(image, sure)
            if "line" not in missed and text == "x6":
                missed.add("line")
                text = ""
            return text

    play(game, Forgetful(), max_attacks=1)
    assert game.troops == [0, 0, 0] and missed == {"words", "line"}


def test_does_not_end_a_battle_while_buildings_still_fall():
    game = FakeGame([RICH], loot_after=50)
    bot, _ = play(game, max_attacks=1, end_when_idle_seconds=20)
    assert bot.gold == pytest.approx(0.8 * RICH[0] + BONUS[0], rel=0.01)


def test_reads_the_troop_bar_of_a_small_window(reader):
    game = FakeGame([RICH], troops=(21, 7), spells=(11, 1))
    game.find()
    game.now = game.clouds
    for chosen in (None, "1", "A"):
        game.selected = chosen
        picture = game.grab()
        at = [w.x + w.w / 2 for w in game.words if w.text.startswith("x")]
        assert len(at) == 4
        for high in (1080, 720, 541, 480):
            small = cv2.resize(picture, (round(high * 1.777), high), interpolation=cv2.INTER_AREA)
            known, found = screen.counters(reader, small, at), screen.counters(reader, small)
            assert list(known.items()) == list(zip(at, [21, 7, 11, 1])), (high, chosen)
            assert chosen or list(found.values()) == [21, 7, 11, 1] and list(found) == pytest.approx(at, abs=0.006), high
            words = screen.read_battle(reader, small)
            assert loot(words) == RICH and all(n in (21, 7, 11, 1) for n in bar_counts(words).values()), high


def test_drops_everything_although_the_counters_cannot_be_read():
    game = FakeGame([RICH], troops=(30, 6, 4))
    quick = QuickReader(game)
    without = SimpleNamespace(words=lambda image: [w for w in quick.words(image) if not w.text.startswith("x")],
                              line=lambda image, sure=0.8: re.sub("^x.*", "", quick.line(image)))
    play(game, without, max_attacks=1)
    assert game.troops == [0, 0, 0] and game.spells == [0, 0] and game.heroes == set("QWER")


def test_spells_go_where_the_troops_fight():
    game = FakeGame([RICH], trickle=0.004)
    play(game, max_attacks=1)
    assert game.spells == [0, 0] and all(distance < 6 for _, _, distance in game.casts)
    first, last = (sum(abs(x - 0.5) + abs(y - 0.42) for x, y, _ in part) for part in (game.casts[:2], game.casts[-2:]))
    assert last < 0.8 * first                                       # they follow the troops into the base


def test_attacks_from_the_side_with_the_storages():
    for globes, right in (([(0.72, 0.40), (0.74, 0.45)], True), ([(0.27, 0.40), (0.3, 0.45)], False)):
        rows = []
        play(FakeGame([RICH], globes=globes), max_attacks=2, keep_record=rows.append)
        assert len(rows) == 2 and all(("right" in row["side"]) == right for row in rows)


def test_tripled_loot(reader):
    game, rows = FakeGame([RICH], trickle=0.02, triple=True), []
    bot, _ = play(game, reader, max_attacks=1, keep_record=rows.append)
    assert bot.gold == pytest.approx(3 * 0.8 * RICH[0] + BONUS[0], rel=0.01) and rows[0]["gold offered"] == RICH[0]
    assert bot.times == pytest.approx(3, rel=0.05) and bot.earned < 0.8 * sum(RICH) + sum(BONUS)


def test_ends_a_battle_when_a_new_one_brings_more():
    for early in (True, False):
        rows = []
        play(FakeGame([RICH], trickle=0.002), max_attacks=5, end_early=early, keep_record=rows.append)
        assert [bool(row["ended early"]) for row in rows] == [False] * 3 + [early] * 2      # it learns from three battles
        assert all((row["seconds"] < 90) == bool(row["ended early"]) for row in rows)


def test_a_number_that_is_read_wrong_does_not_end_a_battle():
    bot = Bot(None, None, Config())
    bot.pace = lambda: 10_000
    battle = Battle(bot, (3_000_000, 3_000_000))
    for second in range(0, 100, 2):
        battle.course.append((second, 0 if second in (60, 80) else 4_000_000 if second == 70 else 20_000 * second, 60))
        assert battle._worth_more()


def test_counts_the_dark_elixir(capsys):
    class Careless(QuickReader):
        def words(self, image):
            """The digits of the dark elixir are small. On the whole picture, one of them gets lost now and then."""
            return [replace(w, text="596") if screen._number(w.text) == 5596 and len(image) == H else w for w in super().words(image)]
    game, rows = FakeGame([RICH]), []
    bot, _ = play(game, Careless(game), max_attacks=2, keep_record=rows.append)
    assert bot.dark == 2 * 7236 and [row["dark elixir won"] for row in rows] == [7236, 7236]
    said = capsys.readouterr().out
    assert " elixir, 7,236 dark elixir, bonus included." in said and " elixir, 14,472 dark elixir.\n" in said


@pytest.mark.parametrize("looks", [1, 2, 99])
def test_loot_that_cannot_be_is_not_counted(looks):
    clean, _ = play(FakeGame([RICH]), max_attacks=1)
    bot, reason = play(FakeGame([RICH], smudge=looks), max_attacks=1)
    assert reason == "Reached the attack limit." and bot.elixir <= clean.elixir and bot.elixir > 0.6 * RICH[1]
    assert looks > 9 or (bot.gold, bot.elixir) == (clean.gold, clean.elixir)


def test_picks_gold_when_offered_a_reward_mid_battle(reader):
    game = FakeGame([RICH], rewards=(0.25, 0.6), trickle=0.02)      # one before the spells, one while it watches
    play(game, reader, max_attacks=1)
    assert game.picked == ["Gold", "Gold"] and game.spells == [0, 0]


def test_turns_loot_into_walls_cheapest_first(reader):
    game = FakeGame([RICH], walls=[(5_000_000, 3), (3_200_000, 2)], storages=(7_516_374, 17_148_104))
    bot, reason = play(game, reader, max_attacks=1)
    cheap, dear = 3_200_000, 5_000_000
    assert game.upgraded == [(cheap, "elixir")] * 2 + [(dear, "elixir")] * 2 + [(dear, "gold")]
    assert reason == "Reached the attack limit." and bot.walls_built == 5 and game.attacked == [RICH]


def test_finds_the_cheap_walls_above_the_dear_ones():
    game = FakeGame([RICH], walls=[(5_000_000, 3), (3_200_000, 9)], storages=(6_500_000, 3_400_000), jumps=True)
    bot, _ = play(game, max_attacks=1)
    assert game.upgraded == [(3_200_000, "gold")] * 2 + [(3_200_000, "elixir")] and bot.walls_built == 3


def test_goes_straight_to_where_the_walls_were_the_last_time(monkeypatch):
    monkeypatch.setattr(walls, "AT_ONCE", 1)

    def farm(**how):
        """There is a lot above them in this list."""
        game = FakeGame([RICH] * 4, walls=[(800_000, 40)], storages=(1_000_000, 0), **how)
        rows, more = game.rows, [("Builder's Hut", 9_000_000)] * 24
        game.rows = lambda: [(name, price, 0.17 + 0.08 * i - game.scroll) for i, (name, price) in enumerate(more)] \
            + [(name, price, y + 0.08 * len(more)) for name, price, y in rows()]
        bot, _ = play(game, max_attacks=4, walls_with="gold")
        assert bot.walls_built == len(game.upgraded) == 5
        return game
    assert farm().quick >= 3 * 2                        # the first time, it reads the whole way
    farm(jumps=True)                                    # after an upgrade, they are somewhere else


def test_knows_both_places_of_the_walls_in_the_list():
    """With more gold than elixir in the storages they are far down, and with more elixir not."""
    game = FakeGame([RICH] * 9, walls=[(400_000, 400)], storages=(9_000_000, 3_000_000))
    rows, looks, more = game.rows, [], [("Builder's Hut", 9_000_000)] * 40

    def longer():
        there = rows()
        first = next(i for i, (name, *_) in enumerate(there) if name == "Laboratory")
        return there[:first] + [(name, price, there[first][2] + 0.08 * i) for i, (name, price) in enumerate(more)] \
            + [(name, price, y + 0.08 * len(more)) for name, price, y in there[first:]]
    game.rows = longer
    bot, _ = play(game, max_attacks=9, trace=lambda line: looks.append(line) if line.startswith("Walls: ") else None)
    visits = "\n".join(looks).split("Walls: stored")
    seen = [visit.count("in the list") for visit in visits]
    assert set(bot.walls.deep) == {True, False} and bot.walls.deep[False] - bot.walls.deep[True] > 3
    assert seen[1] > 6 and max(seen[2:6]) <= 6, seen


@pytest.mark.parametrize("price, many, battles, rounds, several", [(400_000, 90, 6, [5, 5, 6], 4), (900_000, 2, 3, [2], 2),
                                                                  (2_500_000, 90, 12, [3, 2], 4)])
def test_waits_until_several_walls_can_be_bought(capsys, price, many, battles, rounds, several):
    """Looking for one takes as long as looking for several. But it does not wait for too long, nor beyond the last battle."""
    game = FakeGame([(1_000_000, 0)], walls=[(price, many)], storages=(300_000, 0))
    bot, _ = play(game, walls_with="gold", walls_keep=0, min_gold=100_000, max_attacks=battles)
    assert game.rounds == rounds and bot.walls_built == len(game.upgraded) == sum(rounds)
    assert f"Walls: I wait until there is enough loot for {several} at once, because that saves time." in capsys.readouterr().out


def test_opens_the_list_again_when_it_closes(reader):
    game, pictures = FakeGame([RICH], walls=[(3_200_000, 9)], storages=(9_000_000, 0), closes=2), []
    bot, _ = play(game, reader, max_attacks=1, keep_picture=lambda name, image: pictures.append(name))
    assert bot.walls_built == len(game.upgraded) == 3 and not pictures


def test_waits_for_the_numbers_of_the_village():
    game = FakeGame([RICH], walls=[(3_200_000, 1)], storages=(9_000_000, 0), slow=4)
    bot, _ = play(game, max_attacks=1)
    assert bot.walls_built == 1 and len(game.attacked) == 1


def test_says_why_no_wall_was_upgraded(capsys):
    for game, reason in ((dict(slow=900), "cannot read your gold and elixir"), (dict(builders=0), "builders are busy"),
                         (dict(walls=[(12_000_000, 5)]), "It costs 12,000,000")):
        play(FakeGame([RICH], **{"walls": [(3_200_000, 1)], "storages": (9_000_000, 0), **game}), max_attacks=2)
        assert capsys.readouterr().out.count(reason) == 1


def test_walls_keep_what_it_was_told_to_keep():
    game = FakeGame([RICH], walls=[(3_200_000, 9)], storages=(9_000_000, 9_000_000))
    play(game, max_attacks=1, walls_with="gold", walls_keep=2_000_000)
    assert game.upgraded == [(3_200_000, "gold")] * 2 and game.have["elixir"] > 9_000_000


@pytest.mark.parametrize("stored, says", [((9_000_000, 9_000_000), "always keep 18,000,000"), ((0, 90_000), "not enough loot")])
def test_says_why_there_are_no_walls(stored, says):
    game, told = FakeGame([(500_000, 0)], walls=[(3_200_000, 9)], storages=stored), []
    random.seed(1)
    bot = Bot(game, QuickReader(game), Config(max_attacks=1, walls_keep=18_000_000), told.append, clock=game.clock, sleep=game.sleep)
    bot.run()
    assert not game.upgraded and says in next(line for line in told if line.startswith("Walls:"))


def test_upgrades_several_walls_at_once(reader):
    game = FakeGame([RICH], walls=[(500_000, 5), (250_000, 14)], storages=(0, 4_700_000))
    bot, reason = play(game, reader, max_attacks=1)
    assert reason == "Reached the attack limit." and game.rounds[:2] == [14, 2] and bot.walls_built == len(game.upgraded)
    assert game.upgraded[:16] == [(250_000, "elixir")] * 14 + [(500_000, "elixir")] * 2 and min(game.have.values()) >= 100_000


@pytest.mark.parametrize("left, rounds, more", [(7, [4, 3], {}), (7, [4, 3], {"smeared": True, "rings": True}), (2, [2, 2], {}),
                                                (24, [24], {"storages": (0, 82_000_000)}), (12, [12, 14], {"rings": True,
                                                "storages": (0, 100_000_000)})])
def test_presses_the_buttons_where_they_are_now(reader, left, rounds, more):
    """With few walls of a level left, the button that adds ten is not there, so the others have other places."""
    game = FakeGame([RICH], walls=[(3_200_000, left), (4_000_000, 318)], **{"storages": (14_702_019, 18_387_766), **more})
    bot, reason = play(game, reader, max_attacks=1, walls_keep=5_000_000)
    assert reason == "Reached the attack limit." and game.rounds[:2] == rounds and bot.walls_built == len(game.upgraded)
    assert min(game.have.values()) >= 5_000_000 or game.have["gold"] < 5_000_000 and not more.get("smeared")


@pytest.mark.parametrize("selects, rounds", [(5, [5, 5, 4]), (1, [1, 1])])
def test_takes_as_many_walls_as_the_game_selects(selects, rounds):
    game = FakeGame([RICH], walls=[(250_000, 14)], storages=(0, 4_700_000), selects=selects)
    play(game, max_attacks=1)
    assert game.rounds[:3] == rounds and len(game.upgraded) == 14


def test_upgrades_one_wall_at_a_time_when_more_do_not_work():
    game = FakeGame([RICH], walls=[(250_000, 9)], storages=(0, 1_100_000), alone=True)
    bot, reason = play(game, max_attacks=1)
    assert reason == "Reached the attack limit." and len(game.upgraded) == bot.walls_built >= 4 and not game.rounds


OURS, OTHER = (42, "Night Raider"), (187, "Somebody")


def test_spends_nothing_of_an_account_that_is_new_to_it(reader, monkeypatch):
    monkeypatch.setattr("cocfarm.accounts.simple", lambda cfg: cfg)     # with a limit that only tests have
    game = FakeGame([RICH], walls=[(700_000, 90)], storages=(800_000, 0), players=[OURS, OTHER, OTHER, OURS])
    bot, reason = play(game, reader, max_attacks=3, walls_keep=0)
    assert reason == "Reached the attack limit." and game.rounds == [4, 3] and len(game.upgraded) == 8


def test_each_account_has_its_own_settings(tmp_path, monkeypatch):
    monkeypatch.setattr("cocfarm.accounts.simple", lambda cfg: cfg)     # with a limit that only tests have
    accounts = Accounts(tmp_path / "accounts.json")
    accounts.keep(accounts.meet(OTHER), Config(walls_keep=1_500_000, max_attacks=3, min_gold=100))
    game = FakeGame([POOR, RICH], walls=[(700_000, 90)], storages=(800_000, 0), players=[OURS, OTHER, OTHER, OTHER])
    bot, reason = play(game, accounts=accounts, max_attacks=9, walls_keep=0, min_gold=400_000)
    assert reason == "Reached the attack limit." and len(game.attacked) == 3 and POOR in game.attacked
    assert bot.cfg.walls_keep == 1_500_000 and min(game.have.values()) >= 760_000 and game.have["gold"] >= 1_500_000
    again = Accounts(tmp_path / "accounts.json")                # what it has learned, in the next run
    assert [again.settings(again.meet(who)).walls_keep for who in (OURS, OTHER)] == [0, 1_500_000]


def test_accounts_share_no_settings(tmp_path):
    accounts, own = Accounts(tmp_path / "a.json"), Config(min_gold=5, min_elixir=5, plan=(("0123456", 60, 420, "home"),))
    ours = accounts.meet(OURS)
    assert accounts.settings(ours) is None
    accounts.keep(ours, own)
    other, again = accounts.meet(OTHER), accounts.meet((43, "Night Ra1der"))        # the same one, a level higher
    assert again is ours is accounts.open and [a.number for a in accounts.all] == [1, 2] and ours.level == 43
    assert accounts.settings(ours) == own and accounts.settings(other) is None
    assert json.dumps([vars(one) for one in Accounts(tmp_path / "a.json").all]) == json.dumps([vars(one) for one in accounts.all])
    del ours.settings["max_minutes"]                        # as if this version was the first one that has it
    ours.settings["from_a_later_version"] = 1
    assert accounts.settings(ours) == own
    ours.settings["min_gold"] = "a lot"
    assert accounts.settings(ours) is None
    (tmp_path / "a.json").write_text("{", encoding="utf-8")
    assert Accounts(tmp_path / "a.json").all == []


def test_knows_the_account_although_its_name_is_misread():
    me = 187, "Mr. Moss"
    for seen, another in (((187, "Mr.M0ss"), False), ((188, "x"), False), ((186, "Wrnoz"), False), ((187, ""), False),
                          ((193, "Mr Moss"), False),            # it went up without the bot
                          ((42, "Mr Moss"), True), ((60, "Mr. Moss2"), True),   # accounts of one player may have nearly the same name
                          ((187, "Somebody"), True), ((42, "Somebody"), True), ((42, ""), True)):
        assert screen.another_player(me, seen) is another, seen


def test_reads_whose_village_it_is_in_a_small_window(reader):
    for level in (7, 42, 187, 245):
        game = FakeGame([RICH], players=[(level, "Night Raider")])
        picture = game.grab()
        for line in (0.03, 0.058):                          # the timer of a building that shines through
            cv2.putText(picture, "2d 20h", (185, round((line + 0.007) * picture.shape[0])), 0, 0.5, (255, 255, 255), 1, 16)
        for high in (1080, 720, 541, 480):
            small = cv2.resize(picture, (round(high * 1.777), high), interpolation=cv2.INTER_AREA)
            seen = screen.player(reader, small)
            assert seen and seen[0] == level and not screen.another_player(seen, (level, "Night Raider")), (level, high, seen)


def test_two_pictures_have_to_agree_on_the_account(monkeypatch):
    for seen, player in (([OURS, OURS], OURS), ([OURS, OTHER, OTHER], OTHER), ([(5, "Night Raider"), OURS, OURS], OURS),
                         ([None, OURS, (42, "Night Ra1der")], (42, "Night Ra1der")), ([OURS, None, OURS, None], None)):
        pictures = iter(seen)
        monkeypatch.setattr(screen, "player", lambda reader, image: next(pictures))
        assert screen.read_player(None, lambda: None, lambda seconds: None) == player and not list(pictures), seen


def test_a_wall_is_paid_although_a_number_was_misread_before(monkeypatch):
    bot = Bot(FakeGame([RICH]), None, Config(), lambda _: None)
    bot.frame = bot.game.grab()
    monkeypatch.setattr(screen, "read_one", lambda reader, image, kind, likely: {"gold": 61_711}.get(kind))     # nobody can read the other one
    for last, had, paid in ((161_711, 161_711, True), (1_161_711, 161_711, True), (161_711, 61_711, True), (61_711, 61_711, False)):
        bot.walls.stored = last, 119_578
        assert bot.walls._paid("gold", 100_000, had) is paid and not bot.walls._paid("elixir", 100_000, 219_578)
        assert bot.walls.stored == ((61_711 if paid else last), 119_578)


@pytest.mark.parametrize("line, before, cost, left", [
    ("10 1 244 877", 5_244_877, 4_000_000, 1_244_877), ("11763 014", 5_763_014, 4_000_000, 1_763_014), ("1 244 877", 5_244_877, 4_000_000, 1_244_877),
    ("10 5 244 877", 5_244_877, 4_000_000, 105_244_877), ("10 500 000", 10_500_000, 10_000_000, 10_500_000), ("11 000", 5_000_000, 5_000_000, 11_000)])
def test_knows_what_is_left_although_something_stands_in_front_of_it(line, before, cost, left):
    """The time of an upgrade in the village shines through beside the number, on a real PC."""
    reader = SimpleNamespace(line=lambda image, sure: line)
    assert screen.read_one(reader, np.zeros((483, 859, 3), np.uint8), "elixir", screen.rests(cost, before)) == left


def test_a_message_while_it_looks_for_walls_is_not_their_fault():
    why = "Another device is connecting to this village."
    game = FakeGame([RICH], walls=[(100_000, 14)], storages=(400_000, 0), offline=1, why=why, behind="home",
                    cut=lambda game: game.listed)
    bot, reason = play(game, max_attacks=1, walls_keep=0, resume_minutes=1)
    assert reason == "Reached the attack limit." and bot.walls.failures == 0 and game.rounds == [12, 2]


def test_tries_several_walls_at_once_again_after_a_while(monkeypatch):
    monkeypatch.setattr(walls, "AT_ONCE", 1)

    class Later(FakeGame):
        alone = property(lambda self: len(self.attacked) < 5, lambda self, value: None)     # then "Upgrade More" works

    game = Later([RICH], walls=[(250_000, 200)])
    bot, _ = play(game, max_attacks=11, walls_keep=0)
    assert bot.walls.visits == 11 and len(game.rounds) in (2, 3, 4) and min(game.rounds) > 1


def test_reads_what_the_game_says_about_several_walls():
    """Words and places from a real PC."""
    more = [Word("Add Wall", .381, .839), Word("Add Wall", .462, .839), Word("Wall", .3, .85)]

    def title(text, *others, price=0):
        return screen.selected_walls([Word(text, .502, .716), *others, *more], price)
    assert [title(f"Wall (Level {t}") for t in ("9)x'1", "9)x 12", "10)x3", "9)x Il", "9) × 137", "9)")] == [1, 12, 3, 11, 137, None]
    costs = Word("12 800 000", .542, .76, .06), Word("12800 000", .622, .76, .06)
    assert title("Wall (Level IS)x!", *costs, price=3_200_000) == 4 and title("Wall (Level IS)x!", *costs, price=3_000_000) is None
    assert title("Wall", Word("1280000012800000", .582, .76, .14), price=3_200_000) == 4
    assert screen.selected_walls([Word("Wall (Level 9)", .502, .716), *costs], 3_200_000) is None
    row = [Word("II", .746, .557), Word("Wall x Il", .808, .605), Word("10", .746, .637), Word("100 000", .952, .63)]
    assert wall_rows(row) == [(100_000, (.808, .605), 11)]
    small = [Word("Wall x 3D7", .81, .4), Word("4 0D0 0O0", .94, .42), Word("7d 14H", .95, .39), Word("Wall x lB", .81, .5), Word("B00 000", .95, .52)]
    assert wall_rows(small) == [(4_000_000, (.81, .4), 307), (800_000, (.81, .5), 18)]
    question = [Word("UpgRade Walls", .502, .34), Word("Do you really want to upgrade the selected", .501, .442),
                Word("Walls For 300000 Elixir?", .501, .476), Word("Cancel", .409, .617), Word("Okay", .593, .619),
                Word("Battle", .056, .959)]
    assert screen.walls_question(question, 300_000, "elixir") == (.593, .619)
    assert screen.walls_question([*question, Word("dIH", .718, .576)], 300_000, "elixir") == (.593, .619)     # beside the window
    assert not screen.walls_question(question, 300_000, "gold") and not screen.walls_question(question, 200_000, "elixir")
    assert classify(question).button == (.409, .617)            # anywhere else than in walls.py the answer is no


@pytest.mark.parametrize("stored, kind", (((0, 700_000), "elixir"), ((700_000, 0), "gold")))
def test_upgrades_walls_on_sale(reader, stored, kind):
    game = FakeGame([RICH], walls=[(250_000, 1)], storages=stored, sale=True)
    bot, reason = play(game, reader, max_attacks=1, walls_with=kind)
    assert reason == "Reached the attack limit." and game.upgraded and game.upgraded[0] == (250_000, kind)
    game = FakeGame([RICH], walls=[(250_000, 1)], storages=(0, 700_000), sale=True, goblin=True)
    play(game, reader, max_attacks=1)
    assert not game.upgraded


def test_farms_on_when_no_builder_is_free():
    game = FakeGame([RICH], walls=[(3_200_000, 9)], storages=(9_000_000, 9_000_000), builders=0)
    _, reason = play(game, max_attacks=1)
    assert reason == "Reached the attack limit." and not game.upgraded


def test_reads_the_storages_in_a_small_window(reader):
    """The bar behind a number fills from the right, so its colour can change in the middle of the number."""
    for stored in ((5_304, 96_120), (895_019, 12_895_019), (941_400, 7_060_405), (24_000_000, 1_608_435), (0, 7)):
        for listed in (False, True):
            game = FakeGame([RICH], storages=stored)
            game.listed = listed
            picture = game.grab()
            for high in (1080, 720, 541, 480):
                small = cv2.resize(picture, (round(high * 1.777), high), interpolation=cv2.INTER_AREA)
                assert screen.read_storages(reader, small) == stored, (stored, listed, high)


def test_reads_an_empty_storage_in_front_of_the_village(reader):
    """Nothing is behind the only digit but what the player has built."""
    shapes = np.random.default_rng(3)
    for high in (1080, 720, 541, 483):
        game = FakeGame([RICH], storages=(0, 462_000))
        picture = game.grab()
        x0, x1, y0, y1 = 1050, 1206, 19, 46
        for _ in range(14):
            x, y = shapes.integers(x0, x1 - 20), shapes.integers(y0, y1)
            colour = tuple(map(int, shapes.integers(40, 190, 3)))
            cv2.rectangle(picture, (int(x), y0), (int(x) + 16, int(y)), colour, -1)
        small = cv2.resize(picture, (round(high * 1.777), high), interpolation=cv2.INTER_AREA)
        assert screen.read_storages(reader, small) == (0, 462_000), high
    # What the reader says to a picture of the real game: nothing to the whole line, and it is not sure of the 0.
    unsure = SimpleNamespace(line=lambda image, sure: "0" if image.shape[1] < 30 and sure < 0.54 else "")
    assert screen.read_one(unsure, np.zeros((483, 859, 3), np.uint8), "gold") == 0


def test_the_tip_of_the_star_is_not_a_digit(monkeypatch):
    """On a small window, "62" and the edge of the star beside it were read as 623, and that as another account."""
    star = np.full((19, 30, 3), (225, 190, 30), np.uint8)               # blue, with a light sign on its right
    star[:, 25:] = (152, 187, 196)
    for left, right in ((7, 14), (16, 19)):
        star[5:14, left:right] = 245

    class Reader:
        """It is sure of the number only without the edge."""
        def line(self, image, sure=0.8):
            text, how = ("62", 0.99) if image.shape[1] < 20 else ("623", 0.9)
            return text if how > sure else ""

        def words(self, image): return []

    picture = np.zeros((483, 859, 3), np.uint8)
    x0, y0 = int(screen.BADGE[0] * 859), int(screen.BADGE[1] * 483)
    picture[y0:y0 + 19, x0:x0 + 30] = star
    assert screen.player(Reader(), picture) == (62, "")
    monkeypatch.setattr(Reader, "line", lambda self, image, sure=0.8: "623")
    assert screen.player(Reader(), picture)[0] == 62                    # nobody can have more than 500


def test_never_pays_the_goblin_builder_for_a_wall(reader):
    game = FakeGame([RICH], walls=[(3_200_000, 9)], storages=(9_000_000, 9_000_000), goblin=True)
    _, reason = play(game, reader, max_attacks=1)
    assert reason == "Reached the attack limit." and not game.upgraded and game.attacked == [RICH]


def test_knows_when_no_wall_is_left(capsys):
    """It looks through the whole list twice with plenty of loot, and then not again for a long time."""
    game, pictures = FakeGame([RICH], walls=[(500_000, 3)], storages=(9_000_000, 9_000_000)), []
    bot, _ = play(game, max_attacks=6, keep_picture=lambda name, image: pictures.append(name))
    said = capsys.readouterr().out
    assert bot.walls_built == 3 and bot.walls.finished and not pictures and said.count("Looking for walls") == 2
    assert said.count("Walls: none is left to upgrade. I look again after 40 battles.") == 1
    bot.walls.pause = 0                                     # after those: it may keep a builder for a new wall again
    assert not bot.walls.finished


def test_a_wall_with_a_price_that_cannot_be_read_is_still_there(capsys):
    """A red price gets lost in a small window. The bot looks again when there is more loot, not after every battle."""
    game = FakeGame([(200_000, 0)], walls=[(3_200_000, 9)], storages=(300_000, 0), lost=True)
    bot, _ = play(game, max_attacks=9, walls_with="gold", min_gold=100_000)
    said = capsys.readouterr().out
    assert game.upgraded[0] == (3_200_000, "gold") and not bot.walls.finished and said.count("Looking for walls") < 8
    assert "Walls: I found none in the Build list that there is enough loot for." in said


@pytest.mark.parametrize("walls, hidden, finished", [([], False, True), ([(3_200_000, 9)], True, False)])
def test_sees_without_much_loot_that_no_wall_is_left(walls, hidden, finished):
    """The name of a wall can always be read, its red price not. Else one builder would stay free for a wall that is not there."""
    game = FakeGame([RICH], walls=walls, storages=(700_000, 700_000), lost=hidden)
    bot, _ = play(game, max_attacks=2)
    assert bot.walls.finished == finished


def test_stops_when_no_wall_is_left_if_it_shall():
    game = FakeGame([RICH], storages=(16_000_000, 16_000_000), walls=[(3_200_000, 3)])
    bot, reason = play(game, max_attacks=12, stop_walls=True)
    assert reason == "No wall is left to upgrade." and bot.walls_built == 3 and len(game.attacked) <= 4
    game = FakeGame([RICH], storages=(16_000_000, 16_000_000), walls=[(3_200_000, 3)])
    assert play(game, max_attacks=2, stop_walls=True, walls=False)[1] == "Reached the attack limit."


def test_the_next_run_remembers_that_no_wall_was_left(tmp_path):
    """Seen on 2026-12-23: the daily start switched the farming on again, and it took 15 battles to see that once more."""
    def run(walls, stored=(9_000_000, 9_000_000), **more):
        game = FakeGame([RICH], storages=stored, walls=walls, players=[(90, "Night")], **more)
        bot, reason = play(game, max_attacks=6, stop_walls=True, accounts=Accounts(tmp_path / "accounts.json"))
        return len(game.attacked), bot.walls_built, reason, bot.account.last_wall

    done = "No wall is left to upgrade."
    assert run([(500_000, 3)]) == (1, 3, done, 500_000)
    assert run([]) == (0, 0, done, 500_000)                     # one look, no battle
    battles, built, _, last = run([(1_000_000, 2)])             # the Town Hall is higher now
    assert built == 2 and last in (0, 1_000_000)
    assert run([], (1_000_000, 1_000_000))[0] == 0              # not even the name of one is in the list, so the loot does not matter
    (tmp_path / "accounts.json").unlink()                       # it never knew the price, only that the storages were full
    battles, built, reason, last = run([], (1_400_000, 1_300_000), most=1_500_000)
    assert battles > 0 and built == 0 and reason == done and 100_000 < last < 500_000
    assert run([], (1_500_000, 1_500_000), most=1_500_000) == (0, 0, done, last)


def test_with_full_storages_no_wall_in_the_list_means_that_none_is_left(capsys):
    """Storages that hold less than four times the price of the last wall, or a price that it does not know."""
    game = FakeGame([RICH], storages=(1_400_000, 1_300_000), most=1_500_000)
    bot, _ = play(game, max_attacks=6)
    said = capsys.readouterr().out
    assert bot.walls.finished and bot.upgrades.full("gold") and said.count("Looking for walls") <= 4
    assert said.count("Storages: gold and elixir are full. What the next battles bring of it is lost, until something is") == 1


def test_says_when_there_is_room_in_the_storages_again(capsys):
    class Spends(FakeGame):
        """The player buys something by hand after the sixth battle."""
        def tap(self, x, y):
            before = self.state
            super().tap(x, y)
            if before == "results" != self.state and len(self.attacked) == 6:
                self.have, self.most = {"gold": 200_000, "elixir": 200_000}, None

    play(Spends([RICH], storages=(1_400_000, 1_300_000), most=1_500_000), max_attacks=8, walls=False)
    said = [line.partition(".")[0] for line in capsys.readouterr().out.splitlines() if line.startswith("Storages: ")]
    assert said == ["Storages: gold and elixir are full", "Storages: there is room again"]


def test_leaves_walls_alone_after_three_visits_that_bought_nothing():
    game = FakeGame([RICH], storages=(9_000_000, 9_000_000), walls=[(3_200_000, 9)], stuck=True)
    pictures = []
    bot, reason = play(game, max_attacks=4, keep_picture=lambda name, image: pictures.append(name))
    assert reason == "Reached the attack limit." and len(game.attacked) == 4
    assert bot.walls_built == 0 and pictures == ["walls_problem.png"] * 3


@pytest.mark.parametrize("glint, offers", [(1, 0), (2, 0), (3, 0), (40, 1)])
def test_a_digit_too_many_in_the_storages(reader, glint, offers):
    game = FakeGame([RICH], walls=[(3_200_000, 9)], storages=(3_897_304, 0), glint=glint)
    bot, reason = play(game, reader, max_attacks=2)
    assert reason == "Reached the attack limit." and len(game.attacked) == 2 and not bot.problem
    assert not game.missing and (bot.walls_built == len(game.upgraded) == 1 if not offers else game.offers > 0)


MINES = [("gold", .60, .10), ("gold", .63, .13), ("elixir", .57, .10), ("elixir", .55, .32), ("dark elixir", .70, .4)]


@pytest.mark.parametrize("one_by_one, taps", [(False, 3), (True, 5)])
def test_empties_the_mines_and_collectors(reader, one_by_one, taps):
    game = FakeGame([RICH], mines=MINES, one_by_one=one_by_one, storages=(3_190_000, 500_000), walls=[(3_200_000, 1)])
    bot, _ = play(game, reader, max_attacks=1, walls_keep=0)
    assert not game.mines and len(game.bubble_taps) == taps and bot.collected == [2 * IN_MINE, 2 * IN_MINE]
    assert game.upgraded == [(3_200_000, "gold")] and game.attacked == [RICH]       # a wall with what was in the mines


@pytest.mark.parametrize("apart, times", [(400, 1), (1_900, 2)])
def test_empties_the_mines_once_an_hour(apart, times):
    class Digs(FakeGame):
        """There is always something in the mines, and it takes long to find a base."""
        def search(self):
            self.mines, self.now = list(MINES), self.now + apart
            super().search()

    game = Digs([RICH], mines=MINES)
    play(game, max_attacks=3, walls=False)
    assert len(game.bubble_taps) == 3 * times


def test_leaves_the_mines_alone_when_storages_are_full_or_it_should():
    game = FakeGame([RICH], mines=MINES, full=("gold", "elixir", "dark elixir"))
    play(game, max_attacks=1)
    assert not game.bubble_taps and game.attacked == [RICH]
    game = FakeGame([RICH], mines=MINES)
    play(game, max_attacks=1, collect=False)
    assert not game.bubble_taps


def test_reads_a_small_window_again_from_closer_up():
    class Weak(QuickReader):
        def words(self, image):
            return [] if image.shape[0] == H else super().words(image)

    game = FakeGame([RICH], chest=True)
    _, reason = play(game, Weak(game), max_attacks=2, walls=False, collect=False)
    assert reason == "Reached the attack limit." and len(game.attacked) == 2


def test_keeps_away_from_the_clan_war(reader):
    game = FakeGame([RICH], mines=MINES)                # its button looks like a mine with something in it
    play(game, reader, max_attacks=1)
    assert len(game.bubble_taps) == 3 and not [tap for tap in game.taps if tap[0] == "war"]
    for war in (True, "nameless"):                      # the player opens its page
        game = FakeGame([RICH], war=war)
        bot, reason = play(game, reader, max_attacks=3)
        assert reason == "Reached the attack limit." and not game.at_war and bot.troubles == 0


def test_opens_the_star_bonus(reader):
    game = FakeGame([RICH], chest=True)
    _, reason = play(game, reader, max_attacks=1)
    assert reason == "Reached the attack limit." and game.chest == 0
    game = FakeGame([RICH], chest="window")             # in front of the village, whose buttons can still be read
    _, reason = play(game, reader, max_attacks=2)
    assert reason == "Reached the attack limit." and not game.bonus


def test_takes_the_reward_of_the_day_in_front_of_the_village(reader):
    """Its window lets the buttons of the village through for the reader, but no tap reaches them."""
    game = FakeGame([RICH], chest="daily")
    bot, reason = play(game, reader, max_attacks=2)
    assert reason == "Reached the attack limit." and game.claimed and len(game.attacked) == 2 and bot.troubles == 0


@pytest.mark.parametrize("window", ["raid", "raid x"])
def test_closes_the_results_of_the_raid_weekend(reader, window):
    """It has a "Next" where the search for a base has one."""
    game = FakeGame([RICH], chest=window)
    bot, reason = play(game, reader, max_attacks=2)
    assert reason == "Reached the attack limit." and not game.bonus and len(game.attacked) == 2 and bot.troubles == 0


def test_takes_the_chest_of_an_event_on_the_results_page(reader):
    game = FakeGame([RICH], chest=True)
    game.event = True
    bot, reason = play(game, reader, max_attacks=2)
    assert reason == "Reached the attack limit." and game.chest == 0 and len(game.attacked) == 2 and bot.troubles == 0


def test_closes_an_unknown_window_in_front_of_the_village_with_the_back_key(reader):
    game = FakeGame([RICH], chest="offer")
    _, reason = play(game, reader, max_attacks=2)
    assert reason == "Reached the attack limit." and not game.bonus and ("offer", 0.5) not in {(s, round(x, 1)) for s, x, _ in game.taps}


def test_closes_popups_and_never_agrees_to_one_about_gems(reader):
    _, reason = play(FakeGame([RICH], popup="New season started"), reader, max_attacks=1)
    assert reason == "Reached the attack limit."
    game = FakeGame([RICH], popup="Use 50 gems to finish?")
    bot, reason = play(game, reader, max_attacks=2, keep_trying=False)
    assert reason == "Reached the attack limit." and "popup" not in {state for state, *_ in game.taps} and not bot.problem


def test_goes_on_when_a_message_about_gems_is_gone():
    game = FakeGame([RICH], popup="Use 50 gems to finish?", leaves=250)
    _, reason = play(game, max_attacks=2)
    assert reason == "Reached the attack limit." and not [tap for tap in game.taps if tap[0] == "popup"]


def test_the_name_of_a_player_is_not_a_message(reader):
    for rival in ("Gem $hop", "OK banned"):
        _, reason = play(FakeGame([RICH], rival=rival), reader, max_attacks=2)
        assert reason == "Reached the attack limit."


def test_goes_on_after_a_lost_connection(reader):
    game = FakeGame([RICH], offline=2)
    _, reason = play(game, reader, max_attacks=2)
    assert reason == "Reached the attack limit." and len(game.attacked) == 2 and game.now > 75
    bot, reason = play(FakeGame([RICH], offline=9), reader, max_attacks=2, keep_trying=False)
    assert "losing its connection" in reason and bot.problem
    _, reason = play(FakeGame([RICH], offline=1, behind="results"), reader, max_attacks=2)
    assert reason == "Reached the attack limit."


def test_loads_the_game_at_once_after_a_start(capsys):
    """Nobody has played for a while, so the game says that it has lost its connection. Later, somebody else may play."""
    for state, seconds in (("offline", ""), ("home", " in 15 seconds")):
        game = FakeGame([RICH], offline=1)
        game.state, game.behind = state, "home"
        assert play(game, max_attacks=2)[1] == "Reached the attack limit."
        assert f"The game lost its connection. I load it again{seconds}." in capsys.readouterr().out


def test_gives_way_to_another_device(reader):
    why = "Another device is connecting to this Village."
    game = FakeGame([RICH], offline=1, why=why)
    bot, reason = play(game, reader, max_attacks=2)
    assert "another device" in reason and bot.problem and game.state == "offline"
    game = FakeGame([RICH], offline=1, why=why)
    _, reason = play(game, reader, max_attacks=2, resume_minutes=10)
    assert reason == "Reached the attack limit." and len(game.attacked) == 2 and game.now > game.lost_at + 600
    # the time has come at which it should stop: it leaves the game to the other device
    game = FakeGame([RICH], offline=1, why=why)
    bot, reason = play(game, reader, resume_minutes=10, time_is_up=lambda: game.state == "offline")
    assert reason == "It is time to stop, as you have set." and game.state == "offline" and not bot.problem


def test_waits_until_a_break_is_over():
    for why, wait in (("You have been online for a while. Take a break!", 6), ("Maintenance break", 30)):
        game = FakeGame([RICH], offline=3, why=why)
        _, reason = play(game, max_attacks=2)
        assert reason == "Reached the attack limit." and len(game.attacked) == 2 and game.now > game.lost_at + 60 * wait


def test_tries_again_after_a_problem():
    pictures = []
    bot, reason = play(FakeGame([RICH], dark=200), max_attacks=2, walls=False,
                       keep_picture=lambda name, image: pictures.append(name))
    assert reason == "Reached the attack limit." and not bot.problem and pictures == ["last_problem.png"]
    bot, reason = play(FakeGame([RICH], dark=200), max_attacks=2, keep_trying=False)
    assert "do not recognise" in reason and bot.problem and bot.attacks == 1


def test_gets_gold_from_the_mines_when_there_is_none_for_a_search():
    """All of it went into walls, for example. The game offers some for gems, which is never pressed."""
    calls, game = [], FakeGame([POOR, RICH], storages=(905, 132_284), fee=1_000)
    sleep = game.sleep

    def later(seconds):
        sleep(seconds)
        if game.now > 400 and not game.attacked and not game.bubble_taps:
            game.mines = [("gold", 0.36, 0.63), ("elixir", 0.22, 0.52)]

    game.sleep = later
    bot, reason = play(game, max_attacks=2, call=calls.append)
    assert reason == "Reached the attack limit." and not bot.problem
    assert game.offers == 3 and {*game.bubble_taps} == {"gold", "elixir"} and game.attacked == [RICH, RICH]
    assert calls == ["There is not enough gold for a search, since the game takes some for each base. I look again in 5 minutes."]


def test_attacks_the_last_base_that_it_has_gold_for(capsys):
    game = FakeGame([POOR], storages=(7_500, 0), fee=2_000)
    bot, reason = play(game, max_attacks=1)
    assert game.attacked == [POOR] and game.base == 2 and game.offers == 1 and bot.skipped == 3
    assert "no gold left to look at another base, so I attack this one." in capsys.readouterr().out
    game = FakeGame([POOR, POOR, RICH], storages=(3_000, 0), fee=1_000)
    play(game, max_attacks=2)
    assert game.attacked == [POOR, RICH] and not game.offers        # the first one brought enough to choose again
    assert "There are only 3,000 gold left, and each search costs some" in capsys.readouterr().out


def test_always_leaves_gold_for_searches(capsys):
    game = FakeGame([RICH], walls=[(500_000, 9)], storages=(1_000_905, 1_000_905))
    play(game, max_attacks=1, walls_keep=0, time_is_up=lambda: game.upgraded)
    assert game.upgraded == [(500_000, "elixir")] * 2 + [(500_000, "gold")] and game.have == {"gold": 500_905, "elixir": 905}
    game = FakeGame([RICH], walls=[(500_000, 9)], storages=(599_000, 0))
    play(game, max_attacks=1, walls_keep=0, walls_with="gold", time_is_up=lambda: True)
    assert not game.upgraded and "100,000 gold always stay, since each search for a base costs some" in capsys.readouterr().out


def test_does_not_go_round_in_circles():
    """The village comes back after each press on Attack, for a reason that it does not know."""
    game, tries = FakeGame([RICH]), []
    game.find = lambda: (tries.append(game.now), setattr(game, "state", "home"))
    bot, reason = play(game, max_attacks=1, keep_trying=False)
    assert "does not show me a base" in reason and bot.problem and len(tries) == 5
    tries.clear()
    play(game, max_attacks=1, max_minutes=10)
    assert 10 <= len(tries) <= 20 and max(b - a for a, b in zip(tries, tries[1:])) > 180


def test_goes_on_trying_through_the_night():
    calls = []
    bot, reason = play(FakeGame([RICH], dark=9_000), max_attacks=2, max_minutes=0, call=calls.append)
    assert reason == "Reached the attack limit." and not bot.problem and not bot.troubles
    assert calls == ["I do not recognise this screen, so I stopped. I try again in 15 minutes."]
    bot, reason = play(FakeGame([RICH], dark=9_000), max_attacks=2, max_minutes=90)
    assert reason == "Reached the time limit." and not bot.problem and bot.attacks == 1
    bot, reason = play(FakeGame([RICH], dark=90_000), max_attacks=2, max_minutes=0)
    assert "do not recognise" in reason and bot.problem and bot.attacks == 1


def test_tells_the_app_why_it_waits():
    game, said = FakeGame([RICH]), []
    bot = Bot(game, None, Config(resume_minutes=1, max_minutes=0), lambda _: None, clock=game.clock, sleep=game.sleep)

    def wait(seconds):
        said.append((bot.resting, seconds))
        game.now += seconds

    bot.wait, bot.look = wait, lambda: screen.Seen(screen.HOME)
    bot._try_again(Problem("Something went wrong."))
    bot._give_way(screen.Seen(BLOCKED, reason=screen.OTHER_DEVICE))
    bot._give_way(screen.Seen(BLOCKED, reason=screen.LOGIN))
    assert said == [("Tries again soon", 60)] * 3 + [("Open on another device", 60), ("", 5), ("Waits for you to log in", 60), ("", 5)]


def test_does_not_wait_any_longer_if_it_shall_stop_after_the_battle():
    game = FakeGame([RICH])
    bot = Bot(game, None, Config(), lambda _: None, clock=game.clock, sleep=game.sleep)
    bot.rest(5, "Open on another device")
    assert game.now >= 300
    bot.enough = True                                       # no battle is on, and the other device shall keep the game
    with pytest.raises(Stop, match="as you wished"):
        bot.rest(5, "Open on another device")
    assert game.now < 310


def test_a_run_that_goes_on_after_an_update_keeps_its_limits():
    bot, reason = play(FakeGame([RICH]), max_attacks=5, spent=(3, 0))
    assert bot.attacks == 2 and reason == "Reached the attack limit."
    game = FakeGame([RICH])
    _, reason = play(game, max_attacks=0, max_minutes=60, spent=(3, 50 * 60))
    assert reason == "Reached the time limit." and 600 <= game.now < 900


def test_a_search_the_player_opens_while_it_waits_is_not_its_own():
    game = FakeGame([RICH])
    bot = Bot(game, None, Config(max_minutes=0), lambda _: None, clock=game.clock, sleep=game.sleep)
    for state, own in ((RESULTS, False), (MENU, False), (BLOCKED, False), (SCOUT, True)):
        bot.normal, bot.state, bot.troubles = True, state, 0
        bot._try_again(Problem("Something went wrong."))
        assert bot.normal is own


def test_waits_until_the_game_allows_the_next_attack(reader):
    game = FakeGame([RICH], offline=1, cooldown=200)
    bot, reason = play(game, reader, max_attacks=2, keep_trying=False)
    assert reason == "Reached the attack limit." and not bot.problem and game.now > game.lost_at + 200


def test_leaves_results_that_hang():
    _, reason = play(FakeGame([RICH], hangs=True), max_attacks=2)
    assert reason == "Reached the attack limit."


def test_does_not_quit_the_game():
    words = [Word("Quit Game?", .5, .3), Word("Cancel", .4, .6), Word("Okay", .6, .6)]
    assert classify(words).button == (.4, .6)


def test_attacks_without_knowing_the_loot():
    game, rows = FakeGame([RICH], label="Beute:"), []
    bot, reason = play(game, max_attacks=5, keep_record=rows.append)
    assert reason == "Reached the attack limit." and bot.skipped == 4 and not any("little" in row["ended early"] for row in rows)
    assert bot.gold == pytest.approx(5 * (0.8 * RICH[0] + BONUS[0]), rel=0.01) and bot.pace() > 0


def test_closes_a_window_the_player_left_open(reader):
    game = FakeGame([RICH], window=True)
    _, reason = play(game, reader, max_attacks=1)
    assert reason == "Reached the attack limit." and not game.upgraded


def test_gives_up_when_no_base_is_good_enough():
    _, reason = play(FakeGame([POOR, (120_000, 80_000)]), max_skips=3)
    assert reason.startswith("Skipped 3")


def test_leaves_an_attack_that_the_player_has_opened():
    game = FakeGame([RICH])
    game.state = "army"                         # it could be the one of a ranked battle
    bot, reason = play(game, max_attacks=1)
    assert reason == "Reached the attack limit." and game.attacked == [RICH]
    game = FakeGame([RICH])
    game.find()                                 # to leave a base that was found could use one up
    bot, reason = play(game)
    assert "ranked" in reason and not game.taps


FIGHTING = lambda game: game.state == "battle" and game.now - game.begun > 15       # all troops and spells are gone
DROPPING = lambda game: game.state == "battle"                                      # the first troop has landed


@pytest.mark.parametrize("when", [
    FIGHTING, DROPPING, lambda game: game.state == "home" and game.attacked,
    lambda game: game.state == "scout" and game.now > game.clouds])
def test_waits_while_the_window_is_minimized(when):
    game = FakeGame([RICH], away=(when, 400), slow=1)
    bot, reason = play(game, max_attacks=2)
    assert reason == "Reached the attack limit." and not bot.problem and bot.attacks == 2
    assert game.now > 400 and len(game.attacked) == 2


CASTING = lambda game: game.state == "battle" and sum(game.spells) == 5         # in the middle of the first spells
USING = lambda game: 0 < game.abilities < 4             # in the middle of the hero abilities
AROUND = lambda game: game.state == "battle" and game.camera        # the map is moved for the troops at the bottom
HEROES = lambda game: game.state == "battle" and len(game.heroes) == 2


@pytest.mark.parametrize("when", [DROPPING, AROUND, HEROES, CASTING, USING])
@pytest.mark.parametrize("deploy", ["all_sides", "one_side"])
def test_goes_on_with_a_battle_that_was_interrupted(when, deploy, capsys, monkeypatch):
    monkeypatch.setattr(Bot, "pace", lambda bot: 10_000)            # a new battle brings more than the rest of this one
    game = FakeGame([RICH], elsewhere=(when, 4), trickle=0.002)
    bot, _ = play(game, max_attacks=1, deploy=deploy, walls=False)
    assert (game.elsewhere is None) == ((when, deploy) != (AROUND, "one_side"))             # it was interrupted
    assert not any(game.troops) and not any(game.spells) and game.heroes == set("QWER") and abs(game.camera) < 0.01
    assert bot.attacks == len(game.attacked) == 1 and bot.gold > 0 and game.now < 100
    assert "Only a little loot still comes in, ending the battle." in capsys.readouterr().out


@pytest.mark.parametrize("title", ["Buildings & Heroes", "Buildings € Heroes"])      # as it is read in a small window
def test_closes_the_build_menu_that_was_open_when_it_was_interrupted(title):
    game = FakeGame([RICH], walls=[(100_000, 14)], storages=(300_000, 0), away=(lambda game: game.listed, 70))
    game.menu_title = title
    bot, reason = play(game, max_attacks=1, walls_keep=0)
    assert reason == "Reached the attack limit." and not bot.troubles and not game.listed and bot.walls_built > 0


def test_the_time_limit_and_stop_also_count_while_the_window_is_minimized():
    game = FakeGame([RICH], away=(FIGHTING, 10_000))
    bot, reason = play(game, max_minutes=10)
    assert reason == "Reached the time limit." and game.now < 700


@pytest.mark.parametrize("when", [
    DROPPING, lambda game: game.state == "results", lambda game: game.state == "home" and game.attacked])
def test_waits_while_clicks_go_to_another_window_of_the_game(when, capsys):
    game = FakeGame([RICH], elsewhere=(when, 400), slow=1)
    bot, reason = play(game, max_attacks=2)
    assert reason == "Reached the attack limit." and not bot.problem and bot.attacks == 2
    assert game.now > 400 and len(game.attacked) == 2
    said = capsys.readouterr().out
    assert said.count("You use another window of the game. I go on here when you use another program, or after a minute") == 1
    assert said.count("It is the turn of this window again.") == 1 and "see the game" not in said


def test_takes_the_boat_when_the_game_was_left_in_the_builder_base(capsys):
    game = BuilderGame([RICH], starts_there=True)
    bot, reason = play(game, max_attacks=1)
    assert reason == "Reached the attack limit." and bot.attacks == 1 and not bot.problem
    assert capsys.readouterr().out.count("This is the Builder Base. I take the boat to your village.") == 1


def test_asks_for_help_when_it_does_not_find_the_boat(monkeypatch):
    """It lies beside the elixir cart. Without that, nothing is pressed: high up on the right there is the button for gems."""
    game = BuilderGame([RICH], starts_there=True)
    monkeypatch.setattr(screen, "night_cart", lambda image: None)
    bot, reason = play(game, keep_trying=False)
    assert bot.problem and "Take the boat to your village" in reason and not game.attacked
    assert game.moved and not [at for at in game.taps if at[0] == "builder base"]        # it has moved the map to look for it


def test_only_watches_a_battle_the_player_started():
    game = FakeGame([RICH])
    game.find()
    game.key("1")
    game.now = game.clouds
    game.drop(0.5, 0.1)
    bot, _ = play(game, max_minutes=1, walls=False)
    assert all(state == "results" for state, _, _ in game.taps) and bot.attacks == 0


def test_stop_is_immediate():
    game = FakeGame([RICH])
    bot = Bot(game, None, Config(), lambda m: None, lambda: True, game.clock, game.sleep)
    assert bot.run() == "Stopped by you." and not game.taps and not bot.problem


def test_blocked_screens_are_left_alone():
    assert classify([Word("Take a break!", .5, .4), Word("Okay", .5, .6)]).state == "blocked"
    offer = [Word("Special offer $4.99", .5, .3), Word("You have been disconnected due to inactivity.", .5, .45)]
    assert classify([*offer, Word("Reload game", .34, .57)]).state == "lost"
    assert classify([*offer, Word("Try again", .5, .57)]).state == "blocked"


def test_never_presses_anything_on_a_login_page():
    page = [Word("Settings", .54, .117), Word("SUPERCELL", .26, .214), Word("ID", .337, .216),
            Word("Enter verification code", .851, .519), Word("Login instructions have been sent to", .851, .574),
            Word("BACK", .78, .765), Word("SUBMIT", .921, .765), Word("Battle", .055, .961)]      # as read on a real PC
    assert classify(page).state == BLOCKED and classify(page).button is None
    assert classify([*page, Word("Next", .92, .7), Word("Okay", .5, .7)]).button is None
    game = FakeGame([RICH], popup="Enter verification code", leaves=150)
    bot, reason = play(game, max_attacks=2)
    assert reason == "Reached the attack limit." and not [t for t in game.taps if t[0] == "popup"]


def test_numbers_split_in_pieces():
    words = [Word("Available Loot:", .08, .1), Word("553", .04, .13), Word("706", .08, .131),
             Word("1 406 270", .07, .17), Word("12345", .06, .22)]
    assert loot(words) == (553706, 1406270)
    tripled = [Word("Loot Available 3x:", .08, .08), Word("2010156", .07, .12), Word("3x", .15, .125),
               Word("2110881 3x", .09, .167), Word("19455", .06, .21)]
    assert loot(tripled) == (2010156, 2110881)
    assert loot([Word("Available Loot:", .08, .1), Word("9549935", .07, .13), Word("833845", .07, .17)]) is None
    assert bar_counts([Word("x5", .6, .9), Word("X106", .2, .9), Word("x0", .3, .9)]) == {.2: 106, .6: 5}


def test_the_question_whether_to_end_a_battle_is_not_about_money():
    """The own elixir at the top right was once read as "$238 649", and the bot left the question to the player."""
    own, end, okay = Word("$238 649", .92, .1), Word("End Battle", .06, .72), Word("Okay", .59, .62)
    for asks in (["Chief, are you sure you want to end the fight now?"], ["Chief, are you sure you want to end", "the fight now?"],
                 ["Chief, are you sure you want to surrender?"]):
        seen = classify([own, end, Word("End Battle?", .5, .33), Word("Cancel", .41, .62), okay,
                         *(Word(text, .5, .43 + .04 * i) for i, text in enumerate(asks))])
        assert seen.state == "dialog" and seen.button == (.59, .62)
    assert not screen.about_money([own]) and not screen.about_money([Word("$238 649", .65, .1)])        # beside the open list
    assert classify([own, Word("Only today: $4.99", .5, .4), okay]).state == "blocked"
    assert screen.about_money([Word("$4.99", .92, .8)]) and screen.about_money([Word("$4.99", .5, .1)])


def test_real_money_is_not_mistaken_for_an_ampersand():
    assert all(screen.about_money([Word(text, .5, .5)]) for text in ("CA$ 6.99", "US$", "4,99 €", "€4.99", "£ 3", "6.99 USD", "Buy"))
    assert not any(screen.about_money([Word(text, .88, .03)]) for text in ("Buildings € Heroes", "Buildings£Heraes", "Buildings & Heroes"))


def test_wall_prices_split_in_pieces():
    row = [Word("Buildings & Heroes", .88, .03, .12), Word("Wall x25", .84, .5, .06), Word("Wall x2", .84, .6, .06),
           Word("3 200", .93, .52, .03), Word("000", .963, .521, .025), Word("5 000 000", .95, .62, .07)]
    assert [r[:2] for r in wall_rows(row)] == [(3_200_000, (.84, .5)), (5_000_000, (.84, .6))]


def test_reward_choice():
    cards = [Word("Pick a Reward!", .5, .17), Word("Full!", .258, .372), Word("171686", .501, .564),
             Word("Wood", .301, .604), Word("Gold", .501, .645)]
    assert reward(cards) == ("gold", (.501, .645))
    assert reward([*cards, Word("Full!", .458, .372)]) == ("the middle card", (.5, .5)) and reward(cards[1:]) is None
    assert reward([*cards, Word("205 100", .7, .564), Word("Elixir", .7, .645)])[0] == "elixir"


def test_bad_settings_are_refused():
    with pytest.raises(ValueError):
        Config(loot_rule="any")


def test_asks_the_clan_for_troops_before_a_battle(capsys):
    game = FakeGame([RICH], castle="send")
    bot, _ = play(game, max_attacks=12, request_minutes=5)
    waits = [b - a for a, b in zip(game.requests, game.requests[1:])]
    assert len(game.attacked) == 12 and 2 <= len(game.requests) == game.presses == bot.clan.asked and min(waits) >= 5 * 60
    assert capsys.readouterr().out.count("Asked your clan for troops.") == len(game.requests)


@pytest.mark.parametrize("castle, minutes, presses, said", [
    ("send", 0, 0, ""), ("full", 10, 0, ""), ("waits", 10, 0, ""), ("at once", 600, 1, "Asked your clan for troops."),
    ("gems", 1, 1, "the game wants gems for it"), ("odd", 1, 3, "I did not find Send.")])
def test_asks_only_with_the_right_button_and_never_for_gems(capsys, castle, minutes, presses, said):
    """The button beside it costs gems: the game of the tests fails when that one is pressed."""
    game, pictures = FakeGame([RICH], castle=castle), []
    play(game, max_attacks=6, request_minutes=minutes, keep_picture=lambda name, image: pictures.append(name))
    assert len(game.attacked) == 6 and game.presses == presses and said in capsys.readouterr().out
    assert pictures.count("clan_problem.png") == (presses if castle in ("gems", "odd") else 0)


def test_knows_the_messages_as_the_real_game_shows_them():
    """What its reader found on two pictures of the game, with a letter wrong here and there."""
    def words(*found):
        return [Word(text, x, y, 0.05) for text, x, y in found]
    village = ("Battle", .055, .961), ("Build", .947, .960), ("FrEe!", .957, .532)
    window = ("X", .842, .142), ("Daily Reward!", .487, .154), ("claimed", .209, .416), ("Glaimed", .363, .711), \
        ("Log in daily to collect rewards!", .444, .902)
    seen = screen.classify(words(*village, *window, ("Claim", .707, .711)))
    assert (seen.state, seen.button) == (screen.DIALOG, (.707, .711))
    seen = screen.classify(words(*village, *window, ("Claimed", .707, .711)))
    assert (seen.state, seen.button) == (screen.DIALOG, None) and seen.reason == screen.DAILY
    pages = ("Back", .24, .87), ("Next", .75, .87), ("Total Attacks:", .23, .67)
    seen = screen.classify(words(("Raid Weekend Results!", .50, .09), ("You weRe Rewarded", .49, .15), *pages))
    assert (seen.state, seen.button, seen.reason) == (screen.DIALOG, None, screen.NEWS)
    assert screen.classify(words(*pages)).state != screen.SCOUT and screen.classify(words(pages[1])).state == screen.SCOUT
    ask = [("Notifications", .505, .268), ("X", .701, .269), ("All Builders are busy! Turn on notifications to know when one is", .502, .516),
           ("free for your next upgrade!", .501, .547), ("Yes", .583, .672)]
    seen = screen.classify(words(*village, *ask, ("Not NOw", .408, .674)))
    assert (seen.state, seen.button) == (screen.DIALOG, (.408, .674)) and screen.classify(words(*village, *ask)).button is None
    # Two numbers on one line make none, and the bot must not add that up.
    column = [("+12 000", .75, .46), ("+12 000", .75, .525), ("+300", .75, .59)]
    assert screen.winnings(words(("1 200", .45, .46), ("1 300", .45, .525), *column)) == (13_200, 13_300, 24_000, 300)
    assert screen.winnings(words(("1 200", .45, .46), ("1 300", .45, .525), ("+300", .70, .46), *column)) is None
    assert screen.winnings(words(("1 200", .45, .46), ("+1 300", .40, .525), ("+1 300", .45, .525), *column)) is None
    goblin = words(("Hey Chief!", .658, .268), ("Looks like your Laboratory is busy, but you know I", .659, .363),
                   ("can research that For ya, right? I'll just need a", .658, .395), ("few extra Gems for my time!", .658, .425))
    assert screen.offers_gems(goblin) and screen.wants_gems_for_work(goblin) and not screen.offers_gems(words(*village, *window))


def test_a_mine_that_is_selected_behind_the_build_menu_is_no_prize():
    """Its "Collect" was pressed for a minute: with the menu open, the button of the village cannot be read."""
    row = [Word(what, x, .843) for what, x in (("Info", .205), ("Boost All", .285), ("Upgrade", .366), ("Upgrade", .446), ("Collect", .526))]
    menu = [Word("Gold Mine (Level 2)", .366, .715), Word("700", .377, .770), Word("Buildings & Heroes", .865, .032),
            Word("Archer Tower", .825, .601), Word("Bomb x 3", .807, .442)]
    assert screen.classify(row + menu).state == screen.UNKNOWN             # then it closes the menu
    assert screen.classify([*row, *menu, Word("Attack!", .07, .9)]).state == screen.HOME
    assert screen.classify([Word("Star Bonus", .5, .2), Word("Collect", .5, .843)]).state == screen.DIALOG



@pytest.mark.parametrize("way, words", [("x", ("Goblin Party", "Invite your friends")), ("back", ("Goblin Party", "Invite your friends")),
                                        ("x", ("Special Offer", "$4.99", "Buy")), ("back", ("Chest for 500 gems", "Buy")),
                                        ("later", ("Try the new mode!", "Play", "Later")),
                                        ("the battles", ("Season Pass", "The battles will start soon, Chief."))])
def test_gets_out_of_a_page_that_it_has_never_seen(reader, way, words):
    game = FakeGame([RICH])
    game.surprise = {"way": way, "words": words}
    _, reason = play(game, reader, max_attacks=2)
    assert reason == "Reached the attack limit." and game.surprised and game.now < 400
    assert not game.wrong or not any(word in " ".join(words) for word in ("Buy", "gems"))      # there it presses nothing but the way out


def test_gets_past_the_pages_of_a_new_season(reader):
    """Seen on January 1: the bot stopped at the first one, and the game waited until somebody looked."""
    game = FakeGame([RICH])
    card = {"way": "continue", "words": ("Electro Owl", "New", "Continue")}
    pack = {"way": "taps", "taps": 3, "words": (), "then": card}
    helper = {"way": "open pack", "words": ("Take this Starter Pack to", "get things Rolling. Open it", "and see what you get!", "", "", "Open Pack!"),
              "x": 0.308, "y": 0.564, "step": 0.0245, "size": 15, "then": pack}
    event = {"way": "the clash", "words": ("The Clash of Cards event", "is Here! Collect Cards and", "trade them with Your Clan", "to complete a collection."),
             "x": 0.308, "y": 0.606, "step": 0.0225, "size": 15, "then": helper}
    offer = {"way": "back", "words": ("January Season is HERE!", "Get Gold Pass", "$3.99", "Special Discount!"), "village": True, "then": event}
    rewards = {"way": "continue", "words": ("Hoggy Bank Rewards", "Bank Rewards Collected", "Any Rewards exceeding inventory will be converted to Gems.",
                                            "Continue"), "then": offer}
    game.surprise = {"way": "taps", "taps": 2, "words": (), "then": rewards}
    _, reason = play(game, reader, max_attacks=2)
    assert reason == "Reached the attack limit." and game.surprise is None and game.now < 500
    assert not {("Hoggy Bank Rewards",), ("January Season is HERE!",)} & {*game.missed}     # there it presses only Continue and the back key


def test_knows_the_pages_of_a_new_season():
    """What its reader found on pictures of the real game."""
    def words(*found):
        return [Word(text, x, y, w) for text, x, y, w in found]
    village = ("Calect", .059, .276, .033), ("FREE!", .956, .532, .05), ("Sign Up", .045, .654, .049), ("Build", .946, .959, .048)
    bank = words(("Hoggy BankRewaRds", .5, .2, .274), ("4000 000", .422, .379, .115), ("Bank Rewards Collected", .506, .641, .158),
                 ("Any Rewards exceeding inventory will be converted to Gems.", .506, .668, .393), ("4000", .505, .76, .036), ("Continue", .5, .836, .062))
    seen = screen.classify(bank)
    assert (seen.state, seen.button) == (screen.DIALOG, (.5, .836))
    assert screen.classify([*bank, Word("$4.99", .5, .76, .05)]).button is None
    offer = words(*village, ("Battle", .055, .961, .062), ("January Seasonis HERE!", .502, .105, .15), ("GetGold Pass", .505, .631, .178), ("$3.99", .523, .746, .068),
                  ("Special Discount!", .501, .854, .115))
    for some in offer, [w for w in offer if w.text != "$3.99"], [w for w in offer if w.text != "GetGold Pass"]:
        seen = screen.classify(some)
        assert (seen.state, seen.button, seen.reason) == (screen.DIALOG, None, screen.NEWS)
    event = words(*village, ("The ClasH of Cards event", .308, .606, .194), ("is Here! Collect Cards and", .308, .628, .2), ("tRade them wit Your Clan", .308, .651, .205),
                  ("to complete a collection.", .309, .674, .192))
    assert screen.classify(event).state == screen.UNKNOWN and screen.dismissal(event) == (.308, .606)
    pack = words(*village, ("Take this Starter Pack to", .308, .564, .201), ("get tHings Rolling. Open it", .308, .588, .204), ("and see what you get!", .308, .61, .172),
                 ("Open Pack!", .307, .692, .104))
    assert screen.dismissal(pack) == (.307, .692) and screen.dismissal([*pack, Word("$1.99", .4, .69, .05)]) is None
    assert screen.dismissal(words(*village)) is None


def test_wakes_a_game_that_ignores_presses(reader):
    """Seen: the right button was pressed thirteen times, and only the back key did something."""
    game = FakeGame([RICH])
    bot, reason = play(game, reader, max_attacks=2, keep_record=lambda row: setattr(game, "numb", len(game.attacked) == 1))
    assert reason == "Reached the attack limit." and bot.troubles == 0 and len(game.attacked) == 2


class Stubborn(FakeGame):
    """After each battle, the village ignores every press until the back key."""
    def wake(self):
        pass

    def key(self, k):
        self.numb = False
        super().key(k)

    def tap(self, x, y):
        before = self.state
        super().tap(x, y)
        self.numb = self.numb or before == "results" and self.state == "home"


def test_learns_that_only_the_back_key_helps():
    """Seen: 300 battles in a row, each with five presses for nothing before the back key."""
    game, starts = Stubborn([RICH]), []
    bot, reason = play(game, max_attacks=6, keep_record=lambda row: starts.append(len(game.taps)))
    ignored = [sum(state == "home" for state, *_ in game.taps[a:b]) for a, b in zip(starts, starts[1:])]
    assert reason == "Reached the attack limit." and bot.troubles == 0 and ignored[0] > ignored[-1]


def test_a_message_that_comes_up_in_front_of_the_build_button(reader):
    """Seen: the star bonus came some seconds after the village, and the bot left the walls alone."""
    class Late(FakeGame):
        came = False

        def tap(self, x, y):
            if self.state == "home" and y > 0.8 and x > 0.85 and len(self.attacked) == 1 and not (self.came or self.listed):
                self.popup = self.shown = "New season started"
                self.state, self.came = "popup", True
                return
            super().tap(x, y)

    game = Late([RICH], walls=[(200_000, 9)], storages=(900_000, 900_000))
    bot, reason = play(game, reader, walls=True, max_attacks=2)
    assert reason == "Reached the attack limit." and game.came and len(game.upgraded) > 1 and not bot.walls.failures


def test_chooses_bases_by_the_loot_that_still_fits(capsys):
    """Gold is full: a base with much gold and little elixir would be an attack for nothing."""
    game = FakeGame([(900_000, 100_000), (900_000, 150_000), (200_000, 800_000)] * 8, storages=(4_000_000, 100_000), most=4_000_000)
    play(game, max_attacks=3, walls=False, min_gold=400_000, min_elixir=400_000)
    said = capsys.readouterr().out
    assert "gold is full. Until some of it is spent, I choose bases by their elixir only." in said
    assert game.attacked[-1] == (200_000, 800_000) and "is lost" not in said


@pytest.mark.parametrize("full, loot, good", [
    ((), (500_000, 0), True), (("gold",), (500_000, 100_000), False), (("gold",), (0, 500_000), True), (("elixir",), (0, 500_000), False),
    (("gold", "elixir"), (500_000, 0), True)])
def test_a_good_base(full, loot, good):
    bot = Bot(FakeGame([RICH]), None, Config())
    bot.upgrades.full = lambda kind: kind in full
    assert bot.good(loot) == good
