import time
from types import SimpleNamespace

import numpy as np
import pytest

from cocfarm import buildlist, comeback, screen
from cocfarm.accounts import Accounts
from cocfarm.buildlist import BuildList, Card
from cocfarm.schedule import HOME
from cocfarm.screen import Word
from tests.fake_game import FakeGame
from tests.fake_menu import ARMY, EQUIPMENT, PETS, VILLAGE, Item
from tests.playing import RICH, play

GOLD, ELIXIR, DARK, SHINY, GLOWY, STARRY = "gold", "elixir", "dark elixir", "shiny ore", "glowy ore", "starry ore"
ALL = dict(heroes=True, lab=True, buildings=True, pets=True, equipment=True, walls=False)


def menu():
    return {
        VILLAGE: [Item("Monolith", busy=True), Item("Spell Factory", {ELIXIR: 12_800_000}), Item("Town Hall", {GOLD: 9_000_000}),
                  Item("Hero Hall", {ELIXIR: 10_400_000}), Item("Grand Warden", {ELIXIR: 7_600_000}),
                  Item("Inferno Tower x 2", {GOLD: 5_800_000}), Item("X-Bow x 2", {GOLD: 5_600_000}),
                  Item("Wall x 323", {ELIXIR: 4_000_000}), Item("Archer Tower", {GOLD: 3_200_000}), Item("Mortar x 4", {GOLD: 2_720_000}),
                  Item("Cannon", {GOLD: 1_600_000}), Item("Spring Trap x 8", {GOLD: 800_000}), Item("Bomb x 6", {GOLD: 600_000}),
                  Item("Minion Prince", {DARK: 116_000}), Item("Archer Queen", {DARK: 112_000}), Item("Barbarian King", {DARK: 92_000}),
                  Item("Royal Champion", {DARK: 80_000}), Item("Multi-Archer Tower", locked=True)],
        ARMY: [Item("Bat Spell", {DARK: 112_000}), Item("Siege Barracks", {ELIXIR: 4_000_000}), Item("Bowler", {DARK: 80_000}),
               Item("Giant", {ELIXIR: 3_680_000}), Item("Yeti", {ELIXIR: 14_800_000}), Item("Druid", locked=True)],
        EQUIPMENT: [Item("Blizzard Axe", {SHINY: 2_500}, worn=True), Item("Fireball", {SHINY: 3_000, GLOWY: 600, STARRY: 100}, worn=True),
                    Item("Fire Heart", {SHINY: 840, GLOWY: 100}, worn=True), Item("Flame Blower", {SHINY: 400}, worn=True),
                    Item("Metal Pants", {SHINY: 120})],
        PETS: [Item("Unicorn", {DARK: 72_000}), Item("L.A.S.S.I", {DARK: 48_000}), Item("Phoenix", locked=True)]}


def names(game):
    return [name for name, _ in game.started]


def test_starts_upgrades_in_the_players_order(reader, capsys):
    game = FakeGame([RICH], menu=menu(), builders=4, lab=1, pets=1, storages=(6_000_000, 9_000_000), dark_elixir=370_000,
                    ores=(1_300, 150, 0))
    bot, _ = play(game, reader, max_attacks=1, **ALL)
    # Two heroes at once, as set. The laboratory takes what the heroes have left, and one builder stays free.
    assert names(game) == ["Grand Warden", "Minion Prince", "Bat Spell", "Inferno Tower x 2", "Unicorn", "Fire Heart", "Flame Blower"]
    assert game.builders == 1 and game.lab == game.pets == 0 and bot.upgrades.started == 7
    said = capsys.readouterr().out
    assert "Started the upgrade of Minion Prince for 116,000 dark elixir." in said
    assert "Upgraded the equipment Fire Heart for 840 shiny ore and 100 glowy ore." in said
    assert "Builders: none is free for upgrades now. Your settings always keep 1 free." in said


def test_looks_again_only_when_something_has_changed():
    page = [Item("Cannon", {GOLD: 1_600_000}), Item("Bomb", {ELIXIR: 9_000_000})]
    game = FakeGame([RICH], menu={VILLAGE: page}, builders=3, storages=(100_000, 100_000))
    play(game, max_attacks=4, **ALL)
    # 100,000 gold and 960,000 more with every battle: enough for the cannon after two of them. It opens the menu twice more
    # to be sure that there is no page for pets and none for equipment.
    assert names(game) == ["Cannon"] and game.opened.count(VILLAGE) == 5 and len(game.attacked) == 4


def test_takes_a_break_while_nothing_can_be_bought(capsys):
    """Until the next builder is done, or for an hour. Then it buys, and farms until the storages are full again."""
    page = [Item("Cannon", {GOLD: 9_000_000}, busy=True, takes=2_000), Item("Archer Tower", {GOLD: 1_600_000})]
    game = FakeGame([RICH], menu={VILLAGE: page}, builders=0, storages=(3_500_000, 3_500_000), most=4_000_000, bored=300)
    bot, reason = play(game, max_minutes=330, max_attacks=0, builders_free=0, rest_full=True, **ALL)
    said = capsys.readouterr().out
    assert reason == "Reached the time limit." and names(game) == ["Archer Tower"] and bot.attacks == 6
    assert said.count("I take a break until Cannon is done, at ") == 1 and not bot.resting
    assert 4 * 3600 < bot.idle < 330 * 60 - 6 * 60, "the time of its breaks"
    assert said.count("I take a break and look at your village again at ") == said.count("The game lost its connection.") == 5


def test_says_what_the_next_one_costs(capsys):
    game = FakeGame([RICH], menu=menu(), builders=2, lab=1, storages=(50_000, 60_000), dark_elixir=70_000)
    play(game, max_attacks=1, **{**ALL, "buildings": False, "pets": False, "equipment": False})
    said = capsys.readouterr().out
    assert "Heroes: the next one costs 80,000 dark elixir. There is not enough yet." in said and not game.started


def test_what_comes_first_keeps_its_loot():
    """Heroes come first: the laboratory leaves the dark elixir for the next one, and walls leave the elixir."""
    warden, champion = Item("Grand Warden", {ELIXIR: 7_600_000}), Item("Royal Champion", {DARK: 80_000})
    golem, walls = Item("Golem", {DARK: 40_000}), dict(walls=[(1_000_000, 9)], builders=2, storages=(0, 5_000_000))

    def farm(heroes, order="heroes lab buildings walls pets", dark_elixir=70_000, **more):
        game = FakeGame([RICH], menu={VILLAGE: [*heroes, Item("Wall x 9", {ELIXIR: 1_000_000})], ARMY: [golem]}, lab=1,
                        dark_elixir=dark_elixir, **{**walls, **more})
        play(game, max_attacks=1, order=order, **{**ALL, "walls": True, "walls_keep": 0})
        return game

    game = farm([warden, champion])                 # 70,000 of 80,000 is closer than 5,000,000 of 7,600,000
    assert not game.started and len(game.upgraded) == 5
    game = farm([warden], dark_elixir=0)
    assert not game.started and not game.upgraded and game.have[ELIXIR] > 5_000_000
    game = farm([warden, champion], order="lab heroes buildings walls pets")
    assert names(game) == ["Golem"]


@pytest.mark.parametrize("settings, started, builders", [
    ({"builders_free": 0}, 4, 0), ({"builders_free": 3}, 1, 3), ({"builders_free": 4}, 0, 4),
    ({"heroes_at_once": 0, "buildings": False}, 3, 1), ({"heroes_at_once": 1, "buildings": False}, 1, 3), ({"heroes": False, "buildings": False}, 0, 4)])
def test_keeps_builders_free_and_heroes_in_battle(settings, started, builders):
    game = FakeGame([RICH], menu=menu(), builders=4, dark_elixir=370_000, storages=(20_000_000, 1_000_000))
    play(game, max_attacks=1, **{**ALL, "lab": False, "pets": False, "equipment": False, **settings})
    assert len(game.started) == started and game.builders == builders


@pytest.mark.parametrize("settings, started", [
    ({}, ["Archer Tower"]), ({"last_builder": False}, []), ({"last_builder": True, "walls": False}, []),
    ({"last_builder": True, "builders_free": 2}, ["Archer Tower", "Cannon"])])
def test_the_last_builder_works_once_no_wall_is_left(settings, started):
    """And not before that. The Town Hall and its weapon stay as they are then, too."""
    page = [Item("Town Hall", {GOLD: 2_000_000}), Item("Archer Tower", {GOLD: 1_500_000}), Item("Cannon", {GOLD: 1_000_000}),
            Item("Wall x 1", {GOLD: 500_000})]
    settings = {"builders_free": 1, "walls": True, **settings}
    free = settings["builders_free"]
    game = FakeGame([RICH], menu={VILLAGE: page}, walls=[(500_000, 1)], builders=free, storages=(9_000_000, 9_000_000))
    play(game, max_attacks=3, **{**ALL, **settings})
    assert names(game) == started and game.builders == free - len(started) and len(game.upgraded) == settings["walls"]


@pytest.mark.parametrize("first, started", [
    ("", ["Spell Factory", "Hero Hall", "Inferno Tower x 2"]), ("Cannon, mortar", ["Mortar x 4", "Cannon", "Spell Factory"]),
    ("X-bow,,spring  trap", ["X-Bow x 2", "Spring Trap x 8", "Spell Factory"]), ("town hall, walls", ["Spell Factory", "Hero Hall", "Inferno Tower x 2"])])
def test_starts_what_the_player_wants_first(first, started):
    game = FakeGame([RICH], menu=menu(), builders=4, storages=(30_000_000, 30_000_000))
    play(game, max_attacks=1, first=first, **{**ALL, "heroes": False, "lab": False, "pets": False, "equipment": False})
    assert names(game) == started


@pytest.mark.parametrize("gold, most, started", [(24_000_000, 24_000_000, ["Inferno Tower x 2"]), (6_000_000, 24_000_000, ["Grand Warden"]),
                                                 (12_000_000, 24_000_000, ["Grand Warden"])])
def test_the_only_builder_spends_the_loot_that_has_no_room_any_more(gold, most, started):
    game = FakeGame([RICH], menu=menu(), builders=2, storages=(gold, 8_000_000), most=most)
    play(game, max_attacks=1, **ALL | dict(lab=False, pets=False, equipment=False))
    assert names(game) == started


@pytest.mark.parametrize("auto, gold, started", [(True, 20_000_000, ["Inferno Tower x 2"]), (False, 20_000_000, ["Grand Warden"]),
                                                 (True, 15_000_000, ["Grand Warden"])])
def test_what_is_nearly_full_counts_as_full_when_it_plays_by_itself(auto, gold, started):
    """Seen: a raid had taken a little, a hero for dark elixir came first, and the next visit could bring hardly any more gold."""
    game = FakeGame([RICH], menu=menu(), builders=2, storages=(gold, 8_000_000), most=24_000_000)
    play(game, max_attacks=1, **ALL | dict(lab=False, pets=False, equipment=False, auto=auto))
    assert names(game) == started


@pytest.mark.parametrize("busy, was, started", [(True, 9_000, ["Inferno Tower x 2"]), (False, -60, ["Inferno Tower x 2"]), (False, 0, ["Archer Queen"])])
def test_heroes_and_buildings_take_turns_if_both_storages_are_full(busy, was, started):
    """Else all gold and elixir is lost as long as there are heroes for dark elixir."""
    those = menu()
    those[VILLAGE] = [Item("Archer Queen", {DARK: 112_000}, busy=busy, takes=9_000), *(one for one in those[VILLAGE][5:] if one.name != "Archer Queen")]
    accounts = Accounts()
    account = accounts.meet((50, "n-one"))
    accounts.note(account, HOME, comeback.written(None, {"Archer Queen": time.time() + was} if was else {}, (0, 0), time.time()))
    game = FakeGame([RICH], menu=those, builders=2, storages=(24_000_000, 24_000_000), most=24_000_000, dark_elixir=120_000, players=[(50, "n-one")])
    play(game, max_attacks=1, accounts=accounts, **ALL | dict(lab=False, pets=False, equipment=False))
    assert names(game) == started


def test_a_building_comes_before_the_next_hero_once_no_wall_is_left():
    """Seen: each run looks for walls first, and only then the last builder may work. It went to the next hero, and the gold stayed full."""
    those = {VILLAGE: [Item("Archer Queen", {DARK: 112_000}, busy=True, takes=9_000), Item("Minion Prince", {DARK: 40_000}),
                       Item("Cannon", {GOLD: 1_600_000})]}
    accounts = Accounts()
    account = accounts.meet((50, "n-one"))
    accounts.note(account, HOME, comeback.written(None, {"Archer Queen": time.time() + 9_000}, (0, 0), time.time()))
    game = FakeGame([RICH], menu=those, builders=1, storages=(24_000_000, 24_000_000), most=24_000_000, dark_elixir=120_000, players=[(50, "n-one")])
    play(game, max_attacks=2, accounts=accounts, **ALL | dict(lab=False, pets=False, equipment=False, walls=True, last_builder=True))
    assert names(game) == ["Cannon"]


@pytest.mark.parametrize("spent, started", [("", "Blacksmith"), ("gold", "Blacksmith"), ("elixir", "Inferno Tower")])
def test_gold_and_elixir_take_turns_when_both_are_full(spent, started):
    """Seen: the dearest one was for elixir, and the gold stayed full."""
    those = {VILLAGE: [Item("Archer Queen", {DARK: 112_000}, busy=True, takes=9_000), Item("Blacksmith", {ELIXIR: 5_000_000}),
                       Item("Inferno Tower", {GOLD: 3_400_000})]}
    accounts = Accounts()
    account = accounts.meet((50, "n-one"))
    accounts.note(account, HOME, comeback.written(None, {"Archer Queen": time.time() + 9_000}, (0, 0), time.time()))
    accounts.spend(account, spent)
    game = FakeGame([RICH], menu=those, builders=1, storages=(24_000_000, 24_000_000), most=24_000_000, dark_elixir=120_000, players=[(50, "n-one")])
    play(game, max_attacks=1, accounts=accounts, **ALL | dict(lab=False, pets=False, equipment=False, walls=True, last_builder=True))
    assert names(game) == [started] and account.spent == ("elixir" if started == "Blacksmith" else "gold")


def test_eleven_days_can_be_one():
    assert [buildlist.seconds(text) for text in ("11D 23H", "1ID 23H", "11D", "11H 5M", "12D 3H")] == [169_200, 169_200, 86_400, 39_900, 1_047_600]


def test_of_two_that_are_the_same_the_next_one_counts():
    rows = [Word(*w) for y, left in ((0.1, "2d 3H"), (0.13, "5H 10M"), (0.16, "??")) for w in (("Cannon", 0.77, y, 0.05), (left, 0.96, y, 0.04))]
    assert buildlist.running(rows) == {"cannon": 18_600} == buildlist.running(rows[::-1])


def test_waits_for_what_the_player_wants_first(capsys):
    """And nothing else takes the loot or the builder in the meantime, not the walls either."""
    page = [Item("Cannon", {GOLD: 1_000_000}), Item("Archer Tower", {GOLD: 3_000_000}), Item("Wall x 9", {GOLD: 1_000_000})]
    army = [Item("Giant", {ELIXIR: 500_000}), Item("Archer", {DARK: 80_000})]
    game = FakeGame([RICH], menu={VILLAGE: page, ARMY: army}, builders=2, lab=1, walls=[(1_000_000, 9)], storages=(1_500_000, 900_000),
                    dark_elixir=60_000)
    play(game, max_attacks=3, first="archer tower, archer", walls_with="gold", walls_keep=0,
         **{**ALL, "heroes": False, "walls": True})
    said = capsys.readouterr().out
    assert names(game) == ["Archer Tower"] and game.lab == 1
    assert "Buildings: Archer Tower comes first, as you wish. It costs 3,000,000 gold, and I wait until there is enough." in said
    assert "Laboratory: Archer comes first, as you wish. It costs 80,000 dark elixir, and I wait until there is enough." in said


def test_does_not_wait_forever_for_what_the_player_wants_first():
    """The storage is full, and too small for it."""
    page = [Item("Eagle Artillery", {GOLD: 9_000_000}), Item("Cannon", {GOLD: 1_000_000})]
    game = FakeGame([RICH], menu={VILLAGE: page}, builders=2, storages=(3_900_000, 3_900_000), most=4_000_000)
    play(game, max_attacks=9, first="eagle artillery", **ALL)
    assert names(game) == ["Cannon"] and len(game.attacked) == 9


def test_ores_wait_for_the_equipment_that_the_player_wants_first():
    game = FakeGame([RICH], menu=menu(), ores=(2_600, 150, 0))
    play(game, max_attacks=1, first="fireball", **{**ALL, "heroes": False, "lab": False, "buildings": False, "pets": False})
    assert not game.started
    game = FakeGame([RICH], menu=menu(), ores=(2_600, 150, 0))
    play(game, max_attacks=1, first="flame blower", **{**ALL, "heroes": False, "lab": False, "buildings": False, "pets": False})
    assert names(game) == ["Flame Blower", "Flame Blower"]      # and the third level costs too much now


def test_sees_what_the_builders_are_working_on(reader):
    page = [Item("Monolith", busy=True), Item("Archer Tower", {GOLD: 1_500_000})]
    game = FakeGame([RICH], menu={VILLAGE: page, ARMY: [Item("Bat Spell", busy=True)]}, builders=1, storages=(900_000, 900_000))
    bot, _ = play(game, reader, max_attacks=1, **{**ALL, "builders_free": 0})
    (name, done), = bot.list.jobs.items()
    assert name == "monolith" and 26 * 3600 < done - time.time() <= 27 * 3600
    assert [buildlist.seconds(text) for text in ("19H 52M", "1d 3H", "IH", "Id 12H", "4m 10s", "2d", "New", "22 500", "BH 25M", "2D BH")] \
        == [71_520, 97_200, 3_600, 129_600, 250, 172_800, 0, 0, 30_300, 201_600]


@pytest.mark.parametrize("text", ["2H 18M", "2HI8M", "2N 18M", "ZH 1BM", "2 18M", "218M", "2K18M", "2 H 18 M"])
def test_the_hours_of_an_upgrade_do_not_get_lost(text):
    assert buildlist.seconds(text) == 2 * 3600 + 18 * 60
    name = Word("Grand Warden", sum(buildlist.RUNNING) / 2 + 0.05, 0.2, 0.1)
    halves = [Word(half, 0.94 + 0.02 * n, 0.2, 0.02) for n, half in enumerate(text.split(" ", 1))]
    assert buildlist.running([*halves[::-1], name]) == {"grand warden": 2 * 3600 + 18 * 60}
    assert [buildlist.seconds(text) for text in ("6H19m", "GH 18M", "SH", "Id SH", "12M 5S", "45S", "SS")] == [22_740, 22_680, 18_000, 104_400, 725, 45, 5]
    assert buildlist.seconds("H 18M") == 0                      # there is more, but nobody knows how much


def test_the_ores_are_not_taken_for_the_loot():
    """Seen: after the page of the equipment, a full storage counted as nearly empty, and the last builder got nothing to do."""
    game = FakeGame([RICH], menu=menu(), builders=0, storages=(5_000_000, 6_000_000), ores=(116, 360, 86), dark_elixir=100_000)
    bot, _ = play(game, max_attacks=1, **ALL)
    game.state, much = "home", dict(game.have)
    bot.upgrades.have = {GOLD: much[GOLD], ELIXIR: 10 * much[ELIXIR], DARK: game.other[DARK]}      # a digit too many
    for page in EQUIPMENT, VILLAGE:
        assert bot.list.show(page) is not None
        bot.upgrades._count()
    assert bot.upgrades.have == {GOLD: much[GOLD], ELIXIR: much[ELIXIR], DARK: game.other[DARK]}


def test_the_last_builder_stays_free_as_long_as_there_are_walls():
    page = [Item("Archer Tower", {GOLD: 1_500_000}), Item("Wall x 9", {GOLD: 1_000_000})]
    game = FakeGame([RICH], menu={VILLAGE: page}, walls=[(1_000_000, 99)], builders=1, storages=(0, 0))
    play(game, max_attacks=3, **{**ALL, "walls": True, "last_builder": True})
    assert game.upgraded and not game.started and game.builders == 1


def test_closes_the_window_that_a_drag_has_opened():
    """Seen: one of the quick drags to the walls counted as a tap on the card below it."""
    class Slips(FakeGame):
        slips = 0

        def drag(self, start, end, quick=False):
            super().drag(start, end, quick)
            if quick and not self.slips:
                self.slips, self.asking = 1, self.menu[VILLAGE][0]

    page = [Item(name, {GOLD: 1_000_000}) for name in ("Town Hall", *"ABCDEFGHIJKLMNOPQRSTUVW")] + [Item("Wall x 60", {GOLD: 500_000})]
    game, pictures = Slips([RICH], menu={VILLAGE: page}, walls=[(500_000, 60)], storages=(2_000_000, 0)), []
    bot, _ = play(game, max_attacks=2, walls=True, keep_picture=lambda name, image: pictures.append(name))
    assert game.slips and not game.asking and not game.started and not pictures and bot.walls_built >= 8


def test_leaves_the_town_hall_and_what_is_kept():
    pages = {VILLAGE: [Item("Town Hall", {GOLD: 2_000_000}), Item("Wall x 3", {GOLD: 1_000_000}), Item("Cannon", {GOLD: 900_000})]}
    game = FakeGame([RICH], menu=pages, builders=3, storages=(4_000_000, 0))
    play(game, max_attacks=1, upgrades_keep=3_500_000, **ALL)
    assert names(game) == ["Cannon"] and game.have[GOLD] >= 3_500_000 and not game.chosen       # after the battle


@pytest.mark.parametrize("name, asks", [
    ("Town Hall", ""), ("TownHal1", ""), ("Tovm Hall", ""), ("Town Hall Weapon", ""), ("Town Hall x 1", ""),
    ("Cannon", "Town Hall"), ("Tower Hall", "Town Hall"), ("Hero Hall", "Town Hall")])
def test_never_upgrades_the_town_hall(name, asks):
    """Whatever its card says, or if a tap on another card opens its window."""
    hall = Item(name, {GOLD: 1_000_000}, **{"asks": asks} if asks else {})
    game = FakeGame([RICH], menu={VILLAGE: [hall]}, builders=5, storages=(20_000_000, 20_000_000))
    play(game, max_attacks=2, builders_free=0, **{key: on for key, on in ALL.items()})
    assert not game.started and game.have[GOLD] >= 20_000_000


@pytest.mark.parametrize("trouble, says", [
    ({"asks": "Giant Bomb"}, "I tapped Cannon, and the window is about something else."),
    ({"new": True}, "the window to upgrade Cannon looks different."), ({"stuck": True}, "Confirm did nothing for Cannon.")])
def test_leaves_alone_what_goes_wrong(trouble, says, capsys):
    stuck, pictures = trouble.pop("stuck", False), []
    pages = {VILLAGE: [Item("Cannon", {GOLD: 1_600_000}, **trouble), Item("Bomb", {GOLD: 600_000})]}
    game = FakeGame([RICH], menu=pages, builders=2, storages=(5_000_000, 0), stuck=stuck)
    _, reason = play(game, max_attacks=2, keep_picture=lambda name, image: pictures.append(name), **ALL)
    assert reason == "Reached the attack limit." and f"Buildings: I stopped here, because {says}" in capsys.readouterr().out
    assert names(game) == ([] if stuck else ["Bomb"]) and set(pictures) == {"upgrades_problem.png"}


ASKING = lambda game: game.asking                           # the window to upgrade something is open


@pytest.mark.parametrize("trouble", [{"elsewhere": (ASKING, 300)}, {"away": (ASKING, 300)}, {"offline": 1, "cut": ASKING}])
def test_tries_an_upgrade_again_that_was_interrupted(trouble):
    """The player uses another window of the game or minimizes this one right before Confirm, or the connection is lost."""
    game = FakeGame([RICH], menu={VILLAGE: [Item("Cannon", {GOLD: 1_600_000})]}, builders=2, storages=(5_000_000, 0), **trouble)
    play(game, max_attacks=2, **ALL)
    assert names(game) == ["Cannon"]


def test_tries_again_later_what_went_wrong_once():
    game = FakeGame([RICH], menu={VILLAGE: [Item("Cannon", {GOLD: 1_600_000})]}, builders=2, storages=(5_000_000, 0), stuck=True)
    bot, _ = play(game, max_attacks=2, **ALL)
    assert not game.started and list(bot.upgrades.avoid) == ["cannon"]
    game.stuck, bot.upgrades.visits = False, bot.upgrades.visits + 20
    assert bot.upgrades._wanted("buildings", Card("cannon", (0, 0), {GOLD: 1_600_000}, True))


@pytest.mark.parametrize("line, words, says", [
    ("Barbarian Puppet Level ", "Barbarian Puppet Level 6", ("barbarian puppet", 6)),
    ("Barbarian Puppet Level", "Barbarian Puppet Level", ("barbarian puppet", None)),
    ("Upgrading Haste Spell to Level 4", "", ("haste spell", 4)), ("Upgrade Haste Spell to Level 4?", "", None),
    ("Upgrade Haste Spell to Level", "Upgrade Haste Spell  to Level 4?", None)])
def test_knows_that_an_upgrade_has_begun(line, words, says, monkeypatch):
    """The number at the end of the title can get lost."""
    monkeypatch.setattr(screen, "window_open", lambda image: True)
    monkeypatch.setattr(screen, "read_part", lambda reader, image, box: [Word(words, 0.5, 0.07)] if words else [])
    assert buildlist.begun(SimpleNamespace(line=lambda image, sure: line), np.zeros((483, 859, 3), np.uint8)) == says


def test_a_village_without_a_page_for_it(capsys):
    game = FakeGame([RICH], menu={VILLAGE: [Item("Cannon", {GOLD: 600_000})]}, builders=2, lab=1, storages=(5_000_000, 0))
    play(game, max_attacks=2, **ALL)
    said = capsys.readouterr().out
    assert names(game) == ["Cannon"] and said.count("Pets: the Build menu has no page for this yet.") == 1


def test_spends_nothing_on_upgrades_that_nobody_asked_for():
    game = FakeGame([RICH], menu=menu(), builders=5, lab=1, pets=1, dark_elixir=370_000, ores=(9_000, 900, 900), storages=(20_000_000, 20_000_000))
    play(game, max_attacks=1, walls=False)
    assert not game.started and not game.opened


@pytest.mark.parametrize("researcher", [True, "hidden"])
def test_never_pays_the_goblin_researcher(reader, capsys, researcher):
    """During an event, a goblin is counted in the laboratory, and works for gems."""
    game = FakeGame([RICH], menu=menu(), builders=1, lab=researcher is True, storages=(6_000_000, 9_000_000), dark_elixir=370_000)
    game.researcher = researcher
    bot, reason = play(game, reader, max_attacks=2, lab=True, walls=False)
    assert reason == "Reached the attack limit." and names(game) == ["Bat Spell"] * (researcher is True) and not game.spent_gems and not game.missing
    said = capsys.readouterr().out
    assert ("Laboratory: it is busy." in said) == (researcher is True)
    assert ("only the goblin is free for it, and it wants gems" in said) == (researcher == "hidden")


def test_does_not_count_the_goblin_builder_of_an_event(capsys):
    """Seen: "1/6" with five builders at work. The sixth was the goblin, and his window came up after each battle."""
    those = {VILLAGE: [Item("Cannon", {GOLD: 1_000_000}), Item("Mortar", {GOLD: 1_100_000})]}
    accounts = Accounts()
    account = accounts.meet((50, "n-one"))
    game = FakeGame([RICH], menu=those, builders=1, storages=(6_000_000, 6_000_000), players=[(50, "n-one")])
    game.helper = True
    play(game, max_attacks=3, accounts=accounts, **ALL | dict(heroes=False, lab=False, pets=False, equipment=False, builders_free=0))
    assert names(game) == ["Cannon"] and not getattr(game, "goblins", 0) and account.goblin == 6 and not game.spent_gems
    game = FakeGame([RICH], menu={VILLAGE: [Item("Mortar", {GOLD: 1_100_000})]}, builders=0, storages=(6_000_000, 6_000_000), players=[(50, "n-one")])
    game.helper, game.goblins = True, 0
    unknown = Accounts()                                                # when the run begins with "1/6", it learns that from his window
    unknown.meet((50, "n-one"))
    play(game, max_attacks=2, accounts=unknown, **ALL | dict(heroes=False, lab=False, pets=False, equipment=False, builders_free=0))
    assert game.goblins == 1 and unknown.all[0].goblin == 6 and not game.started and not game.spent_gems
    game = FakeGame([RICH], menu={VILLAGE: [Item("Mortar", {GOLD: 1_100_000})]}, builders=0, storages=(6_000_000, 6_000_000), players=[(50, "n-one")])
    game.helper, game.goblins = True, 0
    play(game, max_attacks=1, accounts=accounts, **ALL | dict(heroes=False, lab=False, pets=False, equipment=False, builders_free=0))
    assert not game.goblins and not game.started                        # nor in the next run
    assert "only the goblin is free for it, and it wants gems" in capsys.readouterr().out


def test_the_goblin_is_not_forgotten_when_a_builder_is_free():
    """Seen: the counter says 1/5 then. The bot took that for the end of the event, and his window came up after the next upgrade."""
    accounts = Accounts()
    account = accounts.meet((50, "n-one"))
    accounts.hire(account, 6)
    those = {VILLAGE: [Item("Cannon", {GOLD: 1_000_000}), Item("Mortar", {GOLD: 1_100_000})]}
    game = FakeGame([RICH], menu=those, builders=1, storages=(6_000_000, 6_000_000), players=[(50, "n-one")])
    game.helper, game.goblins = True, 0
    play(game, max_attacks=2, accounts=accounts, **ALL | dict(heroes=False, lab=False, pets=False, equipment=False, builders_free=0))
    assert names(game) == ["Cannon"] and account.goblin == 6 and not game.goblins


@pytest.mark.parametrize("storages, started", [((24_000_000, 24_000_000), "Dragon"), ((24_000_000, 9_000_000), "Skeleton Spell")])
def test_the_laboratory_takes_elixir_while_that_is_full(storages, started):
    """Seen: it took dark elixir, and the elixir of the next battles was lost."""
    those = {ARMY: [Item("Skeleton Spell", {DARK: 40_000}), Item("Dragon", {ELIXIR: 5_000_000})]}
    game = FakeGame([RICH], menu=those, builders=0, lab=1, storages=storages, most=24_000_000, dark_elixir=120_000)
    play(game, max_attacks=1, **ALL | dict(heroes=False, buildings=False, pets=False, equipment=False))
    assert names(game) == [started]


def test_counts_builders_without_the_goblin():
    read = lambda says, **known: screen.free_builders([Word(says, 0.925, 0.807)], **known)
    assert [read("1/6"), read("1/6", goblin=6), read("0/6", goblin=6), read("2/5", goblin=6), read("2/7")] == [1, 0, 0, 2, 1]
    crew = lambda says, goblin=0: buildlist.crew(SimpleNamespace(line=lambda picture, sure: says), np.zeros((483, 859, 3), np.uint8), goblin=goblin)
    assert [crew("1/6")["builders"], crew("1/6", 6)["builders"], crew("2/5", 6)["builders"], crew("2/7")["builders"]] == [1, 0, 2, 1]


def test_the_goblin_is_forgotten_when_the_event_is_over():
    accounts = Accounts()
    account = accounts.meet((50, "n-one"))
    accounts.hire(account, 7)                                           # the pretend village says 6 now
    game = FakeGame([RICH], menu={VILLAGE: [Item("Cannon", {GOLD: 1_000_000})]}, builders=1, storages=(6_000_000, 6_000_000), players=[(50, "n-one")])
    play(game, max_attacks=1, accounts=accounts, **ALL | dict(heroes=False, lab=False, pets=False, equipment=False, builders_free=0))
    assert names(game) == ["Cannon"] and account.goblin == 0


def test_one_bad_look_at_the_menu_does_not_cost_a_page(monkeypatch, capsys):
    """Three presses in a row were lost, and the laboratory stood still for the rest of the run."""
    show, asked = BuildList.show, []

    def bad(self, page, night=False):
        asked.append(page)
        return None if page == ARMY and asked.count(page) == 1 else show(self, page, night)
    monkeypatch.setattr(BuildList, "show", bad)
    game = FakeGame([RICH], menu=menu(), builders=1, lab=1, storages=(6_000_000, 9_000_000), dark_elixir=370_000)
    play(game, max_attacks=1, lab=True, walls=False)
    assert names(game) and "has no page for this" not in capsys.readouterr().out
