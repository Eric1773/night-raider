"""Turns loot into walls between two attacks: Build, a wall in the list, Upgrade, Confirm. With loot for several walls of
that level: Upgrade More, as many as there is loot for, Upgrade, Okay.

Gems are never spent. A price is only pressed with a coin or an elixir drop drawn beside it, and Confirm or Okay only when
the game asks about upgrading walls, for the same price in the same kind of loot.
"""
import math
import time

from . import screen
from .buildlist import ALL, CORNER, GROUND, SCROLLS, SEARCHES, SIDE, STEP, VILLAGE, Unsure

LOOKS = 3                   # a button that is missing so often in a row does not exist
KNOWN = 2 * 24 * 3600       # seconds: then it finds that out again
TRIES = 3                   # visits in a row that went wrong before it leaves the walls alone for a while
PAUSE = 5                   # battles: that while
SLIPS = 2                   # times in a row that several walls at once went wrong before it upgrades one at a time
AGAIN = 10                  # visits: then it tries several at once again
LEAST = 100_000             # no wall worth a look costs less than this
ALL_OF_IT = 6               # visits: then it reads the whole list again, in case there are cheaper walls further up
PLENTY = 4                  # times the price of the last wall: with so much loot, a wall that is not in the list is not there
SURE, LATER = 2, 40         # looks that found none although there was plenty: then none is left, and it looks again after
                            # so many battles
AT_ONCE = 4                 # looking for a wall takes as long as looking for several of them, so it waits until there is loot
PATIENCE = 6                # for so many, but not for more than so many battles
ROOM = 0.96                 # how much a storage holds is estimated from its bar, so this much of that is sure
KINDS = "gold", "elixir"

# Parts of the screen that are read on their own. On the whole screen, small text is sometimes missed.
BAR = (0.3, 0.4, 0.75, 0.9)             # the buttons of the selected wall
CONFIRM = (0.5, 0.7, 0.9, 1)            # the button in the window to confirm, with one price in it, or two while walls are on sale
TITLE = (0.25, 0.05, 0.75, 0.22)        # the top of the window for a wall in the Builder Base
QUESTION = (0.25, 0.3, 0.75, 0.7)       # the question about several walls, with its Cancel and Okay


class NoWall(Unsure):
    """There is none in the whole list."""


class Walls:
    """Those of the village. NightWalls below has what is different in the Builder Base."""
    SAYS = "Walls: "                # how its messages begin
    BUTTON = CONFIRM                # where the button with the price is
    ONE_WINDOW = False              # it can ask about several walls in the same window as about one, or not at all

    def __init__(self, bot):
        self.bot, self.list, self.built = bot, bot.list, 0
        self.forget()

    def forget(self) -> None:
        """This is another village than before, or the first one."""
        self.price = LEAST              # of the cheapest wall, as last seen
        self.left = 1                   # how many walls there are at that price
        self.counts = {}                # {price: how many} of every level it has seen in the list
        self.slips = 0                  # times in a row that several at once went wrong
        self.deep = {}                  # how far down in the list they were the last time, in heights of the screen, with more
                                        # elixir than gold in the storages (True), and with more gold (False): see _search
        self.least = 1                  # so many have to be paid at once
        self.waited = 0                 # battles that it has waited for that
        self.paid = set()               # the kinds of loot that walls were bought with
        self.visits = self.failures = self.pause = 0
        self.none = 0                   # looks in a row that found no wall, although there was plenty of loot
        self.unpriced = False           # the last look found the name of a wall, but not its price
        self.enough = 0                 # it looks again when there is so much loot
        self.told = ""
        self.stored = 0, 0              # gold and elixir, as last read
        self.saved = {}                 # of these, what is kept for upgrades that come first

    def recall(self, last_wall: int) -> None:
        """In an earlier run, this village had no wall left after those for this price. One look in the list is enough now to be
        sure that this is still so: after an upgrade of the Town Hall there are walls again."""
        if last_wall:
            self.price, self.none = last_wall, SURE - 1

    def _remember(self, price: int) -> None:
        if self.bot.account:
            self.bot.accounts.no_wall_left(self.bot.account, price)

    @property
    def wanted(self) -> bool:
        return self.bot.cfg.walls

    @property
    def pays_with(self) -> str:
        return self.bot.cfg.walls_with

    @property
    def leaves(self) -> int:
        """Gold and elixir that stay in the storages."""
        return self.bot.cfg.walls_keep

    @property
    def always(self) -> int:
        """Gold that stays there whatever the player has set."""
        return SEARCHES

    def _is_full(self, kind: str) -> bool:
        return self.bot.upgrades.full(kind)

    def _now(self, stored) -> None:
        """This is in the storages after a payment."""
        self.stored = self.bot.stored = stored

    @property
    def finished(self) -> bool:
        """No wall is left to upgrade, as far as it saw not long ago."""
        return self.none >= SURE and self.pause > 0

    def to_go(self) -> tuple[int, int] | None:
        """(how many walls have the lowest level, what one of them costs), (0, 0) if none is left, None if it has seen none."""
        counts = dict(self.counts)
        return (0, 0) if self.finished else (counts[min(counts)], min(counts)) if counts else None

    def skip(self, reason: str) -> bool:
        """Tell the player why there are no more walls now, once until the reason changes."""
        if reason != self.told:
            self.told = reason
            self.bot.log(f"{self.SAYS}{reason}")
        return False

    def too_poor(self) -> bool:
        price = f" It costs {self.price:,}." * (self.price > LEAST and not self.none)
        if max(self._payable(self.stored).values()) < self.price:
            return self.skip("not enough loot for the next one yet." + price)
        if any(self.saved.get(kind, 0) > self.leaves for kind in self._payable(self.stored)):
            return self.skip("the loot is kept for an upgrade that comes first." + price)
        if self.leaves < self.always:
            return self.skip(f"{SEARCHES:,} gold always stay, since each search for a base costs some, so there is not enough "
                             f"for the next one.{price}")
        return self.skip(f"your settings say to always keep {self.leaves:,}, so there is not enough for the next "
                         f"one.{price}")

    def _payable(self, stored) -> dict[str, int]:
        """What is there of the kinds of loot that may pay for walls."""
        return {kind: amount for kind, amount in zip(KINDS, stored) if self.pays_with in (kind, "either")}

    def _keep(self, kind) -> int:
        return max(self.leaves, self.saved.get(kind, 0), self.always * (kind == "gold"))

    def visit(self, stored, last_look: bool, saved=None) -> bool | None:
        """Called on the village screen with (gold, elixir) in the storages, and how much of each is `saved` for something
        else. Upgrades walls until they cannot be paid any more. True if it did anything, None if it has to look at the
        village again: after a battle, its numbers show up later than its buttons."""
        if self.pause or not self.wanted or self.bot.stranger:
            self.pause = max(0, self.pause - 1)
            return False
        builders = screen.free_builders(self.list.read(CORNER), 0 if self.ONE_WINDOW else self.bot.upgrades.goblin)
        self.bot.trace(f"Walls: stored {stored}, free builders {builders}, cheapest wall {self.price:,}")
        if stored is None or builders is None:
            if not last_look:
                return None
            self.bot.keep_picture("walls_problem.png", self.bot.frame)
            return self.skip(f"I cannot read {'how many builders are free' if stored else 'your gold and elixir'}.")
        if not builders:
            return self.skip("all your builders are busy.")
        self.stored, self.saved = stored, saved or {}
        budget = {kind: amount - self._keep(kind) for kind, amount in self._payable(stored).items()}
        self.least = self._at_once(budget)
        if not self._can_pay(budget):
            self.waited += max(budget.values()) >= self.price
            return False
        if max(budget.values()) < self.enough and not self._full():
            return False                                        # there was none for that much, see _none_there
        self.waited = 0
        before = self.built
        self.visits += 1
        if self.visits % AGAIN == 0:
            self.slips = 0
        self.bot.log("Looking for walls in the Build list.")
        try:
            while self._upgrade(budget):
                pass
            self.failures = 0
        except NoWall:
            self.failures = 0
            self._none_there(budget)
            if 0 < self.none < SURE and self.bot.notes.visit is not None:       # it only looks in, so there may be no next battle
                self.list.close()                               # it covers the number of the free builders
                self.bot.wait(0.5)
                self.bot.frame = self.bot.game.grab()
                return self.visit(stored, last_look, saved)
        except Unsure as problem:
            seen = screen.classify(self.list.read())
            if seen.state in (screen.LOST, screen.BLOCKED) and seen.reason != screen.MONEY:
                return True                                 # a message came up, for example that it is open on another device
            self.failures = 0 if self.built > before else self.failures + 1
            self.pause = PAUSE if self.failures >= TRIES else 0
            self.bot.keep_picture("walls_problem.png", self.bot.frame)
            self.bot.log(f"Left the walls alone: {problem}"
                         + f" I will try again after {PAUSE} more battles." * bool(self.pause))
        self.list.close()
        if self.ONE_WINDOW or screen.selected_walls(self.list.read()):      # there also a single wall stays selected
            self.bot.tap(GROUND)
        return True

    def _at_once(self, kinds) -> int:
        """For how many walls there has to be loot. One is enough if there will not be more, or if it has waited long enough, and
        after a problem it tries again soon."""
        if self.price == LEAST or self.failures or self.waited >= PATIENCE or self.bot.over() \
                or any(map(self._is_full, kinds)):
            return 1
        return min(AT_ONCE, self.counts.get(self.price, AT_ONCE))       # there can be fewer at this level

    def _can_pay(self, budget) -> bool:
        """There is loot for the next walls. If not, the player hears why. To be sure that none is left, it looks without any."""
        if self.none:
            return True
        if max(budget.values()) < self.price:
            return self.too_poor()
        return max(budget.values()) >= self.least * self.price \
            or self.skip(f"I wait until there is enough loot for {self.least} at once, because that saves time.")

    def _full(self) -> bool:
        """There will never be more of the loot that pays for walls."""
        return all(map(self._is_full, self._payable(self.stored)))

    def _none_there(self, budget) -> None:
        """No wall was in the list. The price of one that costs more than there is gets lost in it, since it is red. If its name is
        there, or this run has seen some, it looks again when there is more loot, and only with plenty of it, or full storages, this means that none is left."""
        best = max(budget.values())
        if (self.unpriced or self.counts) and not (best >= PLENTY * self.price > PLENTY * LEAST or self._full()):
            self.enough = best * 5 // 4
            self.skip("I found none in the Build list that there is enough loot for.")
            return
        self.none = min(self.none + 1, SURE)
        self.pause = LATER if self.none == SURE else 0
        if self.pause:
            self._remember(self.price if self.price > LEAST else max(LEAST, best // PLENTY))    # or so much that this is plenty again
        self.skip(f"none is left to upgrade. I look again after {LATER} battles." if self.pause else
                  "I found none in the Build list, so I look once more after the next battle.")

    def _upgrade(self, budget) -> bool:
        """Upgrade walls of the cheapest level, as many at once as there is loot for. False if there is not enough of it."""
        if not self._can_pay(budget):
            return False
        self.budget = budget
        self.price, place, self.left = self._find(max(budget.values()))
        self.stored = screen.read_storages(self.bot.reader, self.bot.frame) or self.stored
        for kind in budget:                                 # a number can be read with a digit too many: the lower one counts
            budget[kind] = min(budget[kind], self.stored[KINDS.index(kind)] - self._keep(kind))
        self.none = self.enough = 0
        self._remember(0)
        if place is None or max(budget.values()) < self.price:
            return self.too_poor()
        self.told = ""
        self.bot.tap(place)
        self.bot.wait(0.5)
        self.list.close()                                       # the list covers the buttons of the wall, or moves them

        def buttons(words):
            found = self._buttons(words)
            return {kind: at for kind, at in found.items() if budget.get(kind, 0) >= self.price}

        found = self.list.until(buttons, BAR)
        if not found and self._refused(budget):
            return True
        if not found:
            raise Unsure("I did not find its Upgrade button.")
        kind = max(found, key=budget.get)
        many, most = 1, min(budget[kind] // self.price, self.left)
        several = most > 1 and self.slips < SLIPS
        if several:
            self.slips += 1                                 # until it has gone well
            many = self._more(most)
        cost = many * self.price
        place = screen.pay_buttons(self.bot.frame, self.list.read(BAR), cost).get(kind)     # "Upgrade More" has moved it
        if not place:
            raise Unsure("I did not find its Upgrade button.")
        self.bot.tap(place)

        def answer(words):
            """Where to press yes. After "Upgrade More" the game asks in its own way, also about a single wall."""
            asked = several and screen.walls_question(self.list.read(QUESTION), cost, kind)
            return asked or (many == 1 or self.ONE_WINDOW) and (self._confirm(words, cost, kind)
                                                                or self._confirm(self._closer(words), cost, kind))

        had = budget[kind] + self._keep(kind)
        confirm = self.list.until(answer, QUESTION if many > 1 and not self.ONE_WINDOW else ALL)
        if confirm:
            self.bot.tap(confirm)
        elif not (many > 1 and self.ONE_WINDOW and self.list.until(lambda words: self._paid(kind, cost, had), None, 1)):
            raise Unsure("the window to confirm looks different.")
        if confirm and not self.list.until(lambda words: self._paid(kind, cost, had), None, 5):
            self.bot.trace(self.doubt)
            if not self.ONE_WINDOW and screen.wants_gems_for_work(self.list.read()):
                self.bot.upgrades.met_goblin()
            raise Unsure(f"the game says that there is not enough {kind} for one." if screen.offers_gems(self.list.read())
                         else "Confirm did nothing.")
        budget[kind] -= cost
        self.paid.add(kind)
        self.built += many
        self.counts[self.price] = self.counts.get(self.price, many) - many
        if self.counts[self.price] < 1:
            del self.counts[self.price]
        self.bot.log(self._done("a wall" if many == 1 else f"{many} walls", f"{cost:,} {kind}"))
        if several:                                         # they stay selected, and could be upgraded once more
            self.slips = 0 if many > 1 else self.slips
            self.bot.tap(GROUND)
            self.bot.wait(0.5)
        return True

    def _buttons(self, words) -> dict[str, tuple[float, float]]:
        """The buttons that pay for the selected wall. What was missed on one of them is read again from close up, and if all
        were missed, on the whole screen."""
        found = screen.pay_buttons(self.bot.frame, words, self.price) \
            or screen.pay_buttons(self.bot.frame, self.list.read(), self.price)
        lone = {round(w.x, 2) for w in words if found and 0.7 < w.y < 0.9 and (w.key == "upgrade" or w.key.endswith("000"))
                and all(abs(w.x - x) > 0.03 for x, _ in found.values())}
        for x in lone:
            box = x - 0.045, 0.68, x + 0.045, 0.9
            again = [v for v in words if not (box[0] < v.x < box[2] and v.y > box[1])] + self.list.read(box)
            found |= {kind: at for kind, at in screen.pay_buttons(self.bot.frame, again, self.price).items() if kind not in found}
        return found

    def _refused(self, budget) -> bool:
        """The selected wall cannot be paid with the kind of loot of which there is enough. It looks for another one."""
        return False

    def _done(self, what: str, cost: str) -> str:
        return f"Upgraded {what} for {cost}."

    def _confirm(self, words, cost, kind) -> tuple[float, float] | None:
        return screen.wall_window(self.bot.frame, words, cost, kind)

    def _open(self) -> bool:
        """The window to confirm is open."""
        return screen.window_open(self.bot.frame)

    def _closer(self, words) -> list[screen.Word]:
        """These words, but those on the button read again from close up: small prices can be missed on the whole screen."""
        left, top, right, bottom = self.BUTTON
        return [w for w in words if not (left < w.x < right and top < w.y < bottom)] + self.list.read(self.BUTTON)

    def _more(self, most: int) -> int:
        """Select so many walls of this level, or as many as there are. Returns how many are selected then."""
        def selected(words):
            return screen.selected_walls(words, self.price)

        start = screen.find(self.list.read(BAR), "upgrade more", "more")
        if start:
            self.bot.tap(start)
        many = start and self.list.until(selected, BAR)
        if not many:
            return 1
        while many < most:
            add, before = screen.add_wall(self.list.read(BAR)), many    # for ten walls, and for one
            if not add:
                break
            ten, ones = len(add) > 1 and most - many >= 10, min(most - many, 9)
            if len(add) > 1:                                # with fewer than ten left, the one for ten goes away, and the
                ones = max(1, min(ones, self.left - many - 9))      # others move
            for _ in range(1 if ten else ones):
                self.bot.tap(add[0 if ten else -1])
                self.bot.wait(0.4)
            self.bot.wait(0.7)                              # the number can still be the one from before
            many = self.list.until(selected, BAR)
            if not many or many > most:
                raise Unsure("I could not select several of them.")
            if many <= before:
                break
        return many

    def _paid(self, kind, cost, had) -> bool:
        """The window is gone, and the storage holds less by about the price: less than as last read, or than it `had` by
        what was spent since. Not to the last digit: one is misread now and then."""
        last = dict(zip(KINDS, self.stored))
        now = screen.read_one(self.bot.reader, self.bot.frame, kind, screen.rests(cost, last[kind], had))
        less = [before - now for before in (last[kind], had)] if now is not None else []
        if self._open() or not any(cost / 2 < paid < cost * 3 / 2 for paid in less) \
                or not self.list.counted(now) and cost not in less:
            self.doubt = f"Walls: {cost:,} {kind} is not paid. Before {self.stored} or {had:,}, now {now}"
            return False
        self._now(tuple({**last, kind: now}.values()))
        return True

    # --- the Build list -----------------------------------------------------------------------------------------
    def _find(self, most: int) -> tuple[int, tuple[float, float] | None, int]:
        """(price, place, how many) of the cheapest walls in the Build list, opening the list if needed. No place if one
        costs more than `most`."""
        for _ in range(TRIES):                              # a click beside the list closes it, also the player's
            found = self._search(most, from_top=self.list.show(VILLAGE))
            if found:
                return found
            if found is not None:
                raise NoWall
        raise Unsure("the Build list closed each time I looked through it.")

    def _search(self, most: int, from_top: bool) -> tuple | None:
        """Looks through the open list, for _find. () if there is no wall in it, None if it closes meanwhile.
        The game shows the price of a wall in the kind of loot of which there is more. What costs elixir comes first in the
        list, and what costs gold after that. So the walls have two places in it, which can be far apart. Mostly they are where
        they were the last time with more of that kind, so it goes there first without reading what is above. If they are not
        there, it looks down to the end of the list, and then up to its start."""
        step, prices, deep, pink = STEP, set(), 0.0, self.stored[1] > self.stored[0]
        self.unpriced = False
        if from_top and self.visits % ALL_OF_IT and self.deep.get(pink, 0) >= 2 * STEP:
            deep, from_top = self.list.skip(int(self.deep[pink] / STEP) - 1), False
        for _ in range(SCROLLS):
            if not screen.list_open(self.bot.frame):
                return None
            words = self.list.read(SIDE)
            rows = screen.wall_rows(words)
            self.bot.trace(f"Walls: in the list {[(price, round(y, 2), many) for price, (_, y), many in rows]}")
            self.unpriced |= not rows and screen.names_wall(words)
            prices.update(price for price, *_ in rows)
            self.counts.update({price: many for price, _, many in rows})
            if rows:
                self.deep[pink] = deep
            rows = [row for row in rows if row[0] <= most]
            heights = [y for _, (_, y), _ in rows]
            at_edge = rows and (max(heights) > 0.7 if step > 0 else min(heights) < 0.2)
            if rows and not at_edge:
                if self.list.settle():
                    return min(rows)
                continue                                    # the list has moved since it was read
            by = step / 2 if at_edge else step              # a cheaper level can be just out of view
            if self.list.scroll(by) or self.list.scroll(by):        # one drag can get lost
                deep += by
                continue
            if rows:                                        # else that was the end of the list
                return min(rows)
            if step < 0 or (from_top and prices):
                break
            step = -step
            deep += step * self.list.scroll(step)
        return (min(prices), None, self.counts[min(prices)]) if prices else ()


class NightWalls(Walls):
    """The walls of the Builder Base, for the gold and the elixir there."""
    SAYS = "Walls of the Builder Base: "
    BUTTON = (0.4, 0.76, 0.62, 0.87)
    ONE_WINDOW = True

    @property
    def wanted(self) -> bool:
        return self.bot.cfg.builder_walls

    @property
    def pays_with(self) -> str:
        return self.bot.cfg.builder_walls_with

    @property
    def leaves(self) -> int:
        return self.bot.cfg.builder_walls_keep

    @property
    def always(self) -> int:
        return 0                                            # a search costs nothing there

    def forget(self) -> None:
        super().forget()
        self.budget = {}
        self.waits = {}                 # battles for which there was enough of this kind for one wall, but none was bought with it
        self.refuses = set()            # (price, kind): these walls cannot be paid with that. The lower levels cost gold only
        self.misses = {}                # how often in a row their button for that was missing
        self.proven = set()             # (price, kind) that has paid for a wall: a missing button is only a bad look then

    def _next(self, budget) -> dict[str, int]:
        """What the next wall costs that can be paid with each kind of loot, as far as it has seen the list."""
        costs = {kind: [price for price in self.counts if (price, kind) not in self.refuses] for kind in budget}
        return {kind: min(prices) for kind, prices in costs.items() if prices}

    def _at_once(self, budget) -> int:
        costs = self._next(budget)
        self.waits = {kind: self.waits.get(kind, 0) + 1 if much >= costs.get(kind, math.inf) and kind not in self.paid else 0
                      for kind, much in budget.items()}
        self.paid.clear()
        return 1 if self.failures or not self.counts else AT_ONCE

    def _several(self, kind: str, cost: int) -> int:
        """For how many walls there has to be loot of this kind: not for more than there is ever room for above what is kept.
        Each kind waits for itself, or purchases for gold would keep the elixir waiting for ever."""
        if self.failures or self.waits.get(kind, 0) > PATIENCE or self._is_full(kind):
            return 1
        room = self.bot.builder.room(kind)
        most = int((ROOM * room - self._keep(kind)) // cost) if room else AT_ONCE
        return max(1, min(AT_ONCE, self.counts[cost], most))

    def _can_pay(self, budget) -> bool:
        costs = self._next(budget)
        if not costs:
            return super()._can_pay(budget)
        if all(budget[kind] < cost for kind, cost in costs.items()):
            self.price = min(costs.values())
            if any(self.saved.get(kind, 0) > self.leaves for kind in budget):
                return self.skip("the loot is kept for an upgrade that comes first.")
            return self.skip(f"not enough loot for the next one yet. It costs {self.price:,}.")
        return any(budget[kind] >= cost * self._several(kind, cost) for kind, cost in costs.items()) \
            or self.skip("I wait until there is enough loot for several at once, because that saves time.")

    def _refused(self, budget) -> bool:
        """One look is not enough to be sure: a button that was missed once must not cost the walls of a whole night."""
        shown = self._buttons(self.list.read(BAR))
        missing = {(self.price, kind) for kind, much in budget.items() if much >= self.price and kind not in shown}
        if not shown or not missing:
            return False
        self.bot.keep_picture("walls_button.png", self.bot.frame)
        for wall in missing:
            self.misses[wall] = self.misses.get(wall, 0) + 1
        self.bot.trace(f"{self.SAYS}buttons {shown}, not there {self.misses}")
        sure = {wall for wall in missing if self.misses[wall] >= LOOKS}
        for wall in sure:
            del self.misses[wall]
        if sure & self.proven:
            raise Unsure("I did not find its Upgrade button.")
        for price, kind in sorted(sure):
            self.bot.log(f"{self.SAYS}those for {price:,} take no {kind}.")
        self.refuses |= sure
        if self.bot.account:
            self.bot.accounts.refuse(self.bot.account, self._known() + [[price, kind, time.time()] for price, kind in sorted(sure)])
        self.bot.tap(GROUND)
        return True

    def visit(self, stored, last_look: bool, saved=None) -> bool | None:
        if not self.visits and self.bot.account and not self.bot.stranger:     # else each short visit would find that out again
            self.refuses |= {(price, kind) for price, kind, _ in self._known()}
        elif self.visits and self.visits % AGAIN == 0 and self.refuses:
            self.refuses.clear()                                # what it was sure of can still be wrong
            if self.bot.account:
                self.bot.accounts.refuse(self.bot.account, [])
        return super().visit(stored, last_look, saved)

    def _known(self) -> list:
        """What it was sure of in the last days."""
        return [wall for wall in self.bot.account.refused if len(wall) == 3 and time.time() - KNOWN < wall[2]
                and (wall[0], wall[1]) not in self.proven]

    def _is_full(self, kind: str) -> bool:
        return self.bot.builder.is_full(kind)

    def _now(self, stored) -> None:
        self.stored = self.bot.builder.stored = stored

    def _remember(self, price: int) -> None:
        pass                                                # what is remembered is about the walls of the village

    def _search(self, most: int, from_top: bool) -> tuple | None:
        """There the list begins with what costs most, and other upgrades are between the levels of the walls. So the first
        walls in it are not the cheapest: it reads all of the list before it picks one, and then goes back to that one."""
        seen = {}
        for step in (STEP,) if from_top else (-STEP, STEP):     # down to the end, which is where the cheap ones are
            for _ in range(SCROLLS):
                if not screen.list_open(self.bot.frame):
                    return None
                rows = screen.wall_rows(self.list.read(SIDE))
                self.bot.trace(f"{self.SAYS}in the list {[(price, round(y, 2), many) for price, (_, y), many in rows]}")
                seen.update({price: many for price, _, many in rows})
                if not (self.list.scroll(step) or self.list.scroll(step)):      # one drag can get lost
                    break
            else:
                raise Unsure("the Build list has no end.")
        if not seen:
            return ()
        missed, self.counts = [price for price in self.counts if price < min(seen)], seen
        if missed:                                          # there were cheaper ones the last time: it looks once more
            self.bot.trace(f"{self.SAYS}{missed} was in the list before")
            self.list.close()
            return None
        cheapest = min((price for price in seen for kind, much in self.budget.items()
                        if much >= price and (price, kind) not in self.refuses), default=None)
        if cheapest is None:
            return min(seen), None, seen[min(seen)]
        for _ in range(SCROLLS):
            if not screen.list_open(self.bot.frame):
                return None
            row = next((row for row in screen.wall_rows(self.list.read(SIDE)) if row[0] == cheapest), None)
            if row and self.list.settle():
                return row
            if not row and not (self.list.scroll(-STEP / 2) or self.list.scroll(-STEP / 2)):
                return None
        return None

    def _confirm(self, words, cost, kind) -> tuple[float, float] | None:
        return screen.night_wall_window(self.bot.frame, words, cost, kind)

    def _open(self) -> bool:
        return screen.night_window_open(self.bot.frame, self.list.read(TITLE))

    def _done(self, what: str, cost: str) -> str:
        much, kind = cost.split()
        self.proven.add((self.price, kind))
        self.misses.pop((self.price, kind), None)
        return f"Builder Base: upgraded {what} for {much} builder {kind}."
