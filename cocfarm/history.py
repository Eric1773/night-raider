"""What all runs so far brought, read from the log file of the app."""
import re
import time
from collections import defaultdict
from dataclasses import dataclass, field, fields

PIECE = 1_000_000           # bytes of the log that are read at once, so that a long one does not hold up the window
AMOUNTS = r"([\d,]+) gold, ([\d,]+) elixir"
STARTED = re.compile(r"Started, version ")
OFFER = re.compile(rf"(Attacking|Skipping): {AMOUNTS}")
OVER = re.compile(rf"Battle \d+ over: {AMOUNTS}")
WALLS = re.compile(r"Upgraded (a|\d+) walls? for ([\d,]+) ")
MINES = re.compile(rf"Emptied your mines and collectors: {AMOUNTS}")
ACCOUNT = re.compile(r"Account (\d+), level (\d+)")
END = re.compile(r"(.+?) Attacks: \d+\.(?: Loot taken: |$)")


@dataclass
class Run:
    start: float
    end: float                                      # so far, while it goes on
    reason: str = ""                                # why it stopped
    battles: list = field(default_factory=list)     # (time, gold, elixir)
    walls: list = field(default_factory=list)       # (time, how many, what they cost)
    mines: list = field(default_factory=list)       # (time, gold, elixir)
    seen: list = field(default_factory=list)        # (time, gold, elixir, whether it attacked) of every base
    fights: list = field(default_factory=list)      # (time, loot the base had, loot it brought)
    accounts: list = field(default_factory=list)    # (time, number, level): whose village it is from then on

    def parts(self) -> list[tuple]:
        """(number of an account or None, start, end) of the times in which this account was open, the first one first."""
        times = [self.start, *(at for at, *_ in self.accounts[1:]), float("inf")]
        return list(zip([number for _, number, _ in self.accounts] or [None], times, times[1:]))


def number(text: str) -> int:
    return int(text.replace(",", ""))


def real(won: int, offered: int) -> int:
    """Versions before 1.6.5 believed a number that was read with digits too many. An event can triple the loot, and the
    bonus comes on top."""
    while won > (3 * offered + 1_500_000 if offered else 15_000_000):
        won //= 10
    return won


class History:
    def __init__(self, path):
        self.path = path
        self._begin()

    def _begin(self) -> None:
        self.runs: list[Run] = []
        self.read_to, self.rest = 0, b""            # how far the file is read, and the start of its last line
        self.offer = 0, 0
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
        going_on = bool(self.runs) and not self.runs[-1].reason
        if STARTED.match(says) or not going_on and says.startswith("Attacking: "):
            self.runs.append(Run(now, now))
            going_on = True
        if not going_on:
            return
        run = self.runs[-1]
        run.end = now
        if found := OFFER.match(says):
            loot, attacks = (number(found[2]), number(found[3])), found[1] == "Attacking"
            run.seen.append((now, *loot, attacks))
            self.offer = loot if attacks else self.offer
        elif found := OVER.match(says):
            won = [real(number(won), offered) for won, offered in zip(found.groups(), self.offer)]
            run.battles.append((now, *won))
            if any(self.offer):
                run.fights.append((now, sum(self.offer), sum(won)))
            self.offer = 0, 0
        elif found := WALLS.match(says):
            run.walls.append((now, 1 if found[1] == "a" else int(found[1]), number(found[2])))
        elif found := MINES.match(says):
            run.mines.append((now, number(found[1]), number(found[2])))
        elif found := ACCOUNT.match(says):
            run.accounts.append((now, int(found[1]), int(found[2])))
        elif found := END.match(says):
            run.reason = found[1]


@dataclass
class Sum:
    """What there was from one time to another."""
    gold: int = 0
    elixir: int = 0
    attacks: int = 0
    walls: int = 0
    paid: int = 0               # for these walls
    mined: int = 0              # gold and elixir from the mines and collectors
    skipped: int = 0
    seconds: float = 0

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
    made = Sum()
    for run in runs:
        if run.end < start or run.start >= end:
            continue
        battles, walls, mines = ([one for one in those if start <= one[0] < end] for those in (run.battles, run.walls, run.mines))
        made += Sum(sum(gold for _, gold, _ in battles), sum(elixir for *_, elixir in battles), len(battles),
                    sum(many for _, many, _ in walls), sum(paid for *_, paid in walls), sum(a + b for _, a, b in mines),
                    sum(start <= at < end and not attacked for at, _, _, attacked in run.seen),
                    min(run.end, end) - max(run.start, start))
    return made


def by_account(runs, since: float = 0) -> dict[int | None, Sum]:
    """What each account brought, by its number, the newest one first. None: versions that did not tell them apart."""
    made = {}
    for run in reversed(runs):
        for number, start, end in reversed(run.parts()):
            if run.end >= since and end > since:
                made[number] = made.get(number, Sum()) + total([run], max(start, since), end)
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
    for run in runs:
        for at, more_gold, more_elixir in run.battles:
            gold, elixir = gold + more_gold, elixir + more_elixir
            made.append((at, gold, elixir))
    return made
