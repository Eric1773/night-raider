"""Half a day of an account that plays by itself, from one visit to the next: the app, its notes and the bot, with the clock of the pretend game."""
import random
import time

import pytest

from cocfarm import screen
from cocfarm.accounts import Accounts
from cocfarm.bot import Bot
from cocfarm.config import Config
from cocfarm.farm import Farm
from cocfarm.marks import Marks
from tests.fake_builder import BuilderGame
from tests.fake_game import QuickReader
from tests.fake_menu import ARMY, VILLAGE, Item
from tests.test_comeback import HOUR, NOW, Quiet

MOST = 3_000_000


class Days(BuilderGame):
    """It counts the battles that bring nothing, since both storages are full, and its upgrades are done after some hours."""
    def __init__(self, seed):
        self.chance, self.fights, self.vain = random.Random(seed), 0, 0
        night = {VILLAGE: [Item("Double Cannon", {"gold": 900_000}), Item("Crusher", {"gold": 1_500_000})],
                 ARMY: [Item("Bomber", {"elixir": 900_000}), Item("Baby Dragon", {"elixir": 1_800_000})]}
        home = {VILLAGE: [Item("Cannon", {"gold": 1_600_000}), Item("Archer Tower", {"gold": 1_100_000}), Item("Mortar", {"gold": 2_400_000})],
                ARMY: [Item("Yeti", {"elixir": 1_500_000}), Item("Miner", {"elixir": 2_600_000})]}
        super().__init__([(500_000, 450_000)], players=[(50, "n-one")], alone=True, menu=home, builders=2, lab=1, storages=(2_900_000, 2_900_000),
                         day=(8, 8), hides=True, icons=True, night_menu=night, night_builders=2, night_lab=1)
        self.most = MOST                                    # of the village, and of the elixir in the other base

    def tap(self, x, y):
        state, before = self.state, dict(self.have)
        super().tap(x, y)
        if state == "results" != self.state:
            self.fights, self.vain = self.fights + 1, self.vain + (self.have == before)

    def over(self):
        self.fights, self.vain = self.fights + 1, self.vain + (self.night_gold >= self.most_gold and self.night_elixir >= self.most)
        super().over()

    def sleep(self, seconds):
        super().sleep(seconds)
        for menu in (self.menu, self.hall.menu):
            for item in sum(menu.values(), []):
                if item.busy and not item.takes:
                    item.takes = self.chance.uniform(1, 5) * HOUR


@pytest.mark.parametrize("seed", [1])
def test_half_a_day_without_a_battle_for_nothing(monkeypatch, tmp_path, seed):
    random.seed(seed)
    game, seen, marks = Days(seed), screen.night_bars, Marks(tmp_path)
    monkeypatch.setattr(time, "time", lambda: NOW + game.now)
    monkeypatch.setattr(screen, "night_bars", lambda image: tuple(much / MOST for much in game.have.values()) if game.state == "home" else seen(image))
    accounts = Accounts()
    account = accounts.meet((50, "n-one"))
    accounts.keep(account, Config())
    farm, runs, problems = Farm(Quiet(accounts), Config()), [], []
    given = []
    start = farm.session.start
    monkeypatch.setattr(farm.session, "start", lambda cfg, *rest: (given.append((cfg, rest[-1])), start(cfg, *rest)))
    farm.use(auto=True, walls=False, builder_walls=False)
    while game.now < 10 * HOUR:
        farm.on_time()
        if farm.session.busy:
            cfg, visit = given[-1]
            bot = Bot(game, QuickReader(game), cfg, lambda message: None, clock=game.clock, sleep=game.sleep, accounts=accounts, visit=visit, marks=marks,
                      trace=lambda message: None, keep_picture=lambda name, image: problems.append(name), keep_record=lambda row: None)
            begun = game.now
            reason = bot.run()
            runs.append((cfg.base, reason, game.now - begun))
            farm.session.over(reason, bot.problem)
            farm.session.bot.account = account
            farm.on_time()
        game.sleep(max(1, min(farm.next_start()[0] - time.time() + 1, HOUR)))
    assert game.vain == 0 and game.fights > 10 and len(game.started) >= 3 and len(game.hall.started) >= 3
    assert {base for base, *_ in runs} == {"home", "builder"} and max(took for *_, took in runs) < HOUR and "last_problem.png" not in problems
