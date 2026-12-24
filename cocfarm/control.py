"""The page over all accounts: what each of them does, and start and stop for all. And the table with every setting of every
account side by side, where one can be changed for all of them at once."""
import time

from PySide6.QtCore import QSignalBlocker, Qt, Signal
from PySide6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QMenu, QScrollArea, QSizePolicy, QVBoxLayout, QWidget

from .config import Config
from .dates import lately
from .farm import HOUR, Farm
from .fields import GROUPS, UPGRADES, field
from .forge import dye, in_all
from .look import (AMBER, CYAN, DARK, DIM, ELIXIR, GOLD, INK, MAGENTA, Button, Light, Line, Meter, Panel, Switch, figures, label,
                   rule)
from .plots import Pulse, clock, plain, short
from .reports import count
from .village import Feed, View

COLOURS = CYAN, MAGENTA, GOLD, "#7CF29A"       # of the accounts, in the list of what happens
LIST, PULSE = 100, 148                          # the least height of the list of what happens, and that of the chart above it
NAMES, CELL, SCROLL = 152, 92, 8                # widths in the table: the names of the settings, a column, the scroll bar


def both(panel: Panel, *rows) -> list[QWidget]:
    """The numbers of the village and those of the Builder Base in one place, see turn()."""
    made = []
    for row in rows:
        made.append(QWidget(objectName="clear"))
        row.setContentsMargins(0, 0, 0, 0)
        made[-1].setLayout(row)
        panel.box.addWidget(made[-1])
    return made


def turn(panel: Panel, rows, builder: bool) -> None:
    """Show those of this base, in its colours."""
    dye(panel, builder)
    for row, shown in zip(rows, (not builder, builder)):
        row.setVisible(shown)


def write(values, numbers: dict) -> None:
    """Numbers of the Builder Base."""
    for name, value in values.items():
        value.setText(f"{numbers[name]:.0f}%" if name == "percent" else short(numbers[name]))


class Card(Panel):
    """One account on the control page. `opened` is emitted when the player wants to see its own pages."""
    opened = Signal(str)

    def __init__(self, farm: Farm):
        super().__init__(8, margins=(12, 10, 12, 12), accent=CYAN)
        self.farm = farm
        top, words = QHBoxLayout(), QVBoxLayout()
        top.setSpacing(6)
        words.setSpacing(0)
        self.light, self.title, self.status = Light(), Line("", "heading"), Line("", "caption")
        words.addWidget(self.title)
        words.addWidget(self.status)
        self.settings = Button("Settings")
        self.settings.clicked.connect(lambda: self.opened.emit("Attack"))
        top.addWidget(self.light)
        top.addLayout(words, 1)
        top.addWidget(self.settings)
        self.box.addLayout(top)
        self.view = View((220, 124))
        self.view.setCursor(Qt.CursorShape.PointingHandCursor)
        self.view.mousePressEvent = lambda _: self.opened.emit("Live")
        self.box.addWidget(self.view, 1)
        row, self.stats = figures((("gold", "GOLD", GOLD), ("elixir", "ELIXIR", ELIXIR), ("an_hour", "AN HOUR", CYAN),
                                   ("attacks", "ATTACKS", INK), ("walls_built", "WALLS", INK)), small=True)
        there, more = figures((("gold", "BUILDER GOLD", GOLD), ("elixir", "ELIXIR", ELIXIR), ("percent", "DESTROYED", CYAN),
                               ("attacks", "ATTACKS", INK), ("perfect", "BOTH BASES", INK)), small=True)
        self.rows = both(self, row, there)
        self.nights = more
        self.walls = Line("", "caption")
        self.box.addWidget(self.walls)
        self.meter = Meter(height=4)
        self.box.addWidget(self.meter)
        line = QHBoxLayout()
        line.setSpacing(8)
        self.left = Line("", "caption")
        self.soon, self.start = Button("After battle", checkable=True), Button("Start", "main")
        self.soon.setToolTip("Stop after the battle that is on")
        self.soon.toggled.connect(lambda yes: self.farm.session.stop_after_battle(yes))
        self.start.clicked.connect(lambda: (self.farm.stop if self.farm.session.busy else self.farm.start)())
        line.addWidget(self.left, 1)
        line.addWidget(self.soon)
        line.addWidget(self.start)
        self.box.addLayout(line)

    def refresh(self) -> None:
        farm, mode, there = self.farm, self.farm.mode, self.farm.there
        turn(self, self.rows, there)
        self.set_accent(farm.light())
        self.light.show_state(farm.light())
        self.title.setText(farm.name.upper())
        self.status.setText(" \u00b7 ".join(part for part in (farm.level.capitalize(), farm.says()) if part))
        now = farm.results()
        for name, value in self.stats.items():
            value.setText(short(now[name]))
        if there:
            made = farm.forge()
            write(self.nights, made)
        self.walls.setText(" and ".join(f"{kind} {part:.0%} full" for kind, part in zip(("Gold", "elixir"), made["filled"]) if part)
                           if there else farm.walls() or "New here. Settings: take those of another account, or your own" * bool(farm.models()))
        # an empty line stays there: all cards are of the same height
        ends = farm.ends()
        self.meter.show_done(ends[0] if ends else 0)
        self.left.setText(f"{clock(ends[1])} left" if ends else "No time limit" if farm.farming else farm.period())
        self.start.setText({"starting": "Stop", "running": "Stop", "stopping": "Stopping"}.get(mode, "Start"))
        self.start.setAccessibleName(f"{self.start.text()} {farm.title}")
        self.start.setEnabled(mode not in ("checking", "stopping"))
        self.start.set_kind("stop" if farm.farming else "main")
        self.soon.setVisible(farm.farming)
        self.soon.setEnabled(mode == "running")
        self.soon.setAccessibleName(f"Stop {farm.title} after this battle")
        with QSignalBlocker(self.soon):
            self.soon.setChecked(farm.farming and farm.session.last_one)


    def resizeEvent(self, event) -> None:
        """No higher than its picture needs."""
        super().resizeEvent(event)
        sides = self.box.contentsMargins()
        picture = round((self.width() - sides.left() - sides.right()) * 9 / 16)
        self.setMaximumHeight(self.box.minimumSize().height() + max(0, picture - self.view.minimumHeight()))


class Control(QWidget):
    """`opened` is emitted with an account and the name of the page that the player wants to see."""
    opened = Signal(object, str)

    def __init__(self, farms: list[Farm]):
        super().__init__()
        self.farms, self.cards = farms, {}
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(12)

        top, words = QHBoxLayout(), QVBoxLayout()
        top.setSpacing(9)
        words.setSpacing(0)
        self.status = Line("", "muted")
        words.addWidget(label("CONTROL", "title"))
        words.addWidget(self.status)
        top.addLayout(words, 1)
        self.soon, self.stop = Button("Stop all after battle"), Button("Stop all", "stop", large=True)
        self.start = Button("Start all", "main", large=True)
        self.soon.setToolTip("Each account stops when the battle is over that is on there")
        self.soon.clicked.connect(self._after_battle)
        self.stop.clicked.connect(lambda: [farm.stop() for farm in self.farms if farm.session.busy])
        self.start.clicked.connect(lambda: [farm.start() for farm in self.farms])
        for button in (self.soon, self.stop, self.start):
            top.addWidget(button)
        outer.addLayout(top)
        self.waiting = label("", "", True)          # accounts that are to start, but are not open
        self.waiting.setStyleSheet(f"color: {AMBER};")
        self.waiting.hide()
        outer.addWidget(self.waiting)

        frame = Panel(margins=(16, 11, 16, 11), accent=MAGENTA)
        row, self.sums = figures((("gold", "GOLD", GOLD), ("elixir", "ELIXIR", ELIXIR), ("dark", "DARK ELIXIR", DARK),
                                  ("an_hour", "AN HOUR", CYAN), ("attacks", "ATTACKS", INK), ("walls_built", "WALLS", INK),
                                  ("since", "SINCE", INK)))
        there, self.nights = figures((("gold", "BUILDER GOLD", GOLD), ("elixir", "BUILDER ELIXIR", ELIXIR), ("percent", "DESTROYED", CYAN),
                                      ("attacks", "ATTACKS", INK), ("perfect", "BOTH BASES", INK), ("an_hour", "GOLD AN HOUR", GOLD)))
        self.top, self.rows = frame, both(frame, row, there)
        outer.addWidget(frame)
        self.above = top, frame                     # what is always there

        self.grid = QGridLayout()
        self.grid.setSpacing(12)
        outer.addLayout(self.grid, 1000)
        self.chart = Panel(4, margins=(14, 11, 12, 8), accent=CYAN)
        self.chart.setFixedHeight(PULSE)
        line, self.names, self.pulse = QHBoxLayout(), label("", "caption"), Pulse()
        line.addWidget(label("LOOT OF EACH BATTLE IN THE LAST HOUR", "tag"), 1)
        line.addWidget(self.names)
        self.chart.box.addLayout(line)
        self.pulse.setAccessibleName("Loot of each battle in the last hour, in millions")
        self.chart.box.addWidget(self.pulse, 1)
        outer.addWidget(self.chart)
        self.frame = Panel(4, margins=(14, 11, 8, 11))
        self.frame.setMinimumHeight(1)              # it goes away when there is little room, see resizeEvent()
        self.frame.box.addWidget(label("WHAT HAPPENS", "tag"))
        self.feed = Feed(500)
        self.feed.setAccessibleName("What happens in all accounts")
        self.feed.setPlaceholderText("Attacks, loot and upgrades of all accounts are listed here.")
        self.frame.box.addWidget(self.feed)
        outer.addWidget(self.frame, 1)
        self.gap = QWidget()                        # keeps the cards together when the list is away
        outer.addWidget(self.gap, 1)

    def _after_battle(self) -> None:
        for farm in self.farms:
            if farm.mode == "running":
                farm.session.stop_after_battle(True)

    def arrange(self) -> None:
        """One card for each account: side by side, and in two rows from the third one on."""
        for farm in [farm for farm in self.cards if farm not in self.farms]:
            card = self.cards.pop(farm)
            self.grid.removeWidget(card)
            card.hide()
            card.deleteLater()
        for n, farm in enumerate(self.farms):
            if farm not in self.cards:
                self.cards[farm] = Card(farm)
                self.cards[farm].opened.connect(lambda page, farm=farm: self.opened.emit(farm, page))
            self.grid.addWidget(self.cards[farm], n // 2, n % 2)
        self.grid.setColumnStretch(0, 1)
        self.grid.setColumnStretch(1, 1 if len(self.farms) > 1 else 0)
        self._fit()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._fit()

    def _fit(self) -> None:
        """The list of what happens needs some room. With many accounts, their pictures come first."""
        rows, card = (len(self.farms) + 1) // 2, next(iter(self.cards.values()), None)
        if card:
            wide = (self.width() - self.grid.spacing() * (len(self.farms) > 1)) / min(2, len(self.farms))
            sides = card.box.contentsMargins()
            high = card.box.minimumSize().height() - card.view.minimumHeight() + (wide - sides.left() - sides.right()) * 9 / 16
            above = sum(one.sizeHint().height() for one in self.above) + (
                self.waiting.heightForWidth(self.width()) + self.grid.spacing() if self.waiting.text() else 0)
            room = self.height() - above - rows * high - (rows + 2) * self.grid.spacing()
            self.chart.setVisible(room >= LIST + PULSE + self.grid.spacing())
            self.frame.setVisible(room >= LIST or rows == 1)
            self.gap.setVisible(not self.frame.isVisibleTo(self))

    def refresh(self) -> None:
        for farm in self.farms:
            self.cards[farm].refresh()
        busy = [farm for farm in self.farms if farm.farming]
        for name, value in together(self.farms).items():
            self.sums[name].setText(value or "\u2013" if name == "since" else short(value))
        there = all(farm.there for farm in self.farms)
        turn(self.top, self.rows, there)
        if there:
            write(self.nights, in_all(self.farms))
        waits = sum(bool(farm.session.bot and farm.session.bot.resting) for farm in busy)
        self.status.setText(f"{count(len(self.farms), 'account is', 'accounts are')} open"
                            + (f", {len(busy) - waits} farming" if busy else ", none is farming") + f", {waits} waiting" * bool(waits))
        self.start.setVisible(len(busy) < len(self.farms))
        self.start.setText("Start the others" if busy else "Start all" if len(self.farms) > 1 else "Start farming")
        self.start.setEnabled(any(farm.mode == "idle" for farm in self.farms))
        self.stop.setVisible(bool(busy))
        self.soon.setVisible(bool(busy))
        self.soon.setEnabled(any(farm.mode == "running" and not farm.session.last_one for farm in busy))

    def show_waiting(self, text: str) -> None:
        if text != self.waiting.text():
            self.waiting.setText(text)
            self.waiting.setVisible(bool(text))
            self._fit()

    def show_pictures(self) -> None:
        for farm, card in self.cards.items():
            card.view.show_frame(*farm.picture(), keep=farm.session.busy)

    def show_battles(self, runs) -> None:
        self.pulse.show_battles(*last_hour(self.farms, runs))
        self.names.setText("&nbsp;&nbsp;&nbsp;".join(f'<span style="color:{colour_of(farm)}">\u25ae {plain(farm.name)}</span>'
                                                     for farm in self.farms))

    def add_news(self, farm: Farm, news) -> None:
        """What has happened there. Bases that were skipped are only on the page of the account."""
        shown = colour_of(farm)
        for at, message in news:
            if not message.startswith("Skipping: "):
                self.feed.appendHtml(f'<span style="color:{DIM}">{at}</span>&nbsp;&nbsp;<span style="color:{shown}"><b>{plain(farm.name)}'
                                     f'</b></span>&nbsp;&nbsp;{plain(message)}')


def together(farms: list[Farm]) -> dict:
    """What these accounts have brought, added up, and since when."""
    now, began = [farm.results() for farm in farms], min((farm.times[0] for farm in farms if farm.times[0]), default=0)
    return {name: sum(one[name] for one in now) for name in ("gold", "elixir", "dark", "attacks", "walls_built")} | {
        "an_hour": sum(one["an_hour"] for one, farm in zip(now, farms) if farm.farming), "since": lately(began) if began else ""}


def last_hour(farms: list[Farm], runs) -> tuple[list[tuple], float]:
    """The battles of these accounts in the last hour, as a Pulse shows them, and the time."""
    now, made = time.time(), []
    for farm in farms:
        for run in runs if farm.account else ():
            if run.end > now - HOUR:
                made += [(at, farm.name, colour_of(farm), gold, elixir) for number, start, end in run.parts()
                         if number == farm.account.number for at, gold, elixir in run.battles
                         if start <= at < end and at > now - HOUR]
    return made, now


def colour_of(farm: Farm) -> str:
    return COLOURS[(farm.number - 1) % len(COLOURS)]


class Table(QWidget):
    """Every setting of every account. The first column changes it for all accounts, the others only for theirs. `changed` is
    emitted after the player has changed something here, `opened` as on the control page."""
    changed, opened = Signal(), Signal(object, str)

    def __init__(self, farms: list[Farm]):
        super().__init__()
        self.farms, self.cells, self.all, self.seen = farms, {}, {}, None
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(12)
        words = QVBoxLayout()
        words.setSpacing(0)
        words.addWidget(label("ALL SETTINGS", "title"))
        words.addWidget(label("Each account has its own. Only what you change in the first column changes for all of them. It counts "
                              "at once, also while the bot is farming.", "muted", True))
        outer.addLayout(words)
        self.frame = Panel(6, margins=(14, 12, 6, 12), accent=CYAN)
        self.scroll = QScrollArea(widgetResizable=True)
        self.scroll.viewport().setObjectName("clear")
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)     # the names stay over their columns
        self.head = QWidget()
        self.frame.box.addWidget(self.head)
        self.frame.box.addWidget(rule())
        self.frame.box.addWidget(self.scroll, 1)
        outer.addWidget(self.frame, 1)

    def arrange(self) -> None:
        """Build it again: other accounts are open than before."""
        self.cells, self.all, self.seen, several = {}, {}, None, len(self.farms) > 1
        head, body = QWidget(), QWidget(objectName="clear")
        self.frame.box.replaceWidget(self.head, head)
        self.head.hide()
        self.head.deleteLater()
        self.head = head
        top, grid = QGridLayout(head), QGridLayout(body)
        for one, right in (top, 10 + SCROLL), (grid, 10):
            one.setContentsMargins(0, 0, right, 0)
            one.setHorizontalSpacing(8)
            one.setVerticalSpacing(5)
            one.setColumnMinimumWidth(0, NAMES)
            one.setColumnStretch(0, 1)
            for n in range(0 if several else 1, len(self.farms) + 1):
                one.setColumnMinimumWidth(n + 1, CELL)
                one.setColumnStretch(n + 1, 2)
        top.addWidget(label("SETTING", "tag"), 0, 0)
        if several:
            everyone = label("ALL", "heading")
            everyone.setAlignment(Qt.AlignmentFlag.AlignCenter)
            everyone.setStyleSheet(f"color: {CYAN};")
            top.addWidget(everyone, 0, 1)
            band = QFrame(objectName="band")
            grid.addWidget(band, 0, 1, sum(map(len, GROUPS.values())) + 2 * len(GROUPS), 1)
        for n, farm in enumerate(self.farms):
            top.addWidget(self._copies(farm), 0, n + 2)
        row = 0
        for group, settings in GROUPS.items():
            grid.addWidget(label(group.upper(), "tag"), row, 0)
            row += 1
            for setting in settings:
                name = label(setting.short or setting.title, "", True)
                free = QSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
                free.setHeightForWidth(True)
                name.setSizePolicy(free)
                grid.addWidget(name, row, 0)
                if setting.kind == "order":
                    self._orders(grid, row)
                else:
                    if several:
                        self.all[setting.name] = self._cell(setting.name)
                        self._put(grid, self.all[setting.name], row, 1)
                    for n, farm in enumerate(self.farms):
                        self.cells[farm, setting.name] = self._cell(setting.name, farm)
                        self._put(grid, self.cells[farm, setting.name], row, n + 2)
                row += 1
            grid.setRowMinimumHeight(row, 10)
            row += 1
        grid.setRowStretch(row, 1)
        self.scroll.setWidget(body)
        self.load()

    def _cell(self, name: str, farm: Farm | None = None):
        """The field for one account, or for all of them."""
        made = field(name, small=True)
        made.setAccessibleName(f"{made.accessibleName()}, {farm.title if farm else 'all accounts'}")
        made.edited.connect(lambda: self._changed(name, made.get(), [farm] if farm else self.farms))
        return made

    def _put(self, grid, cell, row: int, column: int) -> None:
        """A switch stands in the middle of its column, a field fills it."""
        middle = Qt.AlignmentFlag.AlignCenter if isinstance(cell, Switch) else Qt.AlignmentFlag.AlignVCenter
        around = QHBoxLayout()
        around.setContentsMargins(4, 0, 4, 0)
        around.addWidget(cell, 1 if not isinstance(cell, Switch) else 0, middle)
        grid.addLayout(around, row, column)

    def _orders(self, grid, row: int) -> None:
        """What comes first is changed on the page of each account."""
        for n, farm in enumerate(self.farms):
            button = Button("")
            button.clicked.connect(lambda _, farm=farm: self.opened.emit(farm, "Upgrades"))
            button.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
            self.cells[farm, "order"] = button
            self._put(grid, button, row, n + 2)

    def _copies(self, farm: Farm) -> Button:
        """The name of an account, with the way to give its settings to another one."""
        button = Button(farm.name)
        button.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        button.setToolTip(f"{farm.title}: copy its settings to another account")
        menu = QMenu(button)
        others = [other for other in self.farms if other is not farm]
        for other in others:
            menu.addAction(f"Copy these settings to {other.title}", lambda other=other: self._copy(farm, [other]))
        if len(others) > 1:
            menu.addAction("Copy these settings to all other accounts", lambda: self._copy(farm, others))
        menu.addAction("Set all of these to the standard", lambda: self._copy(None, [farm]))
        button.clicked.connect(lambda: menu.popup(button.mapToGlobal(button.rect().bottomLeft())))
        button.menu_of = menu
        return button

    def _copy(self, source: Farm | None, farms) -> None:
        for farm in farms:
            farm.copy_from(source.cfg if source else Config())
        self.changed.emit()

    def _changed(self, name: str, value, farms) -> None:
        for farm in list(farms):
            farm.use(**{name: value})
        self.load()
        self.changed.emit()

    def load(self) -> None:
        """Write the settings into the fields, if any has changed."""
        now = [(farm, farm.edition) for farm in self.farms]
        if now == self.seen:
            return
        self.seen = now
        for (farm, name), cell in self.cells.items():
            value = getattr(farm.cfg, name)
            if name == "order":
                names = [UPGRADES[kind][0] for kind in value.split()]
                cell.setText(names[0])
                cell.setToolTip(f"First {', then '.join(names).lower()}. Click to change it.")
            elif cell.get() != value:
                cell.put(value)
        for name, cell in self.all.items():
            values = {getattr(farm.cfg, name) for farm in self.farms}
            if len(values) > 1:
                cell.put_mixed()
            elif cell.get() != (value := values.pop()) or getattr(cell, "mixed", False):
                cell.put(value)
