"""The same as upgrades.py for the Builder Base: the Star Laboratory there, and buildings.

Its Build menu is that of the village. A card can open the window of the village, or only select its building, which then has an
Upgrade button like a wall there, and a window of its own without the name in its title. All of these are understood, and
whatever else comes up is closed again. The hero stays as it is: nobody could say whether it fights while it is upgraded.
"""
from dataclasses import replace

from . import buildlist, screen
from .buildlist import GROUND, KINDS
from .upgrades import NAMES, Upgrades, nice, same_name
from .walls import BAR, TITLE

LAB_TITLE = (0.25, 0.02, 0.75, 0.12)        # the top of the window for a troop in the Star Laboratory
LAB_BUTTON = (0.66, 0.8, 0.84, 0.94)        # and its button


class NightUpgrades(Upgrades):
    NAMES = NAMES | {"lab": "Star Laboratory", "buildings": "Buildings in the Builder Base", "Builders": "Builders in the Builder Base"}
    HEROES = "battle machine", "battle copter"
    LOOKS = "Builder Base: looking for upgrades: "
    LEAST_GOLD = 0                                  # a search costs nothing there
    NIGHT = True

    def __init__(self, bot, builder):
        self.builder, self.paid, self.made = builder, set(), (None, None)
        super().__init__(bot)

    def forget(self) -> None:
        super().forget()
        self.selected = False                       # a building can be selected in the village. A drag would move it

    @property
    def cfg(self):
        """The player's settings for this base, by the names that they have in the village."""
        cfg = self.bot.cfg
        if self.made[0] is not cfg:
            self.made = cfg, replace(cfg, heroes=False, pets=False, equipment=False, first="", upgrades_keep=0,
                                     lab=cfg.builder_lab, buildings=cfg.builder_buildings, walls=cfg.builder_walls)
        return self.made[1]

    @property
    def walls(self):
        return self.builder.walls

    @property
    def battles(self) -> int:
        return self.builder.attacks

    @property
    def stored(self) -> tuple[int, int] | None:
        return self.builder.stored

    @stored.setter
    def stored(self, stored) -> None:
        self.builder.stored = stored

    def _dark(self) -> None:
        return None                                 # there are the gems in its place

    def _tell_full(self) -> None:
        pass

    def _room(self) -> dict:
        return {}                                   # what is remembered is about the storages of the village

    def _learn_room(self) -> None:
        pass

    def _never(self, kind) -> bool:
        return kind not in KINDS[:2] or self.builder.is_full(kind)

    def _cards(self, words, ores: bool) -> list[buildlist.Card]:
        return buildlist.cards(self.bot.reader, self.bot.frame, words, night=True)

    def _wanted(self, step, card) -> bool:
        return super()._wanted(step, card) and not self._is_hero(card.name) and set(card.costs) <= set(KINDS[:2])

    def _window_open(self) -> bool:
        return super()._window_open() or screen.night_window_open(self.bot.frame, self.list.read(TITLE)) or self._in_the_lab()

    def _in_the_lab(self) -> bool:
        """The window of the Star Laboratory is open."""
        return screen.lab_window_open(self.bot.frame, self.list.read(LAB_TITLE))

    def _paid(self, step, offer, free) -> bool:
        """The window of the Star Laboratory stays open after that, says what has begun, and hides the storages. If it says something
        else, but asks for nothing any more, it is closed, and then the storages tell."""
        if self._in_the_lab():
            self.doubt = f"{self.NAMES[step]}: the window to upgrade it is still there"
            words = self.list.read()
            begun, pays = screen.lab_begun(self.bot.frame, words), screen.lab_payment(self.bot.frame, words)
            if begun and same_name(begun[0], offer.name):
                for kind, price in offer.costs.items():
                    self.have[kind] = max(0, self.have.get(kind, 0) - price)
                self.stored = self.have["gold"], self.have["elixir"]
                return True
            if not pays and not screen.offers_gems(words):
                self.bot.tap(screen.LAB_X)
            return False
        return super()._paid(step, offer, free)

    def _shown(self, card) -> buildlist.Offer | None:
        """The window that asks, in either way."""
        image = self.bot.frame
        if found := buildlist.offer(self.bot.reader, image, night=True):
            return found
        words = self.list.read()
        if self._in_the_lab():
            (kind, price), = card.costs.items()
            pays = screen.lab_payment(image, words)
            if not pays:                            # small words can be missed on the whole screen
                pays = screen.lab_payment(image, self.list.read(LAB_TITLE) + self.list.read(LAB_BUTTON))
            same = pays and pays[1] == kind and pays[0] <= price and screen.like_price(pays[0], price)    # it has no name to compare
            return buildlist.Offer(card.name, pays[3], {kind: price}, pays[2]) if same else None
        pays, about = screen.night_payment(image, words), screen.night_subject(words)
        if not pays:                                # small words can be missed on the whole screen
            words = [w for w in words if not (0.4 < w.x < 0.62 and 0.76 < w.y < 0.87)] + self.list.read((0.4, 0.76, 0.62, 0.87))
            pays = screen.night_payment(image, words)
        return buildlist.Offer(*about, {pays[1]: pays[0]}, pays[2]) if pays and about else None

    def _offer(self, card) -> buildlist.Offer | None:
        self.selected = True
        if (found := self.list.until(lambda _: self._shown(card), None, 2)) or self._window_open():
            return found or self.list.until(lambda _: self._shown(card), None, 3)
        self.list.close()                           # it covers the buttons of the building
        (kind, price), = card.costs.items()
        button = self.list.until(lambda words: screen.pay_buttons(self.bot.frame, words, price).get(kind), BAR)
        if not button:
            return None
        self.bot.tap(button)
        return self.list.until(lambda _: self._shown(card), None, 5)

    def _start(self, step) -> bool:
        before = dict(self.have)
        started = self.started
        again = super()._start(step)
        if self.started > started:
            self.paid |= {kind for kind in KINDS[:2] if self.have[kind] < before[kind]}
        self._unselect()
        return again

    def _leave(self, step, problem) -> None:
        super()._leave(step, problem)
        if screen.classify(self.list.read()).state in (screen.LOST, screen.BLOCKED):
            self.selected = False                   # nothing is selected any more once the game has loaded again
        self._unselect()

    def _unselect(self) -> None:
        if self.selected:
            self.selected = False
            if screen.offers_gems(self.list.read()):        # that window has a button that takes gems: it is not touched at all
                self.list.close()
                return
            self.bot.tap(GROUND)
            self.bot.wait(0.5)
            self.bot.frame = self.bot.game.grab()

    def _done(self, step, offer) -> str:
        (kind, price), = offer.costs.items()
        return f"Builder Base: started the upgrade of {nice(offer.name)} for {price:,} builder {kind}."
