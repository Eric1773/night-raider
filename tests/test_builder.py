"""The Builder Base, against the pretend game."""
import cv2
import pytest

from cocfarm import screen
from tests.fake_builder import BuilderGame
from tests.playing import RICH, play


def test_goes_there_between_two_battles_until_the_bonus_is_reached(capsys):
    game = BuilderGame([RICH])
    bot, reason = play(game, builder="between", max_attacks=2)
    out = capsys.readouterr().out
    assert reason == "Reached the attack limit." and len(game.attacked) == 2
    assert game.trips == 1 and [fight["total"] for fight in game.battles] == [200, 200]
    assert bot.builder.attacks == 2 and bot.builder.stars == 8 and bot.builder.gold == 360_000
    assert "The star bonus of the Builder Base is reached. I go back to your village." in out
    assert "Builder Base: attack 1 over, 200% destroyed, both halves." in out
    assert "Attacks in the Builder Base: 2." in out


def test_stays_in_the_village_as_long_as_the_player_has_not_asked_for_it():
    game = BuilderGame([RICH])
    play(game, max_attacks=2)
    assert not game.trips and not game.battles


def test_all_super_pekkas_land_together_with_the_hero_and_use_their_abilities():
    for machine in ("left", "right"):
        game = BuilderGame([RICH], machine=machine, strength=0.3)
        play(game, builder="between", builder_attacks=1, max_attacks=1)
        fight = game.battles[0]
        first = [(x, y) for half, x, y in fight["spots"] if half == 1]
        assert len(first) == 6 and max(x for x, _ in first) - min(x for x, _ in first) < 0.2
        assert sum(half == 2 for half, *_ in fight["spots"]) == 5       # three are left, and two come
        assert fight["hero"] == "down" and fight["machine"] >= 1 and fight["overcharged"] >= 6


@pytest.mark.parametrize("army", [{"mixed": True}, {"army": (1, 1, 5, 1)}])
def test_with_another_army_it_does_not_start_a_second_battle(army, capsys):
    game = BuilderGame([RICH], **army)
    called = []
    play(game, builder="between", max_attacks=2, call=called.append)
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


def test_closes_a_message_on_arrival():
    game = BuilderGame([RICH], greets="Your base was attacked!")
    play(game, builder="between", builder_attacks=1, max_attacks=1)
    assert len(game.battles) == 1 and len(game.attacked) == 1


def test_only_there_until_its_time_is_over():
    game = BuilderGame([RICH], day=(0, 8), hides=True)
    _, reason = play(game, builder="only", builder_attacks=0, max_minutes=8)
    assert reason == "Reached the time limit." and len(game.battles) > 3 and not game.attacked


def test_only_there_with_a_limit_and_another_army():
    game = BuilderGame([RICH])
    _, reason = play(game, builder="only", builder_attacks=3, max_minutes=600)
    assert reason == "3 attacks in the Builder Base done." and len(game.battles) == 3
    game = BuilderGame([RICH], mixed=True)
    bot, reason = play(game, builder="only", max_minutes=600)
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


def test_drops_the_troops_also_when_their_counters_cannot_be_read():
    game = BuilderGame([RICH], counters=False)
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
    play(game, builder="between", max_attacks=1, keep_picture=lambda name, image: pictures.append(name))
    assert not game.battles and game.menus == 4 and len(game.attacked) == 1 and "builder_unknown.png" in pictures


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
