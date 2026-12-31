"""When an account that plays by itself comes back. Its bot notes when each upgrade is done, and then leaves. It is there again
early enough to fill both storages until that moment, starts the next upgrades, spends what is left on walls, and leaves again."""
import time
from typing import NamedTuple

from .schedule import BUILDER, HOME, Pace

UNDER_WAY = "All upgrades that can begin now are under way."    # why such a run ends
HOUR = 3600
USUALLY, LEAST, MOST = HOUR, HOUR // 2, 3 * HOUR    # seconds before the end of an upgrade: as long as nobody knows how fast it farms, and
SPARE = 1.15                                    # by its pace. The next hour can bring a little less than the last ones
LOOK = 24 * HOUR                                # with nothing under way, it looks again after so long
AGAIN = 3 * HOUR                                # and after a problem
KINDS = "heroes", "lab", "buildings", "pets"    # what takes time in the village
NIGHT_KINDS = "builder_lab", "builder_buildings"
ALL_OF_IT = *KINDS, "walls", "equipment", *NIGHT_KINDS, "builder_walls"         # what it does by itself


class Visit(NamedTuple):
    """`until`: when the upgrade `what` is done, 0 if it only comes to look."""
    start: float
    until: float
    base: str
    what: str


def bases(cfg) -> list[str]:
    """Where there are upgrades to start."""
    return [base for base, kinds in ((HOME, KINDS), (BUILDER, NIGHT_KINDS)) if any(getattr(cfg, kind) for kind in kinds)]


def written(note, jobs: dict[str, float], stored, now: float, problem: bool = False, peak=(0, 0)) -> dict:
    """What there is to remember about a base: when each upgrade is done, and how much its storages have held at most. `peak`: in
    this run."""
    before = note or {}
    stored = [much or 0 for much in stored or (0, 0)][:2]
    most = [max(those) for those in zip(stored, peak, before.get("most", (0, 0)))]
    return {"at": now, "jobs": sorted(jobs.items(), key=lambda job: job[1]), "stored": stored, "most": most, "problem": problem}


def lead(note: dict, pace: Pace | None) -> float:
    """So many seconds before an upgrade is done it comes back, to fill both storages by then."""
    missing = sum(max(0, most - much) for most, much in zip(note["most"], note["stored"]))
    if not pace or not pace.loot or not any(note["most"]):
        return USUALLY
    return min(MOST, max(LEAST, missing / pace.loot * HOUR * SPARE))


def visits(notes: dict, cfg, paces: dict[str, Pace], now: float) -> list[Visit]:
    """All that it knows of now, the next one first."""
    made = []
    for base in bases(cfg):
        note = notes.get(base)
        if not note:
            made.append(Visit(now, 0, base, ""))
        elif note["problem"] or not note["jobs"]:
            made.append(Visit(note["at"] + (AGAIN if note["problem"] else LOOK), 0, base, ""))
        else:
            early = lead(note, paces.get(base))
            made += [Visit(max(note["at"], done - early), done, base, what) for what, done in note["jobs"]]
    made.sort(key=lambda one: one.start)
    return made


def understood(notes) -> dict:
    """What was saved, without what this version cannot read."""
    made = {}
    for base, note in (notes.items() if isinstance(notes, dict) else ()):
        try:
            jobs = [(str(what), float(done)) for what, done in note["jobs"]]
            made[base] = {"at": float(note["at"]), "jobs": jobs, "stored": [int(one) for one in note["stored"]],
                          "most": [int(one) for one in note["most"]], "problem": bool(note["problem"])}
        except (KeyError, TypeError, ValueError):
            pass
    return made


class Notes:
    """The part of a bot that notes this, and that knows when such a visit is over. `visit`: when the upgrade is done for which it
    has come, 0 if it only looks, None if the player or the schedule has started this run."""

    def __init__(self, bot, visit: float | None):
        self.bot, self.visit = bot, visit
        self.forget()

    def forget(self) -> None:
        self.made = {}                          # {base: (upgrades started, their ends)} at the last note of this run

    @property
    def saving(self) -> bool:
        """It fills the storages for the upgrades that come next, so nothing goes into walls until then."""
        return bool(self.visit) and time.time() < self.visit

    def over(self, upgrades) -> bool:
        """It has seen all since that upgrade was done, and nothing more can begin now."""
        return self.visit is not None and not self.bot.cfg.planned(time.time()) and upgrades.looked > self.visit and upgrades.settled()

    def in_vain(self, upgrades, full: bool) -> bool:
        """The player has started this run, but it plays by itself: with full storages and nothing that can begin, it goes on in
        the other base, and comes back for the next upgrade."""
        bot = self.bot
        return self.visit is None and bot.cfg.auto and bot.account is not None and not bot.stranger and full \
            and not bot.cfg.planned(time.time()) and bool(upgrades.looked) and upgrades.settled()

    def write(self, base: str, upgrades, stored) -> bool:
        """After a look at the upgrades. True if it had to open the Build menu for that."""
        bot, now = self.bot, time.time()
        if not bot.cfg.auto or bot.account is None or bot.stranger or base not in bases(bot.cfg):
            return False
        started, ends = self.made.get(base, (-1, ()))
        if started == upgrades.started and all(end > now for end in ends):
            return False
        jobs = {what: now + left for what, left in upgrades.under_way().items()}
        self.made[base] = upgrades.started, tuple(jobs.values())
        bot.trace(f"Under way in the {base} base: {({what: round(end - now) for what, end in jobs.items()})}")
        self._keep(base, jobs, stored, upgrades.peak)
        return True

    def leave(self, base: str, upgrades, stored) -> None:
        """What is in the storages when it goes, for the time that it takes to fill them."""
        if self.bot.account and (note := self.bot.account.notes.get(base)):
            self._keep(base, dict(note["jobs"]), stored, upgrades.peak)

    def _keep(self, base, jobs, stored, peak) -> None:
        self.bot.accounts.note(self.bot.account, base, written(self.bot.account.notes.get(base), jobs, stored, time.time(), peak=peak))
