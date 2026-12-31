"""One window of the game with the account in it: its settings, its times of the day, and what goes on there."""
import math
import time
from dataclasses import fields, replace

from . import comeback, limits, reports, schedule, screen
from .accounts import Account
from .bot import ENOUGH, STOPPED
from .config import Config
from .dates import DAY, day_of, soon, time_of
from .history import Sum, amount, night, total
from .look import ENDS, IDLE, LIVE, WAITS
from .session import Session, player_in
from .upgrades import nice

HOUR = 3600
SOON = 60                       # seconds
MOMENT = 5
PLACES = {schedule.HOME: "your home village", schedule.BUILDER: "the Builder Base"}
RAID = 600                      # seconds from one attack in the Builder Base to the next, at most, that count as busy there


def lasting(seconds: float) -> str:
    """So long, not to the minute if it is many hours: "45 min", "5 h 36 min", "19 h" or "3 days"."""
    minutes = max(1, round(seconds / 60))
    hours = minutes // 60
    return f"{hours // 24:,} days" if hours >= 48 else f"{hours} h" if hours > 9 else f"{hours} h {minutes % 60} min" if hours \
        else f"{minutes} min"


def to_go(stored: int | None, filled: float | None, each: float) -> str:
    """How many more attacks fill a storage, if each brings as much as those before."""
    if stored is None or not filled:
        return "The bot has not read it yet" if stored is None else ""
    if filled >= 0.995:
        return "Full"
    whole = stored / filled
    return f"of about {amount(whole)}" + (f", full after about {reports.count(math.ceil((whole - stored) / each), "attack", "attacks")}"
                                          if each else "")


def standard(cfg: Config) -> bool:
    """True for the settings of an account for which nobody has set anything yet. A goal is no way of farming."""
    plain = Config()
    return all(getattr(cfg, one.name) == getattr(plain, one.name) for one in fields(cfg) if not one.name.startswith("goal"))


def coming(waiting: list[tuple[str, float]]) -> str:
    """What to say about accounts that are to start by themselves at these times, but whose game is not open."""
    said, now = [], time.time()
    for due in sorted({due for _, due in waiting}):
        names = [name for name, at in waiting if at == due]
        who, one = " and ".join(filter(None, (", ".join(names[:-1]), names[-1]))), len(names) == 1
        said.append(f"{who} {"is" if one else "are"} to start at {time_of(due)}. {"Its game has" if one else "Their games have"} to be open then."
                    if due > now else f"{who} {"was" if one else "were"} to start at {time_of(due)}, but {"its game is" if one else
                    "their games are"} not open. Open {"it" if one else "them"} until {time_of(due + HOUR)}, and the bot starts.")
    return " ".join(said)


class Farm:
    """`cfg`: the settings of its account, which no other account shares. `address()` returns where the reports of the app go.
    `edition` goes up when a setting changes, so that all pages that show it know."""

    def __init__(self, session: Session, cfg: Config, address=lambda: ""):
        self.session, self.cfg, self.address = session, cfg, address
        self.account: Account | None = None             # whose settings they are
        self.edition, self.looked, self.due = 0, 0.0, None      # `due`: when it starts by itself the next time
        self.leaves = None                              # the start for which it leaves the other base
        self.quiet = time.time() + SOON                 # it does not come back for upgrades before that
        self.ran = self.renews = False                  # it farmed a moment ago; it ends for a new version of the app
        self.visiting, self.began, self.paces, self.paced = False, 0.0, {}, None    # it farms for such a visit; what an hour brings, and when it saw that
        self.past: list[tuple[str, str]] = []           # what happened there: (time, message)
        self.raids, self.carts, self.night_walls = [], 0, 0     # its attacks in the Builder Base, the elixir from the cart there, walls
        self.night_upgrades = []                        # and other upgrades: (time, what, what it cost)
        self.earlier, self.times = Sum(), (0, 0)        # what the runs before this one have brought, and when: look_back()
        self.recognise()

    # --- whose village it is -------------------------------------------------------------------------------------
    @property
    def number(self) -> int:
        """The place of its window."""
        return self.session.number

    @property
    def name(self) -> str:
        return self.account and self.account.name or player_in(self.session.title) or f"Window {self.number}"

    @property
    def level(self) -> str:
        return f"level {self.account.level}" if self.account else ""

    @property
    def title(self) -> str:
        return ", ".join(part for part in (self.name, self.level) if part)

    def recognise(self) -> bool:
        """Its settings are those of the account that is open there. Until the game has shown which one that is, they are those
        of the account that was open there the last time. True if they have changed."""
        s = self.session
        account = s.accounts.open or s.accounts.expected(self.account)
        if not account or account is self.account or s.busy and s.bot and s.bot.account is not account:
            return False                            # or the bot is still looking up the settings of this account
        own = s.bot.cfg if s.busy and s.bot else s.accounts.settings(account)
        new_here, self.account = self.account is None, account
        if own is None:
            own = self.cfg if new_here else Config()    # an account without settings gets the standard ones, or what the
            if not s.busy:                              # player has set for this window before the village was open
                s.accounts.keep(account, own)
        self._take(own)
        return True

    # --- its settings --------------------------------------------------------------------------------------------
    def use(self, **new) -> None:
        """The player has changed these settings. They count at once, also while the bot is farming."""
        if new.get("auto") and not self.cfg.auto:       # then it does all there is to do. The player can switch some of it off again
            new = dict.fromkeys(comeback.ALL_OF_IT, True) | new
            self.quiet = time.time() + SOON
        cfg = replace(self.cfg, **new)
        if cfg == self.cfg:
            return
        before = self.cfg
        self._take(cfg)
        s = self.session
        if self.account:
            s.accounts.keep(self.account, cfg)
        if s.busy and s.bot and self.account in (None, s.bot.account):
            s.bot.cfg = cfg
            s.trace(f"Settings changed: {({f.name: getattr(cfg, f.name) for f in fields(cfg) if getattr(cfg, f.name) != getattr(before, f.name)})}")

    def copy_from(self, cfg: Config) -> None:
        """All settings of another account, or the standard ones. The goal stays: it is no way of farming."""
        self.use(**{f.name: getattr(cfg, f.name) for f in fields(cfg) if not f.name.startswith("goal")})

    def models(self) -> list[tuple[str, Config]]:
        """The names and the settings of other accounts, if this one still has the standard ones: it could take theirs."""
        if not self.account or not standard(self.cfg):
            return []
        accounts = self.session.accounts
        found = [(one.name or f"Level {one.level}", accounts.settings(one)) for one in accounts.all if one is not self.account]
        return [(name, cfg) for name, cfg in found if cfg and not standard(cfg)]

    def _take(self, cfg: Config) -> None:
        if cfg.builder == "between":            # nobody can see or change that in the app any more
            cfg = replace(cfg, builder="never")
        before, self.cfg = self.cfg, cfg
        self.edition += 1
        if before.plan != cfg.plan or self.edition == 1:
            self.plan()
        elif before.builder != cfg.builder:
            self._until()
        self.report()

    def report(self) -> None:
        """The reports go to the address of the app, unless this account is not to be in them."""
        address = self.address() if self.cfg.reports else ""
        if address != self.session.address:
            self.session.report_to(address)

    # --- when it farms --------------------------------------------------------------------------------------------
    def plan(self) -> None:
        """When it starts and stops by itself the next time."""
        comes = schedule.following(self.cfg.plan, time.time())
        self.due, self.leaves = comes and comes.start, None
        self._until()

    def _until(self) -> None:
        self.session.until = schedule.ends(self.cfg.plan, time.time(), self.cfg.base)

    def on_time(self) -> None:
        """Start if it is the time for it. An hour later is too late: the PC was asleep. If it farms already, it goes on, and
        its limits count from now on. So a run that was started in the afternoon does not end in the middle of the night. If it
        farms in the other base, it stops there after its battle, and then starts where it is to be now."""
        now, s = time.time(), self.session
        if s.busy:
            self.ran = True
        elif self.ran or self.visiting:
            self._has_left(now)
        if s.until and now >= s.until and not s.busy:
            self._until()                               # it has stopped, or there was nothing to stop
        if self.come_back(now):
            return
        if self.due is None or now < self.due or s.mode in ("checking", "stopping") or s.busy and s.last_one:
            return                                      # if it is about to end, it starts right after that
        due, comes = schedule.on(self.cfg.plan, self.due), schedule.following(self.cfg.plan, now)
        late = due is None or now - self.due > HOUR or now >= due.end
        if self.mode == "running" and not late and due.base != self.cfg.base:
            if self.leaves != self.due:
                self.leaves = self.due
                s.log(f"It is time for {PLACES[due.base]}. I go there after this battle.")
            s.until = self.due
            return
        before, self.due = self.due, comes and comes.start
        if late:
            return
        if not s.busy:
            self.use(builder="only" if due.base == schedule.BUILDER else "never")
            self.start(on_time=True)
        elif self.mode == "running" and due.base == self.cfg.base and not self.cfg.planned(before - 1):
            s.log("It is time by your schedule, so I farm on. The limits count from now on.")
            s.bot.start_over()

    def visits(self, now: float | None = None) -> list[comeback.Visit]:
        """When it comes back by itself for upgrades, the next time first."""
        if not self.cfg.auto or not self.account:
            return []
        quiet = max(self.quiet, self.account.quiet)
        return [one._replace(start=max(one.start, quiet)) for one in comeback.visits(self.account.notes, self.cfg, self.paces, now or time.time())]

    def next_start(self) -> tuple[float, str] | None:
        """(when it starts by itself the next time, in which base)"""
        comes = [(one.start, one.base) for one in self.visits()[:1]]
        if self.due:
            comes.append((self.due, schedule.on(self.cfg.plan, self.due).base))
        return min(comes, default=None)

    def come_back(self, now: float) -> bool:
        """Start for an upgrade that is done soon. The times of the schedule come first: then only in the base where it is to be."""
        time_ = schedule.on(self.cfg.plan, now)
        if self.session.busy or self.due and self.due <= now or not (coming := self.visits(now)):
            return False                                # by the same clock: one that is due now is not a moment ahead
        if time_ and self.missed(time_, now):
            self.session.log("It is time by your schedule, so I start now.")
            self.use(builder="only" if time_.base == schedule.BUILDER else "never")
            self.start(on_time=True)
            return True
        one = next((one for one in coming if not time_ or one.base == time_.base), None)
        if not one:
            return False
        if one.start > now:
            return False
        self.use(builder="only" if one.base == schedule.BUILDER else "never")
        self.session.log(f"{one.what} is done {soon(one.until)}. I fill both storages for the next upgrade until then." if one.until > now
                         else f"{one.what} is done, so I start the next upgrade." if one.what else "I look which upgrades can begin.")
        self.began, self.visiting = self.session.started, True
        self.start(on_time=True, visit=one.until)
        return True

    def missed(self, time_, now: float) -> bool:
        """Its game or the app was not open when this time of the schedule began, and it has not farmed since then."""
        return now >= max(self.quiet, self.account.quiet) and max(self.session.started, self.times[1]) < time_.start

    def _has_left(self, now: float) -> None:
        """It has ended. If the player has ended it, or something went wrong, it does not come back at once."""
        s, came, renews = self.session, self.visiting, self.renews
        self.visiting = self.ran = self.renews = False
        self.quiet = now + SOON
        if s.reason == ENOUGH and renews:
            return
        if s.reason in (STOPPED, ENOUGH) or came and s.started == self.began:
            time_ = schedule.on(self.cfg.plan, now)     # who stops it while it is to farm does not want it back in that time
            self.quiet = max(now + HOUR, time_.end if time_ else 0)
            if self.account and self.cfg.auto:
                s.accounts.rest(self.account, self.quiet)
        elif s.reason == comeback.UNDER_WAY:
            self.quiet = now + MOMENT                   # on to the other base
        else:
            if self.account and self.cfg.auto and (s.bot is None or s.bot.problem):
                note = self.account.notes.get(self.cfg.base)
                s.accounts.note(self.account, self.cfg.base, comeback.written(note, {}, None, now, problem=True))
            return
        if coming := self.visits():
            if coming[0].start - now <= 2 * SOON:       # "Start" goes there, too, if the player is faster
                self.use(builder="only" if coming[0].base == schedule.BUILDER else "never")
            s.log(f"{coming[0].what or "The next look"}{" is done " + soon(coming[0].until) if coming[0].until else ""}. "
                  f"I come back {soon(coming[0].start)}.")

    def start(self, on_time: bool = False, spent=(0, 0), visit: float | None = None) -> None:
        if not self.session.busy:
            self.report()
            self._until()
            self.session.start(self.cfg, on_time, spent, visit)

    def aim(self) -> None:
        """Before a start that does not say in which base: an account that plays by itself goes where there is something to do."""
        if self.account and self.cfg.auto and not schedule.on(self.cfg.plan, time.time()):
            self.use(builder="only" if comeback.best(self.account.notes, self.cfg, time.time()) == schedule.BUILDER else "never")

    def stop(self) -> None:
        self.session.stop()

    # --- what goes on --------------------------------------------------------------------------------------------
    @property
    def mode(self) -> str:
        return self.session.mode if self.session.busy else "idle"

    @property
    def farming(self) -> bool:
        return self.mode in ("starting", "running")

    def says(self) -> str:
        """What it does, in a few words."""
        s, bot = self.session, self.session.bot
        if self.mode == "idle":
            return "Not farming"
        if self.mode != "running":
            return {"starting": "Starting", "checking": "Checking the screen", "stopping": "Stopping"}[self.mode]
        full = bot and [kind for kind in ("gold", "elixir") if bot.upgrades.full(kind)]
        return (bot and bot.resting or ("In the Builder Base" if self.there else "Farming")) + ", until this battle is over" * s.last_one \
            + (f", {"storages" if len(full) > 1 else full[0]} full" if full and not bot.resting else "")

    @property
    def there(self) -> bool:
        """It attacks in the Builder Base, and not in the village."""
        bot = self.session.bot
        return self.cfg.builder == "only" or bool(self.farming and bot and bot.builder.here)

    def forge(self) -> dict:
        """The numbers of the Builder Base, of all runs that belong together."""
        there, raids = getattr(self.session.bot, "builder", None), self.raids
        percents, stars = ([one[n] for one in raids if one[n] is not None] for n in (1, 2))
        gold, busy = sum(one[3] for one in raids), sum(min(after[0] - one[0], RAID) for one, after in zip(raids, raids[1:]))
        stored, filled = (there.stored, there.filled) if there else ((None, None), (None, None))
        each = gold / len(raids) if raids else 0, self.carts / len(raids) if raids else 0
        return {"attacks": len(raids), "percent": sum(percents) / max(1, len(percents)), "raids": raids,
                "stars": sum(stars) / len(stars) if stars else None, "perfect": percents.count(200), "gold": gold,
                "elixir": self.carts, "walls": self.night_walls, "upgrades": self.night_started(), "an_hour": (gold - raids[0][3]) / busy * HOUR if busy > 60 else 0,
                "seconds": self.earlier.seconds + self.seconds, "stored": stored, "filled": filled,
                "to_go": tuple(to_go(*those) for those in zip(stored, filled, each))}

    def tells(self) -> str:
        """The same with what it has brought so far, or the last time."""
        now = self.results()
        if self.there and self.raids:
            made = self.forge()
            return (f"{self.says()}, {reports.count(made["attacks"], "attack", "attacks")}, {made["percent"]:.0f}% destroyed on average, "
                    f"{amount(made["gold"])} builder gold")
        if not now["attacks"]:
            return self.says()
        brought = f"{reports.count(now["attacks"], "attack", "attacks")}, {amount(now["gold"] + now["elixir"])} loot" \
            + f", {reports.count(now["walls_built"], "wall", "walls")}" * bool(now["walls_built"]) \
            + f", {reports.count(now["upgrades_started"], "other upgrade", "other upgrades")}" * bool(now["upgrades_started"])
        return f"{self.says()}. {self.period()}: {brought}" if self.mode == "idle" else f"{self.says()}, {brought}"

    def light(self) -> str:
        bot = self.session.bot
        if self.mode in ("idle", "checking"):
            return IDLE
        return ENDS if self.mode == "stopping" or self.session.last_one else WAITS if bot and bot.resting else LIVE

    def light_name(self) -> str:
        """The same in a word, for the page in the browser."""
        return {IDLE: "idle", LIVE: "live", WAITS: "waits", ENDS: "ends"}[self.light()]

    @property
    def seconds(self) -> float:
        """How long this run has gone on, or the last one had."""
        s = self.session
        if not s.bot:
            return 0
        return (time.time() if self.farming or self.mode == "stopping" else s.ended) - s.started

    @property
    def spent(self) -> tuple[int, float]:
        """The attacks and the seconds of this run, with those from before the app was updated."""
        bot = self.session.bot
        return (bot.attacks + bot.spent[0], self.seconds + bot.spent[1]) if bot else (0, 0)

    def look_back(self, runs) -> None:
        """An update of the app or a break does not begin anything new: what the runs before this one have brought counts, too.
        While nothing goes on, these are the numbers of the last time."""
        began = self.session.started
        before = night(runs, self.account.number, began) if self.account else []
        self.earlier = total(before)
        both = night(runs, self.account.number) if self.account else []
        self.raids = [one for run in both for one in run.raids]
        self.carts = sum(row[4] for run in both for row in run.nights)
        self.night_walls = sum(row[1] for run in both for row in run.night_walls)
        self.night_upgrades = [one for run in both for one in run.night_upgrades]
        self.times = (before[0].start, before[-1].end) if before else (began, began)
        if self.cfg.auto and self.account and time.time() - (self.paced or 0) > SOON:
            self.paces, self.paced = schedule.paces(runs, self.account.number), time.time()

    def results(self) -> dict:
        """The numbers since it began to farm, or of the last time that it did."""
        bot, before = self.session.bot, self.earlier
        made = {name: getattr(before, name.split("_")[0]) + (getattr(bot, name) if bot else 0) for name in (
            "gold", "elixir", "dark", "attacks", "skipped", "walls_built", "upgrades_started")}
        seconds = before.seconds + self.seconds
        busy = seconds - (bot.idle if bot else 0)
        return made | {"seconds": seconds, "an_hour": (made["gold"] + made["elixir"]) / busy * HOUR if busy > 60 else 0}

    def period(self) -> str:
        """From when to when that was: "10:00 PM to 9:30 AM". The last time can be days ago."""
        start, end = self.times
        if not start:
            return ""
        return f"{day_of(start)}, " * (time.time() - start > DAY) + f"{time_of(start)} to {time_of(max(end, self.session.ended))}"

    def walls(self) -> str:
        """How many walls are left at their lowest level, and how long they take at the pace of this run."""
        bot = self.session.bot
        there = bot.walls.to_go() if bot and self.cfg.walls else None
        if there is None:
            return ""
        (left, price), now = there, self.results()
        if not left:
            jobs = self.jobs()
            return "No wall is left to upgrade" + (f", next builder in {lasting(jobs[0][1])}" if jobs else "")
        text = f"{reports.count(left, "wall", "walls")} left at {f"{price / 1e6:g} million" if price >= 1e6 else f"{price:,}"}"
        if now["seconds"] < 600 or not now["an_hour"]:
            return text                                     # too early to tell
        return f"{text}, about {lasting(left * price / now["an_hour"] * HOUR)}"

    def nights(self) -> str:
        """What this run has done in the Builder Base."""
        there = getattr(self.session.bot, "builder", None)
        if not there or not there.attacks:
            return there.held.capitalize() if there and there.held else "No attack in the Builder Base yet."
        return (f"{reports.count(there.attacks, "attack", "attacks")}, " + f"{reports.count(there.stars, "star", "stars")} for the bonus, "
                * bool(there.stars) + f"{there.gold:,} builder gold" + f", {there.elixir:,} builder elixir" * bool(there.elixir)
                + f", {reports.count(there.walls.built, "wall", "walls")} upgraded" * bool(there.walls.built) + "." + f" Now it does not attack there any more: {there.held}" * bool(there.held))

    def night_started(self) -> str:
        """The upgrades that it has started in the Builder Base, the last one first."""
        last = [f"{what} for {cost}" for _, what, cost in reversed(self.night_upgrades[-3:])]
        more = len(self.night_upgrades) - len(last)
        return f"Upgrades started: {", ".join(last)}" + f" and {more} more" * bool(more) + "." if last else ""

    def held(self) -> str:
        """Why it does not attack in the Builder Base any more."""
        held = getattr(getattr(self.session.bot, "builder", None), "held", "")
        return held[:1].upper() + held[1:] if self.there and held else ""

    def jobs(self) -> list[tuple[str, float]]:
        """(what a builder is working on, seconds left), the first to be done first, as far as the bot has seen it."""
        bot, now = self.session.bot, time.time()
        return sorted(((nice(name), done - now) for name, done in (bot.list.jobs if bot else {}).items() if done > now),
                      key=lambda job: job[1])

    def comes(self) -> str:
        """How long this run still takes, or when the next one begins."""
        if ends := self.ends():
            return f"{lasting(ends[1])} left"
        due = not self.farming and self.next_start()
        return f"Next run {soon(due[0])}" if due else ""

    def ends(self) -> tuple[float, float] | None:
        """(the part of its time that is over, seconds left) if this run has a limit."""
        s, cfg, now = self.session, self.cfg, time.time()
        if not self.farming or not s.bot:
            return None
        gone, ends = self.spent[1], [s.until - now] if s.until else []
        if cfg.longest and not self.visiting and not cfg.planned(now):
            whole = cfg.longest * 60
            if whole - gone < (self.due - now if self.due else math.inf):       # then the limits count anew
                ends.append(whole - gone)
        if not ends:
            return None
        left = max(0, min(ends))
        return gone / max(1, gone + left), left

    def picture(self) -> tuple:
        """(the game now, what stands over it)"""
        s = self.session
        frame, state = s.view()
        return frame, screen.LABELS[state] if state and frame is not None and (s.busy or s.live is None) else ""

    def news(self) -> list[tuple[str, str]]:
        """What has happened there since the last call."""
        new = []
        while self.session.lines:
            new.append(self.session.lines.popleft())
        self.past = (self.past + new)[-1000:]
        return new

    def better_limits(self, runs) -> tuple[limits.Limits, int, float] | None:
        """By the bases that it has seen lately: (all about them, the best limit, the loot an hour with it)."""
        learned = limits.learn(runs, self.account and self.account.number)
        return learned and (learned, *learned.best(self.cfg.loot_rule))
