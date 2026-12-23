"""Turns loot into walls between two attacks: Build, a wall in the list, Upgrade, Confirm. With loot for several walls of
that level: Upgrade More, as many as there is loot for, Upgrade, Okay.

Gems are never spent. A price is only pressed with a coin or an elixir drop drawn beside it, and Confirm or Okay only when
the game asks about upgrading walls, for the same price in the same kind of loot.
"""
from . import screen
from .buildlist import ALL, CORNER, GROUND, SCROLLS, SEARCHES, SIDE, STEP, VILLAGE, Unsure

TRIES = 3                   # visits in a row that went wrong before it leaves the walls alone for a while
PAUSE = 5                   # battles: that while
SLIPS = 2                   # times in a row that several walls at once went wrong before it upgrades one at a time
AGAIN = 10                  # visits: then it tries several at once again
LEAST = 100_000             # no wall worth a look costs less than this
ALL_OF_IT = 6               # visits: then it reads the whole list again, in case there are cheaper walls further up
KINDS = "gold", "elixir"

# Parts of the screen that are read on their own. On the whole screen, small text is sometimes missed.
BAR = (0.3, 0.4, 0.75, 0.9)             # the buttons of the selected wall
CONFIRM = (0.5, 0.7, 0.9, 1)            # the button in the window to confirm, with one price in it, or two while walls are on sale
QUESTION = (0.25, 0.3, 0.75, 0.7)       # the question about several walls, with its Cancel and Okay


class Walls:
    def __init__(self, bot):
        self.bot, self.list, self.built = bot, bot.list, 0
        self.forget()

    def forget(self) -> None:
        """This is another village than before, or the first one."""
        self.price = LEAST              # of the cheapest wall, as last seen
        self.left = 1                   # how many walls there are at that price
        self.slips = 0                  # times in a row that several at once went wrong
        self.deep = 0.0                 # how far down in the list they were the last time, in heights of the screen
        self.visits = self.failures = self.pause = 0
        self.told = ""
        self.stored = 0, 0              # gold and elixir, as last read
        self.saved = {}                 # of these, what is kept for upgrades that come first

    @property
    def cfg(self):
        return self.bot.cfg

    def skip(self, reason: str) -> bool:
        """Tell the player why there are no more walls now, once until the reason changes."""
        if reason != self.told:
            self.told = reason
            self.bot.log(f"Walls: {reason}")
        return False

    def too_poor(self) -> bool:
        price = f" It costs {self.price:,}." * (self.price > LEAST)
        if max(self._payable(self.stored).values()) < self.price:
            return self.skip("not enough loot for the next one yet." + price)
        if any(self.saved.get(kind, 0) > self.cfg.walls_keep for kind in self._payable(self.stored)):
            return self.skip("the loot is kept for an upgrade that comes first." + price)
        if self.cfg.walls_keep < SEARCHES:
            return self.skip(f"{SEARCHES:,} gold always stay, since each search for a base costs some, so there is not enough "
                             f"for the next one.{price}")
        return self.skip(f"your settings say to always keep {self.cfg.walls_keep:,}, so there is not enough for the next "
                         f"one.{price}")

    def _payable(self, stored) -> dict[str, int]:
        """What is there of the kinds of loot that may pay for walls."""
        return {kind: amount for kind, amount in zip(KINDS, stored) if self.cfg.walls_with in (kind, "either")}

    def _keep(self, kind) -> int:
        return max(self.cfg.walls_keep, self.saved.get(kind, 0), SEARCHES * (kind == "gold"))

    def visit(self, stored, last_look: bool, saved=None) -> bool | None:
        """Called on the village screen with (gold, elixir) in the storages, and how much of each is `saved` for something
        else. Upgrades walls until they cannot be paid any more. True if it did anything, None if it has to look at the
        village again: after a battle, its numbers show up later than its buttons."""
        if self.pause or not self.cfg.walls or self.bot.stranger:
            self.pause = max(0, self.pause - 1)
            return False
        builders = screen.free_builders(self.list.read(CORNER))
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
        if max(budget.values()) < self.price:
            return self.too_poor()
        before = self.built
        self.visits += 1
        if self.visits % AGAIN == 0:
            self.slips = 0
        self.bot.log("Looking for walls in the Build list.")
        try:
            while self._upgrade(budget):
                pass
            self.failures = 0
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
        if screen.selected_walls(self.list.read()):
            self.bot.tap(GROUND)
        return True

    def _upgrade(self, budget) -> bool:
        """Upgrade walls of the cheapest level, as many at once as there is loot for. False if it is not enough for one."""
        if max(budget.values()) < self.price:
            return self.too_poor()
        self.price, place, self.left = self._find(max(budget.values()))
        self.stored = screen.read_storages(self.bot.reader, self.bot.frame) or self.stored
        for kind in budget:                                 # a number can be read with a digit too many: the lower one counts
            budget[kind] = min(budget[kind], self.stored[KINDS.index(kind)] - self._keep(kind))
        if place is None or max(budget.values()) < self.price:
            return self.too_poor()
        self.told = ""
        self.bot.tap(place)
        self.bot.wait(0.5)
        self.list.close()                                       # the list covers the buttons of the wall, or moves them

        def buttons(words):
            found = screen.pay_buttons(self.bot.frame, words, self.price)
            return {kind: at for kind, at in found.items() if budget.get(kind, 0) >= self.price}

        found = self.list.until(buttons, BAR)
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
            return asked or many == 1 and (self._confirm(words, kind) or self._confirm(self._closer(words), kind))

        confirm = self.list.until(answer, QUESTION if many > 1 else ALL)
        if not confirm:
            raise Unsure("the window to confirm looks different.")
        self.bot.tap(confirm)
        had = budget[kind] + self._keep(kind)
        if not self.list.until(lambda words: self._paid(kind, cost, had), None, looks=5):
            raise Unsure(f"the game says that there is not enough {kind} for one." if screen.offers_gems(self.list.read())
                         else "Confirm did nothing.")
        budget[kind] -= cost
        self.built += many
        self.bot.log(f"Upgraded {"a wall" if many == 1 else f"{many} walls"} for {cost:,} {kind}.")
        if several:                                         # they stay selected, and could be upgraded once more
            self.slips = 0 if many > 1 else self.slips
            self.bot.tap(GROUND)
            self.bot.wait(0.5)
        return True

    def _confirm(self, words, kind) -> tuple[float, float] | None:
        return screen.wall_window(self.bot.frame, words, self.price, kind)

    def _closer(self, words) -> list[screen.Word]:
        """These words, but those on the button read again from close up: small prices can be missed on the whole screen."""
        left, top, right, bottom = CONFIRM
        return [w for w in words if not (left < w.x < right and top < w.y < bottom)] + self.list.read(CONFIRM)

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
            many = self.list.until(selected, BAR)
            if not many or many > most:
                raise Unsure("I could not select several of them.")
            if many <= before:
                break
        return many

    def _paid(self, kind, cost, had) -> bool:
        """The window is gone, and the storage holds less by about the price: less than as last read, or than it `had` by
        what was spent since. Not to the last digit: one is misread now and then."""
        now, last = screen.read_one(self.bot.reader, self.bot.frame, kind), dict(zip(KINDS, self.stored))
        if screen.window_open(self.bot.frame) or now is None \
                or not any(cost / 2 < before - now < cost * 3 / 2 for before in (last[kind], had)):
            self.bot.trace(f"Walls: {cost:,} {kind} is not paid yet. Before {self.stored} or {had:,}, now {now}")
            return False
        self.stored = self.bot.stored = tuple({**last, kind: now}.values())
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
                raise Unsure("I found no wall in the Build list.")
        raise Unsure("the Build list closed each time I looked through it.")

    def _search(self, most: int, from_top: bool) -> tuple | None:
        """Looks through the open list, for _find. () if there is no wall in it, None if it closes meanwhile.
        The place of a wall in it depends on what the storages can pay for, so after an upgrade it can be anywhere:
        this looks down to the end of the list, and then up to its start. Mostly they are where they were the last time,
        so it goes there first without reading what is above."""
        step, prices, deep = STEP, set(), 0.0
        if from_top and self.visits % ALL_OF_IT and self.deep >= 2 * STEP:
            deep, from_top = self.list.skip(int(self.deep / STEP) - 1), False
        for _ in range(SCROLLS):
            if not screen.list_open(self.bot.frame):
                return None
            words = self.list.read(SIDE)
            rows = screen.wall_rows(words)
            self.bot.trace(f"Walls: in the list {[(price, round(y, 2), many) for price, (_, y), many in rows]}")
            prices.update(price for price, *_ in rows)
            rows = [row for row in rows if row[0] <= most]
            heights = [y for _, (_, y), _ in rows]
            at_edge = rows and (max(heights) > 0.7 if step > 0 else min(heights) < 0.2)
            if rows and not at_edge:
                if self.list.settle():
                    self.deep = deep
                    return min(rows)
                continue                                    # the list has moved since it was read
            by = step / 2 if at_edge else step              # a cheaper level can be just out of view
            if self.list.scroll(by) or self.list.scroll(by):        # one drag can get lost
                deep += by
                continue
            if rows:                                        # else that was the end of the list
                self.deep = deep
                return min(rows)
            if step < 0 or (from_top and prices):
                break
            step = -step
            deep += step * self.list.scroll(step)
        return (min(prices), None, 0) if prices else ()
