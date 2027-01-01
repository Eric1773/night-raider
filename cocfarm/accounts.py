"""Each account has all of its settings for itself. An account is known by the level and the name at the top left of its
village. They stay on this PC, in accounts.json: the log has only the number and the level of an account, and the reports have
neither."""
import copy
import json
import threading
from dataclasses import asdict, dataclass, field
from pathlib import Path

from . import comeback
from .config import DAILY, Config, put, simple, understood
from .screen import MOST_LEVEL, alike, another_player


@dataclass
class Account:
    number: int                 # 1 is the first one that the game showed
    level: int
    name: str
    settings: dict | None = None        # none yet
    also: list = field(default_factory=list)        # other numbers that it had by mistake: they are in the log
    window: str = ""            # who plays in the window of the game in which it was last open
    last_wall: int = 0          # what its last walls cost, once none was left to upgrade. 0: there are some, or nobody knows
    spent: str = ""             # which of gold and elixir its last upgrade in the village took
    goblin: int = 0             # how many builders its village counts while the goblin of an event is one of them: he works for gems
    refused: list = field(default_factory=list)     # [price, kind of loot, when]: walls of its Builder Base that cannot be paid with that
    notes: dict = field(default_factory=dict)       # by base, when the upgrades are done that are under way: see comeback.py
    room: dict = field(default_factory=dict)        # how much its storages in the village hold, once that was seen: {"gold": 24000000}
    quiet: float = 0.0          # the player has stopped it, so it does not come back by itself before that

    def __post_init__(self):
        self.notes = comeback.understood(self.notes)

    def is_another(self, player) -> bool:
        return another_player((self.level, self.name), player)

    def misread(self, level: int, name: str) -> bool:
        """Whether this can be it, with a digit of its level too many or too few: 174 can look like 74."""
        few, many = sorted((str(self.level), str(level)), key=len)
        return len(few) < len(many) and few in many and alike(self.name, name)


class Accounts:
    """`all`: the last one used is the first. `open`: the one that the game has shown last, None before it has shown any.
    `window`: who plays in the window of the game that this is for, if its title says so. `first`: it is for the first
    window. Without a path, nothing is saved."""

    def __init__(self, path=None):
        self.path, self.all, self.lock = path and Path(path), [], threading.RLock()
        self.open, self.window, self.first = None, "", True
        try:
            self.all = [Account(**understood(Account, saved)) for saved in json.loads(self.path.read_text(encoding="utf-8"))]
        except (AttributeError, OSError, ValueError, TypeError):
            pass                                    # none yet, or a file with a mistake: it learns them again
        self._mend()

    def _mend(self) -> None:
        """Up to version 1.12.1, a level could be read with digits too many. Then the account counted as a new one, and
        began with other settings. The settings that were used last are the right ones."""
        for wrong in [account for account in self.all if account.level > MOST_LEVEL]:
            known, less = [account for account in self.all if account.level <= MOST_LEVEL], wrong.level // 10
            right = next((account for account in known if account.misread(wrong.level, wrong.name)), None)
            wrong.level = right.level if right else less if less <= MOST_LEVEL else less // 10
            right = right or next((account for account in known if not account.is_another((wrong.level, wrong.name))), None)
            if right:
                last, other = sorted((wrong, right), key=self.all.index)
                first = min(last, other, key=lambda account: account.number)
                first.level, first.settings = wrong.level, last.settings or other.settings
                first.also = sorted({wrong.number, right.number, *wrong.also, *right.also} - {first.number})
                self.all = [first if account is last else account for account in self.all if account is not other]

    @property
    def same(self) -> dict[int, int]:
        """A number that an account had by mistake -> its own."""
        return {wrong: account.number for account in self.all for wrong in account.also}

    def beside(self) -> "Accounts":
        """The same accounts for another window of the game, which has shown none of them yet."""
        other = copy.copy(self)
        other.open, other.window, other.first = None, "", False
        return other

    def meet(self, player) -> Account:
        """The account with this level and name, which is open now."""
        with self.lock:
            account = next((a for a in self.all if not a.is_another(player)), None) or next(
                (a for a in self.all if self.window and a.window == self.window and a.misread(*player)), None) or self._renamed(player[0])
            if account is None:
                account = Account(max((n for a in self.all for n in (a.number, *a.also)), default=0) + 1, *player)
            account.level, account.name = player
            account.window = self.window or account.window
            self.all[:] = [account, *(a for a in self.all if a is not account)]
            self.open = account
            self._save()
        return account

    def _renamed(self, level: int) -> Account | None:
        """The one that was open in this window the last time and had this level or the one below, but another name."""
        last = next((a for a in self.all if self.window and a.window == self.window), None)
        return last if last and 0 <= level - last.level <= 1 else None

    def believe(self) -> Account | None:
        """The account that is probably open, for a page that does not say whose it is."""
        self.open = self.open or self.expected()
        return self.open

    def settings(self, account: Account) -> Config | None:
        """The settings of this account, or None if it has none yet. A setting that is new since its last run is as in a new
        installation, not as it is for another account. One that this version does not know is left out."""
        try:
            return simple(Config(**understood(Config, account.settings)))
        except (TypeError, ValueError):
            return None                             # none, or one with a mistake

    def keep(self, account: Account, cfg: Config) -> None:
        """From now on, these are the settings of this account."""
        with self.lock:
            account.settings = asdict(cfg)
            self._save()

    def no_wall_left(self, account: Account, price: int) -> None:
        """For the next runs of this account: its last walls had this price. 0: there are walls again."""
        with self.lock:
            if account.last_wall != price:
                account.last_wall = price
                self._save()

    def hire(self, account: Account, builders: int) -> None:
        """One of so many builders is the goblin. 0: he has gone."""
        with self.lock:
            account.goblin = builders
            self._save()

    def refuse(self, account: Account, walls: list) -> None:
        """For the next runs: these walls of the Builder Base cannot be paid with that kind of loot."""
        with self.lock:
            account.refused = walls
            self._save()

    def spend(self, account: Account, kind: str) -> None:
        """Next time that both storages are full, it is the turn of the other kind."""
        with self.lock:
            account.spent = kind
            self._save()

    def note(self, account: Account, base: str, note: dict) -> None:
        """What is under way in this base."""
        with self.lock:
            account.notes = {**account.notes, base: note}
            self._save()

    def holds(self, account: Account, kind: str, much: int) -> None:
        """So much its storages can hold of this. 0: more than they could."""
        with self.lock:
            account.room = {name: room for name, room in account.room.items() if name != kind} | ({kind: much} if much else {})
            self._save()

    def rest(self, account: Account, until: float) -> None:
        """The player has stopped it. That counts also after the app was closed."""
        with self.lock:
            account.quiet = until
            self._save()

    def bring_along(self, before: dict) -> Config:
        """Up to version 1.12, all accounts had the same times of the day, which are in `before`, with all settings of the
        account shown last. Returns the settings for a window whose account is not known yet."""
        times = {name: before[name] for name in DAILY if name in before}
        with self.lock:
            for account in self.all:
                if account.settings is not None:
                    account.settings = times | account.settings
            if times:
                self._save()
        try:
            return Config() if any(account.settings for account in self.all) else simple(Config(**before))
        except (TypeError, ValueError):
            return Config()                         # with a mistake: the standard settings

    def expected(self, known: Account | None = None) -> Account | None:
        """The account that was open the last time in this window of the game, by who plays in it. As long as no title says
        that, it is the one `known` so far, or for the first window the one that was used last."""
        if self.window:
            return next((account for account in self.all if account.window == self.window), None)
        return known or (self.all[0] if self.all and self.first else None)

    def forget(self, account: Account) -> None:
        """The player does not want to see it any more. If the game shows it again, it is a new one."""
        with self.lock:
            self.all[:] = [known for known in self.all if known is not account]
            self._save()

    def _save(self) -> None:
        if self.path:
            text = json.dumps([asdict(account) for account in self.all], indent=2)
            try:
                put(self.path, text)
            except OSError:
                pass                                # a full or locked disk must not stop the farming
