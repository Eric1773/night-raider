"""One battle: drop the army along a side of the base, follow it with the spells, count the loot."""
import random
from collections import Counter, defaultdict, deque
from math import hypot

from . import screen
from .screen import ARMY, BATTLE, BLOCKED, DIALOG, HOME, LOST, MENU, RESULTS, SCOUT, UNKNOWN
from .stop import Problem

TROOP_KEYS, SIEGE_KEY, HERO_KEYS, SPELL_KEYS = "123456789", "Z", "QWER", "ASDF"
BURST = 12                  # troop taps between two looks at the counters
MAX_BURSTS = 30             # per troop type
BLIND = 4                   # bursts for each troop and spells for each wave when the counters cannot be read
MAX_PICKS = 6               # presses on battle rewards in one battle
CARD = 0.064                # the width of a card on the troop bar
FIRST = 0.25                # the counter of the first card is always on the left of this
SOME = 12                   # troops of a kind whose counter was not read

# Lines on the grass just outside the base, with the camera zoomed all the way out: (start, end).
SIDES = (
    ((0.13, 0.42), (0.40, 0.06)),       # top left
    ((0.62, 0.06), (0.91, 0.42)),       # top right
    ((0.91, 0.50), (0.73, 0.73)),       # bottom right
    ((0.10, 0.50), (0.26, 0.73)),       # bottom left
)
NAMES = dict(zip(SIDES, ("top left", "top right", "bottom right", "bottom left")))
CENTRE = (0.5, 0.42)
TILE = (0.011, 0.0144)      # one tile of the map, on the same view: its width and its height

# All the way around the base, from its top along the left to the bottom and up again on the right.
AROUND = ((0.40, 0.06), (0.13, 0.42), (0.10, 0.50), (0.50, 1.04), (0.91, 0.50), (0.91, 0.42), (0.62, 0.06))
NEARER = 1.5                # tiles: so much closer to the base a troop may land. Beyond the line is the edge of the map
LOWEST = 0.73               # below it are the buttons and the troop bar: the map has to be moved up for the rest
MOVE_UP = (0.5, 0.66), (0.5, 0.26)      # across the middle of the base, where no troop can land

DEPTH = 44                  # tiles from one side of a base to the other
ZOOM = 1                    # seconds that the map still moves after it was zoomed out. The troop bar stands still

WAVES = 3                   # the spells are cast in this many parts
WAVE_SECONDS = (6, 17)      # between two waves: at least, and at most. A rage spell works for 18 seconds
REACH = 5                   # tiles around its middle that a spell works on

# When little loot comes in any more, a new attack brings more than the rest of this one.
EARLIEST = 35               # seconds after the last hero until the bot looks at that
LOOK_BACK = 15              # seconds: what came in during this time


def along(side, n: int) -> list[tuple[float, float]]:
    (x0, y0), (x1, y1) = side
    return [(x0 + (x1 - x0) * i / (n - 1), y0 + (y1 - y0) * i / (n - 1)) for i in range(n)]


def drop_points(side) -> list[tuple[float, float]]:
    """One burst along a side, ordered so that even a few troops are spread over all of it."""
    points = along(side, BURST)
    return points[::3] + points[1::3] + points[2::3]


def tiles(a, b) -> float:
    """The distance on the map between two places on the screen."""
    return hypot((a[0] - b[0]) / TILE[0], (a[1] - b[1]) / TILE[1])


TRAIL = [at for a, b in zip(AROUND, AROUND[1:]) for at in along((a, b), round(4 * tiles(a, b)))]     # four places on each tile
UPPER = sum(y <= LOWEST for _, y in TRAIL) / len(TRAIL)             # the part of it that can be seen


def around(n: int, lowest: float | None = None) -> list[tuple[float, float]]:
    """n places around the base, others each time: on the part that can be seen, or on the rest down to this height. Each has
    its own stretch of the way and lies anywhere on it, so no side stays empty. In an order that spreads even a few of them."""
    there = [at for at in TRAIL if (at[1] <= LOWEST if lowest is None else LOWEST < at[1] <= lowest)]
    points = [towards(there[int((i + random.random()) * len(there) / n)], CENTRE, random.uniform(0, NEARER)) for i in range(n)]
    if random.random() < 0.5:
        points.reverse()
    thirds = [points[i::3] for i in range(3)]
    random.shuffle(thirds)
    return [at for third in thirds for at in third]


def towards(a, b, distance: float) -> tuple[float, float]:
    """The place this many tiles from a on the way to b, but not beyond b."""
    part = min(1.0, distance / (tiles(a, b) or 1))
    return a[0] + (b[0] - a[0]) * part, a[1] + (b[1] - a[1]) * part


def closest_sides(storages: list[tuple[float, float]], loot: tuple[int, int]) -> list:
    """The sides from which most of the loot is close: usually two or three. The gold storages cannot be told from other
    buildings, so the gold counts as if it was in the middle of the base."""
    gold, elixir = loot
    worth = dict.fromkeys(SIDES, gold / 2)
    for x, y in storages:
        right, down = (x - 0.5) / TILE[0], (y - 0.44) / TILE[1]         # tiles from the middle of the base
        to_bottom_right, to_bottom_left = (down + right) / 2 ** 0.5, (down - right) / 2 ** 0.5
        for side, depth in zip(SIDES, (to_bottom_right, to_bottom_left, -to_bottom_right, -to_bottom_left)):
            worth[side] += elixir / len(storages) * (0.5 - max(-0.5, min(0.5, depth / DEPTH)))
    return [side for side in SIDES if worth[side] >= 0.9 * max(worth.values())]


def left_at(bar: dict[float, int], x: float) -> int:
    """The counter at this place of the troop bar, 0 when the card is used up."""
    return next((n for at, n in bar.items() if abs(at - x) < 0.02), 0)


def spent(before: dict[float, int], now: dict[float, int]) -> list[float]:
    """The cards whose counter went down."""
    return [x for x, n in before.items() if left_at(now, x) < n]


class Armies:
    """The troop bar at the start of the last battles of each account. The army is mostly the same again, so a number that
    cannot be read now, or only a part of it, is most likely what it was before."""

    def __init__(self):
        self.seen = {}
        self.shown = defaultdict(lambda: deque(maxlen=5))       # {places(bar): how many of its cards were troops}, by battle

    def troops(self, bar: dict[float, int]) -> dict[float, int]:
        """The cards of this bar that are troops: as many as in two of the last battles, or else up to the first gap."""
        if not bar or min(bar) >= FIRST:
            return {}
        often = [n for n, times in Counter(self.shown[places(bar)]).items() if times > 1]
        return dict(list(bar.items())[:max(often, default=troop_types(bar))])

    def whole(self, account, bar: dict[float, int]) -> dict[float, int]:
        """This bar, with what is missing on it: the largest number that stood at a place at least twice."""
        last = self.seen.setdefault(account, deque(maxlen=6))
        full = {}
        for x in sorted({x for before in last for x in before}):
            again = [n for n, times in Counter(left_at(before, x) for before in last).items() if n and times > 1]
            if again and not left_at(full, x):
                full[x] = max(again)
        if bar:
            last.append(bar)
        for x, n in bar.items():
            at = next((at for at in full if abs(at - x) < 0.02), x)
            full[at] = max(n, full.get(at, 0))
        return dict(sorted(full.items()))


def places(bar: dict[float, int]) -> tuple[int, ...]:
    """Where the cards with a counter are on this bar, as cards from the first one."""
    return tuple(round((x - min(bar)) / CARD) for x in bar)


def troop_types(bar: dict[float, int]) -> int:
    """How many troop cards the bar starts with: the siege machine and heroes after them have no counter, which
    leaves a gap. A smaller gap can also be one counter that was not read, so it does not count as the end."""
    places = list(bar)
    return next((i for i in range(1, len(places)) if places[i] - places[i - 1] > 0.15), len(places))


def share_out(counts: list[int]) -> list[list[int]]:
    """How many of each spell to cast in each wave: of five 2, 2 and 1. A single one goes into the second wave."""
    return [[int(wave == 1) if n == 1 else (n + WAVES - 1 - wave) // WAVES for n in counts] for wave in range(WAVES)]


def spell_places(fight: list[tuple[float, float]], n: int) -> list[tuple[float, float]]:
    """Where to cast this many spells: on the thick of the fight and a little ahead of it, because the troops go on
    towards the middle of the base. Each next one goes where the others do not reach."""
    ahead, places = [towards(at, CENTRE, 2) for at in fight], []
    for _ in range(n):
        free = [at for at in ahead if all(tiles(at, taken) > 1.4 * REACH for taken in places)]
        places.append(max(free, key=lambda at: sum(tiles(at, other) < REACH for other in free)) if free
                      else towards(places[-1], CENTRE, 1.4 * REACH))
    return places


class Battle:
    """`loot` is what the base offers: (gold, elixir), both 0 when that could not be read. Without it the player started
    this battle, so the bot only watches it and never ends it."""

    def __init__(self, bot, loot):
        self.bot, self.cfg, self.loot = bot, bot.cfg, loot
        self.tap, self.taps, self.press, self.wait, self.clock = bot.tap, bot.taps, bot.press, bot.wait, bot.clock
        self.side = None                # where the heroes were dropped, and the troops unless they go on all sides
        self.cards = []                 # the places of the counters on the troop bar
        self.army, self.troops = None, {}       # what was on it at the beginning, and which of that are troops
        self.sent = ""                  # the keys of the heroes and the siege machine that were dropped
        self.up = 0.0                   # how far the map is moved now, as a part of the picture
        self.on = False                 # the whole army was dropped, and it counts as an attack
        self.picks = 0                  # presses on a battle reward
        self.ability_at = None          # when to use the hero abilities
        self.waves = []                 # the spells still to cast: how many of each card, for each wave
        self.begun, self.landed_at = bot.clock(), 0.0       # when it began, and when the last hero was dropped
        self.cast_at, self.cast_on = 0.0, None      # when and where the last wave was cast
        self.course = []                # (time, loot won, percent destroyed) at every look
        self.slow = 0                   # looks in a row at which a new attack would have brought more
        self.ended = ""                 # why the bot ended it before its time was over

    def bar(self) -> dict[float, int]:
        """What is left on the troop bar. Once its places are known, looking at them is much faster than reading the whole
        picture. That is needed again when there is nothing at them: something can cover the bar."""
        self.bot.frame = self.bot.game.grab()
        left = screen.counters(self.bot.reader, self.bot.frame, self.cards)
        if not self.cards or not left:
            words = screen.read_battle(self.bot.reader, self.bot.frame)
            if self._pick_reward(words):
                words = self._words()
            for at, n in screen.bar_counts(words).items():
                if not left_at(left, at):
                    left[at] = n
        self.cards += [at for at in left if all(abs(at - known) > 0.02 for known in self.cards)]
        return dict(sorted(left.items()))

    def _words(self):
        self.bot.frame = self.bot.game.grab()
        return screen.read_battle(self.bot.reader, self.bot.frame)

    def _pick_reward(self, words) -> bool:
        """During events the game offers a choice of rewards in the middle of a battle: take the loot."""
        offer = screen.reward(words)
        if offer is None or self.picks == MAX_PICKS:
            return False
        self.bot.log(f"Picking {offer[0]} as the battle reward.")
        self.picks += 1
        self.tap(offer[1])
        self.wait(1.5)
        return True

    # --- dropping the army --------------------------------------------------------------------------------------
    def deploy(self) -> None:
        """Drop the whole army, or what is still there of it when the player has interrupted this."""
        sides = list(SIDES)
        random.shuffle(sides)                       # another side of the base each time
        start = left = self.bar() or self.bar()
        again = self.army is not None
        army = left if again else self.bot.army(left)
        if not again:
            self.army = army
            self.troops = self.bot.armies.troops(army)
        self.wait(max(0, self.begun + ZOOM - self.clock()))
        self.bot.trace(f"On the troop bar: {list(left.values())}" + (f", most likely {list(army.values())}" if army != left else ""))
        if self.cfg.deploy == "loot_side":
            self.bot.frame = self.bot.game.grab()
            storages = screen.elixir_storages(self.bot.frame)
            close = closest_sides(storages, self.loot if any(self.loot) else (1, 1))
            sides.sort(key=lambda side: side not in close)
            self.bot.trace(f"{len(storages)} elixir storages seen, {len(close)} sides are close to the loot")
        done = again and not left                   # there was nothing more to drop
        if self.cfg.deploy == "all_sides" and army:
            left, done = self._drop_around({x: left_at(left, x) for x in self.troops} if again else self.troops, left)
        if not left and not self.army:
            self._drop_blind(sides[0])
        elif not done:
            left = self._drop(sides, left)
        if down := [x for x, n in self.troops.items() if left_at(left, x) not in {n, left_at(start, x)} - {0}]:
            self.troops = {x: n for x, n in self.troops.items() if x <= down[-1]}       # the counters after it are of spells
            self.bot.armies.shown[places(self.army)].append(len(self.troops))
        self.side = sides[0]
        for key, spot in zip(SIEGE_KEY + HERO_KEYS, along(self.side, 7)[1:6]):
            if key in self.sent:
                continue
            with self.bot.game.turn:
                self.press(key)
                self.wait(0.15)
                self.tap(spot)
            self.sent += key
            self.wait(0.15)
        self.landed_at = self.cast_at = self.clock()
        if self.cfg.hero_ability_seconds:
            self.ability_at = self.clock() + self.cfg.hero_ability_seconds
        if self.cfg.spells:                         # they are the other cards with a counter
            spells = [max(n, left_at(left, x)) for x, n in {**left, **army}.items() if not left_at(self.troops, x)]
            self.waves = share_out(spells) if spells else [[BLIND] * len(SPELL_KEYS)] * WAVES

    def _points(self, side) -> list[tuple[float, float]]:
        return around(BURST) if self.cfg.deploy == "all_sides" else drop_points(side)

    def _drop_around(self, troops: dict[float, int], left: dict[float, int]) -> tuple[dict[float, int], bool]:
        """Drop these troops all the way around the base: of each kind first those for the part that can be seen, then the map
        is moved up for the others. Returns what is left on the bar, and whether it has no troops any more."""
        self._move_back()
        first = min(troops, default=0.2)
        known = {round((x - first) / CARD): n for x, n in troops.items()}
        cards = [(key, first + i * CARD, known.get(i, SOME)) for i, key in enumerate(TROOP_KEYS[:max(known, default=0) + 1])]
        rest, landed = {}, False
        for i, (key, card, many) in enumerate(cards):
            seen = round(many * UPPER) or 1
            before, left = left, self._drop_at(key, around(seen))
            if landed and left_at(before, card) == left_at(left, card) > 0:
                before, left = left, self._drop_at(key, around(2))      # once more: a press can get lost
                if left_at(before, card) == left_at(left, card):
                    last = max(k for k in known if k < i)       # it is a spell. Right before it are the siege machine and heroes
                    cards, known = cards[:last + 1], {k: n for k, n in known.items() if k <= last}
                    break
            landed = landed or bool(spent(before, left))
            rest[card] = max(many - seen, left_at(left, card))
        rest = {card: rest[card] for _, card, _ in cards}
        moved = self._move_map(*MOVE_UP)
        up = self.up = moved[1] if moved else MOVE_UP[1][1] - MOVE_UP[0][1]     # as far as it was dragged, if that is not seen
        if moved and up < -0.05:
            for key, card, _ in cards:
                while many := rest[card]:
                    left = self._drop_at(key, [(x + moved[0], y + up) for x, y in around(many, LOWEST - up)])
                    rest[card] = left_at(left, card)
                    if rest[card] >= many:
                        break                       # nothing lands there
        self._move_back()
        self.bot.trace(f"Around the base: {[many for _, _, many in cards]}, the map moved by {moved and round(up, 2)}, "
                       f"left {list(rest.values())}")
        return left, len(known) == len(cards) and not any(rest.values())

    def _drop_at(self, key: str, points: list) -> dict[float, int]:
        """Drop one troop of this kind at each of these places. Returns what is left on the bar."""
        self.press(key)
        self.wait(0.1)
        for i in range(0, len(points), BURST):
            self.taps(points[i:i + BURST])
        return self.bar()

    def _move_map(self, start, end) -> tuple[float, float] | None:
        """Drag the map. Returns how far it has moved: at its edge it stops."""
        before = self.bot.game.grab()
        self.bot.drag(start, end)
        self.wait(0.2)
        return screen.moved(before, self.bot.game.grab())

    def _move_back(self) -> None:
        if abs(self.up) > 0.01:
            self.bot.drag((0.5, 0.3), (0.5, 0.3 - self.up))
        self.up = 0.0

    def _drop(self, sides: list, left: dict[float, int]) -> dict[float, int]:
        """Drop all troops, on the first of these sides. Another one comes to the front if nothing lands there. Returns
        what is left on the bar."""
        types, idle, landed, cards = len(self.troops) or troop_types(left), 0, False, {}
        for number, key in enumerate(TROOP_KEYS, 1):
            self.press(key)
            self.wait(0.1)
            used = []
            for burst in range(MAX_BURSTS):
                self.taps(self._points(sides[0]))
                before, left = left, self.bar()
                gone = spent(before, left)
                if gone:
                    used, landed = gone, True
                    if not any(left_at(left, x) for x in gone):
                        break                       # that card is used up
                elif not landed and burst + 1 < len(SIDES):
                    sides.append(sides.pop(0))      # nothing landed at all yet: try another side
                else:
                    break
            if used:
                cards[key], idle = used[0], 0
            else:
                idle += 1
                if idle >= (1 if number > types else 2):
                    break                           # that was all of them
        for key, x in cards.items():                # a counter that was not read once looked used up: finish it
            while before := left_at(left, x):
                self.press(key)
                self.wait(0.1)
                self.taps(drop_points(sides[0]))
                left = self.bar()
                if left_at(left, x) >= before:
                    break
        return left

    def _drop_blind(self, side) -> None:
        """The counters cannot be read: every card gets as many taps as there can be troops of one kind."""
        for key in TROOP_KEYS:
            self.press(key)
            self.wait(0.1)
            for _ in range(BLIND):
                self.taps(self._points(side))

    # --- while it goes on ---------------------------------------------------------------------------------------
    def _abilities(self) -> None:
        """Use the hero abilities once their time has come: a second press of a hero's key."""
        if self.ability_at is not None and self.clock() >= self.ability_at:
            for key in HERO_KEYS:
                self.press(key)
            self.ability_at = None

    def _follow(self) -> None:
        """Cast the next wave of spells when the fight has begun, or has moved on from where the last wave works."""
        if not self.waves:
            return
        fight, waited = screen.fight(self.bot.frame), self.clock() - self.cast_at
        soonest, latest = WAVE_SECONDS
        if self.cast_on is None:
            due = len(fight) > 1
        else:
            beyond = [at for at in fight if min(tiles(at, on) for on in self.cast_on) > REACH]
            due = len(beyond) > len(fight) / 2
        if waited < soonest or not (due or waited > latest):
            return
        wave, number = self.waves[0], WAVES + 1 - len(self.waves)
        depth = 0.1 + 0.15 * number                 # of the way to the middle, when no fight can be seen
        blind = [(x + (CENTRE[0] - x) * depth, y + (CENTRE[1] - y) * depth) for x, y in along(self.side, 5)[1:4]]
        places = spell_places(fight or blind, max(wave, default=1) or 1)
        for key, n in zip(SPELL_KEYS, wave):
            if n:
                with self.bot.game.turn:
                    self.press(key)
                    self.wait(0.1)
                    for place in places[:n]:
                        self.tap(place)
                        self.wait(0.1)
        self.bot.trace(f"Spells {number}/{WAVES}: {wave} at " + ", ".join(f"({x:.2f}, {y:.2f})" for x, y in places)
                       + f", {len(fight)} fights seen")
        self.cast_on, self.cast_at = places, self.clock()
        if number == WAVES:
            self._empty(places)
        self.waves.pop(0)                           # not before it is cast: the player can interrupt it

    def _empty(self, places) -> None:
        """Cast what is still there after the last wave: a counter that was not read, or a spell that did not land."""
        left = self.bar()
        for key in SPELL_KEYS:
            if not left:
                break                               # every counter is at 0
            self.press(key)
            self.wait(0.1)
            for _ in range(4):
                for place in places + [towards(at, CENTRE, REACH) for at in places]:
                    self.tap(place)
                    self.wait(0.1)
                before, left = left, self.bar()
                if not any(left_at(left, x) for x in spent(before, left)):
                    break                           # used up, or no such card

    @property
    def where(self) -> str:
        return "all sides" if self.cfg.deploy == "all_sides" else NAMES.get(self.side, "")

    @property
    def taken(self) -> int:
        """Gold and elixir together, as counted on the screen at the last look."""
        return self.course[-1][1] if self.course else 0

    @property
    def destroyed(self) -> int:
        """Percent of the base, at the last look."""
        return self.course[-1][2] if self.course else 0

    def _worth_more(self) -> bool:
        """This battle still brings at least as much as a new attack would in the same time."""
        pace, now = self.bot.pace(), self.course[-1]
        before = [look for look in self.course if now[0] - look[0] >= LOOK_BACK]
        if not (self.cfg.end_early and any(self.loot) and pace and before) or self.waves \
                or now[0] - self.landed_at < EARLIEST:
            return True
        seconds, loot, percent = (b - a for a, b in zip(before[-1], now))
        gain = loot / seconds
        if now[2] < 50 and percent > 0:             # half of the base brings a star, and with it the bonus
            gain += self.bot.bonus / ((50 - now[2]) / percent * seconds)
        self.slow = 0 if gain >= pace else self.slow + 1
        return self.slow < 2                        # one number can be read wrong

    def fight(self) -> None:
        """Watch the battle until it is over, then count the loot. The bot's loop presses Return Home."""
        watched_from = changed_at = self.clock()
        left, destroyed, won = self.loot, None, None
        while True:
            seen = self.bot.pages.arrived() or self.bot.look()
            now = self.clock()
            if seen.state == RESULTS:
                won = self._winnings()
                break
            if seen.state in (HOME, MENU, ARMY, SCOUT, LOST, BLOCKED):
                break                               # the player went home already: the loop goes on from there
            if now - watched_from > 300:
                raise Problem("The battle did not finish, so I stopped.")
            self._abilities()
            if self.loot and self._pick_reward(seen.words):
                continue
            if seen.state == BATTLE:
                self._follow()
            current, damage = screen.loot(seen.words), screen.damage(seen.words)
            if (current or left, damage or destroyed) != (left, destroyed):
                left, destroyed, changed_at = current or left, damage or destroyed, now
            if seen.state == BATTLE and self.loot:
                self.course.append((now, sum(self.loot) - sum(left), destroyed or 0))
                if 0 < self.cfg.end_when_idle_seconds < now - changed_at:
                    self._end(seen, "Nothing is being destroyed any more, ending the battle.")
                    changed_at = self.clock()
                elif not self._worth_more():
                    self._end(seen, "Only a little loot still comes in, ending the battle.")
            self.bot.pages.expect(RESULTS)
        if self.loot:
            self.bot.trace(f"The course of this battle: {self._story()}")
            got = won or screen.Won(max(0, self.loot[0] - left[0]), max(0, self.loot[1] - left[1]))
            self.bot.finished(self, got, sure=bool(won))

    def _end(self, seen, why: str) -> None:
        if why != self.ended:
            self.bot.log(why)
            self.ended = why
        self.bot.pages.turn(seen)
        for _ in range(5):
            asked = self.bot.pages.arrived() or self.bot.look()
            if asked.state == DIALOG and self.bot.pages.steady(asked):
                self.bot.pages.turn(asked)
                return
            if asked.state not in (DIALOG, BATTLE, UNKNOWN):
                return
            self.wait(0.2)

    def _story(self) -> str:
        """Seconds since the last hero was dropped, thousands of loot taken and percent destroyed, every five seconds."""
        looks, said = [], None
        for at, loot, percent in self.course:
            if said is None or at - said >= 5 or at == self.course[-1][0]:
                looks.append(f"{at - self.landed_at:.0f} s {loot / 1000:.0f}k {percent}%")
                said = at
        return ", ".join(looks)

    def _winnings(self) -> screen.Won | None:
        """The loot on the results screen. Its numbers show up late and count up: look until they stand still, and are not
        less than what was taken in the battle. That can have been read wrong, so it does not wait for it for long."""
        won, since = None, self.clock()
        while self.clock() - since < 10:
            now = self._possible(screen.read_winnings(self.bot.reader, self.bot.frame))
            if now and now == won and (now.gold + now.elixir - now.bonus >= 0.9 * self.taken or self.clock() - since > 3):
                return won
            won = now or won
            self.wait(0.4)
            self.bot.frame = self.bot.game.grab()
            if not self.bot.pages.shows(RESULTS) and self.bot.look().state != RESULTS:
                break
        return won

    def _possible(self, won) -> screen.Won | None:
        """What was won, or None when that is more than there was: then a digit too many was read, and it would spoil the
        sum of the night and what the bot expects from an attack."""
        most = self.loot if any(self.loot or ()) else (screen.MOST_LOOT, screen.MOST_LOOT)
        if won and won.bonus <= screen.EVENT * screen.MOST_BONUS \
                and all(n - won.bonus <= screen.EVENT * there for n, there in zip(won, most)):
            return won
        return None
