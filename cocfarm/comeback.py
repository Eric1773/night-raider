"""When an account that plays by itself comes back. Its bot notes when each upgrade is done, and then leaves. It is there again
early enough to fill both storages until that moment, starts the next upgrades, spends what is left on walls, and leaves again."""
import time
from typing import NamedTuple

from . import VERSION
from .schedule import BUILDER, HOME, Pace

UNDER_WAY = "All upgrades that can begin now are under way."    # why such a run ends
HOUR = 3600
USUALLY, LEAST, MOST = HOUR, HOUR // 2, 3 * HOUR    # seconds before the end of an upgrade: as long as nobody knows how fast it farms, and
SPARE = 1.15                                    # by its pace. The next hour can bring a little less than the last ones
LATE = 65                                       # the game shows whole minutes only: a moment too early, and the builder still works
LOOKS = 3                                       # so often in a row it looks for what is under way, if it cannot see it
LOOK = 24 * HOUR                                # with nothing under way, it looks again after so long
AGAIN = 3 * HOUR                                # and after a problem
ENOUGH = 0.97                                   # so much of what a storage has held, and there is nothing to fill any more
CHECKS = 10                                     # seconds before that look
WAITS = 600                                     # so many seconds it waits with full storages. For longer it leaves, and the other base can use the time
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


def steady(jobs: dict[str, float], unread, before: dict[str, float], now: float) -> dict[str, float]:
    """The ends of the upgrades, with what the last look has seen. Its larger half can get lost when a time is read: if one ends
    whole hours or days earlier than before, or its time cannot be read at all, what it knew counts. A 6 that is read as a 5 is one
    hour, too."""
    made = dict(jobs)
    for what, done in before.items():
        if what in unread and done > now:
            made[what] = done
        elif what in jobs and now < done < jobs[what] - 1.5 * HOUR:     # nothing takes longer than before: a digit too many
            made[what] = done
        elif what in jobs and done > jobs[what]:
            for less, whole, about in ((HOUR, HOUR, 90), (24 * HOUR, 24 * HOUR, HOUR + 90)):       # "18m" of "2h 18m", "3h" of "1d 3h"
                off = (done - jobs[what] + about) % whole
                if (jobs[what] - now < less or done - jobs[what] < 1.5 * whole) and done - jobs[what] > whole / 2 and off <= 2 * about:
                    made[what] = done
    return made


def written(note, jobs: dict[str, float], stored, now: float, problem: bool = False, peak=(0, 0), holds=(0, 0)) -> dict:
    """What there is to remember about a base: when each upgrade is done, and how much its storages have held at most. `peak`: in
    this run. `holds`: what they have room for, by their bars, 0 if nobody could see that. It counts more, since a storage that was
    never full would look full else."""
    before = note or {}
    stored = [much or 0 for much in stored or (0, 0)][:2]
    most = [max(much, high, room or had) for much, high, room, had in zip(stored, peak, holds, before.get("most", (0, 0)))]
    return {"at": now, "jobs": sorted(jobs.items(), key=lambda job: job[1]), "stored": stored, "most": most, "problem": problem, "by": VERSION}


def lead(note: dict, pace: Pace | None) -> float:
    """So many seconds before an upgrade is done it comes back, to fill both storages by then."""
    missing = [max(0, most - much) for most, much in zip(note["most"], note["stored"])]
    if any(note["most"]) and all(much >= ENOUGH * most for much, most in zip(note["stored"], note["most"])):
        return 0                                    # both are full: a battle before that would be for nothing
    if not pace or not pace.loot or not any(note["most"]):
        return USUALLY
    hours = max(much / kind for much, kind in zip(missing, (pace.gold, pace.elixir))) if pace.gold and pace.elixir else sum(missing) / pace.loot
    return min(MOST, max(LEAST, hours * HOUR * SPARE))         # the storage that takes longer counts


def visits(notes: dict, cfg, paces: dict[str, Pace], now: float) -> list[Visit]:
    """All that it knows of now, the next one first."""
    made = []
    for base in bases(cfg):
        note = notes.get(base)
        if not note:
            made.append(Visit(now, 0, base, ""))
        elif note.get("by", VERSION) != VERSION:            # the new version may start what the old one could not
            made.append(Visit(note["at"], 0, base, ""))
        elif note["problem"] or not note["jobs"]:
            made.append(Visit(note["at"] + (AGAIN if note["problem"] else LOOK), 0, base, ""))
        else:
            early = lead(note, paces.get(base))
            made += [Visit(max(note["at"], done - early), done, base, what) for what, done in note["jobs"]]
    made.sort(key=lambda one: one.start)
    return made


def best(notes: dict, cfg, now: float) -> str:
    """Where a run is of most use now, if the player has not said where: where an upgrade can begin or is done soon, else where the
    storages have room."""
    here, there = cfg.base, HOME if cfg.base == BUILDER else BUILDER
    if there not in bases(cfg):
        return here
    due = {one.base for one in visits(notes, cfg, {}, now) if one.start <= now}
    if due:
        return here if here in due else there
    full = {base for base, note in notes.items() if any(note["most"]) and all(
        much >= ENOUGH * most for much, most in zip(note["stored"], note["most"]))}
    return there if here in full and there not in full else here


def understood(notes) -> dict:
    """What was saved, without what this version cannot read."""
    made = {}
    for base, note in (notes.items() if isinstance(notes, dict) else ()):
        try:
            jobs = [(str(what), float(done)) for what, done in note["jobs"]]
            made[base] = {"at": float(note["at"]), "jobs": jobs, "stored": [int(one) for one in note["stored"]],
                          "most": [int(one) for one in note["most"]], "problem": bool(note["problem"]),
                          "by": str(note.get("by", ""))}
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
        self.blind = set()                      # where it could not see what is under way
        self.full_since = None                  # (battles, things bought) when it first saw both storages full
        self.checked = None                     # battles when it looked once more before a battle for nothing

    @property
    def saving(self) -> bool:
        """It fills the storages for the upgrades that come next, so nothing goes into walls until then."""
        return bool(self.visit) and time.time() < self.visit

    def vain(self, upgrades, full: bool) -> bool:
        """The last battle has brought nothing: both storages were full before it, and nothing was bought since. Whatever the reason is,
        and even if the bot does not know it, another one would be for nothing, too."""
        battles, bought = upgrades.battles, upgrades.started + upgrades.walls.built
        if not full:
            self.full_since = None
        elif self.full_since is None or self.full_since[1] != bought:
            self.full_since = battles, bought
        return full and battles > self.full_since[0]

    def over(self, upgrades, full: bool) -> bool:
        """It has seen all since that upgrade was done, and nothing more can begin now."""
        vain = self.vain(upgrades, full)
        return self.visit is not None and not self.bot.cfg.planned(time.time()) and upgrades.looked > self.visit \
            and (vain or upgrades.settled())

    def look_again(self, upgrades, full: bool) -> bool:
        """Before a battle that would bring nothing: somebody can have become free since the look, or a number was misread. Once per
        battle."""
        if not full or not self.bot.cfg.auto or self.bot.account is None or self.checked == upgrades.battles:
            return False
        self.checked = upgrades.battles
        return True

    def early(self, full: bool) -> bool:
        """Both storages are full long before the upgrade is done for which it fills them."""
        return self.saving and full and self.visit - time.time() > WAITS and self.bot.account is not None

    def in_vain(self, upgrades, full: bool) -> bool:
        """The player has started this run, but it plays by itself: with full storages and nothing that can begin, it goes on in
        the other base, and comes back for the next upgrade."""
        bot, vain = self.bot, self.vain(upgrades, full)
        return self.visit is None and bot.cfg.auto and bot.account is not None and not bot.stranger and full \
            and not bot.cfg.planned(time.time()) and bool(upgrades.looked) and (vain or upgrades.settled())

    def write(self, base: str, upgrades, stored) -> bool:
        """After a look at the upgrades. True if it had to open the Build menu for that."""
        bot, now = self.bot, time.time()
        if not bot.cfg.auto or bot.account is None or bot.stranger or base not in bases(bot.cfg):
            return False
        started, ends = self.made.get(base, (-1, ()))
        if started == upgrades.started and all(end > now for end in ends):
            return False
        for _ in range(LOOKS):
            found = upgrades.under_way()
            if found is not None:
                break
            bot.trace(f"I could not see what is under way in the {base} base.")
            bot.wait(3)                         # something was in front of it
            bot.frame = bot.game.grab()
        else:
            self.made[base] = upgrades.started, ()              # what it knew stays, until something new is started
            self.blind.add(base)
            return True
        self.blind.discard(base)
        jobs = {what: now + left + LATE for what, left in found.items()}
        jobs = steady(jobs, upgrades.unread, dict((bot.account.notes.get(base) or {"jobs": ()})["jobs"]), now)
        self.made[base] = upgrades.started, tuple(jobs.values())
        bot.trace(f"Under way in the {base} base: {({what: round(end - now) for what, end in jobs.items()})}")
        self._keep(base, jobs, stored, upgrades)
        bot.trace(f"The storages of the {base} base hold about {bot.account.notes[base]["most"]}")
        return True

    def leave(self, base: str, upgrades, stored) -> None:
        """What is in the storages when it goes, for the time that it takes to fill them."""
        if self.bot.account:
            note = self.bot.account.notes.get(base) or {"jobs": ()}
            self._keep(base, dict(note["jobs"]), stored, upgrades, base in self.blind or not upgrades.settled() and not self.saving)

    def _keep(self, base, jobs, stored, upgrades, problem=False) -> None:
        self.bot.accounts.note(self.bot.account, base,
                               written(self.bot.account.notes.get(base), jobs, stored, time.time(), problem, upgrades.peak,
                                       upgrades.capacity()))
