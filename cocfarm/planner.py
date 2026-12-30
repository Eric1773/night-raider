"""The page Schedule: a week of all accounts, what they have played and what they are going to play, and where it is set."""
import time
from dataclasses import dataclass, field

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import (QComboBox, QFrame, QGridLayout, QHBoxLayout, QHeaderView, QPushButton, QScrollArea, QSizePolicy, QToolTip, QVBoxLayout,
                               QWidget)

from . import schedule
from .config import Config
from .dates import day_of, minute_of, soon, time_of
from .fields import Clock, Segments, Setting, beside, named
from .history import amount
from .look import CYAN, DIM, INK, MUTED, RED, VIOLET, Button, Panel, Switch, clear, colour, cut, dress, label, titles
from .past import head
from .plots import fill, table
from .schedule import BUILDER, DAYS, HOME, WEEK, WHOLE, Block

PLACES = {HOME: "Home village", BUILDER: "Builder Base"}
FILLS = {HOME: ("#6D35F0", "#8B45F2"), BUILDER: ("#C2410C", "#D55F0C")}       # the colours of the two bases, always the same
LANE, BETWEEN, LEAST = 17, 2, 44                 # pixels: a line of one account on a day, from one to the next, and a day at least
LEFT, TOP = 62, 22                              # room for the names of the days, and for the hours
STEP = 15                                       # minutes to which a click is rounded
FURTHEST = 52                                   # weeks to go back or ahead
EARLIER, LATER = "\u2039", "\u203a"


@dataclass
class Player:
    """An account, also one whose game is not open. `key`: its number, or below 0 the window whose account nobody knows yet."""
    key: int
    name: str
    cfg: Config
    visits: list = field(default_factory=list)      # when it comes back by itself, see comeback.py


def says(block: Block) -> str:
    """Every day, 4:00 PM to 9:30 AM, home village"""
    at = lambda minutes: time_of(time.mktime((2026, 1, 5, *divmod(minutes, 60), 0, 0, 0, -1)))
    return f"{schedule.days_of(block.days)}, {at(block.start)} to {at(block.end)}, {PLACES[block.base]}"


def refused(plan, name: str) -> str:
    """Why an account cannot have this schedule, "" if it can."""
    if two := schedule.clash(plan):
        return f"{name} would play at two times at once: {says(two[0])}, and {says(two[1])}." if two[0] != two[1] \
            else f"{says(two[0])}: that begins again before it is over."
    return f"{name} has {schedule.MOST} times already." if len(plan) > schedule.MOST else ""


def change(players: list[Player], keep, old: tuple | None, key: int | None, block: Block | None) -> str:
    """Take out the time as it was, and put this one in, which can be for another account. Returns why it cannot be, if so."""
    known, plans = {one.key: one for one in players}, {}
    if old and old[0] in known:
        plans[old[0]] = [one for one in known[old[0]].cfg.plan if one != old[1]]
    if block and key in known:
        plans[key] = [*plans.get(key, known[key].cfg.plan), block]
        if why := refused(plans[key], known[key].name):
            return why
    for one, plan in plans.items():
        keep(one, tuple(plan))
    return ""


def block_at(one: Player, start: float) -> Block | None:
    """The one from which this time has come. It may have begun before the week that is shown."""
    at = time.localtime(start)
    return next((block for block in one.cfg.plan if block.start == at.tm_hour * 60 + at.tm_min and str(at.tm_wday) in block.days), None)


def next_run(plan, now: float, visits=()) -> str:
    """Tomorrow at 4:00 PM, Home village"""
    comes, on = schedule.following(plan, now), schedule.on(plan, now)
    if visits and not on and (not comes or visits[0].start < comes.start):
        when = soon(max(now, visits[0].start))
        when = f"today {when}" if when.startswith("at") else when
        return f"{when[0].upper()}{when[1:]}, {visits[0].what or PLACES[visits[0].base]}"
    if on := schedule.on(plan, now):
        return f"Until {time_of(on.end)}, {PLACES[on.base]}"
    if comes := schedule.following(plan, now):
        when = soon(comes.start)
        when = f"today {when}" if when.startswith("at") else when
        return f"{when[0].upper()}{when[1:]}, {PLACES[comes.base]}"
    return "No time set"


def about(bar) -> str:
    if bar.what:
        return f"{bar.what} is done {minute_of(bar.end)}, {PLACES[bar.base].replace("Home", "home")}. It fills the storages from {time_of(bar.start)} on"
    return f"{"Played" if bar.played else "Plays"} in the {PLACES[bar.base].replace("Home", "home")}, {minute_of(bar.start)} to " \
           f"{time_of(bar.end) if bar.end - bar.start < 43200 else minute_of(bar.end)}"


def which_week(week: float, ahead: int) -> str:
    away = {0: "this week", 1: "next week", -1: "last week"}.get(ahead) or (f"in {ahead} weeks" if ahead > 0 else f"{-ahead} weeks ago")
    return f"{day_of(week)} to {day_of(schedule.midnight(week, 6))}, {away}"


class Week(QWidget):
    """Seven days, one below the other, with a line for each account. `picked`: (key, the start of a time) or, beside all bars,
    (key, None, day of the week, minute)."""
    picked = Signal(tuple)

    def __init__(self):
        super().__init__()
        self.players, self.bars, self.week, self.at, self.chosen = [], {}, 0.0, 0.0, None
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setAccessibleName("The week")

    def show_week(self, players: list[Player], bars: dict, week: float, at: float) -> None:
        """`bars`: those of each account, by its key. `at`: now."""
        self.players, self.bars, self.week, self.at = players, bars, week, at
        self.setMinimumHeight(self._high() * 7 + TOP)
        self.setAccessibleDescription("; ".join(
            f"{one.name}: " + ", ".join(about(bar) for bar in bars.get(one.key, ())) for one in players))
        self.update()

    def _high(self) -> float:
        return max(LEAST, len(self.players) * (LANE + BETWEEN) + 7)

    def sizeHint(self) -> QSize:
        return QSize(700, int(self._high() * 7 + TOP))

    # --- where things are --------------------------------------------------------------------------------------
    def _row(self) -> float:
        return (self.height() - TOP) / 7

    def _area(self, n: int, bar) -> QRectF:
        wide, row = self.width() - LEFT - 1, self._row()
        above = (row - len(self.players) * (LANE + BETWEEN) + BETWEEN) / 2
        return QRectF(LEFT + bar.left * wide, TOP + bar.day * row + above + n * (LANE + BETWEEN), max(3, (bar.right - bar.left) * wide), LANE)

    def _under(self, at) -> tuple | None:
        """(account, bar) under the mouse. The newest one is on top."""
        for n, one in enumerate(self.players):
            for bar in reversed(self.bars.get(one.key, ())):
                if self._area(n, bar).adjusted(-1, -1, 1, 1).contains(QPointF(at)):
                    return one, bar
        return None

    def mouseMoveEvent(self, event) -> None:
        found = self._under(event.position())
        QToolTip.showText(event.globalPosition().toPoint(), f"{found[0].name}\n{about(found[1])}" if found else "", self)

    def mousePressEvent(self, event) -> None:
        at, found = event.position(), self._under(event.position())
        if not self.players or at.x() < LEFT or at.y() < TOP:
            return
        if found and found[1].what:
            return                                          # its bot has set this one
        if found and not found[1].played:
            self.picked.emit((found[0].key, found[1].start))
            return
        row, day = self._row(), min(6, int((at.y() - TOP) / self._row()))
        lane = min(len(self.players) - 1, max(0, int((at.y() - TOP - day * row) / row * len(self.players))))
        self.picked.emit((self.players[lane].key, None, day, int((at.x() - LEFT) / (self.width() - LEFT) * WHOLE) // 60 * 60))

    # --- how it looks ------------------------------------------------------------------------------------------
    def paintEvent(self, _) -> None:
        dress(self)
        p, wide, row = QPainter(self), self.width() - LEFT - 1, self._row()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setFont(titles(11, 500))
        for hour in range(0, 25, 3):
            x = LEFT + wide * hour / 24
            p.setPen(QPen(colour(VIOLET, 0.32 if hour % 12 == 0 else 0.15), 1))
            p.drawLine(QPointF(x, TOP - 3), QPointF(x, self.height()))
            if hour < 24:
                p.setPen(colour(MUTED))
                p.drawText(QRectF(x + 3, 0, 60, TOP - 5), Qt.AlignmentFlag.AlignVCenter, f"{hour % 12 or 12} {"AM" if hour < 12 else "PM"}")
        today = schedule.midnight(self.at)
        for day in range(7):
            top, date = TOP + day * row, schedule.midnight(self.week, day)
            p.setPen(QPen(colour(VIOLET, 0.28), 1))
            p.drawLine(QPointF(0, top), QPointF(self.width(), top))
            if date == today:
                p.fillRect(QRectF(0, top, self.width(), row), colour(CYAN, 0.06))
            p.setFont(titles(13, 600))
            p.setPen(colour(CYAN if date == today else INK))
            p.drawText(QRectF(4, top + row / 2 - 17, LEFT, 17), Qt.AlignmentFlag.AlignVCenter, DAYS[day])
            p.setFont(titles(11, 500))
            p.setPen(colour(MUTED))
            p.drawText(QRectF(4, top + row / 2, LEFT, 15), Qt.AlignmentFlag.AlignVCenter, day_of(date))
        for n, one in enumerate(self.players):
            for bar in self.bars.get(one.key, ()):
                self._draw(p, self._area(n, bar), one, bar)
        if 0 <= (day := round((today - self.week) / 86400)) < 7:
            x = LEFT + wide * (self.at - today) / (schedule.midnight(self.at, 1) - today)
            p.setPen(QPen(colour(CYAN), 2))
            p.drawLine(QPointF(x, TOP + day * row + 1), QPointF(x, TOP + (day + 1) * row - 1))

    def _draw(self, p: QPainter, area: QRectF, one: Player, bar) -> None:
        shape, fill_ = cut(area, min(5, area.width() / 3)), QLinearGradient(area.topLeft(), area.topRight())
        for part, name in enumerate(FILLS[bar.base]):
            fill_.setColorAt(part, colour(name, 0.33 if bar.played else 0.55 if bar.what else 1))
        picked = self.chosen == (one.key, bar.start) and not bar.played
        p.setPen(QPen(colour(CYAN if picked or bar.what else FILLS[bar.base][1], 1 if picked else 0.6), 2 if picked else 1))
        p.setBrush(fill_)
        p.drawPath(shape)
        room = area.adjusted(5, 0, -3, 0)
        p.setFont(titles(11, 600))
        wide = p.fontMetrics().horizontalAdvance(bar.what) + 6
        if bar.what and wide > room.width():                # its name stands beside it
            fits = area.right() + wide + 4 < self.width()
            p.setPen(colour(INK, 0.85))
            p.drawText(QRectF(area.right() + 5 if fits else area.left() - wide, area.top(), wide, area.height()),
                       Qt.AlignmentFlag.AlignVCenter, bar.what)
            return
        if room.width() < 18:
            return
        p.setPen(colour("#FFFFFF", 0.8 if bar.played else 1))
        name, times = bar.what or one.name, f"{bar.what or one.name}  {short_time(bar.start)} to {short_time(bar.end)}"
        text = times if p.fontMetrics().horizontalAdvance(times) <= room.width() else \
            p.fontMetrics().elidedText(name, Qt.TextElideMode.ElideRight, int(room.width()))
        p.drawText(room, Qt.AlignmentFlag.AlignVCenter, text)


def short_time(moment: float) -> str:
    """4 PM or 9:30 AM"""
    return time_of(moment).replace(":00", "")


class Days(QWidget):
    """A button for each day of the week, any of which can be on."""
    edited = Signal()

    def __init__(self):
        super().__init__()
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(4)
        self.buttons = []
        for name in DAYS:
            button = QPushButton(name, objectName="day", checkable=True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setMinimumWidth(38)
            button.clicked.connect(self.edited)
            self.buttons.append(button)
            row.addWidget(button, 1)

    def put(self, days: str) -> None:
        for day, button in enumerate(self.buttons):
            button.setChecked(str(day) in days)

    def get(self) -> str:
        return "".join(str(day) for day, button in enumerate(self.buttons) if button.isChecked())


class Editor(Panel):
    """One time of an account. `saved` and `gone` say that the player wants to keep it or to take it out."""
    saved, gone, closed = Signal(), Signal(), Signal()

    def __init__(self):
        super().__init__(accent=CYAN)
        self.title = label("ADD A TIME", "heading")
        self.whose, self.base = QComboBox(), Segments(PLACES.items(), "Where it plays")
        self.whose.setAccessibleName("Account")
        self.days = Days()
        self.start, self.end = (Clock(Setting(name, title, "time")) for name, title in (("start", "From"), ("end", "To")))
        self.wrong = label("", "", True)
        self.wrong.setProperty("ink", RED[1:])
        self.keep, self.remove, self.leave = Button("Save", "main"), Button("Delete"), Button("Cancel")
        self.keep.clicked.connect(self.saved)
        self.remove.clicked.connect(self.gone)
        self.leave.clicked.connect(self.closed)
        self.box.addWidget(self.title)
        self.box.addLayout(beside(named(self.whose, "Account"), named(self.base, "Plays in")))
        self.box.addLayout(beside(named(self.days, "Begins on"), beside(named(self.start, "From"), named(self.end, "To"))))
        self.long = label("", "caption", True)
        self.box.addWidget(self.wrong)
        row = QHBoxLayout()
        row.setSpacing(8)
        for button in (self.keep, self.remove, self.leave):
            row.addWidget(button)
        row.addWidget(self.long, 1)
        self.box.addLayout(row)
        for one in (self.days, self.start, self.end):
            one.edited.connect(self.tell)
        self.old = None                         # (key, the time as it was) while one is changed

    def open(self, players, key: int, block: Block, old: bool) -> None:
        self.title.setText("CHANGE THIS TIME" if old else "ADD A TIME")
        self.old = (key, block) if old else None
        self.whose.clear()
        for one in players:
            self.whose.addItem(one.name, one.key)
        self.whose.setCurrentIndex(max(0, self.whose.findData(key)))
        self.base.put(block.base)
        self.days.put(block.days)
        self.start.put(block.start)
        self.end.put(block.end)
        self.remove.setVisible(old)
        self.say("")
        self.tell()
        self.show()

    def block(self) -> Block:
        return Block(self.days.get(), self.start.get(), self.end.get(), self.base.get())

    def tell(self) -> None:
        """How long that is."""
        self.say("")
        one = self.block()
        hours, minutes = divmod(one.minutes, 60)
        long = f"{hours} h" * bool(hours) + f" {minutes} min" * bool(minutes)
        self.long.setText(f"{long.strip()} each time" + ", until the next day" * (one.end <= one.start) + "." if one.days else "Choose at least one day.")
        self.keep.setEnabled(bool(one.days))

    def say(self, text: str) -> None:
        self.wrong.setText(text)
        self.wrong.setVisible(bool(text))


class Planner(QWidget):
    """`players()`: all accounts. `keep(key, plan)` saves the schedule of one, `let(key, on)` whether it
    plays by itself. `changed` tells the other pages."""
    changed = Signal()

    def __init__(self, players, keep, let=lambda key, on: None):
        super().__init__()
        self.players, self.keep, self.let, self.ahead, self.shown = players, keep, let, 0, None
        self.runs, self.learned, self.learned_by = [], {}, None
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(12)
        self.back, self.now, self.next = (Button(text) for text in (EARLIER, "This week", LATER))
        for button, by, name in ((self.back, -1, "The week before"), (self.now, 0, "This week"), (self.next, 1, "The week after")):
            button.setAccessibleName(name)
            button.setToolTip(name)
            button.clicked.connect(lambda _=False, by=by: self.turn(by))
        self.add = Button("Add a time", "main")
        self.add.clicked.connect(lambda: self.pick(()))
        top, self.which = head("SCHEDULE", "", self.back, self.now, self.next, self.add)
        box.addLayout(top)
        frame = Panel(6, margins=(12, 10, 14, 10), accent=VIOLET)
        self.week = Week()
        self.week.picked.connect(self.pick)
        roll = QScrollArea(widgetResizable=True)                    # many accounts need more room than a small window has
        for one in (roll.viewport(), self.week):
            one.setObjectName("clear")
        roll.setFrameShape(QFrame.Shape.NoFrame)
        roll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        roll.setWidget(self.week)
        roll.setMinimumHeight(240)
        frame.box.addWidget(roll, 1)
        self.hint = label("Purple is the home village, orange the Builder Base, and pale is what was played. Click a bar to change it, or an "
                          "empty place to add a time. With a light edge: until an upgrade is done. Leave the app and the games open.", "caption", True)
        frame.box.addWidget(self.hint)
        box.addWidget(frame, 1)
        ahead = self.coming = Panel(4, margins=(8, 10, 8, 8))
        title = label("WHAT COMES", "heading")
        title.setContentsMargins(8, 0, 0, 0)
        ahead.box.addWidget(title)
        self.alone, self.switches = QGridLayout(), {}                      # one for each account
        self.alone.setContentsMargins(8, 0, 8, 4)
        does = label("Plays by itself: starts upgrades, notes when each is done, comes back early enough to fill both storages, and "
                     "spends what is left on walls.", "caption", True)
        does.setContentsMargins(8, 0, 0, 0)
        ahead.box.addWidget(does)
        ahead.box.addLayout(self.alone)
        self.table = table("What comes", ("Account", "Next run", "Hours a week", "Loot a week", "Loot in 30 days", "Walls in 30 days"), range(2, 6))
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        ahead.box.addWidget(self.table)
        self.learns = label("", "caption", True)
        self.learns.setContentsMargins(8, 0, 0, 0)
        ahead.box.addWidget(self.learns)
        box.addWidget(ahead)
        self.editor = Editor()
        self.editor.hide()
        self.editor.saved.connect(self.save)
        self.editor.gone.connect(self.delete)
        self.editor.closed.connect(self.close_editor)
        box.addWidget(self.editor)                                  # in the place of what comes, while it is open

    # --- what the player does ----------------------------------------------------------------------------------
    def turn(self, by: int) -> None:
        self.ahead = max(-FURTHEST, min(FURTHEST, self.ahead + by)) if by else 0
        self.shown = None
        self.refresh()

    def pick(self, what: tuple) -> None:
        """A time to change, the place for a new one, or a new one anywhere."""
        players = self.players()
        if not players:
            return
        one = next((one for one in players if what and one.key == what[0]), players[0])
        if len(what) == 2:
            block = block_at(one, what[1])
            if block:
                self.editor.open(players, one.key, block, old=True)
        else:
            day, start = what[2:] if what else (None, 22 * 60)
            self.editor.open(players, one.key, Block(WEEK if day is None else str(day), start, (start + 240) % WHOLE, one.cfg.base), old=False)
        self.coming.hide()
        self.week.chosen = what if len(what) == 2 else None
        self.week.update()

    def save(self) -> None:
        self._change(self.editor.whose.currentData(), self.editor.block())

    def delete(self) -> None:
        self._change(None, None)

    def _change(self, key: int | None, block: Block | None) -> None:
        if why := change(self.players(), self.keep, self.editor.old, key, block):
            self.editor.say(why)
            return
        self.close_editor()
        self.changed.emit()

    def _show_switches(self, players: list[Player]) -> None:
        if [one.key for one in players] != list(self.switches):
            clear(self.alone)
            self.switches = {one.key: Switch(one.name) for one in players}
            for n, (key, switch) in enumerate(self.switches.items()):
                switch.setAccessibleName(f"{switch.text()} plays by itself")
                switch.clicked.connect(lambda on, key=key: self.by_itself(key, on))
                self.alone.addWidget(switch, n // 4, n % 4)
        for one in players:
            self.switches[one.key].setChecked(one.cfg.auto)

    def by_itself(self, key: int, on: bool) -> None:
        self.let(key, on)
        self.shown = None
        self.refresh()
        self.changed.emit()

    def close_editor(self) -> None:
        self.editor.hide()
        self.coming.show()
        self.week.chosen = self.shown = None
        self.refresh()

    # --- what it shows -----------------------------------------------------------------------------------------
    def show_runs(self, runs) -> None:
        """What was played so far, from the log."""
        self.runs, self.shown = runs, None
        self.refresh()

    def bars_of(self, one: Player, week: float, now: float) -> list:
        return schedule.bars(self.runs, one.key, one.cfg.plan, week, now, one.visits)

    def look_ahead(self, players: list[Player], now: float) -> list[tuple]:
        """(account, its next run, hours a week, what a week brings, what 30 days bring) of each. None: nobody can know that yet."""
        rows, by = [], (len(self.runs), now // 600)
        if by != self.learned_by:
            self.learned, self.learned_by = {}, by
        for one in players:
            if one.key not in self.learned:
                self.learned[one.key] = schedule.paces(self.runs, one.key)
            plan, paces = one.cfg.plan, self.learned[one.key]
            rows.append((one, next_run(plan, now, one.visits), schedule.hours(plan), *(schedule.brings(plan, paces, days) for days in (7, 30))))
        return rows

    def refresh(self) -> None:
        now, players = time.time(), self.players()
        sign = self.ahead, int(now // 60), [(one.key, one.name, one.cfg.plan, one.cfg.auto, [(visit.start // 60, visit.what) for visit in one.visits])
                                                 for one in players]
        if sign == self.shown:
            return
        self.shown, week = sign, schedule.monday(now, self.ahead)
        bars = {one.key: self.bars_of(one, week, now) for one in players}
        shown = [one for one in players if one.cfg.plan or bars[one.key]] or players[:1]
        self.week.show_week(shown, bars, week, now)
        self._show_switches(players)
        self.which.setText(which_week(week, self.ahead))
        self.back.setEnabled(self.ahead > -FURTHEST)
        self.next.setEnabled(self.ahead < FURTHEST)
        self.now.setEnabled(self.ahead != 0)
        rows = self.look_ahead(players, now)
        fill(self.table, [(one.name, comes, f"{hours:g}" if hours else "", amount(soon_.loot) if soon_ else "", amount(month.loot) if month else "",
                           f"{month.walls:,.0f}" if month and month.walls else "") for one, comes, hours, soon_, month in rows])
        self.table.setFixedHeight(28 * len(rows) + 30)
        unknown = any(one.cfg.plan and not month for one, *_, month in rows)
        self.learns.setText("The loot and the walls are what the last hours of play of each account have brought, if it goes on like that and there "
                            "are walls left." + " For an account without a number, the bot has not played there long enough yet." * unknown)
