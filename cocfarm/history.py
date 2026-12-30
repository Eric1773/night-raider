"""What all runs so far brought, read from the log file of the app."""
import re
import time
from collections import defaultdict
from dataclasses import dataclass, field, fields, replace

NIGHT = 3600                # seconds between two runs, at most, that belong together
PIECE = 1_000_000           # bytes of the log that are read at once, so that a long one does not hold up the window
AMOUNTS = r"([\d,]+) gold, ([\d,]+) elixir"
FARM = re.compile(r"\[(\d+)\] ")              # with several windows of the game: the lines of all but the first one begin so
STARTED = re.compile(r"Started, version ")
OFFER = re.compile(rf"(Attacking|Skipping): {AMOUNTS}")
OVER = re.compile(rf"Battle \d+ over: {AMOUNTS}(?:, ([\d,]+) dark)?")
WALLS = re.compile(r"Upgraded (a|\d+) walls? for ([\d,]+) ((?:gold|elixir)?)")
LOOKING = re.compile(r"Looking for upgrades: (.+)\.$")
UPGRADE = re.compile(r"(Started the upgrade of|Upgraded the equipment) (.+?) for (\d[\w, ]+)\.$")
COST = re.compile(r"([\d,]+) ([a-z ]+?)(?= and |$)")
FULL = re.compile(r"Storages: (?:(gold|elixir)(?: and (elixir))? (?:is|are) full|there is room again)\.")
AWAY = re.compile(r"The game is open on another device\.")
MINES = re.compile(rf"Emptied your mines and collectors: {AMOUNTS}")
NIGHT_OVER = re.compile(r"Builder Base: attack \d+ over(?:, (\d+)% destroyed)?(?:, (\d) stars?)?")
NIGHT_PAID = re.compile(r"The Builder Base paid (?:(\d+) stars? for the bonus)?(?: and )?(?:([\d,]+) builder gold)?")
NIGHT_WALLS = re.compile(r"Builder Base: upgraded (a|\d+) walls? for ([\d,]+) builder (gold|elixir)\.")
NIGHT_UPGRADE = re.compile(r"Builder Base: started the upgrade of (.+) for ([\d,]+ builder (?:gold|elixir))\.")
CART = re.compile(r"The elixir cart had ([\d,]+) builder elixir\.")
ACCOUNT = re.compile(r"Account (\d+), level (\d+)")
END = re.compile(r"(.+?) Attacks: \d+\.(?: Loot taken: |$)")
BREAK = re.compile(r"(Your storages are full, and nothing can be bought now\.)")
AGAIN = re.compile("Attacking: |Skipping: |Upgraded |Started the upgrade |Emptied your |Account ")   # it is over

LISTS = "battles", "dark", "lost", "walls", "upgrades", "mines", "seen", "fights", "away", "nights", "raids", "night_walls", "night_upgrades"     # of a run


@dataclass
class Run:
    start: float
    end: float                                      # so far, while it goes on
    farm: int = 1                                   # the number of its window: several can farm at the same time
    reason: str = ""                                # why it stopped
    again: bool = False                             # it goes on after a break
    battles: list = field(default_factory=list)     # (time, gold, elixir)
    dark: list = field(default_factory=list)        # (time, dark elixir) of those that brought some
    lost: list = field(default_factory=list)        # (time, gold and elixir): did not fit, the storages were full
    walls: list = field(default_factory=list)       # (time, how many, what they cost)
    upgrades: list = field(default_factory=list)    # (time, what, what it cost, which kind): all but walls
    mines: list = field(default_factory=list)       # (time, gold, elixir)
    seen: list = field(default_factory=list)        # (time, gold, elixir, whether it attacked) of every base
    fights: list = field(default_factory=list)      # (time, loot the base had, loot it brought)
    away: list = field(default_factory=list)        # (time,) at which another device took over the game
    nights: list = field(default_factory=list)      # (time, attacks, stars, gold, elixir) of the Builder Base
    raids: list = field(default_factory=list)       # (time, percent, stars, gold) of each attack there. None: not known
    night_walls: list = field(default_factory=list)     # (time, how many, what they cost) there
    night_upgrades: list = field(default_factory=list)  # (time, what, what it cost): all else there
    accounts: list = field(default_factory=list)    # (time, number, level): whose village it is from then on
    whole: object = None                            # the run that this one is a part of, see only()

    def parts(self) -> list[tuple]:
        """(number of an account or None, start, end) of the times in which this account was open, the first one first."""
        times = [self.start, *(at for at, *_ in self.accounts[1:]), float("inf")]
        return list(zip([number for _, number, _ in self.accounts] or [None], times, times[1:]))


def number(text: str) -> int:
    return int(text.replace(",", ""))


def costs(text: str) -> dict[str, int]:
    """840 shiny ore and 100 glowy ore"""
    return {kind: number(much) for much, kind in COST.findall(text)}


def real(won: int, offered: int) -> int:
    """Versions before 1.6.5 believed a number that was read with digits too many. An event can triple the loot, and the
    bonus comes on top."""
    while won > (3 * offered + 1_500_000 if offered else 15_000_000):
        won //= 10
    return won


class History:
    """`same`: the numbers that accounts had by mistake, see accounts.py."""

    def __init__(self, path, same=None):
        self.path, self.same = path, same or {}
        self._begin()

    def _begin(self) -> None:
        self.runs: list[Run] = []
        self.read_to, self.rest = 0, b""            # how far the file is read, and the start of its last line
        self.now: dict[int, Run] = {}               # the run that goes on in each window
        self.breaks = {}                            # {window: whose village it is} where the bot takes a break
        self.offer = {}                             # the loot of the base that is attacked there
        self.kind = {}                              # which upgrades it looks for there
        self.full = {}                              # the kinds of loot for which there is no room
        self.hour = "", 0.0                         # of the last line: working out the time of each one takes long

    def read(self) -> bool:
        """Read the next piece of the file. True if there was one."""
        try:
            with open(self.path, "rb") as file:
                if file.seek(0, 2) < self.read_to:  # it was emptied or replaced
                    self._begin()
                file.seek(self.read_to)
                piece = file.read(PIECE)
        except OSError:
            return False
        self.read_to += len(piece)
        *lines, self.rest = (self.rest + piece).split(b"\n")
        for line in lines:
            self._line(line.decode("utf-8", "replace").rstrip())
        return bool(piece)

    def _time(self, line: str) -> float:
        """2026-12-22 17:44:57 as seconds."""
        if line[:13] != self.hour[0]:
            year, month, day, hour = int(line[:4]), int(line[5:7]), int(line[8:10]), int(line[11:13])
            self.hour = line[:13], time.mktime((year, month, day, hour, 0, 0, 0, 0, -1))
        return self.hour[1] + int(line[14:16]) * 60 + int(line[17:19])

    def _line(self, line: str) -> None:
        try:
            now, says = self._time(line), line[21:]
        except ValueError:
            return
        farm = 1
        if found := FARM.match(says):
            farm, says = int(found[1]), says[found.end():]
        again = farm in self.breaks and AGAIN.match(says)
        if STARTED.match(says) or again or farm not in self.now and says.startswith("Attacking: "):
            whose = self.breaks.pop(farm, [])
            if not again:
                self.full.pop(farm, None)           # the bot has to find that out again
            self.now[farm] = Run(now, now, farm, again=bool(again), accounts=whose if again else [])
            self.runs.append(self.now[farm])
        if farm not in self.now:
            return
        run = self.now[farm]
        run.end = now
        if found := OFFER.match(says):
            loot, attacks = (number(found[2]), number(found[3])), found[1] == "Attacking"
            run.seen.append((now, *loot, attacks))
            if attacks:
                self.offer[farm] = loot
        elif found := OVER.match(says):
            offer = self.offer.pop(farm, (0, 0))
            won = [real(number(won), offered) for won, offered in zip(found.groups(), offer)]
            run.battles.append((now, *won))
            if found[3]:
                run.dark.append((now, number(found[3])))
            if any(offer):
                run.fights.append((now, sum(offer), sum(won)))
            if much := sum(won[kind == "elixir"] for kind in self.full.get(farm, ())):
                run.lost.append((now, much))
        elif found := WALLS.match(says):
            run.walls.append((now, 1 if found[1] == "a" else int(found[1]), number(found[2])))
            self._paid(farm, {found[3]})
        elif found := LOOKING.match(says):
            self.kind[farm] = found[1]
        elif found := UPGRADE.match(says):
            equipment, what, cost = found.groups()
            run.upgrades.append((now, what, cost, "equipment" if equipment[0] == "U" else self.kind.get(farm, "")))
            self._paid(farm, costs(cost))
        elif found := FULL.match(says):
            self.full[farm] = [kind for kind in found.groups() if kind]
        elif AWAY.match(says):
            run.away.append((now,))
        elif found := MINES.match(says):
            run.mines.append((now, number(found[1]), number(found[2])))
        elif found := NIGHT_OVER.match(says):
            run.nights.append((now, 1, 0, 0, 0))
            run.raids.append((now, *(int(one) if one else None for one in found.groups()), 0))
        elif found := NIGHT_PAID.match(says):
            run.nights.append((now, 0, int(found[1] or 0), number(found[2] or "0"), 0))
            if run.raids:
                run.raids[-1] = *run.raids[-1][:3], number(found[2] or "0")
        elif found := NIGHT_WALLS.match(says):
            run.night_walls.append((now, 1 if found[1] == "a" else int(found[1]), number(found[2])))
        elif found := NIGHT_UPGRADE.match(says):
            run.night_upgrades.append((now, *found.groups()))
        elif found := CART.match(says):
            run.nights.append((now, 0, 0, 0, number(found[1])))
        elif found := ACCOUNT.match(says):
            whose = int(found[1])
            run.accounts.append((now, self.same.get(whose, whose), int(found[2])))
        elif found := BREAK.match(says) or END.match(says):
            run.reason = found[1]
            if found.re is BREAK:                   # what comes after it counts as another run
                self.breaks[farm] = run.accounts[-1:]
            del self.now[farm]

    def _paid(self, farm: int, kinds) -> None:
        """There is room again for what this was bought with."""
        self.full[farm] = [kind for kind in self.full.get(farm, ()) if kind not in kinds]


@dataclass
class Sum:
    """What there was from one time to another."""
    gold: int = 0
    elixir: int = 0
    attacks: int = 0
    walls: int = 0
    mined: int = 0              # gold and elixir from the mines and collectors
    skipped: int = 0
    seconds: float = 0
    dark: int = 0               # dark elixir, which is no part of the loot below
    upgrades: int = 0           # all but walls
    lost: int = 0               # gold and elixir that did not fit into full storages

    def __add__(self, other):
        return Sum(*(getattr(self, f.name) + getattr(other, f.name) for f in fields(self)))

    @property
    def loot(self) -> int:
        return self.gold + self.elixir

    @property
    def an_hour(self) -> float:
        return self.loot / self.seconds * 3600 if self.seconds else 0

    @property
    def an_attack(self) -> float:
        return self.loot / self.attacks if self.attacks else 0


def amount(number: float) -> str:
    return f"{number / 1e9:.2f} billion" if number >= 1e9 else f"{number / 1e6:.1f} million" if number >= 1e6 \
        else f"{number:,.0f}"


def total(runs, start: float = 0, end: float = float("inf")) -> Sum:
    """Time in which several of them went on, in different windows of the game, counts once."""
    made, until = Sum(), start
    for run in runs:
        if run.end < start or run.start >= end:
            continue
        battles, walls, mines, dark, upgrades, lost = ([one for one in those if start <= one[0] < end] for those in (
            run.battles, run.walls, run.mines, run.dark, run.upgrades, run.lost))
        made += Sum(sum(gold for _, gold, _ in battles), sum(elixir for *_, elixir in battles), len(battles),
                    sum(many for _, many, _ in walls), sum(a + b for _, a, b in mines),
                    sum(start <= at < end and not attacked for at, _, _, attacked in run.seen),
                    max(0, min(run.end, end) - max(run.start, until)), sum(much for _, much in dark), len(upgrades),
                    sum(much for _, much in lost))
        until = max(until, run.end)
    return made


def only(runs, number: int | None) -> list[Run]:
    """These runs as if there had been no other account: each time in which this one was open is a run of its own."""
    made = []
    for run in runs:
        for whose, start, end in run.parts():
            if whose == number:
                lists = {name: [one for one in getattr(run, name) if start <= one[0] < end] for name in LISTS}
                made.append(replace(run, start=max(run.start, start), end=min(run.end, end), whole=run, **lists))
    return made


def night(runs, number: int, before: float = 0) -> list[Run]:
    """The last runs of this account that belong together: between two of them the bot took a break, or it was only a short
    pause, as for an update. With `before`, those that a run goes on with that began at this moment."""
    made, first = [], int(before)
    for run in reversed(runs):
        if before and run.start >= int(before) or number not in [whose for whose, *_ in run.parts()]:
            continue
        for part in reversed(only([run], number)):
            if first and first - part.end > NIGHT and not (made and made[-1].again):
                return made[::-1]
            made.append(part)
            first = part.start
    return made[::-1]


def by_account(runs, since: float = 0) -> dict[int | None, Sum]:
    """What each account brought, by its number, the newest one first. None: versions that did not tell them apart."""
    made = {}
    for run in reversed(runs):
        for number, start, end in reversed(run.parts()):
            if run.end >= since and end > since:
                made[number] = made.get(number, Sum()) + total([run], max(start, since), end)
    return made


@dataclass
class Bought:
    """Everything of one kind."""
    many: int = 0
    loot: int = 0                                   # gold and elixir
    dark: int = 0
    names: dict = field(default_factory=dict)       # {what: how often}, the first one first


def bought(runs, start: float = 0, end: float = float("inf")) -> dict[str, Bought]:
    """What was bought in this time: walls, heroes, laboratory, ... "" if a version did not say which kind it was."""
    made = {}
    things = [(at, "walls", "", many, {"gold": paid}) for run in runs for at, many, paid in run.walls] + \
             [(at, kind, what, 1, costs(cost)) for run in runs for at, what, cost, kind in run.upgrades]
    for at, kind, what, many, paid in sorted(things, key=lambda one: one[0]):
        if start <= at < end:
            one = made.setdefault(kind, Bought())
            one.many, one.loot = one.many + many, one.loot + paid.get("gold", 0) + paid.get("elixir", 0)
            one.dark += paid.get("dark elixir", 0)
            one.names[what] = one.names.get(what, 0) + many
    return made


@dataclass
class Records:
    attack: tuple = (0, 0)                          # (when, how much) of the best one
    hour: tuple = (0, 0)
    day: tuple = (0, 0)
    walls: tuple = (0, 0)                           # on one day
    run: tuple = (0, 0)                             # the longest one: when it started, how many seconds it took


def day_start(moment: float) -> float:
    day = time.localtime(moment)
    return time.mktime((day.tm_year, day.tm_mon, day.tm_mday, 0, 0, 0, 0, 0, -1))


def records(runs) -> Records:
    hours, best = defaultdict(int), Records()
    days, walls = defaultdict(int), defaultdict(int)
    for run in runs:
        for at, gold, elixir in run.battles:
            best.attack = max(best.attack, (at, gold + elixir), key=lambda one: one[1])
            hours[at // 3600 * 3600] += gold + elixir
        for at, many, _ in run.walls:
            walls[day_start(at)] += many
        best.run = max(best.run, (run.start, run.end - run.start), key=lambda one: one[1])
    for hour, loot in hours.items():
        days[day_start(hour)] += loot
    best.hour, best.day, best.walls = (max(those.items(), key=lambda one: one[1], default=(0, 0))
                                       for those in (hours, days, walls))
    return best


def growth(runs) -> list[tuple[float, int, int]]:
    """(time, gold, elixir) after each battle: all there was until then."""
    made, gold, elixir = [], 0, 0
    for at, more_gold, more_elixir in sorted(battle for run in runs for battle in run.battles):
        gold, elixir = gold + more_gold, elixir + more_elixir
        made.append((at, gold, elixir))
    return made
