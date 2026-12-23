"""What all runs so far have brought, of all accounts together or of one of them."""
import time
from html import escape

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QHeaderView, QVBoxLayout, QWidget

from . import history, reports, story
from .dates import DAY, day_of, hour_of, minute_of
from .farm import HOUR
from .fields import Number, Segments, Setting
from .look import CYAN, DARK, ELIXIR, GOLD, INK, MAGENTA, Line, Meter, Panel, figures, label
from .plots import Chart, Curve, Shares, clock, fill, legend, short, table, titled

EVERYONE = -1                                   # instead of the number of an account
WORDS = 3                                       # sentences for each account while all of them are shown
SPENT = {"walls": "WALLS", "heroes": "HEROES", "laboratory": "LABORATORY", "buildings": "BUILDINGS", "pets": "PETS",
         "lost": "DID NOT FIT"}                 # where the loot went


class Whose(QComboBox):
    """All accounts, or one of them. `chosen` is emitted when the player takes another one."""
    chosen = Signal()

    def __init__(self):
        super().__init__()
        self.setAccessibleName("Whose numbers")
        self.setMinimumWidth(190)
        self.known = None
        self.activated.connect(lambda _: self.chosen.emit())
        self.show_accounts([])

    def show_accounts(self, accounts) -> None:
        """`accounts`: (number, name) of those that have farmed."""
        if accounts == self.known:
            return
        before, self.known = self.currentData(), accounts
        self.clear()
        for number, name in [(EVERYONE, "All accounts"), *accounts]:
            self.addItem(name, number)
        self.setCurrentIndex(max(0, self.findData(before)))

    def runs(self, runs) -> list:
        number = self.currentData()
        return runs if number in (None, EVERYONE) else history.only(runs, number)

    def number(self) -> int | None:
        number = self.currentData()
        return None if number == EVERYONE else number


def head(title: str, says: str, *right) -> tuple[QHBoxLayout, QWidget]:
    """The top of a page: its title, a line below it, and what stands on the right."""
    row, words = QHBoxLayout(), QVBoxLayout()
    row.setSpacing(10)
    words.setSpacing(0)
    words.addWidget(label(title, "title"))
    below = Line(says, "muted")
    words.addWidget(below)
    row.addLayout(words, 1)
    for one in right:
        row.addWidget(one, 0, Qt.AlignmentFlag.AlignBottom)
    return row, below


class Past(QWidget):
    """The loot of each hour or day, and all runs."""

    def __init__(self):
        super().__init__()
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(12)
        self.whose, self.period = Whose(), Segments((("hours", "24 hours"), ("week", "7 days"), ("all", "All")), "Which time")
        self.period.put("hours")
        self.period.setFixedWidth(230)
        top, _ = head("HISTORY", "What each hour, day and run has brought.", self.whose, self.period)
        box.addLayout(top)
        frame = Panel(margins=(16, 11, 16, 11), accent=MAGENTA)
        row, self.sums = figures((("gold", "GOLD", GOLD), ("elixir", "ELIXIR", ELIXIR), ("dark", "DARK ELIXIR", DARK),
                                  ("attacks", "ATTACKS", INK), ("walls", "WALLS", INK), ("time", "FARMED FOR", INK),
                                  ("an_hour", "AN HOUR", CYAN)), small=True)
        frame.box.addLayout(row)
        box.addWidget(frame)
        frame = Panel(5, margins=(16, 11, 16, 12))
        frame.box.addWidget(label("IN WORDS", "heading"))
        self.words = label("", "muted", True)
        self.words.setTextFormat(Qt.TextFormat.RichText)
        frame.box.addWidget(self.words)
        box.addWidget(frame)
        frame, _ = titled("", legend(), accent=CYAN)
        self.title, self.chart = frame.heading, Chart()
        frame.box.addWidget(self.chart, 1)
        box.addWidget(frame, 3)
        frame = Panel(4, margins=(8, 8, 6, 10))
        self.runs = table("All runs", ("Started", "Account", "Time", "Attacks", "Gold", "Elixir", "Dark", "Walls", "An hour",
                                       "How it ended"), range(2, 9))
        self.runs.horizontalHeader().setSectionResizeMode(9, QHeaderView.ResizeMode.Stretch)
        frame.box.addWidget(self.runs)
        box.addWidget(frame, 4)

    def show_runs(self, all_runs, names, busy) -> None:
        """`names`: number -> name of each account that is known. `busy`: the numbers of the windows in which the bot is
        farming."""
        kind, runs, now = self.period.get(), self.whose.runs(all_runs), time.time()
        today = time.localtime(now)
        midnight = lambda back: time.mktime((today.tm_year, today.tm_mon, today.tm_mday - back, 0, 0, 0, 0, 0, -1))
        if kind == "hours":
            hour = now // HOUR * HOUR
            edges = [hour - HOUR * back for back in range(23, -2, -1)]
            bars = [(hour_of(a) if n % 4 == 3 else "", f"{hour_of(a)} to {hour_of(b)}", history.total(runs, a, b))
                    for n, (a, b) in enumerate(zip(edges, edges[1:]))]
        else:
            days = 7 if kind == "week" or not runs else max(7, int((midnight(0) - runs[0].start) // DAY) + 2)
            wide = 1 if days <= 31 else 7                           # days to a bar
            edges = [midnight(back) for back in range((days - 1) // wide * wide, -1, -wide)] + [midnight(-1)]
            every = -(-len(edges) // 10)
            bars = [(day_of(a) if n % every == 0 else "", day_of(a) if wide == 1 else f"From {day_of(a)} on",
                     history.total(runs, a, b)) for n, (a, b) in enumerate(zip(edges, edges[1:]))]
        every = "HOUR" if kind == "hours" else "DAY" if wide == 1 else "WEEK"
        self.title.setText(f"LOOT OF EACH {every}, IN MILLIONS")
        self.chart.show_bars(bars)
        made = history.total(runs, edges[0])
        for name in ("gold", "elixir", "dark", "attacks", "walls"):
            self.sums[name].setText(f"{getattr(made, name):,}")
        self.sums["time"].setText(clock(made.seconds))
        self.sums["an_hour"].setText(short(made.an_hour))
        last = {run.farm: run for run in all_runs}              # of each window of the game
        still = [last.get(number) for number in busy]
        self.words.setText(self._in_words(all_runs, names, edges[0], [run.accounts[-1][1] for run in still if run and run.accounts]))
        rows = []
        for run in reversed(runs):
            if run.end >= edges[0]:
                made, one = history.total([run]), run.whole or run
                whose = dict.fromkeys(names.get(number, f"Level {level}") for _, number, level in one.accounts
                                      if one is run or number == self.whose.number())
                rows.append((minute_of(run.start), ", ".join(whose), clock(made.seconds), f"{made.attacks:,}", made.gold,
                             made.elixir, made.dark or "", f"{made.walls:,}", made.an_hour, one.reason or (
                                 "It is still farming." if any(one is other for other in still)
                                 else "The app or the PC was shut down.")))
        fill(self.runs, rows)

    def _in_words(self, all_runs, names, start: float, farming) -> str:
        """`farming`: the numbers of the accounts for which a bot is at work."""
        chosen = self.whose.number()
        told = [f"<p style='margin: 0 0 {5 * (chosen is None)}px 0'><b style='color: {INK}'>{escape(name)}</b> &nbsp;{escape(says)}</p>"
                for number, name, says in story.of_each(all_runs, names, start, farming, WORDS if chosen is None else None)
                if chosen in (None, number)]
        return "".join(told) or "Nothing has been farmed in this time."


class Life(QWidget):
    """Everything since the first run, the best of it, and how far it is to the goal of an account."""
    changed = Signal(float)                     # the player has set another goal for the account that is shown

    def __init__(self):
        super().__init__()
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(12)
        self.whose = Whose()
        top, self.since = head("LIFETIME", "", self.whose)
        box.addLayout(top)

        frame = Panel(margins=(18, 12, 18, 14), accent=MAGENTA)
        row, left = QHBoxLayout(), QVBoxLayout()
        row.setSpacing(28)
        left.setSpacing(5)
        self.ever, self.shares = label("0", "ever"), Shares()
        left.addWidget(self.ever)
        left.addWidget(self.shares)
        line, self.kinds = QHBoxLayout(), {}
        for name, shown in (("gold", GOLD), ("elixir", ELIXIR)):
            self.kinds[name] = label("", "caption")
            self.kinds[name].setStyleSheet(f"color: {shown};")
            line.addWidget(self.kinds[name])
            if name == "gold":
                line.addStretch()
        left.addLayout(line)
        row.addLayout(left, 5)
        right, self.all_time = QVBoxLayout(), {}
        right.setSpacing(8)
        for cells in ((("attacks", "ATTACKS", INK), ("walls", "WALLS", INK), ("dark", "DARK ELIXIR", DARK), ("time", "FARMED FOR", INK)),
                      (("skipped", "SKIPPED", INK), ("an_attack", "AN ATTACK", INK), ("mined", "FROM MINES", INK), ("an_hour", "AN HOUR", CYAN))):
            cells, values = figures(cells, small=True)
            self.all_time |= values
            right.addLayout(cells)
        row.addLayout(right, 7)
        frame.box.addLayout(row)
        box.addWidget(frame)
        box.addWidget(self._goal())
        frame = Panel(5, margins=(16, 10, 16, 11), accent=GOLD)
        frame.box.addWidget(label("WHERE THE LOOT WENT", "heading"))
        cells, self.spent = figures([(name, title, INK) for name, title in SPENT.items()], small=True)
        frame.box.addLayout(cells)
        box.addWidget(frame)

        middle = QHBoxLayout()
        middle.setSpacing(12)
        frame, _ = titled("ALL LOOT SO FAR, IN MILLIONS", legend(), accent=CYAN)
        self.curve = Curve()
        frame.box.addWidget(self.curve, 1)
        middle.addWidget(frame, 8)
        frame = Panel(6)
        frame.box.addWidget(label("RECORDS", "heading"))
        self.records = {}
        for name, title in (("attack", "Best attack"), ("hour", "Best hour"), ("day", "Best day"),
                            ("walls", "Most walls in a day"), ("run", "Longest run")):
            line, words, when, value = QHBoxLayout(), QVBoxLayout(), label("", "caption"), label("", "small")
            words.setSpacing(0)
            words.addWidget(label(title))
            words.addWidget(when)
            line.addLayout(words, 1)
            line.addWidget(value)
            frame.box.addLayout(line)
            self.records[name] = when, value
        frame.box.addStretch()
        middle.addWidget(frame, 5)
        box.addLayout(middle, 5)

        frame = Panel(4, margins=(8, 8, 6, 10))
        self.villages = table("Your accounts", ("Account", "Attacks", "Gold", "Elixir", "Dark", "Walls", "Farmed for", "An hour",
                                                "Last open"), range(1, 8))
        self.villages.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        frame.box.addWidget(self.villages)
        box.addWidget(frame, 2)

    def _goal(self) -> Panel:
        frame, line, words = Panel(margins=(16, 10, 16, 11)), QHBoxLayout(), QVBoxLayout()
        line.setSpacing(12)
        words.setSpacing(5)
        self.goal = Number(Setting("goal", "Goal: gold and elixir that you still want to get", step=100_000_000, high=10 ** 12,
                                   zero="None"))
        self.goal.setFixedWidth(150)
        self.goal.edited.connect(lambda: self.changed.emit(self.goal.get()))
        self.way, self.so_far, self.to_go = Meter(MAGENTA, 8), label("", "caption", True), label("", "caption")
        line.addWidget(label("GOAL", "heading"))
        line.addWidget(self.goal)
        beside = QHBoxLayout()
        beside.addWidget(self.so_far, 1)
        beside.addWidget(self.to_go)
        words.addWidget(self.way)
        words.addLayout(beside)
        line.addLayout(words, 1)
        frame.box.addLayout(line)
        return frame

    def show_goal(self, all_runs, cfg, number) -> None:
        """`cfg`: the settings of the account that is shown, or None for all of them together."""
        self.goal.setVisible(cfg is not None)
        self.way.setVisible(cfg is not None and bool(cfg.goal))
        self.to_go.setText("")
        if cfg is None:
            self.so_far.setText("Each account has a goal of its own. Choose one at the top right.")
            return
        if self.goal.get() != cfg.goal:
            self.goal.put(cfg.goal)
        if not cfg.goal:
            self.so_far.setText("How much gold and elixir do you still want to get, both together? The app tells you how long "
                                "that takes.")
            return
        now = time.time()
        week = now - 7 * DAY
        own = lambda start: history.by_account(all_runs, start).get(number) or history.Sum()
        got, lately = own(cfg.goal_since), own(week)
        have = got.loot + got.mined
        self.way.show_done(min(1, have / cfg.goal))
        self.so_far.setText(f"{have:,} since {day_of(cfg.goal_since)}, {min(100, int(100 * have / cfg.goal))}%")
        left = max(0, cfg.goal - have)
        if not left:
            self.to_go.setText("You have it all.")
        elif not lately.loot:
            self.to_go.setText(f"{left:,.0f} to go")
        else:
            seconds = left / lately.an_hour * HOUR
            first = max(week, min(run.start for run in all_runs))
            a_day = lately.seconds / max(1, (now - first) / DAY)
            self.to_go.setText(f"{reports.count(round(seconds / HOUR) or 1, 'hour', 'hours')} of farming to go, at the pace of "
                               f"the last days: about {day_of(now + seconds / a_day * DAY)}")

    def show_runs(self, all_runs, names) -> None:
        """`names`: number -> name of each account that is known."""
        runs, now = self.whose.runs(all_runs), time.time()
        made, best = history.total(runs), history.records(runs)
        start = runs[0].start if runs else now
        self.since.setText(f"Loot since {day_of(start)}, {time.localtime(start).tm_year}" if runs else
                           "All your loot will be counted here")
        self.ever.setText(f"{made.loot:,}")
        self.shares.show_gold(made.gold / made.loot if made.loot else 0.5)
        for name, text in self.kinds.items():
            text.setText(f"{getattr(made, name):,} {name}")
        for name in ("attacks", "walls", "skipped"):
            self.all_time[name].setText(f"{getattr(made, name):,}")
        for name in ("an_attack", "an_hour", "dark", "mined"):
            self.all_time[name].setText(short(getattr(made, name)))
        goods = history.bought(runs)
        for name, value in self.spent.items():
            one = history.Bought(loot=made.lost) if name == "lost" else goods.get(name, history.Bought())
            value.setText(" + ".join([short(one.loot)] * bool(one.loot or not one.dark)
                                     + [f"{short(one.dark)} dark"] * bool(one.dark)))
        self.all_time["time"].setText(clock(made.seconds))
        self.curve.show_growth(start, max(run.end for run in runs) if runs else now, history.growth(runs))
        for name, (when, value) in self.records.items():
            at, much = getattr(best, name)
            when.setText({"attack": minute_of, "run": minute_of, "day": day_of, "walls": day_of}.get(
                name, lambda at: f"{day_of(at)}, {hour_of(at)} to {hour_of(at + HOUR)}")(at) if much else "None yet")
            value.setText({"run": clock, "walls": "{:,}".format}.get(name, short)(much) if much else "")
        seen = {}
        for run in all_runs:
            for at, number, level in run.accounts or [(run.start, None, 0)]:
                seen[number] = names.get(number, f"Account {number}, level {level}" if number else "Before version 1.9.1"), at
        fill(self.villages, [(seen[number][0], f"{one.attacks:,}", one.gold, one.elixir, one.dark or "", f"{one.walls:,}",
                              clock(one.seconds), one.an_hour, day_of(seen[number][1]))
                             for number, one in history.by_account(all_runs).items()])
