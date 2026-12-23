"""Own settings for each account. An account is known by the level and the name at the top left of its village. They stay on
this PC, in accounts.json: the log has only the number and the level of an account, and the reports have neither."""
import copy
import json
import threading
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path

from .config import DAILY, Config
from .screen import MOST_LEVEL, alike, another_player

SHARED = "discord", *DAILY      # settings that are the same for all accounts


@dataclass
class Account:
    number: int                 # 1 is the first one that the game showed
    level: int
    name: str
    settings: dict | None = None        # none yet
    also: list = field(default_factory=list)        # other numbers that it had by mistake: they are in the log
    window: str = ""            # who plays in the window of the game in which it was last open

    def is_another(self, player) -> bool:
        return another_player((self.level, self.name), player)

    def misread(self, level: int, name: str) -> bool:
        """Whether this can be it, with a digit of its level too many or too few: 174 can look like 74."""
        few, many = sorted((str(self.level), str(level)), key=len)
        return len(few) < len(many) and few in many and alike(self.name, name)


class Accounts:
    """`all`: the last one used is the first. `open`: the one that the game showed last. `window`: who plays in the window of
    the game that this is for, if its title says so. Without a path, nothing is saved."""

    def __init__(self, path=None):
        self.path, self.all, self.lock, self.window = path and Path(path), [], threading.RLock(), ""
        try:
            self.all = [Account(**known) for known in json.loads(self.path.read_text(encoding="utf-8"))]
        except (AttributeError, OSError, ValueError, TypeError):
            pass                                    # none yet, or a file with a mistake: it learns them again
        self._mend()
        self.open = self.all[0] if self.all else None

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
        other.open, other.window = None, ""
        return other

    def meet(self, player) -> Account:
        """The account with this level and name, which is open now."""
        with self.lock:
            account = next((a for a in self.all if not a.is_another(player)), None) or next(
                (a for a in self.all if self.window and a.window == self.window and a.misread(*player)), None)
            if account is None:
                account = Account(max((n for a in self.all for n in (a.number, *a.also)), default=0) + 1, *player)
            account.level, account.name = player
            account.window = self.window or account.window
            self.all[:] = [account, *(a for a in self.all if a is not account)]
            self.open = account
            self._save()
        return account

    def settings(self, account: Account, now: Config) -> Config | None:
        """The settings of this account, or None if it has none yet. What all accounts share stays as it is `now`. A setting
        that is new since its last run is as in a new installation, not as it is for the account from before."""
        try:
            own = {name: value for name, value in account.settings.items() if name not in SHARED}
            return replace(Config(), **{name: getattr(now, name) for name in SHARED}, **own)
        except (AttributeError, TypeError, ValueError):
            return None                             # none, or one that this version does not know

    def keep(self, account: Account, cfg: Config) -> None:
        """From now on, these are the settings of this account."""
        with self.lock:
            account.settings = {name: value for name, value in asdict(cfg).items() if name not in SHARED}
            self._save()

    def _save(self) -> None:
        if self.path:
            text = json.dumps([asdict(account) for account in self.all], indent=2)
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                self.path.write_text(text + "\n", encoding="utf-8")
            except OSError:
                pass                                # a full or locked disk must not stop the farming
