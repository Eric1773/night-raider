"""Own settings for each account. An account is known by the level and the name at the top left of its village. They stay on
this PC, in accounts.json: the log has only the number and the level of an account, and the reports have neither."""
import json
from dataclasses import asdict, dataclass, replace
from pathlib import Path

from .config import Config
from .screen import another_player

SHARED = "discord", "daily", "daily_at"         # settings that are the same for all accounts


@dataclass
class Account:
    number: int                 # 1 is the first one that the game showed
    level: int
    name: str
    settings: dict | None = None        # none yet

    def is_another(self, player) -> bool:
        return another_player((self.level, self.name), player)


class Accounts:
    """`all`: the last one used is the first. `open`: the one that the game showed last. Without a path, nothing is saved."""

    def __init__(self, path=None):
        self.path, self.all = path and Path(path), []
        try:
            self.all = [Account(**known) for known in json.loads(self.path.read_text(encoding="utf-8"))]
        except (AttributeError, OSError, ValueError, TypeError):
            pass                                    # none yet, or a file with a mistake: it learns them again
        self.open = self.all[0] if self.all else None

    def meet(self, player) -> Account:
        """The account with this level and name, which is open now."""
        account = next((a for a in self.all if not a.is_another(player)), None)
        if account is None:
            account = Account(max((a.number for a in self.all), default=0) + 1, *player)
        account.level, account.name = player
        self.all = [account, *(a for a in self.all if a is not account)]
        self.open = account
        self._save()
        return account

    def settings(self, account: Account, now: Config) -> Config | None:
        """The settings of this account, or None if it has none yet. What all accounts share stays as it is `now`."""
        try:
            own = {name: value for name, value in account.settings.items() if name not in SHARED}
            return replace(now, **own)
        except (AttributeError, TypeError, ValueError):
            return None                             # none, or one that this version does not know

    def keep(self, account: Account, cfg: Config) -> None:
        """From now on, these are the settings of this account."""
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
