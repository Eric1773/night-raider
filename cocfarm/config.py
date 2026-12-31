"""Settings, stored in the user's own app data folder: those of each account, and the few that belong to the app itself."""
import json
import os
import shutil
import time
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

from . import NAME, anywhere, phone, reports, schedule

DATA = Path(os.environ.get("APPDATA") or Path.home() / ".config") / NAME.replace(" ", "")
BEFORE = DATA.with_name("ClashFarmBot")            # up to version 1.6 the app was called Clash Farm Bot
PATH = DATA / "config.json"                         # up to version 1.12: the settings of the account shown last
APP = DATA / "app.json"
DAILY = "daily", "daily_at", "daily_stop", "daily_until"        # up to version 2.16: one time for every day
UPGRADES = "heroes", "lab", "buildings", "walls", "pets"        # what the loot can go into


def bring_along(old=BEFORE, new=DATA) -> None:
    """The first start under the new name goes on with the settings and the log of the old one."""
    if old.is_dir() and not new.exists():
        try:
            shutil.copytree(old, new)
        except OSError:
            pass                                    # it starts with what could be copied, or with the defaults


@dataclass
class Config:
    min_gold: int = 400_000
    min_elixir: int = 400_000
    loot_rule: str = "either"          # "either" or "both" minimums must be met
    max_skips: int = 100               # stop after skipping this many bases in a row
    deploy: str = "loot_side"          # "loot_side" (closest to the storages), "one_side" (any) or "all_sides"
    spells: bool = True
    hero_ability_seconds: float = 12   # after the heroes land; 0 = never
    end_when_idle_seconds: float = 25  # end the battle when nothing is destroyed any more; 0 = wait for the timer
    end_early: bool = True             # end it as soon as a new attack would bring more in the same time
    collect: bool = True               # empty the mines, collectors and drills between attacks
    request_minutes: float = 0         # ask the clan for troops, but not more often than this; 0 = never
    builder: str = "never"             # attack in the Builder Base: "never", or "only" there. The app sets it by the page on which
                                       # the player presses Start. "between" the attacks in the village is not offered there any more
    builder_attacks: int = 0           # so often in one visit, or in one run with "only"; 0 = no limit
    builder_hours: float = 6           # so long from one visit to the next
    builder_bonus: bool = True         # come back as soon as the star bonus there is reached
    builder_pekka: bool = False        # attack there only with an army that is all Super P.E.K.K.As
    builder_deploy: str = "circle"     # there: "circle" all the way around the base, or "one_side"
    builder_ability: bool = True       # use the ability of the hero there whenever it has loaded
    builder_fast: bool = True          # play the rest of a battle there at 4x, once the game offers it
    builder_idle: float = 40           # end the battle there when nothing is destroyed for so many seconds; 0 = wait
    builder_collect: bool = True       # empty the mines and collectors there
    builder_cart: bool = True          # and the elixir cart beside the ship
    builder_minutes: float = 60        # so long is a visit, or a run with "only"; 0 = no limit
    builder_full: bool = True          # leave when both storages there are full, and no wall there can use it
    builder_stop_gold: int = 0         # or as soon as BOTH have reached these; 0 = off
    builder_stop_elixir: int = 0
    builder_daily: bool = False        # go there from the village only at this time of day
    builder_from: int = 22 * 60        # minutes since midnight
    builder_until: int = 7 * 60
    builder_lab: bool = False          # start upgrades in the Star Laboratory there
    builder_buildings: bool = False    # and of buildings there. The hero stays free to fight
    builder_walls: bool = False        # upgrade the walls there
    builder_walls_with: str = "either"         # "gold", "elixir" or "either": of the Builder Base
    builder_stop_walls: bool = False   # stop once no wall is left to upgrade there
    builder_walls_keep: int = 0        # builder gold and elixir that these walls leave there
    order: str = " ".join(UPGRADES)    # what comes first when there is loot for several of these
    first: str = ""                    # names of upgrades that come before all others of their kind, with commas between them
    heroes: bool = False               # start these upgrades between attacks
    lab: bool = False
    buildings: bool = False
    walls: bool = True
    pets: bool = False
    equipment: bool = False            # the equipment of the heroes, with ores: no place in the order, no builder
    builders_free: int = 1             # builders that never get a hero or a building to do
    last_builder: bool = True          # but for these too, once no wall is left to upgrade: only walls need them
    heroes_at_once: int = 2            # heroes that are upgraded at the same time: they do not fight until then; 0 = no limit
    upgrades_keep: int = 0             # gold and elixir that stay in the storages, for all but walls
    dark_keep: int = 0                 # dark elixir that stays there
    walls_with: str = "either"         # "gold", "elixir" or "either"
    walls_keep: int = 100_000          # gold and elixir that walls leave there
    max_attacks: int = 0               # 0 = no limit
    max_minutes: float = 60            # 0 = no limit
    stop_walls: bool = False           # stop once no wall is left to upgrade
    resume_minutes: float = 0          # go on this long after another device took over the game; 0 = stop
    keep_trying: bool = True           # after a problem, wait a little and try again
    stop_at_gold: int = 0              # stop once BOTH storages reach these; 0 = off
    stop_at_elixir: int = 0
    rest_full: bool = False            # take a break while the storages are full and nothing can be bought
    auto: bool = False                 # it comes back by itself for every upgrade, see comeback.py
    plan: tuple = ()                   # when it plays by itself, and in which base: see schedule.py
    daily: bool = False                # the same up to version 2.16: once a day
    daily_at: int = 22 * 60            # at this time: minutes since midnight
    daily_stop: bool = False           # until the time below, after the battle that is on
    daily_until: int = 7 * 60
    goal: float = 0                    # gold and elixir that the player wants to get; 0 = no goal
    goal_since: float = 0              # when they set it: what came before does not count
    reports: bool = True               # this account is in the reports, if the app has an address for them

    def __post_init__(self):
        if self.loot_rule not in ("either", "both"):
            raise ValueError('loot_rule must be "either" or "both"')
        if self.deploy not in ("loot_side", "one_side", "all_sides"):
            raise ValueError('deploy must be "loot_side", "one_side" or "all_sides"')
        if self.builder not in ("never", "between", "only"):
            raise ValueError('builder must be "never", "between" or "only"')
        if self.builder_deploy not in ("circle", "one_side"):
            raise ValueError('builder_deploy must be "circle" or "one_side"')
        for name in ("walls_with", "builder_walls_with"):
            if getattr(self, name) not in ("gold", "elixir", "either"):
                raise ValueError(f'{name} must be "gold", "elixir" or "either"')
        if not isinstance(self.first, str):
            raise ValueError("first must be a text")
        if sorted(self.order.split()) != sorted(UPGRADES):
            raise ValueError(f"order must have each of these once: {' '.join(UPGRADES)}")
        for f in fields(self):
            if f.type in (int, float) and getattr(self, f.name) < 0:
                raise ValueError(f"{f.name} cannot be negative")
        if max(self.daily_at, self.daily_until, self.builder_from, self.builder_until) >= 24 * 60:
            raise ValueError("a time of day must be less than 1440, the minutes of a day")
        self.plan = schedule.blocks(self.plan)

    @property
    def base(self) -> str:
        """The one in which it attacks, as schedule.py calls it."""
        return schedule.BUILDER if self.builder == "only" else schedule.HOME

    def planned(self, moment: float) -> bool:
        """Whether that is a time of its schedule in this base. It farms all that time, whatever its time limit is."""
        now = schedule.on(self.plan, moment)
        return now is not None and now.base == self.base

    @property
    def longest(self) -> float:
        """Minutes that a run takes at most, 0 without a limit. Each of the two bases has its own limit."""
        return self.builder_minutes if self.builder == "only" else self.max_minutes

    def there_now(self, moment: float) -> bool:
        """Whether it may go from the village to the Builder Base at that moment."""
        return not self.builder_daily or within(moment, self.builder_from, self.builder_until)


# What the player can set, see fields.py. All else is as in a new installation: the bot decides it.
SET = ("min_gold", "min_elixir", "deploy", "request_minutes", *UPGRADES, "equipment", "walls_keep", "stop_at_gold", "stop_at_elixir",
       "builder", "builder_lab", "builder_buildings", "builder_walls", "builder_walls_keep", "builder_stop_gold", "builder_stop_elixir", "builder_minutes", "builder_stop_walls",
       "max_minutes", "stop_walls", "auto", "plan", "resume_minutes", "reports", "goal", "goal_since")
BACK, ASK = 1, 20           # minutes until it takes the game back from another device, and from one request to the clan to the next


def simple(cfg: Config) -> Config:
    """The settings of an older version, which had three times as many. Those that are gone are as in a new installation, and
    where one has taken the place of two, it does what both did."""
    there, new = cfg.builder == "only", {name: getattr(cfg, name) for name in SET}
    new["min_gold"] = new["min_elixir"] = max(cfg.min_gold, cfg.min_elixir)
    new["deploy"] = "all_sides" if cfg.deploy == "all_sides" else "loot_side"
    for gold, elixir in ("stop_at_gold", "stop_at_elixir"), ("builder_stop_gold", "builder_stop_elixir"):
        new[gold] = new[elixir] = max(new[gold], new[elixir]) if new[gold] and new[elixir] else 0       # one alone never counted
    new["max_minutes"] = new["builder_minutes"] = cfg.longest
    new["stop_walls"] = new["builder_stop_walls"] = cfg.builder_stop_walls if there else cfg.stop_walls
    if cfg.daily and not cfg.plan:
        limited = not cfg.daily_stop and 0 < cfg.longest < 24 * 60          # its time limit has ended it
        until = round(cfg.daily_at + cfg.longest) % (24 * 60) if limited else cfg.daily_until
        new["plan"] = (schedule.WEEK, cfg.daily_at, until, cfg.base),
    new["resume_minutes"], new["request_minutes"] = BACK * bool(cfg.resume_minutes), ASK * bool(cfg.request_minutes)
    return Config(**new)


def within(moment: float, start: int, end: int) -> bool:
    """Whether the time of day is between these two, which can lie on both sides of midnight."""
    at = time.localtime(moment)
    since, whole = ((minute - start) % 1440 for minute in (at.tm_hour * 60 + at.tm_min, end))
    return since < whole


def understood(kind, saved) -> dict:
    """What is saved for this kind of thing, without what only a later version knows: the player can go back to this one."""
    return {f.name: saved[f.name] for f in fields(kind) if f.name in saved}


def put(path: Path, text: str) -> None:
    """Write this file. The PC can be shut down at any moment, so the old one stays until the new one is whole."""
    path.parent.mkdir(parents=True, exist_ok=True)
    new = path.with_name(path.name + ".new")
    with open(new, "w", encoding="utf-8") as file:
        file.write(text + "\n")
        file.flush()
        os.fsync(file.fileno())
    try:
        new.replace(path)
    except OSError:                         # on Windows, that is refused while another program reads the old one
        path.write_text(text + "\n", encoding="utf-8")


@dataclass
class App:
    """What belongs to the app, and to none of the accounts."""
    discord: str = ""                  # address of a webhook that takes the reports; empty = no reports
    place: list = field(default_factory=list)       # of its window: left, top, width and height
    full: bool = False                 # the window filled the screen there
    small: bool = False                # only the big numbers are shown, see board.py
    small_place: list = field(default_factory=list)         # of the window then
    phone_on: bool = False             # listen to what the player writes on their phone
    channel: str = ""                  # the name of the channel for that, which only they should know
    web_on: bool = False               # show the accounts in the browser of other devices, see anywhere.py
    web_key: str = ""                  # opens that page, so only the player should know it
    updates: bool = False              # look for new versions, and install them between two battles

    def __post_init__(self):
        self.discord, self.channel = reports.clean(self.discord), phone.clean(self.channel)
        self.web_key = anywhere.clean(self.web_key)

    @classmethod
    def load(cls, path=APP, before=PATH) -> tuple["App", dict]:
        """And the settings from before version 2.0, when there was one file for the app and for the account shown last. They
        are only needed once, as long as there is no file for the app."""
        try:
            return cls(**understood(cls, json.loads(Path(path).read_text(encoding="utf-8")))), {}
        except FileNotFoundError:
            pass
        except (OSError, ValueError, TypeError):
            return cls(), {}
        try:
            old = dict(json.loads(Path(before).read_text(encoding="utf-8")))
        except (OSError, ValueError, TypeError):
            old = {}
        address = old.pop("discord", "")
        return cls(discord=address if isinstance(address, str) else ""), old

    def save(self, path=APP) -> None:
        put(Path(path), json.dumps(asdict(self), indent=2))
