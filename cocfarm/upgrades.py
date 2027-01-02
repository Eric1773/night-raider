"""Starts upgrades between two attacks: heroes, the laboratory, buildings, pets, and the equipment of the heroes. The player says
what comes first when there is loot for several of them, and walls have their place in that order too, see walls.py.

Gems and hammers are never spent. A card is only tapped if a coin, a drop or an ore stands behind its price, and Confirm is
only pressed in the window of that same upgrade, for the same kind of loot.
"""
import re
import time
from dataclasses import dataclass
from difflib import SequenceMatcher

from . import buildlist, screen
from .buildlist import ARMY, EQUIPMENT, KINDS, PETS, SCROLLS, SIDE, STEP, VILLAGE, Unsure
from .schedule import HOME

USES = {"heroes": KINDS[1:], "lab": KINDS[1:], "buildings": KINDS[:2], "walls": KINDS[:2], "pets": KINDS[1:]}  # the loot they take
PAGES = {"heroes": VILLAGE, "lab": ARMY, "buildings": VILLAGE, "pets": PETS, "equipment": EQUIPMENT}
NAMES = {"heroes": "Heroes", "lab": "Laboratory", "buildings": "Buildings", "pets": "Pets", "equipment": "Equipment"}
WORKERS = {"heroes": "builders", "lab": "laboratory", "buildings": "builders", "pets": "pet house"}
HEROES = "barbarian king", "archer queen", "minion prince", "grand warden", "royal champion", "dragon duke"
AGAIN = 20                  # battles until it looks through a page again, although nothing that it knows of has changed
FULL = 5                    # battles that bring no more of a kind of loot: its storage is full
SAME = 3                    # the same after so many battles, to the last digit
BRIM = 0.975                # of its bar at the top right, which is the same in both bases: less room than half a battle brings
LITTLE = 0.05               # with less than that in it, its bar says nothing about how much the storage holds
HEAVY = 0.8                 # so much of it, and it gets spent before the other loot
NEARLY = 0.975              # of what a storage holds, and it counts as full
DAY = 24 * 3600
ONE_AT_WORK = "lab", "pets"  # they do one upgrade at a time
COUNTS = 8                  # looks until the numbers of the storages stand still
TRIES, PAUSE = 3, 10        # after so many problems in a row it leaves the upgrades alone, for so many battles


@dataclass
class Look:
    """What there was on a page when nothing there could be started."""
    visit: int
    free: int                       # how many there were to do the work
    prices: dict[str, int]          # the lowest one in each kind of loot
    budget: dict[str, int]          # and what there was to spend
    waits: bool = False             # for what the player wants first, so nobody has looked at the rest


def letters(name: str) -> str:
    """The name on a card or a window without its spaces, and without how many there are: "Air Bomb x 4". In the game's font a
    letter can look like a digit or like another letter."""
    return re.sub(r" ?x ?\d+$|[^a-z0-9]", "", name).translate(str.maketrans("5081l", "sobii"))


def same_name(one: str, other: str, alike: float = 0.75) -> bool:
    return SequenceMatcher(None, letters(one), letters(other), autojunk=False).ratio() > alike


def is_town_hall(name: str) -> bool:
    """The Town Hall, also if two of its letters are misread, or something that belongs to it, such as its weapon. And the Builder
    Hall, which has the same place in the Builder Base. The Builder's Hut is not much different, so there only one may be."""
    return same_name(name, "town hall", 0.7) or same_name(name, "builder hall", 0.88) \
        or any(letters(hall) in letters(name) for hall in ("town hall", "builder hall"))


def nice(name: str) -> str:
    """With capital letters: "Builder's Hut", "L.A.S.S.I"."""
    return re.sub(r"(?<![a-z'’])[a-z]", lambda first: first[0].upper(), name)


def in_words(costs: dict[str, int]) -> str:
    return " and ".join(f"{amount:,} {kind}" for kind, amount in costs.items())


class Upgrades:
    """Those of the village. night_upgrades.py has what is different in the Builder Base."""
    NAMES, HEROES = NAMES, HEROES
    LOOKS = "Looking for upgrades: "            # how that message begins
    LEAST_GOLD = buildlist.SEARCHES             # stays there whatever the player has set
    NIGHT = False                               # the menu of the Builder Base has other tabs

    def __init__(self, bot):
        self.bot, self.list, self.started = bot, bot.list, 0
        self.forget()

    # What the two bases do not have in common.
    @property
    def walls(self):
        return self.bot.walls

    @property
    def battles(self) -> int:
        return self.bot.attacks

    @property
    def stored(self) -> tuple[int, int] | None:
        """Gold and elixir in the storages, as last read, or after a payment."""
        return self.bot.stored

    @stored.setter
    def stored(self, stored) -> None:
        self.bot.stored = stored

    def _dark(self) -> int | None:
        return screen.read_dark(self.bot.reader, self.bot.frame)

    def _never(self, kind) -> bool:
        """There will never be more of it: its storage is full."""
        return self.still[kind] >= FULL

    def _window_open(self) -> bool:
        return screen.window_open(self.bot.frame)

    def _cards(self, words, ores: bool) -> list[buildlist.Card]:
        return buildlist.cards(self.bot.reader, self.bot.frame, words, ores)

    def _offer(self, card) -> buildlist.Offer | None:
        """The window about this card, after a tap on it."""
        return self.list.until(lambda _: buildlist.offer(self.bot.reader, self.bot.frame), None, 5)

    def _done(self, step, offer) -> str:
        return f"{"Upgraded the equipment" if step == "equipment" else "Started the upgrade of"} " \
               f"{nice(offer.name)} for {in_words(offer.costs)}."

    def forget(self) -> None:
        """This is another village than before, or the first one."""
        self.looks: dict[str, Look] = {}
        self.list.jobs = {}
        self.missing = {}                   # {page that this village does not have yet: the visit from which on it looks again}
        self.avoid: dict[str, int] = {}     # upgrades that went wrong, and the visit from which on it tries them again
        self.trying = ""                    # the one that it is about to start
        self.visits = self.failures = self.pause = 0
        self.looked = 0.0                   # the time of the last visit
        self.peak = 0, 0                    # the most gold and elixir that there was at one
        self.holds = [(0, 0), (0, 0)]               # (how full it was, what the whole storage holds by that) of gold and elixir
        self.brim = set()                           # of what its bar is full
        self.hired = self.builders = 0              # for an account that it does not know, the same as `goblin` there. And how many there are
        self.at_step = "buildings"                  # what it is looking for
        self.working = {}                           # {laboratory or pet house: the visit in which it started something there}
        self.idle = {}                              # {page: how many are free there, counted along in case that nobody can read it}
        self.unread = set()                         # what is being upgraded, but nobody can read how long
        self.told = {}
        self.only = ()                              # while it looks for upgrades that cost one of these kinds of loot
        self.spilled = {}                           # {page: the visit of the last such look, and how many were free}
        self.have = dict.fromkeys(KINDS, 0)
        self.still = dict.fromkeys(KINDS, 0)        # battles in a row that brought no more of it
        self.same = dict.fromkeys(KINDS, 0)         # and after which there was exactly as much
        self.counted = None                         # how many battles there had been at the last count
        self.dark = False                           # it could read how much dark elixir there is
        self.saved = dict.fromkeys(KINDS, 0)        # for upgrades that come first and cannot be paid yet

    @property
    def cfg(self):
        return self.bot.cfg

    def visit(self, stored, last_look: bool) -> bool | None:
        """Called on the village screen with (gold, elixir) in the storages. Starts what can be paid, in the player's order.
        True if it did anything, None if it has to look at the village again: see walls.py."""
        steps = [step for step in [*self.cfg.order.split(), "equipment"] if getattr(self.cfg, step)]
        self.looked = time.time() if stored is not None else self.looked
        ready = stored is not None and not self.bot.stranger and not self.pause
        self.pause, self.visits = max(0, self.pause - 1), self.visits + 1
        bought = self.started + self.walls.built
        if stored:
            self.peak = tuple(map(max, self.peak, stored))
            bars = screen.night_bars(self.bot.frame)
            self.brim = {kind for kind, part in zip(KINDS, bars) if part and part >= BRIM}
            for n, (much, part) in enumerate(zip(stored, bars)):        # the fuller it is, the more exact this gets
                if part and much and part > max(LITTLE, self.holds[n][0]):
                    self.holds[n] = part, much if part >= BRIM else round(much / part)
            before, dark = self.have, self._dark()
            self.have, self.dark = dict(zip(KINDS, (*stored, dark or 0))), dark is not None
            if self.counted != self.battles:                # else this is another look after the same battle
                self.counted = self.battles
                self.still = {kind: (self.still[kind] + 1) * (self.have[kind] <= before[kind]) for kind in KINDS}
                self.same = {kind: (self.same[kind] + 1) * (self.have[kind] == before[kind] > 0) for kind in KINDS}
                self._learn_room()
                self._tell_full()
            else:                                           # the player can have spent some
                self.same = {kind: self.same[kind] * (self.have[kind] >= before[kind]) for kind in KINDS}
        self.saved, done, had_walls = dict.fromkeys(KINDS, 0), False, not self.walls.finished
        try:
            if ready:
                done = self._spill(steps)
            for step in steps:
                if step == "walls" and self.bot.notes.saving:
                    continue
                if step == "walls":
                    self._close()
                    walls = self.walls.visit(self.stored if done else stored, last_look, self._left_by_walls())
                    if walls is None:
                        return None
                    done = done or walls
                elif ready and self.visits >= self.missing.get(step, 0):
                    done = self._visit(step) or done
            if ready and had_walls and self.walls.finished:     # now the last builder can work too, and not only after a battle
                self.bot.wait(0.5)
                self.bot.frame = self.bot.game.grab()
                spilled = self._spill(steps)                    # each run finds out again that no wall is left
                done = done or spilled
                for step in steps:
                    done = WORKERS.get(step) == "builders" and self._visit(step) or done
        except Unsure as problem:                           # the rest has time until after the next battle
            self._leave(self.at_step, problem)
            return True
        finally:
            if self.started + self.walls.built > bought:
                self.same, self.brim = dict.fromkeys(KINDS, 0), set()       # there is room again
                self.have |= {kind: min(self.have[kind], much) for kind, much in zip(KINDS, self.stored or ()) if much is not None}
        self._close()
        return done

    def _spill(self, steps) -> bool:
        """The storage of one kind of loot is full, and the other one is not: what costs that kind gets a builder first, before one
        goes to something for the other kind and all further loot of this one is lost. Walls would take it, too. With both full, that is
        so for dark elixir, too: heroes come first as always, but one after the other, and a building between them."""
        full = [kind for kind in KINDS[:2] if self._heavy(kind)]
        if not full or self.cfg.first.strip() or "walls" in steps and not self.walls.finished:
            return False
        if len(full) == 2 and ("heroes" not in steps or not self._hero_at_work()):
            return False
        for step in steps:
            if WORKERS.get(step) != "builders" or not {*full} & {*USES[step]} or len(full) == 2 and step == "heroes" or self.visits < self.missing.get(step, 0):
                continue
            free, (last, had) = self._free(step), self.spilled.get(step, (-AGAIN, 0))
            if not free or free < 1 or self.visits - last < AGAIN and free <= had:
                continue
            self.spilled[step], look = (self.visits, free), self.looks.get(step)
            self.bot.log(f"{self.LOOKS}{NAMES[step].lower()} for {" or ".join(full)}, because {"its storage is" if len(full) == 1 else "both storages are"}"
                         f"{"" if all(map(self.full, full)) else " nearly"} full.")
            last = self.bot.account.spent if self.bot.account and not self.bot.stranger else ""
            turn = [kind for kind in full if kind != last]
            try:
                self.only = turn or full                    # with both full, they take turns: else one of them stays full for days
                started = self._start(step)
                if not started and turn and turn != full:
                    self.only = full
                    started = self._start(step)
            finally:
                self.only = ()
                self.looks.pop(step, None)                  # it has looked at one kind of loot only
                if look:
                    self.looks[step] = look
            if started:
                self.brim -= {*full}
                return True
        return False

    def _start_with(self, step, kinds) -> bool:
        """Start an upgrade that costs this kind of loot, because its storage is full. True if one was started."""
        before, look, self.only = self.started, self.looks.get(step), kinds
        self.bot.log(f"{self.LOOKS}{NAMES[step].lower()} for {" or ".join(kinds)}, because its storage is"
                     f"{"" if all(map(self.full, kinds)) else " nearly"} full.")
        try:
            self._start(step)
        finally:
            self.only = ()
            self.looks.pop(step, None)                      # it has looked at one kind of loot only
            if look:
                self.looks[step] = look
        if self.started > before:
            self.brim -= {*kinds}
        return self.started > before

    def _hero_at_work(self) -> bool:
        """One of the heroes is being upgraded, or was at the last look at the Build menu and is done since then: with a single builder
        for all of it, the next one would always be a hero again."""
        note = self.bot.account.notes.get(HOME) if self.bot.account and not self.bot.stranger else None
        return any(done > time.time() - DAY and self._is_hero(name) for name, done in [*(note or {"jobs": ()})["jobs"], *self.list.jobs.items()])

    def _leave(self, step, problem) -> None:
        """Something is not as it should be. Go back to the village."""
        seen = screen.classify(self.list.read())
        if seen.state in (screen.LOST, screen.BLOCKED) and seen.reason != screen.MONEY:
            return                                          # a message came up, for example that it is open on another device
        self.failures += 1
        if self.trying:
            self.avoid[self.trying] = self.visits + AGAIN
        self.bot.keep_picture("upgrades_problem.png", self.bot.frame)
        if self.failures == TRIES:
            self.failures, self.pause = 0, PAUSE
        self.bot.log(f"{self.NAMES[step]}: I stopped here, because {problem}"
                     + f" I will look at upgrades again after {PAUSE} more battles." * bool(self.pause))
        if not self._close() and seen.state == screen.UNKNOWN:
            self.bot.press("back")                          # a new building waits for its place, for example, or the goblin asks for
            self.bot.wait(1)                                # gems: then the menu is still open behind his window
            self.bot.frame = self.bot.game.grab()
            self._close()

    def _visit(self, step) -> bool:
        """Start what can be paid of this kind, one after the other. True if it looked through its page."""
        self.at_step = step
        free, last = self._free(step), self.looks.get(step)
        if step != "pets" and free is None:
            self.bot.trace(f"{self.NAMES[step]}: I cannot read how many are free to do the work.")
            return False
        if step in self.working:                            # it has just started one there: a counter that says something else is misread
            if free == 0:
                del self.working[step]
            elif self.visits - self.working[step] < AGAIN:
                return False
        finished = last and free is not None and free > last.free
        if last and free is not None:
            last.free = free
        if free is not None and free < 1:
            self._busy(step)
            return False
        if last and not finished and not self._worth_a_look(last):
            self._save_for(step)
            return False
        self.idle[step] = 1 if free is None else free
        if step == "lab" and not self.NIGHT and not self.cfg.first.strip() and self._heavy("elixir") and self._start_with(step, ["elixir"]):
            self._save_for(step)
            return True
        self.bot.log(f"{self.LOOKS}{NAMES[step].lower()}.")
        while self._start(step):
            pass
        self._save_for(step)
        return True

    def _start(self, step) -> bool:
        """Start one upgrade. False if none can be paid, or if nobody is free to do it."""
        self.trying, self.at_step = "", step
        card = self._find(step)
        if card is None:
            return False
        self.bot.trace(f"{self.NAMES[step]}: tapping {card}")
        self.trying = card.name
        free, budget = self._free(step), self._budget()
        if (self.idle.get(step, 1) if free is None else free) < 1:
            self.bot.trace(f"{self.NAMES[step]}: nobody is free for {card.name}")       # then the game wants gems for it
            self.trying = ""
            return False
        self.bot.frame = self.bot.game.grab()               # beside the menu, in the village, is the way to the gem shop
        if not screen.list_open(self.bot.frame):
            raise Unsure("the Build menu closed before I could tap a card.")
        self.bot.tap(card.at)
        offer = self._offer(card)
        if not offer:
            raise Unsure(f"the window to upgrade {nice(card.name)} looks different.")
        self.bot.trace(f"{self.NAMES[step]}: the window says {offer}")
        if is_town_hall(offer.name) or not same_name(card.name, offer.name) or set(card.costs) != set(offer.costs):
            raise Unsure(f"I tapped {nice(card.name)}, and the window is about something else.")
        if any(price > budget.get(kind, price) for kind, price in offer.costs.items()):
            self.avoid[card.name] = self.visits + AGAIN     # its price was read wrong on the card
            self._close()
            return True
        self.bot.tap(offer.at)
        if not self.list.until(lambda _: self._paid(step, offer, free), None, 6):
            self.bot.trace(self.doubt)
            words = self.list.read()
            if screen.wants_gems_for_work(words):
                if WORKERS.get(step) == "builders":
                    self.met_goblin()
                raise Unsure("only the goblin is free for it, and it wants gems.")
            raise Unsure(f"the game says that there is not enough for {nice(offer.name)}." if screen.offers_gems(words)
                         else f"Confirm did nothing for {nice(offer.name)}.")
        self.trying = ""
        self.started, self.failures = self.started + 1, 0
        self.bot.log(self._done(step, offer))
        if WORKERS.get(step) == "builders" and not self.NIGHT and self.bot.account and not self.bot.stranger:
            for kind in {*KINDS[:2]} & {*offer.costs}:
                self.bot.accounts.spend(self.bot.account, kind)
        self.told.pop(step, None)
        if self._window_open():
            self._close()
        if step in ONE_AT_WORK:                             # that one is busy now, whatever its counter looks like
            self.working[step] = self.visits
            return False
        self.idle[step] = self.idle.get(step, 1) - (step != "equipment")
        return True

    def _find(self, step) -> buildlist.Card | None:
        """The first card on this page that can be paid, from its top. The game puts what it suggests first, and then what
        costs the most. If one of those that the player wants first is there, nothing else is started until it is paid."""
        at_top = self.list.show(PAGES[step], self.NIGHT)
        if at_top is None:                                  # one bad look must not cost it for the whole run
            self._close()
            at_top = self.list.show(PAGES[step], self.NIGHT)
        if at_top is None:
            self.missing[step] = self.visits + 2 * AGAIN
            return self._tell(step, "the Build menu has no page for this yet.")
        self.missing.pop(step, None)
        free = self._free(step)
        if (self.idle.get(step, 1) if free is None else free) < 1:         # its counter cannot always be read
            self.looks[step] = Look(self.visits, 0, {}, {})
            self._busy(step)
            return None
        if names := [name for name in map(str.strip, self.cfg.first.lower().split(",")) if name]:
            card, seen = self._search(step, free, at_top, names)
            if card or seen is None:
                return card
            at_top, kind = False, self._next(self.looks[step])
            if seen and (step == "equipment" or not self._never(kind)):       # there will never be enough in a full storage
                self.looks[step].waits = step != "equipment"
                first = min(seen, key=lambda card: card.costs.get(kind, 0))
                return self._tell(step, f"{nice(first.name)} comes first, as you wish. It costs {in_words(first.costs)}, and I wait "
                                        "until there is enough.")
        card, seen = self._search(step, free, at_top)
        if card or seen is None:
            return card
        if not seen:
            return self._tell(step, "there is nothing to upgrade now.")
        if step == "equipment":
            return self._tell(step, "not enough ores for the next one yet.")
        kind = self._next(self.looks[step])
        price = self.looks[step].prices[kind]
        return self._tell(step, f"the next one costs {price:,} {kind}. " + (
            "There is not enough yet." if self.have[kind] < price else
            "There is enough, but it is kept for what comes first, or because of your settings."))

    def _search(self, step, free, at_top, names=()) -> tuple[buildlist.Card | None, list[buildlist.Card] | None]:
        """(the first card that can be paid, all that there were), from the top of the page to its end. With `names`, only those
        cards count. No list if none is wanted now, and the player knows why."""
        for _ in range(0 if at_top else SCROLLS):
            if not self.list.scroll(-STEP):
                break
        self._count()
        budget, least, there = self._budget(), {}, []
        for number in range(SCROLLS):
            if not screen.list_open(self.bot.frame):
                raise Unsure("the Build menu closed while I looked through it.")
            words = self.list.read(SIDE)
            if step == "heroes" and not number:
                busy = sum(self._is_hero(name) for name in buildlist.running(words))
                if busy >= self.cfg.heroes_at_once > 0:
                    self.looks[step] = Look(self.visits, free or 0, {}, {})
                    self._tell(step, f"{busy} of them {"is" if busy == 1 else "are"} being upgraded. Your settings allow no more "
                                     "at the same time.")
                    return None, None
            cards = [card for card in self._cards(words, step == "equipment")
                     if self._wanted(step, card) and (not names or any(same_name(card.name, name, 0.82) for name in names))]
            self.bot.trace(f"{self.NAMES[step]}: " + ("; ".join(f"{c.name} {in_words(c.costs)}{"" if c.enough else " (too much)"}"
                                                           for c in cards) or "nothing for this here"))
            for card in cards:
                there.append(card)
                if card.enough and all(price <= budget.get(kind, price) for kind, price in card.costs.items()):
                    if self.list.settle():
                        return card, there
                    break                                   # the list has moved since it was read
                for kind, price in card.costs.items():
                    least[kind] = min(price, least.get(kind, price))
            else:
                if not self.list.scroll(STEP) and not self.list.scroll(STEP):       # one drag can get lost
                    break
        self.looks[step] = Look(self.visits, free or 0, least if step != "equipment" else {}, budget)
        return None, there

    def _wanted(self, step, card) -> bool:
        if self.only and not {*self.only} & {*card.costs}:
            return False
        if any(self.visits < until and same_name(card.name, name) for name, until in self.avoid.items()):
            return False
        if step == "equipment":
            return card.worn
        if step == "heroes":
            return self._is_hero(card.name)
        # A new Town Hall changes who you fight against, and nobody can undo it: that stays with the player. Walls are for
        # walls.py.
        return step != "buildings" or not (self._is_hero(card.name) or is_town_hall(card.name)
                                           or letters(card.name) in (letters("wall"), letters("walls")))

    def _is_hero(self, name: str) -> bool:
        return any(same_name(name, hero) for hero in self.HEROES)

    # --- who does the work, and what there is to spend --------------------------------------------------------------
    def _free(self, step) -> int | None:
        """How many are free to do this work now, without the builders that stay free. None if it cannot tell: the pet house
        has its counter in the menu only."""
        if step == "equipment":
            return 1                                        # it takes nobody, and no time
        free = self._crew().get(WORKERS[step])
        if free is None and step != "pets":             # something can have been in front of it
            self.bot.wait(1)
            self.bot.frame = self.bot.game.grab()
            free = self._crew().get(WORKERS[step])
        return free - self._kept() if free is not None and WORKERS[step] == "builders" else free

    def _crew(self) -> dict[str, int | None]:
        crew = buildlist.crew(self.bot.reader, self.bot.frame, self.NIGHT, self.goblin)
        there, free, before = crew.get("all"), crew.get("counted"), self.builders
        if self.NIGHT or not there or crew["builders"] is None:
            return crew
        # He is counted only while nobody else is free: "1/6" then, and "1/5" when one of the five has finished.
        self.builders = there
        if self.goblin and (there == self.goblin - 1 and free == 0 or there == self.goblin and free != 1):
            self.bot.trace(f"The goblin has gone: {free}/{there} builders are free.")
            self._hire(0)
            crew["builders"] = free
        elif not self.goblin and before and there == before + 1 and free == 1:
            self.met_goblin()                               # the last one has just begun to work, and there is one more than before
            crew["builders"] = 0
        return crew

    @property
    def goblin(self) -> int:
        """How many builders there are when one of them is the goblin of an event, who works for gems. 0: he is not there."""
        return 0 if self.NIGHT else self.bot.account.goblin if self.bot.account and not self.bot.stranger else self.hired

    def _hire(self, builders: int) -> None:
        self.hired = builders
        if self.bot.account and not self.bot.stranger:
            self.bot.accounts.hire(self.bot.account, builders)

    def met_goblin(self) -> None:
        """He is the one who is free. His window comes up instead of an upgrade."""
        if not self.NIGHT and self.builders:
            self.bot.trace(f"One of the {self.builders} builders is the goblin. I don't count him.")
            self._hire(self.builders)

    def _kept(self) -> int:
        """Builders that stay free. A wall needs one for a moment, so the player can say that all of them work once no wall is
        left to upgrade."""
        account = self.bot.account                  # with walls switched off, it goes by what it saw before
        none = self.walls.finished or not self.cfg.walls and account and not self.bot.stranger and account.last_wall
        return 0 if self.cfg.last_builder and none else self.cfg.builders_free

    def full(self, kind) -> bool:
        """The storage for this kind of loot is full: battles bring some, and there is as much as before. Or there is as much as when
        it was full the last time, but for what the searches have cost since then."""
        return self.same[kind] >= SAME or kind in self.brim or 0 < NEARLY * self._room().get(kind, 0) <= self.have[kind]

    def _heavy(self, kind) -> bool:
        """It is full, or so nearly that the next visit could hardly bring any more of it. That counts for an account that plays by itself:
        it is away for hours, and seen: a raid had taken a little, and the builder went to a hero for dark elixir once more."""
        room = self._room().get(kind, 0) or self.holds[KINDS.index(kind)][1]
        return self.full(kind) or self.cfg.auto and 0 < HEAVY * room <= self.have[kind]

    def capacity(self) -> list[int]:
        """What the storages of gold and elixir hold, as far as this run has seen it. 0 if it cannot tell."""
        return [self.have[kind] if self.full(kind) else room for kind, (_, room) in zip(KINDS, self.holds)]

    def _room(self) -> dict:
        """How much the storages hold, as far as this account has filled them before."""
        return self.bot.account.room if self.bot.account and not self.bot.stranger else {}

    def _learn_room(self) -> None:
        """Remember it for the next run. If there is more now, a storage was upgraded."""
        for kind in KINDS[:2] if self.bot.account and not self.bot.stranger else ():
            much, room = self.have[kind], self._room().get(kind, 0)
            if (self.same[kind] >= SAME or kind in self.brim) and much != room:
                self.bot.accounts.holds(self.bot.account, kind, much)
            elif room and much > room:
                self.bot.accounts.holds(self.bot.account, kind, 0)

    @property
    def nothing_to_gain(self) -> bool:
        """All storages are full of which something is bought, and still nothing can be: what the next battle brings is lost. After
        a problem that is not so sure."""
        steps = [step for step in USES if getattr(self.cfg, step) and not (step == "walls" and self.walls.finished)]
        kinds = {kind for step in steps for kind in USES[step]} or set(KINDS[:2])
        return (not (self.failures or self.pause or self.walls.failures) or self.bot.notes.vain(self, self.all_full)) \
            and all(self.full(kind) for kind in kinds if kind != "dark elixir" or self.dark)

    def next_done(self) -> tuple[str, float] | None:
        """(what is done first of all that is being upgraded, seconds until then), as the Build menu says."""
        return min((self.under_way() or {}).items(), key=lambda job: job[1], default=None)

    def under_way(self) -> dict[str, int] | None:
        """{what is being upgraded: seconds until it is done}. None if the page of the builders could not be seen."""
        jobs, pages = {}, dict.fromkeys(PAGES[step] for step in ("buildings", "lab", "pets")
                                        if getattr(self.cfg, step) or step == "buildings")
        seen = False
        try:
            for page in pages:
                if self.list.show(page, self.NIGHT) is not None:
                    found = buildlist.running(self.list.read(SIDE))
                    seen = seen or page == PAGES["buildings"] and bool(found or self._crew().get("builders") != 0)   # else somebody has work
                    jobs |= found
            self._close()
        except Unsure:
            self._close()
        self.unread = {nice(name) for name, left in jobs.items() if not left}
        return {nice(name): left for name, left in jobs.items() if left} if seen or jobs else None

    @property
    def all_full(self) -> bool:
        return all(self.full(kind) for kind in KINDS[:2])

    def settled(self) -> bool:
        """Asked in the village: nothing more can begin now. Nobody is free to do it, there is nothing to upgrade, or it costs more
        than the storage holds. After too many problems, too."""
        if self.pause:
            return True
        for step in ("heroes", "lab", "buildings", "pets"):
            free, look = self._free(step), self.looks.get(step)
            if not getattr(self.cfg, step) or step in self.missing or free is not None and free < 1:
                continue
            if look is None or look.free and look.prices and not self._never(self._next(look)):
                return False
        return True

    def _worth_a_look(self, last) -> bool:
        """There is loot for something now that could not be paid at the last look, or that was a while ago, or what the player
        wants first costs more than the storage holds."""
        budget = self._budget()
        return (self.visits - last.visit >= AGAIN or last.waits and self._never(self._next(last))
                or any(last.budget[kind] < price <= budget[kind] for kind, price in last.prices.items()))

    def _count(self) -> None:
        """What is in the storages now. A number can be read with a digit too many: the lower one counts. But the page of the equipment
        shows the ores in that place, and after it all numbers count up for a moment: less than before must stay the same."""
        if self.list.page == EQUIPMENT:
            return
        last = None
        for _ in range(COUNTS):
            stored = screen.read_storages(self.bot.reader, self.bot.frame)
            now = {kind: much for kind, much in zip(KINDS, (*stored[:2], self._dark())) if much is not None} if stored else {}
            if now == last or all(much >= self.have[kind] for kind, much in now.items()):
                self.have |= {kind: min(self.have[kind], much) for kind, much in now.items()}
                return
            last = now
            self.bot.wait(0.5)
            self.bot.frame = self.bot.game.grab()

    def _budget(self) -> dict[str, int]:
        """What may be spent now of each kind of loot."""
        keep = max(self.cfg.upgrades_keep, self.LEAST_GOLD), self.cfg.upgrades_keep, self.cfg.dark_keep
        return {kind: self.have[kind] - left - self.saved[kind] for kind, left in zip(KINDS, keep)}

    def _next(self, look) -> str | None:
        """The kind of loot in which the next upgrade is the closest."""
        return max(look.prices, key=lambda kind: look.budget[kind] / look.prices[kind], default=None)

    def _save_for(self, step) -> None:
        """Somebody is free, but there is too little loot. What comes later in the player's order must not take it away, but
        for a storage that is full: there will never be enough in it."""
        look = self.looks.get(step)
        kind = self._next(look) if look and look.free else None
        if kind and not self._never(kind):
            self.saved[kind] += look.prices[kind]

    def _left_by_walls(self) -> dict[str, int]:
        return {kind: self.saved[kind] + self.cfg.upgrades_keep for kind in KINDS[:2] if self.saved[kind]}

    def _paid(self, step, offer, free) -> bool:
        """It has started: the window says so, or it is gone, and there is less loot, or somebody less to do the work."""
        self.doubt = f"{self.NAMES[step]}: the window to upgrade it is still there"
        if screen.window_open(self.bot.frame):
            begun = buildlist.begun(self.bot.reader, self.bot.frame)
            if not begun or not same_name(begun[0], offer.name) or (begun[1] or offer.level) < offer.level:
                return False
            for kind, price in offer.costs.items():
                self.have[kind] = max(0, self.have.get(kind, 0) - price)
            self.stored = self.have["gold"], self.have["elixir"]
            return True
        if step == "equipment":
            return screen.list_open(self.bot.frame)
        now = {kind: screen.read_one(self.bot.reader, self.bot.frame, kind, screen.rests(price, self.have[kind]))
               for kind, price in offer.costs.items()}
        less = all(now[kind] is not None and price / 2 < self.have[kind] - now[kind] < price * 3 / 2
                   for kind, price in offer.costs.items())
        if less and not self.list.counted(now) and any(self.have[kind] - now[kind] != price for kind, price in offer.costs.items()):
            return False
        working = self._free(step)
        self.doubt = f"{self.NAMES[step]}: before {self.have}, {free} free, now {now}, {working} free"
        if not less and (working is None or free is None or working >= free):
            return False
        for kind, price in offer.costs.items():
            self.have[kind] = now[kind] if less else max(0, self.have[kind] - price)
        self.stored = self.have["gold"], self.have["elixir"]
        return True

    # --- what it says -------------------------------------------------------------------------------------------
    def _tell(self, step, reason: str) -> None:
        """Tell the player why there is no upgrade of this kind now, once until the reason changes."""
        if self.only:
            return
        if self.told.get(step) != reason:
            self.told[step] = reason
            self.bot.log(f"{self.NAMES.get(step, step)}: {reason}")

    def _tell_full(self) -> None:
        full = [kind for kind in KINDS[:2] if self.full(kind)]
        if len(full) > 1:
            self._tell("Storages", f"{" and ".join(full)} are full. What the next battles bring of it is lost, until something is bought.")
        elif full:
            other, = {*KINDS[:2]} - {*full}
            self._tell("Storages", f"{full[0]} is full. Until some of it is spent, I choose bases by their {other} only.")
        elif "Storages" in self.told:
            self._tell("Storages", "there is room again.")
            del self.told["Storages"]

    def _busy(self, step) -> None:
        if WORKERS[step] == "builders":
            keep = self._kept()
            self._tell("Builders", f"none is free for upgrades now. Your settings always keep {keep} free." if keep
                       else "all of them are busy.")
        else:
            self._tell(step, "the pet house is busy." if step == "pets" else "it is busy.")

    def _close(self) -> bool:
        """Close the menu or a window. False if none was open."""
        there = self._window_open() or screen.list_open(self.bot.frame)
        if there:
            self.list.close()
        return there
