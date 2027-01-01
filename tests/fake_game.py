"""A pretend Clash of Clans that draws its screens as pictures and reacts to taps and keys."""
from contextlib import nullcontext
from functools import cache

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from cocfarm import screen
from cocfarm.screen import Word
from cocfarm.stop import NotItsTurn, Unseen
from tests.fake_menu import COLOURS, EQUIPMENT, VILLAGE, Menu

W, H = 1280, 720
font_of = cache(ImageFont.load_default)
FILTERS = {"gold": (0.477, 0.205), "elixir": (0.597, 0.205), "Army": (0.477, 0.337), "Defense": (0.597, 0.337), "Hero": (0.716, 0.337),
           "Resource": (0.477, 0.418)}                      # what the list of upgrades can be filtered by
BUTTONS = {"home": ("Battle", 95, 635), "builder base": ("Battle", 95, 635), "menu": ("Find a Match", 164, 488), "ranked": ("Find a Match", 465, 480),
           "army": ("Attack!", 1070, 620), "scout": ("Next", 1200, 530), "battle": ("Surrender", 95, 565),
           "confirm": ("Okay", 750, 440), "results": ("Return\nHome", 640, 617), "cancel": ("Return\nHome", 70, 650),
           "chest": ("Tap!", 640, 145), "reward": ("Continue", 640, 600), "claim": ("Claim", 640, 569),
           "buy": ("Buy", 640, 569), "stay": ("Cancel", 530, 440), "war": ("Return\nHome", 71, 678),
           "offline": ("Try again", 640, 440)}
BONUS = (240_000, 240_000)
CARDS = {"Wood": 0.30, "Gold": 0.50, "Ice Hound": 0.70}         # a choice of rewards in the middle of a battle
IN_MINE = 20_000


PATCHES = [(int(x), int(y), int(wide), int(high), int(light)) for x, y, wide, high, light in       # of grass, all over a base
           np.random.default_rng(5).integers((330, 90, 14, 12, -20), (900, 980, 40, 34, 20), (170, 5))]


def near(x, y, button):
    _, bx, by = BUTTONS[button]
    return abs(x * W - bx) < 90 and abs(y * H - by) < 40


class FakeGame(Menu):
    """`popup`: a message after the first battle. `deaf`: ways of sending input that do not work before one does.
    `chest`: the star bonus after the first battle, a chest to open or "window": what was in it, in front of the village.
    Or "offer": something for sale is there, and only the back key closes it. Or "daily": the reward for playing every day.
    Or "raid": the results of the raid weekend, and "raid x": only its red X closes them.
    `blocked`: "side" (the top left takes no troops) or "all".
    `rewards`: how much loot is taken when the game offers a choice of rewards. `walls`: [price, how many] per level.
    `sale`: the window to confirm also shows the old price of the wall, crossed out: twice as much.
    `alone`: "Upgrade More" does not work. `selects`: it selects at most so many walls. `smeared`: how many are selected
    cannot be read above the buttons. `rings`: there is one more button, for wall rings.
    `goblin`: the free builder is one that works for gems. `stuck`: Confirm buys nothing. `loot_after`: seconds until
    the troops reach the loot. `slow`: seconds until the numbers of the village show up after a battle. `jumps`: buying
    a wall leaves the Build list at its end. `closes`: how many times the player's click closes the list.
    `mines`: (kind, x, y) of every bubble in the village. `one_by_one`: a tap empties one mine, not all of its kind.
    `full`: kinds whose storage is full: their bubbles are orange, and a tap does nothing.
    `war`: after the first battle the player opens the page of the clan war. Its button in the village looks as if there
    was something to collect. Or "nameless": a page without a way home that can be read.
    `castle`: the button to ask the clan for troops. It opens a window with "Send", or it asks "at once", wants "gems", or shows
    something "odd". It can be "full", or it "waits" for some minutes.
    `players`: (level, name) of whose village it is, before the first battle, after it, and so on.
    `offline`: how many times "Try again" has to be pressed after the connection is lost in the first battle, because of
    `why`. That message is on top of the screen `behind`. `cut(game)`: it comes as soon as this is true, not in the battle.
    `window`: the player left the window to upgrade a wall open. `globes`: where the elixir storages of the bases are.
    `trickle`: once a third of the loot is taken, the rest comes in this slowly (part of it per second).
    `cooldown`: seconds after a lost connection until the menu allows an attack.
    `hangs`: nothing but the back key leaves the results of the first battle.
    `triple`: an event triples the loot. `label`: what stands above the loot. `dark`: seconds of a screen with nothing on
    it after the first battle. `rival`: the name of every opponent. `leaves`: seconds until the popup is gone.
    `smudge`: something behind the elixir of the results that looks like two more digits, for this many looks.
    `glint`: the gold of the village shows one more digit than there is, for this many looks.
    `menu`, `lab`, `pets`, `dark_elixir`, `ores`, `reduced`: the pages of the Build menu, see fake_menu.py. Without a `menu`,
    it has one page with walls, and nothing but walls may be pressed there.
    `away`: (when, seconds): the window is minimized for so long, as soon as `when(game)` is true.
    `elsewhere`: the same, but the input goes to another window of the game for so long.
    `boat`: the player left the game in the Builder Base, and this is where the boat to the village is, once the map is zoomed
    out and moved down. `between`: how many cards without a counter are between the troops and the spells. `reach`: how far the map of a battle can be moved up, as a part of the picture. `fee`: the gold that
    `gold_only`: the prices of walls that cannot be paid with elixir.
    `picks`: a card of the Build menu only selects its building. It has an Upgrade button, and that opens a window like that of a wall.
    `night`: the wall window of the Builder Base. For several walls: "question", "window", or "at once" without asking.
    each base costs which it shows. `most`: what fits into each storage. `lost`: the price of a wall that costs more than there
    is cannot be read. `bored`: after so many seconds without a press the game wants to be loaded again. `lag`: seconds until the picture shows what a press has done. `slides`: seconds that a new page takes
    until it is in its place."""

    menu_title = "Buildings & Heroes"

    def __init__(self, bases, troops=(40, 5), blocked="", popup=None, deaf=0, chest=False, rewards=(), walls=(),
                 builders=1, storages=(50_000, 50_000), goblin=False, stuck=False, loot_after=0, slow=0, jumps=False, closes=0,
                 mines=(), one_by_one=False, full=(), offline=0, window=False, globes=(), trickle=0, triple=False,
                 label="", dark=0, hangs=False, cooldown=0,
                 why="Connection lost", behind="battle", rival="", leaves=0, smudge=0, glint=0, away=None, sale=False,
                 alone=False, selects=99, smeared=False, rings=False, war=False, cut=None, players=(), spells=(5, 1),
                 elsewhere=None, between=2, menu=None, lab=0, pets=0, dark_elixir=305_020, ores=(0, 0, 0), reduced=False, boat=None,
                 reach=0.36, fee=0, most=0, lost=False, bored=0, lag=0.0, slides=0.0, castle="", night="", gold_only=(), picks=False):
        self.picks, self.raised = picks, None
        self.night, self.gold_only = night, gold_only
        self.hides_drop = 0         # this minus one: how many selected walls more seem to have no button for elixir
        self.castle, self.letter, self.requests, self.presses = castle, False, [], 0
        self.most, self.lost, self.bored, self.last, self.between = most, lost, bored, 0.0, between
        self.lag, self.slides, self.late, self.hasty = lag, slides, -slides, 0
        self.ores_at = -9
        self.set_up(menu, lab, pets, dark_elixir, ores, reduced)
        self.sale, self.alone, self.selects, self.smeared, self.rings = sale, alone, selects, smeared, rings
        self.many, self.asked, self.rounds = None, None, []         # walls selected together, the question, what was upgraded
        self.away, self.away_until, self.elsewhere, self.elsewhere_until = away, 0, elsewhere, 0
        self.war, self.at_war, self.cut, self.players = war, False, cut, players
        self.globes, self.trickle, self.casts, self.triple, self.hangs = globes, trickle, [], triple, hangs
        self.cooldown, self.lost_at = cooldown, 0
        self.label, self.dark, self.dark_until = label or ("Loot Available 3x:" if triple else "Available Loot:"), dark, 0
        self.offline, self.why, self.behind, self.rival, self.leaves = offline, why, behind, rival, leaves
        self.smudge, self.glint, self.missing, self.offers = smudge, glint, None, 0
        self.mines, self.one_by_one, self.full, self.bubble_taps = list(mines), one_by_one, full, []
        self.loot_after, self.slow, self.home_at, self.jumps, self.closes = loot_after, slow, 0, jumps, closes
        self.walls, self.builders, self.goblin, self.stuck = [list(w) for w in walls], builders, goblin, stuck
        self.have = dict(zip(("gold", "elixir"), storages))
        self.listed, self.scroll, self.chosen, self.window = False, 0, None, (3_200_000, "gold") if window else None
        self.filters, self.filtering = set(), False         # what is selected in the window with the filters, and whether it is open
        self.quick = 0                              # drags through a list whose rows nobody looks at
        self.upgraded, self.spent_gems = [], False
        self.numb = False                       # presses do nothing until it is activated again, keys do
        self.missed = []           # the pages on which a press was somewhere else
        self.surprise, self.surprised, self.wrong = None, False, 0      # a page that nobody knows after the first battle: see draw
        self.bases, self.start_troops, self.start_spells, self.blocked, self.popup = bases, troops, spells, blocked, popup
        self.event = False                                  # its chest comes after a battle, before "Return Home"
        self.claimed = False
        self.deaf, self.chest, self.bonus, self.rewards = deaf, 8 * (chest is True), {"window": "bonus", "offer": "offer", "daily": "daily", "raid": "raid", "raid x": "raid x"}.get(chest), list(rewards)
        self.offer, self.picked = False, []
        self.state, self.base, self.now, self.clouds = "builder base" if boat else "home", -1, 0.0, 0.0
        self.taps, self.attacked, self.abilities, self.zooms, self.boat, self.upper = [], [], 0, 0, boat, False
        self.ranked = self.cancelled = False
        self.reach, self.camera, self.fee = reach, 0.0, fee

    # time only moves when the bot sleeps
    def clock(self): return self.now

    def sleep(self, seconds):
        self.now += seconds
        self.work(seconds)
        if self.bored and self.now - self.last > self.bored and self.state == "home":
            self.state, self.offline, self.behind = "offline", 1, "home"
        if self.state == "popup" and self.leaves and self.now > self.home_at + self.leaves:
            self.state = "home"
        if self.state == "battle" and self.landed:
            if self.taken < 0.8:
                self.wrecked += seconds
            if self.now - self.begun > self.loot_after:
                slow = self.trickle and self.taken > 0.33
                self.taken = min(0.8, self.taken + seconds * (self.trickle if slow else 0.05))
            if self.rewards and self.taken >= self.rewards[0]:
                self.offer = bool(self.rewards.pop(0))
            if self.now - self.begun > 180:
                self.state = "results"
            if self.offline and self.now - self.begun > 20:
                self.state, self.lost_at = "offline", self.now

    def search(self):
        """With too little gold it offers some for gems, in front of the village, or of the last base."""
        if self.have["gold"] < self.fee:
            self.missing, self.offers = (self.fee - self.have["gold"], "gold"), self.offers + 1
            self.state = "home" if self.state == "army" else self.state
            return
        self.have["gold"] -= self.fee
        self.find()

    def find(self):
        self.base += 1
        self.state, self.clouds = "scout", self.now + 3
        self.troops, self.heroes, self.selected = list(self.start_troops), set(), None
        self.spells = list(self.start_spells)
        self.landed, self.taken, self.wrecked, self.dropped, self.camera = 0, 0.0, 0.0, [], 0.0

    turn = nullcontext()                    # the only window of the game: nobody waits for its presses

    def switch_input(self): self.deaf -= 1

    def wake(self): self.numb = False

    def back(self): return self.now >= max(self.away_until, self.elsewhere_until)

    def seen(self):
        if self.away and self.away[0](self):
            self.away_until, self.away = self.now + self.away[1], None
        if self.now < self.away_until:
            raise Unseen("The game window is minimized.")
        if self.cut and self.cut(self):
            self.state, self.lost_at, self.listed, self.asking, self.cut = "offline", self.now, False, None, None

    def my_turn(self):
        self.last = self.now
        self.seen()
        if self.elsewhere and self.elsewhere[0](self):
            self.elsewhere_until, self.elsewhere = self.now + self.elsewhere[1], None
        if self.now < self.elsewhere_until:
            raise NotItsTurn("You use another window of the game.")

    def tap(self, x, y):
        self.my_turn()
        self.taps.append((self.state, x, y))
        if self.deaf or self.numb:
            return
        if self.lag and self.state in BUTTONS and near(x, y, self.state):
            self.hasty += self.now < self.late          # the picture does not show yet what the last press has done
            self.late = self.now + self.lag
        if self.now < self.clouds:
            self.cancelled = self.cancelled or near(x, y, "cancel")
            return
        s = self.state
        if (s == "home" or self.missing) and self.tap_village(x, y):
            return
        assert not (s == "army" and abs(x - 0.8) < 0.04 and abs(y - 0.775) < 0.04), "pressed the button that costs gems"
        if self.letter:
            if self.castle == "send" and abs(x - 0.6) < 0.05 and abs(y - 0.6) < 0.05:
                self.letter = False
                self.requests.append(self.now)
        elif s == "army" and self.castle and abs(x - 0.889) < 0.04 and abs(y - 0.775) < 0.035:
            self.presses += 1
            if self.castle == "at once":
                self.requests.append(self.now)
            else:
                self.letter = True
        elif self.offer:
            for card, at in CARDS.items():
                if abs(x - at) < 0.08 and 0.3 < y < 0.75:
                    self.offer = False
                    self.picked.append(card)
        elif s == "builder base":
            assert not near(x, y, s), "began a battle in the Builder Base"
            if self.upper and abs(x - self.boat[0]) < 0.03 and abs(y - self.boat[1]) < 0.05:
                self.state, self.clouds = "home", self.now + 3
        elif s == "popup" and near(x, y, "confirm"): self.state = "home"
        elif s == "surprise":
            way, at, step = self.surprise["way"], self.surprise.get("x", 0.5), self.surprise.get("step", 0.12)
            if way == "taps":
                self.surprise["taps"] -= abs(x - 0.5) < 0.1 and 0.4 < y < 0.8
                if not self.surprise["taps"]: self.next_surprise()
            elif way == "x" and abs(x - 0.72) < 0.03 and abs(y - 0.21) < 0.05 or way not in ("x", "back") and any(
                    way in line.lower() and abs(x - at) < 0.2 and abs(y - self.surprise.get("y", 0.3) - step * n) < 0.04 for n, line in enumerate(self.surprise["words"])):
                self.next_surprise()
            else:
                self.wrong += 1
                self.missed.append(self.surprise["words"][:1])
        elif s == "war":
            self.at_war |= abs(y * H - 545) < 50                    # Start War! or Send War Sign-up
            if near(x, y, "war") and self.war != "nameless": self.state, self.war = "home", None
        elif s == "quit" and near(x, y, "stay"): self.state = "home"
        elif s == "offline" and near(x, y, "offline"):
            self.offline -= 1
            if not self.offline: self.state = "home"
        elif s == "home" and near(x, y, "home"): self.state = "menu"
        elif s == "menu" and near(x, y, "ranked"): self.ranked = True
        elif s == "menu" and near(x, y, "menu") and self.now > self.lost_at + self.cooldown: self.state = "army"
        elif s == "army" and near(x, y, "army"): self.search()
        elif s == "scout" and near(x, y, "scout"): self.search()
        elif s in ("scout", "battle") and y < 0.75 and not near(x, y, "battle"): self.drop(x, y)
        elif s == "battle" and near(x, y, "battle"): self.state = "confirm"
        elif s == "confirm" and near(x, y, "confirm"): self.state = "results"
        elif s == "chest" and abs(x - 0.5) < 0.1 and abs(y - 0.5) < 0.1:
            self.chest -= 1
            if not self.chest: self.state = "glow"
        elif s == "glow" and abs(x - 0.5) < 0.1 and abs(y - 0.5) < 0.1: self.state = "reward"
        elif s == "reward" and near(x, y, "reward"): self.state = "home"
        elif s == "bonus" and near(x, y, "claim"): self.state, self.bonus = "home", None
        elif s == "daily" and abs(x - 0.706) < 0.04 and abs(y - 0.711) < 0.04: self.bonus, self.claimed = None, True
        elif s in ("raid", "raid x") and abs(x - 0.83) < 0.02 and abs(y - 0.09) < 0.03: self.state, self.bonus = "home", None
        elif s == "daily" and abs(x - 0.842) < 0.02 and abs(y - 0.143) < 0.03: self.state = "home"
        elif s == "results" and near(x, y, "results") and not self.hangs:
            for kind, offered, bonus in zip(self.have, self.bases[self.base % len(self.bases)], BONUS):
                self.have[kind] += int(offered * self.taken) + bonus
                self.have[kind] = min(self.have[kind], self.most or self.have[kind])
            self.state, self.home_at = "chest" if self.chest else self.bonus if self.bonus else "popup" if self.popup else "home", self.now
            if self.war: self.state = "war"
            if self.surprise and not self.surprised: self.state, self.surprised = "surprise", True
            if self.state == "popup": self.shown, self.popup = self.popup, None
            self.dark_until, self.dark = self.now + self.dark, 0

    def rows(self):
        """(name, price, y) of the Build list, from top to bottom. As in the game, a wall is among what costs elixir if there
        is more of that than gold, and else among what costs gold."""
        places, payer = {"elixir": [], "gold": [], None: []}, max("gold", "elixir", key=self.have.get)
        for price, n in self.walls:
            if n:
                enough = self.have[payer] >= price
                places[payer if enough else None].append((f"Wall x{n}", price if enough or not self.lost else 0))
        if self.night:              # there what costs most comes first, and other upgrades are between the levels of the walls
            names = [("Battle Machine", 2_100_000), ("Star Laboratory", 1_900_000), ("Archer Tower", 1_700_000),
                     ("Roaster", 1_600_000), ("Guard Post", 1_500_000)]
            for price, n in sorted(self.walls, reverse=True):
                names += [(f"Wall x{n}", price if max(self.have.values()) >= price or not self.lost else 0)] * bool(n)
                names += [("Double Cannon", 640_000), ("Crusher", 600_000), ("Air Bombs", 500_000), ("Firecrackers", 420_000),
                          ("Mega Mine", 410_000), ("Spring Trap", 400_000), ("Push Trap", 390_000), ("Mine", 380_000)]
            if self.filters:
                names = [("Filtered", 0)] + [row for row in names if not row[0].startswith("Wall")]
            return [(name, price, 0.17 + 0.08 * i - self.scroll) for i, (name, price) in enumerate(names)]
        names = [("Minion Prince", 116_000), ("Hero Hall", 14_500_000), ("Blacksmith", 8_000_000), ("Barracks", 7_000_000),
                 ("Workshop", 7_600_000), ("Clan Castle", 11_000_000), ("Pet House", 9_500_000), ("Gold Mine", 3_360_000)]
        names += places["elixir"] + [("Laboratory", 18_400_000), ("Archer Tower", 3_200_000), ("Mortar", 2_720_000),
                                     ("Hidden Tesla", 2_400_000), ("Cannon", 1_600_000), ("Giant Bomb", 1_500_000),
                                     ("Spring Trap", 900_000), ("Air Bomb", 1_700_000)]
        names += places["gold"] + [("Scattershot", 16_000_000), ("Inferno Tower", 13_000_000), ("X-Bow", 11_000_000)]
        names += places[None] + [("Air Defense", 9_800_000), ("Town Hall", 17_000_000), ("Ricochet Cannon", 15_000_000)]
        return [(name, price, 0.17 + 0.08 * i - self.scroll) for i, (name, price) in enumerate(names)]

    def end(self):
        """How far the Build list can be scrolled."""
        return max(0, 0.08 * len(self.cards() if self.menu else self.rows()) - 0.6)

    def there(self):
        """How many walls have the level of the selected ones."""
        return next((w[1] for w in self.walls if w[0] == self.chosen), self.many)

    def bar(self):
        """The buttons of the selected wall, or of several, and where they are: side by side around the middle. The ones that
        add walls are only there while there are so many more of them, and the last one takes wall rings."""
        names = ["info", "row", "more", "gold", "elixir"]
        if self.many:
            more = self.there() - self.many
            names = ["-1", *["+10"] * (more >= 10), *["+1"] * (more >= 1), "gold", "elixir"]
        if self.chosen in self.gold_only or self.hides_drop > 0:
            names.remove("elixir")
        names += ["rings"] * self.rings
        return [(name, 0.502 + 0.0805 * (i - (len(names) - 1) / 2)) for i, name in enumerate(names)]

    def tap_village(self, x, y):
        """The Build list and walls. True if the tap was for them; a tap outside a window closes it."""
        if self.missing:                            # nothing but its own buttons and the back key works now
            self.spent_gems |= 0.4 < x < 0.75 and 0.5 < y < 0.7
            return True
        if self.asking:
            self.tap_window(x, y)
            return True
        if self.raised and not self.listed:
            self.tap_picked(x, y)
            return True
        if self.placing:
            raise AssertionError("tapped the village while a new building waits for its place")
        if self.window:
            price, kind = self.window
            many = self.many or 1
            if self.night:
                yes, beside = abs(x - 0.503) < 0.07 and abs(y - 0.815) < 0.04, abs(x - 0.782) < 0.02 and abs(y - 0.137) < 0.03
            else:
                yes, beside = abs(x - 0.70) < 0.08 and abs(y - 0.855) < 0.06, not (0.12 < x < 0.88 and 0.04 < y < 0.95)
            if yes:
                self.spent_gems |= kind == "gems"
                if kind != "gems" and self.have[kind] < price:
                    self.missing, self.window, self.offers = (price - self.have[kind], kind), None, self.offers + 1
                    return True
                if kind != "gems" and not self.stuck:
                    self.have[kind] -= price
                    level = next(w for w in self.walls if w[0] * many == price)
                    level[1] -= many
                    self.upgraded += [(level[0], kind)] * many
                    self.rounds += [many] * bool(self.many)
                    if self.jumps:
                        self.scroll = self.end()
                if self.night and self.stuck:
                    return True
                self.window = None
                self.chosen = 2 * self.chosen if self.night else None       # there the wall stays selected
            elif beside:
                self.window = None
            return True
        if self.asked:
            cost, kind = self.asked
            if abs(x - 0.593) < 0.05 and abs(y - 0.619) < 0.04:
                self.spent_gems |= kind == "gems"
                self.asked = None
                if kind != "gems" and self.have[kind] < cost:
                    self.missing, self.offers = (cost - self.have[kind], kind), self.offers + 1
                elif kind != "gems" and not self.stuck:
                    self.have[kind] -= cost
                    next(w for w in self.walls if w[0] == self.chosen)[1] -= self.many
                    self.upgraded += [(self.chosen, kind)] * self.many
                    self.rounds.append(self.many)
                    self.chosen *= 2                # they are still selected, one level higher
            elif abs(x - 0.409) < 0.05 and abs(y - 0.617) < 0.04:
                self.asked = None
            return True
        if self.chosen and not self.listed and abs(y - 0.8) < 0.06:
            button = next((b for b, at in self.bar() if abs(x - at) < 0.035), None)
            assert button, f"pressed between two buttons at {x:.3f}: that selects what is behind them"
            if button in ("gold", "elixir"):
                kind = "gems" if self.goblin else button
                if self.many and self.night == "at once":
                    self.have[kind] -= self.many * self.chosen
                    next(w for w in self.walls if w[0] == self.chosen)[1] -= self.many
                    self.upgraded += [(self.chosen, kind)] * self.many
                    self.rounds.append(self.many)
                    self.chosen *= 2
                elif self.many and self.night == "window":
                    self.window = (self.many * self.chosen, kind)
                elif self.many:
                    self.asked = (self.many * self.chosen, kind)
                else:
                    self.window = (self.chosen, kind)
            elif self.many:
                self.many = max(1, min(self.many + {"-1": -1, "+10": 10, "+1": 1}[button], self.there(), self.selects))
            elif button == "more" and not self.alone:
                self.many = 1
            return True
        if self.listed and self.filtering and 0.4 < x < 0.79 and 0.09 < y < 0.62:
            hit = [name for name, at in FILTERS.items() if abs(x - at[0]) < 0.05 and abs(y - at[1]) < 0.03]
            assert hit, "pressed beside the filters"
            self.filters ^= set(hit)
            self.scroll = min(self.scroll, self.end())
            return True
        if self.listed and abs(x - 0.764) < 0.02 and y < 0.06 and self.night:
            self.filtering = not self.filtering
            return True
        assert not self.filtering, "pressed something while the window with the filters is open"
        if self.listed and x > 0.73:
            assert y < 0.89 or self.menu, "pressed a tab below the Build list"
            if x > 0.97 and y < 0.06:
                self.listed = False
            elif self.menu:
                self.tap_card(x, y)
                return True
            for name, price, at in self.rows():
                if abs(y - at) < 0.03 and 0.1 < y < 0.87:
                    assert name.startswith("Wall"), f"pressed {name}"
                    assert not self.many, "the walls from before are still selected"
                    self.chosen = price
                    self.hides_drop -= 1
            return True
        if x > 0.9 and y > 0.84:
            self.listed, self.scroll = True, 0
            self.opened.append(self.page)
            return True
        assert not (x > 0.8 and y < 0.25), "pressed beside the storages: that is the way to the gem shop"
        if y < 0.7:
            self.chosen = self.many = None
        if x < 0.075 and abs(y - 0.63) < 0.05:
            self.state = "war"
            return True
        for kind, at_x, at_y in self.mines:
            if abs(x - at_x) < 0.011 and abs(y - at_y) < 0.018:
                self.bubble_taps.append(kind)
                emptied = [m for m in self.mines if m[0] == kind and (not self.one_by_one or m[1:] == (at_x, at_y))]
                if kind not in self.full:
                    self.mines = [m for m in self.mines if m not in emptied]
                    self.have[kind] = self.have.get(kind, 0) + IN_MINE * len(emptied)
                return True
        return False

    def drag(self, start, end, quick=False):
        self.my_turn()
        self.quick += quick
        if self.state == "builder base":
            self.upper = self.zooms > 0 and end[1] - start[1] > 0.4
            return
        if self.state in ("scout", "battle"):
            self.camera = min(0.05, max(-self.reach, self.camera + end[1] - start[1]))
            return
        assert self.listed and start[0] > 0.73 and end[0] > 0.73, "dragged the village"
        self.scroll = max(0, min(self.scroll + start[1] - end[1], self.end()))
        if self.closes:
            self.closes, self.listed = self.closes - 1, False

    def drop(self, x, y):
        y -= self.camera
        if self.blocked == "all" or (self.blocked == "side" and x < 0.5 and y < 0.45):
            return
        k = self.selected
        if k is None:
            return
        if k in "QWER":
            self.heroes.add(k)
        elif k.isdigit() and self.troops[int(k) - 1] > 0:
            self.troops[int(k) - 1] -= 1
            self.dropped.append((x, y))
        elif k in "AS" and self.spells["AS".index(k)] > 0:
            self.spells["AS".index(k)] -= 1
            self.casts.append((x, y, min(np.hypot((x - fx) / 0.011, (y - fy) / 0.0144) for fx, fy in self.front())))
        else:
            return
        self.landed += 1
        if self.state == "scout":
            self.state, self.begun = "battle", self.now
            self.attacked.append(self.bases[self.base % len(self.bases)])

    def key(self, k):
        self.my_turn()
        if k == "back" and self.letter:
            self.letter = False
        elif k == "back" and self.missing:
            self.missing = None
        elif k == "back" and self.placing:
            self.placing = False
        elif k == "back" and self.state == "home":
            self.state = "quit"
        elif k == "back" and self.state == "raid x":
            pass
        elif k == "back" and self.state == "surprise":
            if self.surprise["way"] == "back":
                self.next_surprise()
        elif k == "back" and self.state in ("offer", "raid"):
            self.state, self.bonus = "home", None
        elif k == "back":
            self.state, self.hangs, self.home_at, self.war = "home", False, self.now, None
        if self.state not in ("scout", "battle") or self.deaf:
            return
        if k in self.heroes:
            self.abilities += 1
        elif k in "QWERAS" or (k.isdigit() and int(k) <= len(self.troops)):
            self.selected = k

    def next_surprise(self):
        self.surprise = self.surprise.get("then")
        if not self.surprise:
            self.state, self.home_at = "home", self.now

    def zoom_out(self):
        self.my_turn()
        self.zooms += 1

    def front(self):
        """Where the troops are: they walk from where they were dropped to the middle, in a minute."""
        part = min(1, (self.now - self.begun) / 60)
        return [(x + (0.5 - x) * part, y + (0.42 - y) * part) for x, y in self.dropped[::len(self.dropped) // 6 or 1]]

    def grab(self):
        self.seen()
        if self.now < self.late:
            return self.picture
        im = Image.new("RGB", (W, H), (70, 110, 50))
        d = ImageDraw.Draw(im)

        texts = []

        def text(s, x, y, size=26, colour=(255, 255, 255)):
            font = font_of(size)
            d.text((x, y), s, colour, font, "mm", stroke_width=2, stroke_fill=(0, 0, 0), align="center")
            box = tuple(map(int, d.textbbox((x, y), s, font, "mm")))
            texts.append((s, box, im.crop(box)))

        def finish():
            """The picture. Its words are those that nothing was drawn over."""
            self.words = []
            for s, box, before in texts:
                if im.crop(box).tobytes() == before.tobytes():
                    lines, (x0, y0, x1, y1) = s.split("\n"), box
                    self.words += [Word(line, (x0 + x1) / 2 / W, (y0 + (y1 - y0) * (i + 0.5) / len(lines)) / H, (x1 - x0) / W)
                                   for i, line in enumerate(lines)]
            self.picture = cv2.cvtColor(np.asarray(im), cv2.COLOR_RGB2BGR)
            if self.now < self.late + self.slides:              # the page comes in from the right
                by = int(W / 2 * (self.late + self.slides - self.now) / self.slides)
                self.picture = np.roll(self.picture, by, 1).copy()
                self.words = [Word(w.text, w.x + by / W, w.y, w.w) for w in self.words if w.x + by / W < 1]
            return self.picture

        def column(values, x, y, step, size=22, sign=""):
            for i, v in enumerate(values):
                text(sign + f"{v:,}".replace(",", " "), x, y + step * i, size)

        def red_x(x, y, size):                      # as in the game: a pale shine on its upper half
            d.rectangle((x - size / 2, y - size / 2, x + size / 2, y + size / 2), (220, 25, 30))
            d.rectangle((x - size * 0.38, y - size * 0.38, x + size * 0.38, y + size * 0.02), (215, 130, 130))
            text("X", x, y, size * 0.7)

        def counters(numbers, x, keys, colour):
            """The cards on the troop bar. The chosen one is a little higher and has a white frame."""
            for i, (n, key) in enumerate(zip(numbers, keys)):
                words, end, up = f"x{n}", x + 82 * i, 6 * (key == self.selected)
                d.rectangle((end - 66, 615 - up, end + 8, 709 - up), colour if n else (52, 52, 52),
                            (255, 255, 255) if up else (20, 20, 20), 2)
                if n and not up:                    # a light line above the number
                    d.rectangle((end - 64, 617, end - 4, 618), (232, 232, 232))
                text(words, end - d.textlength(words, font_of(20)) / 2, 627 - up, 20,
                     (255, 255, 255) if n else (140, 140, 140))

        base = self.bases[self.base % len(self.bases)]
        if self.now < self.dark_until:
            return finish()
        if self.now < self.clouds:
            text(*BUTTONS["cancel"], 18)
            return finish()
        if self.placing:                            # only the building, with a tick and a cross beside it
            text("New!", 640, 300)
            return finish()
        cooling = self.state == "menu" and self.now < self.lost_at + self.cooldown
        if cooling:
            text(f"Attack available in: {self.lost_at + self.cooldown - self.now:.0f}s", 164, 488, 18)
        for name in {"popup": ["confirm"], "bonus": ["home", "claim"], "offer": ["home", "buy"], "daily": ["home"], "raid": [], "raid x": [], "surprise": [], "quit": ["confirm", "stay"], "confirm": ["battle", "confirm"], "offline": [self.behind, "offline"], "war": ["war"] if self.war != "nameless" else [],
                     "menu": ["ranked"] if cooling else ["ranked", "menu"], "glow": []}.get(self.state, [self.state]):
            text(*(("Claim Reward", 640, 617) if name == "results" and self.event else BUTTONS[name]))
        def price(amount, kind, x, y, size=22, coin=0, colour=(255, 255, 255), coin_size=0):
            """Centred on x, with its coin right behind it; or up to a coin that has its own place."""
            words, large = f"{amount:,}".replace(",", " "), coin_size or size * 0.8
            half = d.textlength(words, font_of(size)) / 2
            text(words, coin - 6 - half if coin else x, y, size, colour)
            edge = coin or x + half + 4
            d.ellipse((edge, y - large / 2, edge + large, y + large / 2), COLOURS[kind], (0, 0, 0))

        def on_button(amount, kind, x):
            """The price at the top of a button, with its coin in the middle of it, and small enough to fit."""
            size = 15
            while d.textlength(f"{amount:,}", font_of(size)) + 4 + size * 0.8 > 90:
                size -= 1
            price(amount, kind, x - 2 - size * 0.4, 547, size)

        if self.state == "builder base":
            text("0/7", 66, 583, 22)
            text("Build", 1211, 690)
        if self.state == "home":
            if self.now >= self.home_at + self.slow:
                shown = [self.have["gold"], self.have["elixir"], self.other["dark elixir"], 1660]
                if self.menu and self.listed and self.page == EQUIPMENT:    # the ores have their place there, and then it counts up
                    shown[:3], self.ores_at = [self.other[ore] for ore in ("shiny ore", "glowy ore", "starry ore")], self.now
                elif self.now - self.ores_at < 3:
                    shown[:3] = [int(much * (self.now - self.ores_at) / 3) for much in shown[:3]]
                if self.glint and not self.missing:
                    self.glint, shown[0] = self.glint - 1, shown[0] * 10 + 4
                for i, n in enumerate(shown):               # right beside the coin, which looks like a 0
                    words, edge, y = f"{n:,}".replace(",", " "), (0.689 if self.listed else 0.959) * W, 32 + 40.5 * i
                    full = edge + 24 - min(1, n / (self.most or 24_000_000)) * 203.5        # the bar behind it fills from the right
                    d.rectangle((edge - 178, y - 14, edge + 12, y + 14), (104, 128, 92), (0, 0, 0))
                    d.rectangle((min(full, edge + 12), y - 14, edge + 12, y + 14), ((214, 170, 20), (190, 40, 210), (60, 30, 90), (90, 90, 90))[i % 4])
                    text(words, edge - d.textlength(words, font_of(22)) / 2, y, 22)
                    text("0", edge + 0.0185 * W, y, 30, (255, 212, 40))
                text(f"{self.builders + bool(self.helper)}/6", 1186, 581, 22)
                text(self.laboratory(), 1236, 581, 22)
            text("Build", 1211, 690)
            for level, name in self.players[len(self.attacked):][:1] or self.players[-1:]:
                text(str(level), 32, 35, 20)
                text(name, 100 + d.textlength(name, font_of(20)) / 2, 58, 20)
                text("Our Clan", 134, 78, 16)
            for kind, x, y in [*self.mines, ("gold", 0.045, 0.63)]:         # the last one is the button of the clan war
                x, y = x * W, y * H
                box = (240, 90, 40) if kind in self.full else (196, 192, 168)
                d.polygon(((x - 7, y + 11), (x + 7, y + 11), (x, y + 19)), box, (0, 0, 0), 2)
                d.rounded_rectangle((x - 15, y - 14, x + 15, y + 13), 5, box, (0, 0, 0), 2)
                d.rectangle((x - 4, y + 10, x + 4, y + 14), box)
                d.ellipse((x - 9, y - 9, x + 8, y + 8), {**COLOURS, "dark elixir": (45, 38, 55)}[kind], (0, 0, 0))
        if self.chosen and self.state == "home" and not self.listed:
            title = "Wall (Level 15)" + f"x {self.many}" * bool(self.many)
            text(title.replace("5)x ", "S)x!") if self.smeared else title, 640, 514)
            labels = {"-1": "Remove\nWall", "+10": "Add Wall", "+1": "Add Wall", "info": "Info", "row": "Select\nRow",
                      "more": "Upgrade\nMore"}
            for button, at in self.bar():
                d.rectangle(((at - 0.036) * W, 0.74 * H, (at + 0.036) * W, 0.865 * H), (120, 112, 96), (30, 30, 30))
                text(labels.get(button, "Upgrade"), at * W, 604, 15 if "\n" in labels.get(button, "") else 18)
                if button in ("gold", "elixir"):
                    on_button(self.chosen * (self.many or 1), button, at * W)
                if button == "more":                                                    # its picture, no price
                    d.rectangle(((at + 0.003) * W, 0.745 * H, (at + 0.023) * W, 0.775 * H), COLOURS["gold"])
            d.rectangle((0.74 * W, 0.74 * H, 0.76 * W, 0.8 * H), (235, 165, 40))        # golden walls beside the buttons
        tools = d, text, price, red_x, font_of, W, H
        if self.listed and self.menu and self.state == "home":
            d.rectangle((0.73 * W, 0, W, H), (110, 95, 85))
            self.draw_menu(*tools)
            if not self.asking:                                 # behind that window, all is dark
                red_x(0.984 * W, 0.032 * H, 31)
        elif self.listed and self.state == "home":
            d.rectangle((0.73 * W, 0, W, H), (110, 95, 85))
            for name, amount, y in self.rows():
                if name == "Filtered" and 0.06 < y < 0.87:
                    d.rectangle((0.74 * W, (y - 0.02) * H, 0.985 * W, (y + 0.02) * H), (226, 159, 25))
                    text(name, 0.868 * W, y * H, 20)
                elif 0.06 < y < 0.87:
                    text("10", 0.745 * W, y * H, 16)            # its level, beside the elixir for the row at the top
                    text(name, 0.83 * W, y * H, 20)
                    if amount:
                        price(amount, "gold", 0, y * H + 20, 16, coin=0.981 * W)
            d.rectangle((0.73 * W, 0, W, 0.08 * H), (110, 95, 85))
            text(self.menu_title, 0.87 * W, 23, 22)
            red_x(0.984 * W, 0.032 * H, 31)
            if self.filtering:
                d.rectangle((0.406 * W, 0.095 * H, 0.788 * W, 0.615 * H), (225, 220, 210))
                for title, x, y in (("Resource", 0.465, 0.14), ("Type", 0.444, 0.275), ("Sorting", 0.456, 0.484)):
                    text(title, x * W, y * H, 20)
                for name, (x, y) in {**FILTERS, "Cost Max": (0.477, 0.544), "Cost Min": (0.597, 0.544)}.items():
                    d.rectangle(((x - 0.055) * W, (y - 0.03) * H, (x + 0.055) * W, (y + 0.03) * H),
                                (252, 199, 54) if name in self.filters or name == "Cost Max" else (112, 82, 54))
                    if name in COLOURS:
                        d.ellipse((x * W - 9, y * H - 9, x * W + 9, y * H + 9), COLOURS[name], (0, 0, 0))
                    else:
                        text(name, x * W, y * H, 18)
        if self.asking:
            self.draw_window(*tools)
        if self.raised and not self.listed:
            self.draw_picked(*tools)
        if self.window and self.night:
            amount, kind = self.window
            d.rectangle((0.2 * W, 0.09 * H, 0.8 * W, 0.9 * H), (225, 220, 210))
            text("Upgrade to level 5?", 0.478 * W, 0.137 * H)
            red_x(0.782 * W, 0.137 * H, 40)
            text("Wall", 0.322 * W, 0.222 * H, 20)
            text("Hitpoints: 1 600+300", 0.579 * W, 0.237 * H, 18)
            text("Upgrade time", 0.271 * W, 0.425 * H, 18)
            text("None", 0.271 * W, 0.459 * H, 18)
            d.rectangle((0.42 * W, 0.77 * H, 0.585 * W, 0.86 * H), (130, 210, 60))
            text(f"{amount:,}".replace(",", " "), 0.487 * W, 0.813 * H, 28)
            d.ellipse((0.547 * W, 0.79 * H, 0.571 * W, 0.837 * H), COLOURS[kind], (0, 0, 0))
        elif self.window:
            amount, kind = self.window
            d.rectangle((0.12 * W, 0.03 * H, 0.88 * W, 0.95 * H), (225, 220, 210))
            text("Upgrade Wall to Level 16?" if kind != "gems" else "Hire the Goblin Builder?", 0.5 * W, 49)
            red_x(0.884 * W, 0.0775 * H, 55)
            d.rectangle((0.63 * W, 0.8 * H, 0.77 * W, 0.92 * H), (130, 210, 60))
            text("Confirm", 0.70 * W, 0.833 * H)
            if self.sale:                                       # the new price is as yellow as a coin
                text(f"{amount:,}".replace(",", " "), 0.685 * W, 0.8696 * H, 27, (255, 226, 40))
                text(f"{2 * amount:,}".replace(",", " "), 0.686 * W, 0.9014 * H, 24, (255, 60, 50))
                d.line((0.645 * W, 0.902 * H, 0.727 * W, 0.902 * H), (224, 9, 10), 2)
            else:
                text(f"{25 if kind == "gems" else amount:,}".replace(",", " "), 0.685 * W, 0.887 * H, 28)
            d.ellipse((0.747 * W, 0.863 * H, 0.773 * W, 0.91 * H), COLOURS[kind], (0, 0, 0))
        if self.asked:
            amount, kind = self.asked
            d.rectangle((0.3 * W, 0.3 * H, 0.7 * W, 0.68 * H), (225, 220, 210))
            text("Upgrade Walls", 0.502 * W, 0.34 * H)
            text("Do you really want to upgrade the selected", 0.501 * W, 0.442 * H, 20)
            text(f"Walls For {25 if kind == "gems" else amount} {kind.title()}?", 0.501 * W, 0.476 * H, 20)
            text("Cancel", 0.409 * W, 0.617 * H)
            text("Okay", 0.593 * W, 0.619 * H)
        if self.state == "bonus":
            text("Star Bonus received!", 640, 150, 30)
        if self.state == "offer":
            text("Only today: $4.99", 640, 300)
        if self.state == "quit":
            text("Do you want to quit the game?", 640, 300)
        if self.state == "confirm":
            text("Do you really want to end the battle?", 640, 300)
        if self.state == "army" and self.castle:                    # green while something is missing in the castle
            full = self.castle == "full" or bool(self.requests and self.now < self.requests[-1] + 240)
            for at in (0.8, 0.889):
                d.rectangle(((at - 0.04) * W, 0.742 * H, (at + 0.04) * W, 0.808 * H), (177, 177, 177) if full else (147, 200, 105))
            if self.castle == "waits":
                text("9m 30s", 0.889 * W, 0.72 * H, 18)
        if self.state in ("raid", "raid x"):
            for words, x, y in (("Raid Weekend Results!", 0.5, 0.09), ("You were Rewarded", 0.49, 0.15), ("Offensive Reward:", 0.3, 0.36),
                                ("Total Attacks:", 0.23, 0.67), ("Back", 0.24, 0.87), ("Next", 0.79, 0.87)):
                text(words, x * W, y * H, 22)
            red_x(0.83 * W, 0.09 * H, 31)
        if self.state == "daily":
            text("Daily Reward!", 640, 103, 36)
            text("Log in daily to collect rewards!", 640, 160, 20)
            for number in range(6):
                text("Claimed", (0.3 + 0.135 * (number % 4)) * W, (0.45 + 0.261 * (number // 4)) * H, 18)
            text("Claimed" if self.claimed else "Claim", 0.706 * W, 0.711 * H, 22)
        if self.letter:
            d.rectangle((0.3 * W, 0.3 * H, 0.7 * W, 0.68 * H), (225, 220, 210))
            text("Request Reinforcements", 0.5 * W, 0.34 * H)
            text({"send": "Send", "gems": "Ask again now for 10 gems?"}.get(self.castle, "Something new"), 0.6 * W, 0.6 * H, 20)
        if self.state == "war":
            text("Clan Wars", 643, 283, 40)
            text("Battle clan versus clan for glory, bonus\nloot and Clan XP!", 643, 365, 18)
            text("Your clan Ready? Take them to war!", 643, 443, 20)
            text("Send War\nSign-up", 534, 544)
            text("Start War!", 801, 543)
        if self.state == "surprise":
            d.rectangle((0.2 * W, 0.15 * H, 0.8 * W, 0.9 * H), (120, 60, 160))
            for n, line in enumerate(self.surprise["words"]):
                text(line, self.surprise.get("x", 0.5) * W, (self.surprise.get("y", 0.3) + self.surprise.get("step", 0.12) * n) * H, self.surprise.get("size", 24))
            if self.surprise.get("village"):
                text(*BUTTONS["home"])
            if self.surprise["way"] == "x":
                red_x(0.72 * W, 0.21 * H, 40)
        if self.state in ("popup", "offline"):
            text(self.shown if self.state == "popup" else self.why, 640, 300)
        if self.state == "menu":
            text("Battle", 164, 440)
            text("Ranked Battle", 465, 440)
        if self.state == "results":
            text("You got:", 614, 290)
            column([*(int(v * self.taken) * (3 if self.triple else 1) for v in base), 5596], 614, 330, 48)
            column([*BONUS, 1640], 960, 330, 48, sign="+")
            if self.smudge:
                self.smudge -= 1
                text("70", 720, 378, 22)
        if self.state in ("scout", "battle", "confirm"):
            if self.rival:
                text(self.rival, 110, 23, 18)
            text(self.label, 100, 72, 18)
            for i in range(3 if self.triple else 0):
                text("3x", 0.15 * W, 95 + 32 * i, 18)
            column([*(int(v * (1 - self.taken)) for v in base), 1234], 95, 95, 32)
            if self.state != "scout":
                text("Overall Damage", 0.926 * W, 545, 18)
                text(f"{self.wrecked:.0f}%", 0.966 * W, 569, 20)
            up = self.camera * H
            for x, y, wide, high, light in PATCHES if self.state != "confirm" else ():
                if 0.1 * H < y + up and y + high + up < 0.72 * H:
                    d.rectangle((x, y + up, x + wide, y + high + up), (70 + light, 110 + light, 50 + light))
            for x, y in self.globes:
                d.ellipse((x * W - 16, y * H - 14 + up, x * W + 16, y * H + 14 + up), COLOURS["elixir"])
            for x, y in self.front() if self.state == "battle" and self.taken < 0.8 else ():
                x, y = round(x * W) - 9, round((y - 0.035) * H + up)    # a health bar above each group of troops
                if y < 0.8 * H:
                    d.rectangle((x, y, x + 17, y + 4), (80, 230, 40), (20, 20, 20))
            counters(self.troops, 246, "123456789", (70, 130, 60))
            counters(self.spells, 246 + 82 * (len(self.troops) + self.between), "AS", (96, 74, 200))
        if self.offer:
            text("Pick a Reward!", 640, 122)
            text("Full!", 0.26 * W, 268, 18)
            text("171 686", 640, 406)
            for card, at in CARDS.items():
                text(card, at * W, 464)
        if self.missing == "goblin":
            d.rectangle((0.16 * W, 0.25 * H, 0.84 * W, 0.7 * H), (225, 220, 210))
            text("Hey Chief! Looks like your Laboratory is busy, but you\nknow I can research that for ya, right? I'll just need a\n"
                 "few extra Gems for my time!", 0.55 * W, 0.4 * H, 22)
            red_x(0.829 * W, 0.264 * H, 31)
            d.rectangle((0.58 * W, 0.54 * H, 0.74 * W, 0.64 * H), (130, 210, 60))
            price(1, "gems", 0.658 * W, 0.587 * H)
        elif self.missing:
            amount, kind = self.missing
            d.rectangle((0.32 * W, 0.3 * H, 0.68 * W, 0.7 * H), (225, 220, 210))
            text(f"You need more {kind.title()}!", 0.5 * W, 0.335 * H)
            text(f"Buy the missing {amount} {kind.title()}?", 0.5 * W, 0.45 * H, 20)
            red_x(0.67 * W, 0.335 * H, 31)
            d.rectangle((0.42 * W, 0.55 * H, 0.58 * W, 0.65 * H), (130, 210, 60))
            price(424, "gems", 0.5 * W, 0.6 * H)
        return finish()


class QuickReader:
    """Knows the words on the game's last picture, or on a part of it, without OCR."""

    def __init__(self, game):
        self.game = game

    def words(self, image):
        if image is self.game.picture or image.shape[1] > W:            # the last picture, or that enlarged
            return self.game.words
        if image.shape[0] > H:
            return self._with_the_bar(image.shape[0])
        if image.base is None:                      # made for the reader, such as the white alone: only OCR can tell
            return []
        start = image.__array_interface__["data"][0] - self.game.picture.__array_interface__["data"][0]
        assert 0 <= start < W * H * 3, "that is not the last picture"
        (top, left), (high, wide) = divmod(start // 3, W), image.shape[:2]
        found = [Word(w.text, (w.x * W - left) / wide, (w.y * H - top) / high, w.w * W / wide) for w in self.game.words]
        return [w for w in found if 0 < w.x < 1 and 0 < w.y < 1]

    def line(self, image, sure=0.8):
        return " ".join(w.text for w in self.words(image))

    def _with_the_bar(self, high):
        """The last picture, with the halves of its troop bar below it."""
        top, bottom, scale, _, halves = screen._bar_again(H, W)
        found = [Word(w.text, w.x, w.y * H / high, w.w) for w in self.game.words]
        for left, below in halves:
            for w in self.game.words:
                x, y = (w.x * W - left) * scale / W, below + (w.y * H - top) * scale
                if top <= w.y * H < bottom and 0 < x < 1:
                    found.append(Word(w.text, x, y / high, w.w * scale))
        return found
