"""When an account plays: times that come again every week, each in one of its two bases. They are set for the days on which
they begin, and one that ends no later than it begins goes on past midnight. From them comes what the player sees weeks ahead."""
import time
from typing import NamedTuple

from .history import only

HOME, BUILDER = "home", "builder"
WEEK = "0123456"                                # the days of a week, Monday first
DAYS = "Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"
WHOLE = 24 * 60                                 # minutes of a day
AHEAD = 10                                      # days in which everything that comes every week has come once
LEARNED = 20 * 3600                             # so many seconds of play tell how much an hour brings
MOST = 20                                       # times of one account


class Block(NamedTuple):
    """What the player sets. The times are minutes since midnight."""
    days: str
    start: int
    end: int
    base: str = HOME

    @property
    def minutes(self) -> int:
        return (self.end - self.start) % WHOLE or WHOLE


class Time(NamedTuple):
    """One of the times that come out of that."""
    start: float
    end: float
    base: str


def blocks(those) -> tuple[Block, ...]:
    """These times in their order. Raises a ValueError if there is something wrong with them."""
    made = []
    for days, start, end, base in those:
        if not isinstance(days, str) or not days or set(days) - set(WEEK):
            raise ValueError("a time needs at least one day")
        if any(isinstance(at, bool) or not isinstance(at, int) or not 0 <= at < WHOLE for at in (start, end)):
            raise ValueError("a time of day must be less than 1440, the minutes of a day")
        if base not in (HOME, BUILDER):
            raise ValueError('the base must be "home" or "builder"')
        made.append(Block("".join(sorted(set(days))), start, end, base))
    if len(made) > MOST:
        raise ValueError(f"an account can have {MOST} times at most")
    made.sort(key=lambda one: (one.start, one.days))
    if clash(made):
        raise ValueError("an account cannot play at two times at once")
    return tuple(made)


def clash(plan) -> tuple[Block, Block] | None:
    """Two of these times that are at the same moment, or one that begins again before it is over."""
    taken = sorted((int(day) * WHOLE + one.start, int(day) * WHOLE + one.start + one.minutes, n)
                   for n, one in enumerate(plan) for day in one.days)
    if not taken:
        return None
    first = taken[0]
    for before, after in zip(taken, (*taken[1:], (first[0] + 7 * WHOLE, 0, first[2]))):
        if after[0] < before[1]:
            return plan[before[2]], plan[after[2]]
    return None


def midnight(moment: float, days: int = 0) -> float:
    """The start of that day, or of the one so many days later."""
    day = time.localtime(moment)
    return time.mktime((day.tm_year, day.tm_mon, day.tm_mday + days, 0, 0, 0, 0, 0, -1))


def monday(moment: float, weeks: int = 0) -> float:
    """The start of that week, or of the one so many weeks later."""
    return midnight(moment, 7 * weeks - time.localtime(moment).tm_wday)


def times(plan, since: float, until: float) -> list[Time]:
    """All that lie between these two moments, or partly so, one after the other."""
    made, n = [], -1
    while (start := midnight(since, n)) < until:
        day = time.localtime(start)
        date = day.tm_year, day.tm_mon, day.tm_mday
        for one in plan:
            if str(day.tm_wday) in one.days:
                made.append(Time(time.mktime((*date, *divmod(one.start, 60), 0, 0, 0, -1)),
                                 time.mktime((*date[:2], date[2] + (one.end <= one.start), *divmod(one.end, 60), 0, 0, 0, -1)), one.base))
        n += 1
    return sorted(one for one in made if one.end > since and one.start < until)


def on(plan, moment: float) -> Time | None:
    """The time that is on at this moment."""
    return next(iter(times(plan, moment, moment + 1)), None)


def following(plan, moment: float) -> Time | None:
    """The first one that begins after this moment."""
    return next((one for one in times(plan, moment, moment + AHEAD * 86400) if one.start > moment), None)


def ends(plan, moment: float, base: str) -> float | None:
    """When a run in this base ends that goes on now. At the end of the time that is on, or of the next one, unless one in the
    same base follows at once. A time in the other base ends it, too. None: never."""
    until = None
    for one in times(plan, moment, moment + AHEAD * 86400):
        if one.base != base:
            if one.start > moment:                      # else the player has started it there although it is time for the other base
                return min(until or one.start, one.start)
        elif until is None or one.start <= until:
            until = one.end
        else:
            return until
    return until if until and until < moment + (AHEAD - 1) * 86400 else None


def hours(plan) -> float:
    """Of play in a week."""
    return sum(one.minutes * len(one.days) for one in plan) / 60


def days_of(days: str) -> str:
    """Every day, Mon to Fri, or Mon, Wed, Sat"""
    if days == WEEK:
        return "Every day"
    if len(days) > 2 and days in WEEK:
        return f"{DAYS[int(days[0])]} to {DAYS[int(days[-1])]}"
    return ", ".join(DAYS[int(day)] for day in days)


# --- what comes out of it ------------------------------------------------------------------------------------------
class Pace(NamedTuple):
    """What an hour of play in a base brings."""
    loot: float = 0
    attacks: float = 0
    walls: float = 0
    gold: float = 0
    elixir: float = 0


def there(run) -> bool:
    """Whether it was in the Builder Base."""
    return bool(run.raids) and not run.battles


def paces(runs, number: int) -> dict[str, Pace]:
    """By the last hours that this account has played in each of its bases. Nothing for a base without any."""
    made = {HOME: [0] * 6, BUILDER: [0] * 6}
    for run in reversed(only(runs, number)):
        builder = there(run)
        sums = made[BUILDER if builder else HOME]
        if sums[0] < LEARNED and (run.raids or run.battles):
            gold, elixir = (sum(one[n] for one in (run.nights if builder else run.battles)) for n in ((3, 4) if builder else (1, 2)))
            walls = run.night_walls if builder else run.walls
            for n, much in enumerate((run.end - run.start, gold + elixir, len(run.raids if builder else run.battles),
                                       sum(one[1] for one in walls), gold, elixir)):
                sums[n] += much
    return {base: Pace(*(much * 3600 / sums[0] for much in sums[1:])) for base, sums in made.items() if sums[0] > 600}


def brings(plan, paces: dict[str, Pace], days: int) -> Pace | None:
    """In so many days, if it goes on as before. None if nobody can know that yet."""
    if not plan or any(one.base not in paces for one in plan):
        return None
    return Pace(*(sum(one.minutes / 60 * len(one.days) * paces[one.base][n] for one in plan) * days / 7 for n in range(3)))


class Bar(NamedTuple):
    """A piece of a day: how far it goes, in parts of the day, on which day of the week, and whether it is over."""
    day: int
    left: float
    right: float
    base: str
    played: bool
    start: float                                # of the whole of it
    end: float
    what: str = ""                              # the upgrade for which it comes back, see comeback.py


def bars(runs, number: int, plan, week: float, now: float, visits=()) -> list[Bar]:
    """What an account has played in the week that begins then, and what it is going to play. `visits`: see comeback.py."""
    after, made = monday(week, 1), []
    past = [Time(run.start, min(run.end, now), BUILDER if there(run) else HOME) for run in only(runs, number)
            if run.end > week and run.start < min(after, now) and run.end - run.start >= 60] if week < now else []
    joined = []
    for one in past:                            # a break or an update does not make two of one
        if joined and joined[-1].base == one.base and one.start - joined[-1].end < 600:
            joined[-1] = joined[-1]._replace(end=max(joined[-1].end, one.end))
        else:
            joined.append(one)
    coming = [one for one in times(plan, max(week, now), after)] if after > now else []
    edges = [midnight(week, n) for n in range(8)]
    for those, played in (joined, True), (coming, False):
        for one in those:
            since = one.start if played else max(one.start, now)
            for day, (left, right) in enumerate(zip(edges, edges[1:])):
                if since < right and one.end > left:
                    made.append(Bar(day, (max(since, left) - left) / (right - left), (min(one.end, right) - left) / (right - left),
                                    one.base, played, one.start, one.end))
    for one in visits:
        since, until = max(one.start, now), max(one.until, one.start + 1800)
        for day, (left, right) in enumerate(zip(edges, edges[1:])):
            if since < right and until > left and one.what:
                made.append(Bar(day, (max(since, left) - left) / (right - left), (min(until, right) - left) / (right - left),
                                one.base, False, since, until, one.what))
    return made
