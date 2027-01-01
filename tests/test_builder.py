"""The Builder Base, against the pretend game."""
import math
import time
from types import SimpleNamespace

import cv2
import numpy as np
import pytest

from cocfarm import buildlist, screen
from cocfarm.accounts import Accounts
from cocfarm.config import Config
from cocfarm.marks import Marks
from cocfarm.night_upgrades import NightUpgrades
from cocfarm.screen import Word
from cocfarm.walls import BAR, NightWalls
from tests.fake_builder import BuilderGame
from tests.fake_game import FakeGame
from tests.fake_menu import ARMY, VILLAGE, Item
from tests.playing import RICH, play


def test_goes_there_between_two_battles_until_the_bonus_is_reached(capsys):
    game = BuilderGame([RICH])
    bot, reason = play(game, builder="between", max_attacks=2)
    out = capsys.readouterr().out
    assert reason == "Reached the attack limit." and len(game.attacked) == 2
    assert game.trips == 1 and [fight["total"] for fight in game.battles] == [200, 200]
    assert bot.builder.attacks == 2 and bot.builder.stars == 8 and bot.builder.gold == 360_000
    assert "The star bonus of the Builder Base is reached. I go back to your village." in out
    assert "Builder Base: attack 1 over, 200% destroyed, 6 stars, both halves." in out
    assert "Attacks in the Builder Base: 2." in out


def test_stays_in_the_village_as_long_as_the_player_has_not_asked_for_it():
    game = BuilderGame([RICH])
    play(game, max_attacks=2)
    assert not game.trips and not game.battles


def test_all_super_pekkas_land_together_with_the_hero_and_use_their_abilities():
    game = BuilderGame([RICH], strength=0.3)
    play(game, builder="between", builder_attacks=1, max_attacks=1)
    fight = game.battles[0]
    assert sum(half == 2 for half, *_ in fight["spots"]) == 5           # three are left, and two come
    # the ability of the hero is used, that of the others comes by itself when they die
    assert fight["hero"] == "down" and fight["machine"] >= 1 and not fight["overcharged"]


@pytest.mark.parametrize("loads, refused", [(14.5, 0), (16.5, 1)])
def test_uses_the_ability_of_the_hero_as_soon_as_it_is_loaded(loads, refused):
    game = BuilderGame([RICH], strength=0.12)
    game.loads = loads
    play(game, builder="between", builder_attacks=1, max_attacks=1, builder_fast=False)
    fight = game.battles[0]
    assert fight["machine"] >= 4 and bool(fight["refused"]) == bool(refused) and len(fight["refused"]) <= fight["machine"]


@pytest.mark.parametrize("machine", [False, True])
def test_small_troops_land_one_by_one_all_around_the_base(machine):
    game = BuilderGame([RICH], army=(4,) * 4, small=True, machine=machine, strength=0.1)
    play(game, builder="between", builder_attacks=1, max_attacks=1, builder_pekka=False)
    fight = game.battles[0]
    assert not any(fight["cards"]) and fight["hero"] == ("down" if machine else "ready") and fight["total"] == 200
    angles = sorted(math.degrees(math.atan2(y - 0.42, x - 0.5)) for half, x, y in fight["spots"] if half == 1)
    assert len(angles) == 16 and len(fight["spots"]) == 16 + 5          # three are left for the second half, and two come
    gaps = [b - a for a, b in zip(angles, angles[1:])] + [angles[0] + 360 - angles[-1]]
    assert max(gaps) < 62                              # there is no room right below this base


def test_small_and_large_troops_in_one_army_all_land():
    game = BuilderGame([RICH], army=(4, 1, 1, 1), small=True, strength=0.1)
    play(game, builder="between", builder_attacks=1, max_attacks=1, builder_pekka=False)
    fight = game.battles[0]
    assert not any(fight["cards"]) and fight["hero"] == "down"
    assert [spot[0] for spot in fight["spots"]].count(1) == 7


def test_stays_away_after_attacks_without_a_star(capsys):
    game = BuilderGame([RICH], army=(1,) * 6, strength=0.004)
    play(game, builder="between", builder_attacks=5, max_attacks=2)
    assert len(game.battles) == 3 and "have not brought a single star" in capsys.readouterr().out


@pytest.mark.parametrize("camps", [6, 4])
def test_both_bases_are_attacked_from_all_around(camps):
    game = BuilderGame([RICH], army=(1,) * camps)
    play(game, builder="between", builder_attacks=1, max_attacks=1)
    for half, many in (1, camps), (2, 5):                   # three are left, and two come
        angles = sorted(math.degrees(math.atan2(y - 0.42, x - 0.5)) for h, x, y in game.battles[0]["spots"] if h == half)
        gaps = [b - a for a, b in zip(angles, angles[1:])] + [angles[0] + 360 - angles[-1]]
        assert len(angles) == many and max(gaps) < 540 / many


def test_plays_the_rest_of_a_battle_four_times_as_fast():
    game = BuilderGame([RICH], strength=0.2)
    play(game, builder="between", builder_attacks=1, max_attacks=1)
    assert game.battles[0]["pressed"] == [(1, 4), (2, 4)] and game.battles[0]["total"] == 200


def test_on_the_second_base_the_hero_lands_first():
    game = BuilderGame([RICH])
    play(game, builder="between", builder_attacks=1, max_attacks=1)
    assert game.battles[0]["order"][0] != "hero" and game.battles[0]["order"].index("hero", 7) == 7


def test_empties_the_elixir_cart_wherever_the_map_ends(capsys):
    game = BuilderGame([RICH], day=(8, 8), hides=True, starts_there=False)
    bot, _ = play(game, builder="only", builder_attacks=7, max_minutes=600)
    assert len(game.battles) == 7 and game.night_elixir == bot.builder.elixir + 150_000 == 150_000 + 975_000 + 600_000
    assert len(game.cart_tries) == 3 and not any(game.cart_tries[1:])   # once found, it knows the place by the pier
    game = BuilderGame([RICH])
    play(game, builder="between", builder_attacks=1, max_attacks=1, builder_cart=False)
    assert game.night_elixir == 150_000                     # it may only look for the cart, to find the ship beside it


def test_stops_when_both_storages_are_full():
    game = BuilderGame([RICH], day=(8, 8), hides=True)
    game.most, game.most_gold = 1_300_000, 700_000
    _, reason = play(game, builder="only", builder_attacks=0, max_minutes=600)
    assert reason == "Both storages of the Builder Base are full." and game.night_gold == 700_000 and game.night_elixir == 1_300_000
    assert len(game.battles) < 12
    game = BuilderGame([RICH], day=(8, 8), hides=True, icons=True, night_walls=([50_000, 60],))
    game.most, game.most_gold = 1_300_000, 700_000          # with walls to buy, it goes on
    _, reason = play(game, builder="only", builder_attacks=8, max_minutes=600, builder_walls=True, builder_walls_keep=600_000)
    assert reason == "8 attacks in the Builder Base done." and game.hall.upgraded


@pytest.mark.parametrize("army", [{"mixed": True}, {"mixed": True, "army": (1,) * 4}])
def test_with_another_army_it_does_not_start_a_second_battle(army, capsys):
    game = BuilderGame([RICH], **army)
    called = []
    play(game, builder="between", builder_pekka=True, max_attacks=2, call=called.append)
    assert len(game.battles) == 1 and len(game.attacked) == 2 and "all Super P.E.K.K.As" in called[0]
    game = BuilderGame([RICH], **army)
    play(game, builder="between", builder_pekka=False, max_attacks=2)
    assert len(game.battles) > 1


def test_with_empty_camps_it_does_not_attack_again_and_again():
    game = BuilderGame([RICH], strength=0)
    called = []
    play(game, builder="between", max_attacks=1, call=called.append)
    assert len(game.battles) == 2 and len(game.attacked) == 1 and "camps are full" in called[0]


def test_without_troops_for_the_second_half(capsys):
    game = BuilderGame([RICH], survive=0, more=0)
    play(game, builder="between", builder_attacks=1, max_attacks=1)
    assert [f["total"] for f in game.battles] == [100] and len(game.attacked) == 1
    assert capsys.readouterr().out.count("no troops for the second half") == 1


@pytest.mark.parametrize("cut, others", [(1, {}), (2, {"reloads_there": True}), (1, {"reloads_there": True, "day": (8, 8), "hides": True})])
def test_goes_on_after_the_connection_was_lost_in_a_battle(cut, others):
    game = BuilderGame([RICH], cut=lambda g: g.night and g.night["landed"] and g.night["half"] == cut, offline=1, **others)
    play(game, builder="between", builder_attacks=2, builder_bonus=False, max_attacks=1)
    assert len(game.battles) >= 1 and len(game.attacked) == 1 and game.trips == (1 if "reloads_there" in others else 2)


@pytest.mark.parametrize("there", [True, False])
def test_goes_on_after_the_player_was_there_on_another_device(there):
    game = BuilderGame([RICH], cut=lambda g: g.night and g.night["landed"] and len(g.battles) == 1, offline=1, reloads_there=there,
                       why="Another device is connecting to this Village", day=(8, 8), hides=True, icons=True)
    _, reason = play(game, builder="only", builder_attacks=2, max_minutes=600, resume_minutes=1)
    assert reason == "2 attacks in the Builder Base done." and len(game.battles) == 3 and not game.attacked


def test_does_not_go_round_when_the_boat_is_not_found_again():
    """Seen: the game was loaded again in the village, and the bot believed that it was there. It went round without a word."""
    def cut(g):
        g.nowhere = g.nowhere or bool(g.night and g.night["landed"] and len(g.battles) == 1)
        return g.nowhere

    def kept(name, image):
        game.nowhere = game.nowhere and name != "last_problem.png"

    game = BuilderGame([RICH], cut=cut, offline=1, why="Another device is connecting to this Village", icons=True)
    _, reason = play(game, builder="only", builder_attacks=2, max_minutes=600, resume_minutes=1, keep_picture=kept)
    assert reason == "2 attacks in the Builder Base done." and not game.attacked and game.trips == 2


def test_sees_a_message_while_it_looks_for_the_boat():
    """Another device takes the game over just then."""
    class Twice(BuilderGame):
        again = False

        def tap(self, x, y):
            before = self.state
            super().tap(x, y)
            if before == "offline" and self.state == "home":
                self.nowhere = self.again = not self.again
                if self.again:
                    since = self.now
                    self.cut, self.offline = lambda g: g.now > since + 5, 1

    game = Twice([RICH], cut=lambda g: g.night and g.night["landed"] and len(g.battles) == 1, offline=1,
                 why="Another device is connecting to this Village", icons=True)
    game.troubled = []
    _, reason = play(game, builder="only", builder_attacks=2, max_minutes=600, resume_minutes=1,
                     keep_picture=lambda name, image: game.troubled.append(name))
    assert reason == "2 attacks in the Builder Base done." and game.trips == 2 and "last_problem.png" not in game.troubled


def test_closes_a_message_on_arrival():
    game = BuilderGame([RICH], greets="Your base was attacked!")
    play(game, builder="between", builder_attacks=1, max_attacks=1)
    assert len(game.battles) == 1 and len(game.attacked) == 1


@pytest.mark.parametrize("notice", ["bell", "red x", "odd"])
def test_closes_a_window_in_front_of_it(reader, notice):
    """The buttons behind it can still be read. It never turns on notifications."""
    game = BuilderGame([RICH], notice=notice)
    play(game, reader, builder="between", builder_attacks=1, max_attacks=1)
    assert len(game.battles) == 1 and len(game.attacked) == 1 and not game.told_yes and not game.notice


def test_says_why_it_ends_there_when_no_battle_begins(monkeypatch):
    """With attacks only there, it does not look for the boat to the village."""
    game = BuilderGame([RICH], starts_there=True, day=(8, 8), hides=True, icons=True)
    real = game.tap
    monkeypatch.setattr(game, "tap", lambda x, y: None if game.state == "builder base" and x < 0.2 and y > 0.8 else real(x, y))
    monkeypatch.setattr(game, "key", lambda k: None)
    _, reason = play(game, builder="only", builder_attacks=1, max_minutes=600)
    assert "I press Attack! there, but no battle begins." in reason and not game.battles and game.state == "builder base"


@pytest.mark.parametrize("sees_x", [True, False])
def test_leaves_the_page_behind_attack_without_quitting_the_game(sees_x, monkeypatch):
    if not sees_x:
        monkeypatch.setattr(screen, "night_x", lambda image: None)
    game = BuilderGame([RICH])
    game.state = "night menu"                               # as a player left it. The pretend game fails if it is told to quit
    play(game, builder="never", max_attacks=1)
    assert not game.battles and len(game.attacked) == 1 and not game.quits


def test_only_there_until_its_time_is_over():
    game = BuilderGame([RICH], day=(0, 8), hides=True)
    _, reason = play(game, builder="only", builder_attacks=0, builder_minutes=8, max_minutes=1)      # that one is for the village
    assert reason == "Reached the time limit." and len(game.battles) > 3 and not game.attacked


def test_only_there_with_a_limit_and_another_army():
    game = BuilderGame([RICH])
    _, reason = play(game, builder="only", builder_attacks=3, max_minutes=600)
    assert reason == "3 attacks in the Builder Base done." and len(game.battles) == 3
    game = BuilderGame([RICH], mixed=True)
    bot, reason = play(game, builder="only", builder_pekka=True, max_minutes=600)
    assert bot.problem and "all Super P.E.K.K.As" in reason and len(game.battles) == 1 and not game.attacked


def test_comes_back_after_its_hours_and_leaves_at_once_when_the_bonus_is_there():
    game = BuilderGame([RICH], hides=True)
    play(game, builder="between", builder_hours=0.05, max_minutes=11, max_attacks=0)
    assert game.trips >= 3 and len(game.battles) == 2 and len(game.attacked) >= 3


def test_finds_the_boat_wherever_the_village_was_left():
    for drift in (-0.05, 0.05):
        game = BuilderGame([RICH], drift=drift)
        play(game, builder="between", builder_attacks=1, max_attacks=1)
        assert game.trips == 1 and len(game.battles) == 1


def test_without_a_boat_it_goes_on_in_the_village():
    game, pictures = BuilderGame([RICH], nowhere=True), []
    play(game, builder="between", max_attacks=2, keep_picture=lambda name, image: pictures.append(name))
    assert len(game.attacked) == 2 and not game.trips and "builder_boat.png" in pictures


@pytest.mark.parametrize("closed", [("top",), ("left",), ("low", "right")])
def test_tries_the_other_sides_when_nothing_lands(closed):
    game = BuilderGame([RICH], closed=closed)
    play(game, builder="between", builder_attacks=1, max_attacks=1)
    assert game.battles[0]["total"] == 200


def test_when_no_side_takes_troops_the_village_still_gets_its_battles():
    game = BuilderGame([RICH], closed=("top", "low"))
    bot, _ = play(game, builder="between", max_attacks=2, max_minutes=600)
    assert len(game.battles) == 1 and len(game.attacked) == 2 and not bot.problem


def test_drops_the_troops_also_when_their_cards_cannot_be_seen():
    game = BuilderGame([RICH], dark=True)
    play(game, builder="between", builder_attacks=1, max_attacks=1)
    assert len(game.battles) == 1 and game.battles[0]["total"] == 200


def test_ends_a_battle_in_which_nothing_falls_any_more():
    game = BuilderGame([RICH], strength=0.02)
    play(game, builder="between", builder_attacks=1, max_attacks=1)
    assert len(game.battles) == 1


def test_knows_a_battle_without_a_button_that_it_knows():
    game = BuilderGame([RICH], plain=True)
    play(game, builder="between", builder_attacks=1, max_attacks=1)
    assert game.battles[0]["total"] == 200


def test_knows_the_button_also_when_it_says_find_a_match():
    game = BuilderGame([RICH], button="Find a Match")
    play(game, builder="between", builder_attacks=1, max_attacks=1)
    assert len(game.battles) == 1 and len(game.attacked) == 1


def test_gives_up_when_no_battle_begins_there():
    game, pictures = BuilderGame([RICH], button="Something new"), []
    game.may_ask = True                                     # there could be a window that it does not know
    play(game, builder="between", max_attacks=1, keep_picture=lambda name, image: pictures.append(name))
    assert not game.battles and game.menus == 8 and len(game.attacked) == 1 and "builder_unknown.png" in pictures
    assert not game.quits and not game.may_ask


def test_never_pays_gems_there():
    game = BuilderGame([RICH], wants="gems")
    play(game, builder="between", max_attacks=2)
    assert not game.battles and len(game.attacked) == 2


def test_goes_on_when_the_game_leads_back_to_the_village_after_a_battle():
    game = BuilderGame([RICH], returns=True)
    play(game, builder="between", max_attacks=1)
    assert len(game.battles) == 2 and len(game.attacked) == 1


def test_left_in_the_builder_base():
    game = BuilderGame([RICH], starts_there=True)
    play(game, builder="between", builder_attacks=1, max_attacks=1)
    assert len(game.battles) == 1 and len(game.attacked) == 1
    game = BuilderGame([RICH], starts_there=True)
    play(game, max_attacks=1)
    assert not game.battles and len(game.attacked) == 1


def test_knows_the_builder_base_by_its_button_when_the_bonus_is_there():
    game = BuilderGame([RICH], starts_there=True, day=(8, 8), hides=True, icons=True)
    _, reason = play(game, builder="only", builder_attacks=2, max_minutes=600)
    assert reason == "2 attacks in the Builder Base done." and len(game.battles) == 2 and not game.attacked
    game = BuilderGame([RICH], starts_there=True, day=(8, 8), hides=True, icons=True)
    play(game, max_attacks=1)                               # it takes the boat home, and presses nothing else before that
    assert len(game.attacked) == 1 and not game.battles
    game.icons = False
    assert screen.which_base(game.grab()) is None


@pytest.mark.parametrize("wide", [962, 1920])
def test_the_button_looks_the_same_in_a_window_of_any_size(wide):
    game = BuilderGame([RICH], icons=True, starts_there=True)
    small = cv2.resize(game.grab(), (wide, wide * 9 // 16), interpolation=cv2.INTER_AREA)
    assert screen.which_base(small) == screen.which_base(small // 3) == "builder base"


def test_stops_there_when_the_player_wants_it_to():
    game = BuilderGame([RICH], day=(0, 99))
    _, reason = play(game, builder="only", builder_attacks=0, time_is_up=lambda: len(game.battles) == 2)
    assert "time to stop" in reason and len(game.battles) == 2


def test_the_window_goes_away_in_a_battle_there():
    game = BuilderGame([RICH], away=(lambda g: g.night and g.night["landed"] and g.night["half"] == 1, 40))
    play(game, builder="between", builder_attacks=1, max_attacks=1)
    assert len(game.battles) == 1 and len(game.attacked) == 1


def test_reads_the_counter_of_the_stars():
    words = [screen.Word("Attack!", 0.07, 0.88), screen.Word("3/8", 0.06, 0.81)]
    assert screen.stars_of_the_day(words) == (3, 8) and screen.classify(words).state == screen.BUILDER_BASE
    assert screen.stars_of_the_day([screen.Word("3/8", 0.5, 0.81)]) is None
    for said, means in (("O/8", (0, 8)), ("l/8", (1, 8)), ("9/8", None), ("3/0", None), ("7/250", None)):
        assert screen.stars_of_the_day([screen.Word(said, 0.06, 0.81)]) == means


def test_the_builder_hall_is_never_upgraded():
    from cocfarm.upgrades import is_town_hall
    assert all(map(is_town_hall, ("builder hall", "buiider hall", "bullder hail", "town hall")))
    assert not any(map(is_town_hall, ("builder's hut", "builder barracks", "star laboratory")))


def test_reads_all_its_pages_as_a_person_would(reader):
    """With the real reader, from the boat to the way back."""
    game = BuilderGame([RICH], strength=1.5)
    bot, _ = play(game, reader=reader, builder="between", builder_attacks=1, max_attacks=1)
    assert game.battles[0]["total"] == 200 and bot.builder.stars == 6 and bot.builder.gold == 180_000 and len(game.attacked) == 1


class SmallGame(BuilderGame):
    def grab(self):
        return cv2.resize(super().grab(), (859, 483), interpolation=cv2.INTER_AREA)


def test_a_whole_visit_in_a_small_window(reader):
    game = SmallGame([RICH], strength=1.5)
    bot, _ = play(game, reader=reader, builder="between", max_attacks=1)
    assert [fight["total"] for fight in game.battles] == [200, 200] and bot.builder.stars == 8 and len(game.attacked) == 1


def test_how_full_the_storages_are():
    """The bars fill from the right, and a full one is 0.159 of the picture long."""
    for kind, colour, y in ((0, (14, 190, 236), 0.0623), (1, (220, 40, 200), 0.1198)):
        for left, full in ((0.95, 0.176), (0.9, 0.491), (0.85, 0.805), (0.819, 1)):
            for wide, high in ((1239, 697), (1771, 996)):
                image = np.full((high, wide, 3), 40, np.uint8)
                cv2.rectangle(image, (round(left * wide), round(y * high) - 4), (round(0.967 * wide), round(y * high) + 4), colour, -1)
                bars = screen.night_bars(image)
                assert bars[kind] == pytest.approx(full, abs=0.01) and bars[1 - kind] is None


def test_the_numbers_for_the_dashboard(capsys):
    game = BuilderGame([RICH], strength=0.35)
    bot, _ = play(game, builder="only", builder_attacks=4)
    there, out = bot.builder, capsys.readouterr().out
    assert [f"attack {n} over, {fight["total"]}% destroyed, {fight["stars"]} star" in out for n, fight in enumerate(game.battles, 1)] == [True] * 4
    assert there.stored[0] == pytest.approx(game.night_gold, abs=game.most_gold / 30)
    assert there.filled[1] == pytest.approx(there.stored[1] / game.most, abs=0.03)


@pytest.mark.parametrize("middle", [(0.62, 0.45), (0.4, 0.47), (0.5, 0.54)])
def test_the_circle_goes_around_the_base_wherever_it_is(middle):
    game = BuilderGame([RICH], middle=middle)
    play(game, builder="only", builder_attacks=2)
    spots = [(x, y) for fight in game.battles for half, x, y in fight["spots"] if half == 1]
    assert len(spots) == 12
    for one in (spots[:6], spots[6:]):                      # some from each side
        assert {(x > middle[0], y > middle[1]) for x, y in one} == {(a, b) for a in (True, False) for b in (True, False)}


def test_finds_the_middle_of_the_base():
    ground = np.full((697, 1239, 3), (60, 110, 80), np.uint8)
    assert screen.night_base(ground) is None
    for x, y in ((0.5, 0.47), (0.62, 0.56), (0.4, 0.54)):
        image = ground.copy()
        for n in range(36):
            at = round((x + 0.04 * (n % 6 - 2.5)) * 1239), round((y + 0.05 * (n // 6 - 2.5)) * 697)
            cv2.circle(image, at, 5, (40, 170, 235), -1)
        cv2.circle(image, (round(0.2 * 1239), round(0.45 * 697)), 3, (40, 170, 235), -1)        # a lamp at the edge of the map
        assert screen.night_base(image) == pytest.approx((x, y), abs=0.02)
        assert screen.night_base(cv2.resize(image, (1771, 996))) == pytest.approx((x, y), abs=0.02)


@pytest.mark.parametrize("player", [(118, "Ember"), None])
def test_started_there_it_attacks_at_once_for_the_account_of_this_window(player, monkeypatch):
    """The way to the village and back would take minutes. The level and the name can be unreadable."""
    monkeypatch.setattr(screen, "player", lambda reader, image: player)
    accounts = Accounts()
    accounts.window = "Clash of Clans - Ember"
    known = accounts.meet((118, "Ember"))
    monkeypatch.setattr("cocfarm.accounts.simple", lambda cfg: cfg)     # with a limit that only tests have
    accounts.keep(known, Config(builder="only", builder_attacks=2, max_minutes=600))
    accounts.beside().meet((61, "Moon"))                    # in another window
    accounts.open = None                                    # the app was started again
    game = BuilderGame([RICH], starts_there=True, day=(8, 8), hides=True, icons=True)
    bot, reason = play(game, builder="only", builder_attacks=2, max_minutes=600, accounts=accounts)
    assert reason == "2 attacks in the Builder Base done." and len(game.battles) == 2
    assert not game.trips and game.state == "builder base" and bot.account is known is accounts.open


def test_lands_on_one_side_and_leaves_ability_and_speed_alone_if_the_player_wants_that():
    game = BuilderGame([RICH], strength=0.2)
    play(game, builder="only", builder_attacks=1, max_minutes=600, builder_deploy="one_side", builder_ability=False, builder_fast=False)
    fight = game.battles[0]
    assert fight["total"] == 200 and not fight["pressed"] and not fight["machine"] and fight["hero"] == "down"
    for half, many in (1, 6), (2, 5):
        spots = [(x, y) for h, x, y in fight["spots"] if h == half]
        assert len(spots) == many and all(x > 0.5 for x, _ in spots)


def test_waits_for_the_end_of_a_battle_if_the_player_wants_that():
    totals = []
    for idle in (20, 0):
        game = BuilderGame([RICH], strength=0)
        play(game, builder="only", builder_attacks=1, max_minutes=600, builder_idle=idle)
        totals.append(game.now)
    assert totals[1] > totals[0] + 100


@pytest.mark.parametrize("limit, says", [
    ({"builder_minutes": 8}, "The time for the Builder Base is over."),
    ({"builder_stop_gold": 700_000}, "The storages of the Builder Base have reached what you have set."),
    ({"builder_stop_gold": 700_000, "builder_stop_elixir": 1_000_000}, "The storages of the Builder Base have reached what you have set.")])
def test_ends_a_visit_by_its_own_limits(limit, says, capsys):
    game = BuilderGame([RICH], day=(0, 99))
    play(game, builder="between", builder_attacks=0, builder_bonus=False, max_attacks=1, **limit)
    assert f"{says} I go back to your village." in capsys.readouterr().out and len(game.attacked) == 1
    assert game.night_gold >= limit.get("builder_stop_gold", 0) and game.night_elixir >= limit.get("builder_stop_elixir", 0)
    game = BuilderGame([RICH], day=(0, 99))
    _, reason = play(game, builder="only", builder_attacks=0, max_minutes=600, **limit)
    assert reason == ("Reached the time limit." if "builder_minutes" in limit else says) and 1 < len(game.battles) < 8


def test_goes_there_only_at_its_time_of_day():
    now = time.localtime()
    this = now.tm_hour * 60 + now.tm_min
    for since, until, trips in ((this - 60, this + 60, 1), (this + 60, this + 120, 0)):
        game = BuilderGame([RICH])
        play(game, builder="between", builder_attacks=1, max_attacks=1, builder_daily=True, builder_from=since % 1440, builder_until=until % 1440)
        assert game.trips == len(game.battles) == trips and len(game.attacked) == 1


def test_goes_on_with_full_storages_if_the_player_wants_that():
    game = BuilderGame([RICH], day=(8, 8), hides=True)
    game.most, game.most_gold = 1_300_000, 300_000
    _, reason = play(game, builder="only", builder_attacks=6, max_minutes=600, builder_full=False)
    assert reason == "6 attacks in the Builder Base done."


@pytest.mark.parametrize("asks", ["question", "window", "at once"])
def test_turns_the_loot_there_into_walls(capsys, asks):
    game = BuilderGame([RICH], day=(8, 8), hides=True, icons=True, asks=asks, night_walls=([120_000, 9], [200_000, 30], [250_000, 2]))
    bot, reason = play(game, builder="only", builder_attacks=4, max_minutes=600, builder_walls=True)
    out = capsys.readouterr().out
    assert reason == "4 attacks in the Builder Base done." and len(game.battles) == 4 and not game.attacked
    bought = game.hall.upgraded
    assert bot.builder.walls.built == len(bought) > 9 and {kind for _, kind in bought} == {"gold", "elixir"}
    assert [price for price, _ in bought] == sorted(price for price, _ in bought)       # the cheapest ones first
    assert game.hall.rounds and max(game.hall.rounds) > 1 and "looks different" not in out and "did nothing" not in out
    assert "Builder Base: upgraded " in out and " builder elixir." in out and "Upgraded " not in out


def test_buys_the_cheapest_walls_there_although_the_dear_ones_come_first(capsys):
    game = BuilderGame([RICH], day=(8, 8), hides=True, icons=True, night_walls=([120_000, 27], [192_000, 50], [640_000, 2], [800_000, 2]))
    game.night_gold = 945_000
    play(game, builder="only", builder_attacks=3, max_minutes=600, builder_walls=True, builder_walls_with="gold")
    assert len(game.hall.upgraded) > 6 and {price for price, _ in game.hall.upgraded} == {120_000}
    assert "went wrong" not in capsys.readouterr().out


def test_buys_walls_there_for_elixir_that_take_it(capsys):
    """The lower levels cost gold only."""
    game = BuilderGame([RICH], day=(8, 8), hides=True, icons=True, night_walls=([120_000, 27], [192_000, 50], [400_000, 9]), gold_only=(120_000, 192_000))
    game.night_gold, game.night_elixir = 20_000, 1_300_000
    play(game, builder="only", builder_attacks=4, max_minutes=600, builder_walls=True)
    assert {(400_000, "elixir"), (120_000, "gold")} == set(game.hall.upgraded)
    assert "Left the walls alone" not in capsys.readouterr().out


@pytest.mark.parametrize("gold_only", [(50_000,), (50_000, 150_000)])
def test_spends_the_elixir_there_although_gold_buys_walls_all_the_time(capsys, gold_only):
    """There is never room for the elixir of four walls above what is kept."""
    game = BuilderGame([RICH], day=(8, 8), hides=True, icons=True, night_walls=([50_000, 60], [150_000, 20]), gold_only=gold_only)
    game.most = game.most_gold = 1_250_000
    game.night_gold, game.night_elixir = 1_000_000, 250_000
    _, reason = play(game, builder="only", builder_attacks=7, max_minutes=600, builder_walls=True, builder_walls_keep=900_000)
    bought, out = game.hall.upgraded, capsys.readouterr().out
    assert reason == "7 attacks in the Builder Base done." and (50_000, "gold") in bought and "Left the walls alone" not in out
    assert (bought.count((150_000, "elixir")) > 2) == (150_000 not in gold_only)       # and not only at the first look
    assert game.night_gold >= 900_000 and game.night_elixir >= 900_000


@pytest.mark.parametrize("days, finds_out", [(0, 0), (3, 1)])
def test_remembers_for_the_next_visit_which_walls_there_take_no_elixir(monkeypatch, capsys, days, finds_out):
    """Seen: each visit of auto play tried that again, for two minutes."""
    accounts, now = of_ember(), time.time()
    walls = dict(night_walls=([50_000, 60], [400_000, 9]), gold_only=(50_000,))
    for later, times in ((0, 1), (days * 86400, finds_out)):
        monkeypatch.setattr(time, "time", lambda: now + later)
        game = BuilderGame([RICH], starts_there=True, day=(8, 8), hides=True, icons=True, **walls)
        game.night_gold, game.night_elixir = 20_000, 200_000
        bot, _ = play(game, builder="only", builder_attacks=2, max_minutes=600, builder_walls=True, accounts=accounts)
        assert capsys.readouterr().out.count("those for 50,000 take no elixir") == times
        assert [wall[:2] for wall in accounts.all[0].refused] == [[50_000, "elixir"]]
        accounts.open = None


@pytest.mark.parametrize("gold, elixir", [("BOD 000", "300000"), ("B0D 000", "800000"), ("800 000", "BOO 000"), ("800,000", "600 000")])
def test_knows_a_button_whose_price_was_misread(gold, elixir):
    """On Dec 31, "BOD 000" and "300000" were read on buttons for 800 000, and no wall was bought with elixir."""
    hall = FakeGame([RICH], walls=[[800_000, 60]], night="question", storages=(5_000_000, 5_000_000))
    hall.chosen = 800_000
    image, places = hall.grab(), {name: x for name, x in hall.bar()}
    words = [Word(text, places[kind], y, 0.05) for kind, price in (("gold", gold), ("elixir", elixir))
             for text, y in ((price, 0.76), ("Upgrade", 0.83))]
    found = screen.pay_buttons(image, words, 800_000)
    assert {kind: round(x, 2) for kind, (x, _) in found.items()} == {kind: round(places[kind], 2) for kind in ("gold", "elixir")}


@pytest.mark.parametrize("read, price, same", [
    (300_000, 800_000, True), (600_000, 800_000, True), (800_000, 800_000, True), (80_000, 800_000, False), (3_000_000, 800_000, False),
    (500_000, 800_000, False), (640_000, 800_000, False), (None, 800_000, False), (2_400_000, 1_600_000, False), (333_888, 888_333, False)])
def test_what_can_be_a_bad_look_at_a_price(read, price, same):
    assert screen.like_price(read, price) == same


@pytest.mark.parametrize("lost", ["800,000", "upgrade"])
def test_reads_a_button_again_from_close_up(reader, lost):
    """One word of the button for elixir was missed on the whole bar."""
    hall = FakeGame([RICH], walls=[[800_000, 60]], night="question", storages=(5_000_000, 5_000_000))
    hall.chosen = 800_000
    image = hall.grab()
    words = screen.read_part(reader, image, BAR)
    whole = screen.pay_buttons(image, words, 800_000)
    assert set(whole) == {"gold", "elixir"}
    x = whole["elixir"][0]
    few = [w for w in words if abs(w.x - x) > 0.03 or screen.plain(lost) not in w.key]
    assert set(screen.pay_buttons(image, few, 800_000)) == {"gold"}
    bot = SimpleNamespace(frame=image, list=SimpleNamespace(read=lambda box: screen.read_part(reader, image, box)))
    found = NightWalls._buttons(SimpleNamespace(bot=bot, list=bot.list, price=800_000), few)
    assert set(found) == {"gold", "elixir"} and all(abs(found["elixir"][n] - whole["elixir"][n]) < 0.01 for n in (0, 1))


@pytest.mark.parametrize("bad_looks", [1, 2, 99])
def test_one_bad_look_does_not_end_the_walls_for_elixir(capsys, bad_looks):
    """The button was not seen once, and after that no wall was bought with elixir for the rest of the night."""
    game = BuilderGame([RICH], day=(8, 8), hides=True, icons=True, night_walls=([150_000, 60],))
    game.most = game.most_gold = 1_250_000
    game.night_gold, game.night_elixir = 900_000, 1_100_000
    game.hall.hides_drop = 1 + bad_looks
    play(game, builder="only", builder_attacks=4, max_minutes=600, builder_walls=True, builder_walls_keep=900_000)
    out = capsys.readouterr().out
    assert ((150_000, "elixir") in game.hall.upgraded) == (bad_looks < 9) == ("take no elixir" not in out)
    assert "Left the walls alone" not in out


def test_goes_on_with_elixir_where_it_has_paid_before(capsys):
    game = BuilderGame([RICH], day=(8, 8), hides=True, icons=True, night_walls=([150_000, 60],))
    game.most = game.most_gold = 1_250_000
    game.night_gold, game.night_elixir = 900_000, 1_060_000
    bought = game.hall.upgraded
    old = type(game.hall).bar
    game.hall.bar = lambda: [b for b in old(game.hall) if not (b[0] == "elixir" and len(bought) == 1 and game.hall.hides_drop > -6)]
    play(game, builder="only", builder_attacks=8, max_minutes=600, builder_walls=True, builder_walls_keep=900_000)
    assert bought.count((150_000, "elixir")) > 1 and "take no elixir" not in capsys.readouterr().out


@pytest.mark.parametrize("filters", [{"Defense"}, {"gold", "Army", "Resource"}])
def test_switches_off_a_filter_that_hides_the_walls_there(capsys, reader, filters):
    """The player has set it on another device, and the game keeps it. With the real reader."""
    game = BuilderGame([RICH], strength=1.5, night_walls=([120_000, 27], [192_000, 50]))
    game.night_gold, game.hall.filters = 900_000, set(filters)
    play(game, reader, builder="between", builder_attacks=1, max_attacks=1, builder_walls=True, builder_walls_with="gold")
    out = capsys.readouterr().out
    assert game.hall.upgraded and not game.hall.filters and not game.hall.filtering and out.count("I switched the filter off.") == 1


def test_says_that_a_filter_hides_the_walls_when_it_cannot_switch_it_off(monkeypatch, capsys):
    game, calls = BuilderGame([RICH], day=(8, 8), hides=True, icons=True, night_walls=([120_000, 27],)), []
    game.night_gold, game.hall.filters = 900_000, {"Defense"}
    monkeypatch.setattr(screen, "filters_on", lambda image, words: None)
    game.hall.__class__ = type("Odd", (type(game.hall),), {"filtering": property(lambda self: False, lambda self, value: None)})
    play(game, builder="only", builder_attacks=2, max_minutes=600, builder_walls=True, call=calls.append)
    assert not game.hall.upgraded and [call for call in calls if "Please switch the filter off" in call] == calls and len(calls) == 1


def test_stops_when_no_wall_is_left_there(capsys):
    game = BuilderGame([RICH], day=(8, 8), hides=True, icons=True, night_walls=([120_000, 3],))
    game.night_gold = 1_400_000
    _, reason = play(game, builder="only", builder_attacks=20, max_minutes=600, builder_walls=True, builder_stop_walls=True)
    assert reason == "No wall of the Builder Base is left to upgrade." and len(game.hall.upgraded) == 3 and len(game.battles) < 6


def test_waits_there_until_the_game_allows_the_next_attack():
    """After a battle that was cut off. A press beside that page closes it."""
    game = BuilderGame([RICH], starts_there=True, day=(8, 8), hides=True, icons=True, blocks=110)
    _, reason = play(game, builder="only", builder_attacks=2, max_minutes=600, accounts=of_ember())
    assert reason == "2 attacks in the Builder Base done." and game.menus == 2 and game.now > 110


def test_searches_again_when_the_game_finds_nobody(capsys):
    game = BuilderGame([RICH], starts_there=True, day=(8, 8), hides=True, icons=True, hangs_there=7)
    bot, reason = play(game, builder="only", builder_attacks=2, max_minutes=600, accounts=of_ember())
    assert reason == "2 attacks in the Builder Base done." and game.gave_up == 7 and not bot.troubles
    assert capsys.readouterr().out.count("I cancel that and search again") == 7


def test_a_hero_whose_card_turns_grey_has_landed(monkeypatch, capsys):
    """Seen: it was dropped again from all sides, for 13 seconds in each battle."""
    times = []
    for fades in (False, True):
        monkeypatch.setattr(BuilderGame, "fades", fades)
        game = BuilderGame([RICH], starts_there=True, day=(8, 8))
        play(game, builder="only", builder_attacks=1, max_minutes=600, accounts=of_ember())
        assert game.battles[0]["order"].count("hero") == 1 + (game.battles[0]["half"] == 2)
        times.append(game.now)
    assert times[1] < times[0] + 8


@pytest.mark.parametrize("faint", [True, "cancel"])
def test_cancels_a_hanging_search_that_is_hard_to_read(monkeypatch, capsys, faint):
    """Seen: it began to count again with each look that missed the words, and stood there for more than four minutes."""
    monkeypatch.setattr(BuilderGame, "faint", faint)
    game = BuilderGame([RICH], starts_there=True, day=(8, 8), hides=True, icons=True, hangs_there=1)
    bot, reason = play(game, builder="only", builder_attacks=2, max_minutes=600, accounts=of_ember())
    assert reason == "2 attacks in the Builder Base done." and game.gave_up == 1 and not bot.troubles
    assert "do not recognise" not in capsys.readouterr().out


def test_closes_the_window_of_a_wall_there_that_does_nothing(capsys):
    game = BuilderGame([RICH], day=(8, 8), hides=True, icons=True, stuck_walls=True, night_walls=([120_000, 1],))
    _, reason = play(game, builder="only", builder_attacks=2, max_minutes=600, builder_walls=True)
    assert reason == "2 attacks in the Builder Base done." and not game.hall.upgraded and not game.hall.window
    assert "Confirm did nothing." in capsys.readouterr().out


def test_leaves_the_walls_there_alone_unless_the_player_wants_them():
    game = BuilderGame([RICH], day=(8, 8), hides=True, icons=True, night_walls=([120_000, 9],))
    play(game, builder="only", builder_attacks=2, max_minutes=600)
    assert not game.hall.opened
    game = BuilderGame([RICH], day=(8, 8), hides=True, icons=True, night_walls=([120_000, 40],))
    play(game, builder="only", builder_attacks=3, max_minutes=600, builder_walls=True, builder_walls_with="gold", builder_walls_keep=300_000)
    assert game.hall.upgraded and {kind for _, kind in game.hall.upgraded} == {"gold"} and game.night_gold >= 300_000


def of_ember():
    """The account of this window is known, but the pretend Builder Base does not say whose it is."""
    accounts = Accounts()
    accounts.window = "Ember"
    accounts.meet((118, "Ember"))
    accounts.open = None
    return accounts


def test_finds_the_cart_by_its_bubble_and_never_presses_the_ship(capsys):
    """The map shows its second part at first. A blind press beside the cart once hit the ship."""
    game = BuilderGame([RICH], starts_there=True, far=True, day=(8, 8), hides=True, icons=True)
    bot, reason = play(game, builder="only", builder_attacks=4, max_minutes=600, accounts=of_ember())
    assert reason == "4 attacks in the Builder Base done." and not game.trips and not any(game.cart_tries) and game.cart_tries
    assert bot.builder.elixir > 900_000 and "the ship" not in capsys.readouterr().out
    game = BuilderGame([RICH], starts_there=True, far=True, day=(8, 8), hides=True, icons=True)
    play(game, max_attacks=1)                               # and that is the way home, too
    assert len(game.attacked) == 1 and not any(game.cart_tries)


def test_a_new_bot_finds_the_ship_beside_an_empty_cart(tmp_path):
    """An empty cart has no bubble. What the last bot has seen there is kept on the disk."""
    game = BuilderGame([RICH], starts_there=True, day=(8, 8), hides=True, icons=True)
    play(game, builder="only", builder_attacks=2, max_minutes=600, accounts=of_ember(), marks=Marks(tmp_path))
    assert [file.name for file in tmp_path.iterdir()] == ["cart.png"]
    for marks, found in (Marks(), False), (Marks(tmp_path), True):
        game = BuilderGame([RICH], starts_there=True, day=(8, 8), hides=True, icons=True)
        game.cart = 0
        bot, _ = play(game, max_attacks=1, max_minutes=30, keep_trying=False, marks=marks)
        assert len(game.attacked) == found and bool(bot.problem) != found and not any(game.cart_tries)


def test_a_piece_of_the_map_fits_another_size_of_the_window(tmp_path):
    image = np.random.default_rng(1).integers(0, 255, (14, 20, 3), np.uint8)
    image = cv2.resize(image, (1280, 720), interpolation=cv2.INTER_CUBIC)
    Marks(tmp_path).keep("cart", image[100:200, 300:450], 720)
    assert Marks(tmp_path).find("cart").shape == (150, 225, 3) and Marks(tmp_path).find("boat") is None and Marks().find("cart") is None
    (tmp_path / "cart.png").write_bytes(b"")
    assert Marks(tmp_path).find("cart") is None


def test_comes_back_at_once_when_the_ship_was_pressed(monkeypatch, capsys):
    game = BuilderGame([RICH], starts_there=True, day=(8, 8), hides=True, icons=True)
    monkeypatch.setattr(screen, "night_cart", lambda image: game.boat if game.moved else None)
    _, reason = play(game, builder="only", builder_attacks=2, max_minutes=600, accounts=of_ember())
    assert reason == "2 attacks in the Builder Base done." and game.trips == 1 and not game.attacked
    assert "I pressed the ship and not the elixir cart." in capsys.readouterr().out and not game.upgraded


# --- upgrades there ---------------------------------------------------------------------------------------------------
def night_menu():
    """What the Build menu there can show, with what the bot must never press."""
    return {VILLAGE: [Item("Archer Tower", busy=True), Item("Builder Hall", {"gold": 300_000}), Item("Battle Machine", {"elixir": 100_000}),
                      Item("Battle Copter", {"elixir": 110_000}), Item("Giant Cannon", {"gold": 450_000}), Item("Wall x 9", {"gold": 400_000}),
                      Item("Double Cannon", {"gold": 260_000}), Item("Firecrackers", {"gold": 250_000})],
            ARMY: [Item("Raged Barbarian", {"elixir": 420_000}), Item("Sneaky Archer", {"elixir": 200_000})]}


def upgrading(reader=None, builders=3, lab=1, menu=None, walls=(), battles=12, stuck=False, picks=False, **settings):
    game = BuilderGame([RICH], day=(8, 8), hides=True, icons=True, night_menu=menu or night_menu(), night_builders=builders, night_lab=lab,
                       picks=picks, stuck_walls=stuck, night_walls=walls)
    bot, _ = play(game, reader, builder="only", builder_attacks=battles, max_minutes=600,
                  **{"builder_lab": True, "builder_buildings": True, **settings})
    assert not game.attacked and not game.hall.offers
    return game, bot, [name for name, _ in game.hall.started]


@pytest.mark.parametrize("picks", [False, True])
def test_starts_upgrades_there(picks, capsys):
    game, bot, started = upgrading(picks=picks, battles=20)
    out = capsys.readouterr().out
    assert started.count("Raged Barbarian") + started.count("Sneaky Archer") == 1       # its laboratory does one at a time
    those = [name for name in started if name not in ("Raged Barbarian", "Sneaky Archer")]
    assert len(those) == 2 and set(those) <= {"Giant Cannon", "Double Cannon", "Firecrackers"}
    assert game.hall.builders == 1 and bot.builder.upgrades.started == 3                # one stays free, and so do both heroes
    assert all(f"Builder Base: started the upgrade of {name} for " in out for name in started) and " builder gold." in out
    assert "Builders in the Builder Base: none is free for upgrades now. Your settings always keep 1 free." in out
    assert "looks different" not in out and "did nothing" not in out and bot.upgrades_started == 0


@pytest.mark.parametrize("builders", [0, 1])
def test_the_last_builder_there_stays_free(builders):
    game, _, started = upgrading(builders=builders)
    assert len(started) == 1 and started[0] in ("Raged Barbarian", "Sneaky Archer") and game.hall.builders == builders


def test_only_what_is_switched_on_there():
    assert upgrading(builder_lab=False)[2] and not {"Raged Barbarian", "Sneaky Archer"} & set(upgrading(builder_lab=False)[2])
    assert upgrading(builder_buildings=False)[2] in (["Raged Barbarian"], ["Sneaky Archer"])
    assert not upgrading(builder_buildings=False, builder_lab=False)[2]


def test_walls_there_wait_for_what_comes_first(capsys):
    menu = {VILLAGE: [Item("Giant Cannon", {"gold": 700_000}), Item("Wall x 9", {"gold": 400_000})]}
    game, bot, started = upgrading(menu=menu, builders=2, lab=0, walls=([400_000, 9],), battles=16, builder_walls=True)
    out = capsys.readouterr().out
    assert started == ["Giant Cannon"] and bot.builder.walls.built
    before = out[:out.index("started the upgrade of Giant Cannon")]
    assert "gold." not in "".join(line for line in before.splitlines() if "upgraded a wall" in line)        # those took elixir


@pytest.mark.parametrize("picks", [False, True])
def test_an_upgrade_there_that_does_not_begin_does_no_harm(picks, capsys):
    game, bot, started = upgrading(stuck=True, picks=picks, lab=0)
    out = capsys.readouterr().out
    assert not started and len(game.battles) == 12 and out.count("Confirm did nothing for ") <= 3
    assert not game.in_hall                             # all is closed again, and nothing selected


def test_a_window_about_something_else_there(capsys):
    menu = {VILLAGE: [Item("Giant Cannon", {"gold": 300_000}, asks="Builder Hall"), Item("Crusher", {"gold": 310_000}, new=True)]}
    for picks in (False, True):
        menu[VILLAGE][1].new = picks is False
        game, _, started = upgrading(menu=menu, lab=0, picks=picks)
        assert "Giant Cannon" not in started and len(game.battles) == 12
        assert "the window is about something else" in capsys.readouterr().out


@pytest.mark.parametrize("stays, stuck", [(True, False), (False, False), (True, True)])
def test_the_window_of_the_star_laboratory(monkeypatch, capsys, stays, stuck):
    """It does not name the troop, and its button is at another place. After the start, a button there could take gems."""
    monkeypatch.setattr(FakeGame, "stays", stays)
    game, bot, started = upgrading(picks=True, stuck=stuck, builder_buildings=False)
    assert started == [] if stuck else started == ["Raged Barbarian"]
    out = capsys.readouterr().out
    assert ("Star Laboratory: I stopped here, because Confirm did nothing for Raged Barbarian." in out) == stuck
    assert ("Builder Base: started the upgrade of Raged Barbarian for 420,000 builder elixir." in out) != stuck
    assert not game.in_hall and len(game.battles) == 12


@pytest.mark.parametrize("free", [1, None])
def test_the_star_laboratory_gets_one_upgrade_at_a_time(monkeypatch, free):
    """Seen: it went on to a second one, for which the game wanted gems. The counter can be misread."""
    menu = {ARMY: [Item("Bomber", {"elixir": 100_000}), Item("Boxer Giant", {"elixir": 110_000})]}
    seen = NightUpgrades._free
    monkeypatch.setattr(NightUpgrades, "_free", lambda self, step: free if self.started and step == "lab" else seen(self, step))
    monkeypatch.setattr(FakeGame, "stays", True)
    game, bot, started = upgrading(menu=menu, picks=True, builder_buildings=False, battles=4)
    assert started[:1] == ["Bomber"] and bot.builder.upgrades.started == 1 and not game.in_hall


def test_knows_the_window_that_wants_gems_for_a_busy_laboratory():
    """As it was read, with the menu beside it on the same lines."""
    says = [Word(*w) for w in (("Your LaboratoRy is", 0.498, 0.320), ("x", 0.670, 0.335), ("busy!", 0.498, 0.361),
                               ("Complete the previous upgrade and start this", 0.499, 0.457), ("one now?", 0.499, 0.489), ("134", 0.483, 0.610))]
    menu = [Word(*w) for w in (("Beta Minion", 0.817, 0.293), ("SH", 0.977, 0.292), ("220 000", 0.958, 0.317), ("CANNDN CaRt", 0.819, 0.374),
                               ("12H", 0.971, 0.371), ("1000 000", 0.946, 0.399), ("Baby DragoN", 0.820, 0.452), ("18H", 0.975, 0.450))]
    for some in says, says[:3], says[3:5]:
        words = sorted(some + menu, key=lambda w: w.y)
        assert screen.offers_gems(words) and screen.wants_gems_for_work(words)
    assert not screen.offers_gems(menu)


@pytest.mark.parametrize("says, count", [("0/1", [0, 1]), ("1/1", [1, 1]), ("01\u00ed", [0, 1]), ("or\u00ed", [0, 1]), ("ol\u00ed", [0, 1]), ("\u00ed\u00ed", None)])
def test_reads_the_counter_of_the_laboratory_there_enlarged(says, count):
    """As it is, nothing could be read there: seen in 34 of 35 pictures."""
    box = 0.9125, 0.945, 0.9555, 0.973
    reader = SimpleNamespace(line=lambda picture, sure: says if picture.shape[0] > 30 else "\u00ed\u00ed")
    assert buildlist._counter(reader, np.zeros((483, 859, 3), np.uint8), box) == count


@pytest.mark.parametrize("builders", [2, 3])
def test_counts_along_when_the_counters_in_the_menu_cannot_be_read(monkeypatch, builders):
    crew = buildlist.crew
    monkeypatch.setattr(buildlist, "crew", lambda reader, image, night=False, goblin=0: dict.fromkeys(("builders", "laboratory"))
                        if screen.list_open(image) else crew(reader, image, night, goblin))
    game, bot, started = upgrading(builders=builders, picks=True)
    assert game.hall.builders == 1 and game.hall.lab == 0 and len(started) == builders


def test_reads_the_window_of_the_star_laboratory(reader):
    hall = FakeGame([RICH], menu=night_menu(), night="question", picks=True, builders=3, lab=1)
    hall.listed, hall.page, hall.asking = True, ARMY, night_menu()[ARMY][1]
    image = hall.grab()
    words = reader.words(image)
    price, kind, at, level = screen.lab_payment(image, words)
    assert (price, kind, level) == (200_000, "elixir", 6) and abs(at[0] - 0.745) < 0.02 and abs(at[1] - 0.866) < 0.01
    x, y = screen.close_button(image, words)
    assert abs(x - 0.824) < 0.01 and abs(y - 0.068) < 0.01
    hall.under_way = hall.asking                        # and now the button takes gems
    image = hall.grab()
    words = reader.words(image)
    assert screen.lab_payment(image, words) is None and screen.lab_begun(image, words) in (("sneaky archer", 6), ("sneakyarcher", 6))
    assert screen.close_button(image, words) == (x, y)


def test_reads_the_menu_there(reader):
    """With real character recognition."""
    hall = FakeGame([RICH], menu=night_menu(), night="question", picks=True, builders=3, lab=1)
    hall.listed = True
    image = hall.grab()
    cards = buildlist.cards(reader, image, screen.read_part(reader, image, buildlist.SIDE), night=True)
    assert [(card.name, card.costs) for card in cards] == [
        (item.name.lower(), item.costs) for item in night_menu()[VILLAGE] if item.costs and not item.name.startswith("Wall")]
    hall.listed, hall.raised, hall.asks_there = False, Item("Giant Cannon", {"gold": 450_000}), False
    image = hall.grab()
    assert set(screen.pay_buttons(image, screen.read_part(reader, image, BAR), 450_000)) == {"gold"}
    hall.asks_there = True
    image = hall.grab()
    words = reader.words(image)
    assert screen.night_payment(image, words)[:2] == (450_000, "gold") and screen.night_subject(words) == ("giant cannon", 6)
