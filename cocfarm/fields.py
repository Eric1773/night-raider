"""Every setting of an account: what it is called, and the field in which the player changes it. The pages of an account and
the table with all accounts are made of the same ones."""
import re
from dataclasses import dataclass

from PySide6.QtCore import QSignalBlocker, Qt, QTime, Signal
from PySide6.QtWidgets import (QButtonGroup, QComboBox, QFrame, QHBoxLayout, QLineEdit, QPushButton, QSizePolicy, QTimeEdit,
                               QVBoxLayout, QWidget)

from .look import AMBER, INK, Line, Switch, label

MIXED = "mixed"             # what stands in a field for several accounts that have different settings
MINUTES = " min"


@dataclass(frozen=True)
class Setting:
    name: str               # as in config.py
    title: str
    kind: str = "number"    # or "switch", "choice", "time", "order", "names"
    step: int = 1
    high: int = 0
    low: int = 0
    zero: str = ""          # what 0 means
    suffix: str = ""
    options: tuple = ()     # of a choice: (value, text)
    short: str = ""         # the title in the table with all accounts, where it differs


GROUPS = {
    "Attack": (
        Setting("min_gold", "Gold, at least", step=50_000, high=20_000_000, short="Gold in a base, at least"),
        Setting("min_elixir", "Elixir, at least", step=50_000, high=20_000_000, short="Elixir in a base, at least"),
        Setting("loot_rule", "Enough when it has", "choice", options=(("either", "Either one"), ("both", "Both"))),
        Setting("max_skips", "Stop after skipping this many bases in a row", step=10, high=1000, low=1,
                short="Stop after so many skipped in a row"),
        Setting("deploy", "Drop troops on", "choice", options=(("loot_side", "Loot side"), ("one_side", "Any side"),
                                                               ("all_sides", "All around"))),
        Setting("spells", "Cast spells where the troops fight", "switch", short="Cast spells"),
        Setting("hero_ability_seconds", "Use hero abilities after", high=120, zero="Never", suffix=" s",
                short="Hero abilities after"),
        Setting("end_early", "End a battle when a new one brings more loot", "switch", short="End when a new one brings more"),
        Setting("end_when_idle_seconds", "End when nothing is destroyed for", step=5, high=180, zero="Never", suffix=" s",
                short="End when nothing falls for"),
        Setting("collect", "Empty the mines, collectors and drills", "switch", short="Empty mines and collectors"),
        Setting("request_minutes", "Ask the clan for troops, at most every", step=10, high=600, zero="Never", suffix=MINUTES,
                short="Ask the clan for troops every")),
    "Builder Base": (
        Setting("builder", "Attack in the Builder Base", "choice",
                options=(("never", "Never"), ("between", "Now and then"), ("only", "Only there"))),
        Setting("builder_attacks", "Attacks in one visit, at most", high=1000, zero="No limit", short="Attacks there in one visit"),
        Setting("builder_hours", "Hours from one visit to the next", high=48, zero="Always", short="Hours between two visits"),
        Setting("builder_bonus", "Come back when the star bonus is reached", "switch", short="Back when the star bonus is reached"),
        Setting("builder_pekka", "Only with an army of Super P.E.K.K.As", "switch", short="Only with Super P.E.K.K.As"),
        Setting("builder_deploy", "Drop troops on", "choice", options=(("circle", "All around"), ("one_side", "One side"))),
        Setting("builder_ability", "Use the hero's ability each time it is ready", "switch", short="Use the hero's ability"),
        Setting("builder_fast", "Play on at 4x speed as soon as the game offers it", "switch", short="Play on at 4x speed"),
        Setting("builder_idle", "End when nothing is destroyed for", step=5, high=180, zero="Never", suffix=" s",
                short="End when nothing falls for"),
        Setting("builder_collect", "Empty the mines and collectors", "switch"),
        Setting("builder_cart", "Empty the elixir cart beside the ship", "switch", short="Empty the elixir cart"),
        Setting("builder_walls", "Upgrade walls, the cheapest ones first", "switch", short="Walls"),
        Setting("builder_walls_with", "Pay for walls with", "choice",
                options=(("gold", "Gold"), ("elixir", "Elixir"), ("either", "Either one"))),
        Setting("builder_walls_keep", "Walls leave at least this much gold and elixir", step=100_000, high=100_000_000, zero="Nothing",
                short="Walls leave gold and elixir"),
        Setting("builder_minutes", "Stop after", step=15, high=10_000, zero="No limit", suffix=MINUTES, short="Longest visit"),
        Setting("builder_full", "Stop when both storages are full", "switch"),
        Setting("builder_stop_gold", "Gold", step=100_000, high=100_000_000, zero="Off", short="Stop when storages have gold"),
        Setting("builder_stop_elixir", "Elixir", step=100_000, high=100_000_000, zero="Off", short="and elixir"),
        Setting("builder_daily", "Only at this time of day", "switch"),
        Setting("builder_from", "From", "time"),
        Setting("builder_until", "Until", "time")),
    "Upgrades": (
        Setting("heroes", "Heroes", "switch"),
        Setting("lab", "Laboratory", "switch"),
        Setting("buildings", "Buildings", "switch", short="Buildings, never the Town Hall"),
        Setting("walls", "Walls", "switch"),
        Setting("pets", "Pets", "switch"),
        Setting("order", "What comes first", "order"),
        Setting("first", "In each of these, start with", "names", zero="archer, army camp, clan castle", short="Upgrades to start with"),
        Setting("equipment", "Hero equipment, with ores", "switch"),
        Setting("builders_free", "Builders always free", high=6, zero="None"),
        Setting("last_builder", "When no wall is left, use all builders", "switch"),
        Setting("heroes_at_once", "Heroes at a time, at most", high=6, zero="No limit"),
        Setting("upgrades_keep", "Gold and elixir", step=500_000, high=100_000_000, short="These leave gold and elixir"),
        Setting("dark_keep", "Dark elixir", step=10_000, high=1_000_000, short="These leave dark elixir"),
        Setting("walls_with", "Pay for walls with", "choice",
                options=(("gold", "Gold"), ("elixir", "Elixir"), ("either", "Either one"))),
        Setting("walls_keep", "Walls leave at least this much gold and elixir", step=500_000, high=100_000_000,
                short="Walls leave gold and elixir")),
    "Time": (
        Setting("max_minutes", "Stop after", step=15, high=10_000, zero="No limit", suffix=MINUTES),
        Setting("max_attacks", "Or after so many attacks", step=5, high=10_000, zero="No limit",
                short="Stop after so many attacks"),
        Setting("stop_walls", "Or when no wall is left to upgrade", "switch", short="Stop when no wall is left"),
        Setting("daily", "Start every day", "switch"),
        Setting("daily_at", "Start at", "time"),
        Setting("daily_stop", "Stop every day", "switch"),
        Setting("daily_until", "Stop at", "time"),
        Setting("stop_at_gold", "Gold", step=500_000, high=100_000_000, zero="Off", short="Stop when storages have gold"),
        Setting("stop_at_elixir", "Elixir", step=500_000, high=100_000_000, zero="Off", short="and elixir"),
        Setting("rest_full", "Take a break until something can be bought", "switch", short="Break while storages are full"),
        Setting("resume_minutes", "Take the game back after", step=1, high=1440, zero="Never", suffix=MINUTES,
                short="Back from another device after"),
        Setting("keep_trying", "After a problem, wait a little and try again", "switch", short="Try again after a problem"),
        Setting("reports", "Report this account in Discord", "switch", short="Reports in Discord")),
}
SETTINGS = {setting.name: setting for group in GROUPS.values() for setting in group}
UPGRADES = {"heroes": ("Heroes", "Can't fight meanwhile"),
            "lab": ("Laboratory", "Troops, spells and sieges"),
            "buildings": ("Buildings", "Never the Town Hall"),
            "walls": ("Walls", "The cheapest ones first"),
            "pets": ("Pets", "They need dark elixir")}


def number_of(text: str, suffix: str = "") -> float | None:
    """What the player means: "1,250,000", "1 250 000", "1.25m" or "800k", and "90", "6h" or "6 h 30 min" for minutes."""
    text = re.sub(r"[\s,']", "", text.lower())
    if suffix == MINUTES:
        found = re.fullmatch(r"(?:(\d+(?:\.\d+)?)h)?(?:(\d+)(?:m|min)?)?", text)
        return round(float(found[1] or 0) * 60 + float(found[2] or 0)) if found and text else None
    found = re.fullmatch(r"(\d+(?:\.\d+)?)(k|m)?", text.removesuffix(suffix.strip() or "?"))
    return round(float(found[1]) * {"k": 1e3, "m": 1e6}.get(found[2], 1)) if found else None


def shown(value: float, suffix: str = "") -> str:
    """The number as it stands in its field."""
    if suffix != MINUTES or value < 60:
        return f"{value:,.0f}{suffix}"
    hours, minutes = divmod(round(value), 60)
    return f"{hours:,} h" + f" {minutes} min" * bool(minutes)


class Number(QLineEdit):
    """A number that can be typed in several ways. The arrow keys, and the wheel while it is chosen, change it by a step."""
    edited = Signal()

    def __init__(self, setting: Setting):
        super().__init__()
        self.setting, self.number = setting, 0
        self.setAccessibleName(setting.short or setting.title)
        self.setPlaceholderText(MIXED)
        self.editingFinished.connect(self._done)
        self._show()

    def put(self, value: float) -> None:
        self.number = value
        self._show()

    def put_mixed(self) -> None:
        self.number = None
        self._show()

    def get(self):
        return self.number

    def _show(self) -> None:
        zero = self.setting.zero
        self.setText("" if self.number is None else zero if zero and not self.number else
                     shown(self.number, self.setting.suffix))

    def setValue(self, value: float) -> None:
        """As if the player had typed it."""
        self.setText(f"{value:.0f}")

    def value(self) -> float:
        return self.number or 0

    def _done(self) -> None:
        typed, before = self.text(), self.number
        value = 0 if self.setting.zero and typed.strip().lower() in (self.setting.zero.lower(), "0", "-", "no", "none") else \
            number_of(typed, self.setting.suffix)
        if value is not None:
            self.number = min(max(value, self.setting.low), self.setting.high)
        self._show()                                        # what it does not understand goes away
        if self.number != before:
            self.edited.emit()

    def _step(self, by: int) -> None:
        step = self.setting.step
        self.number = min(max(((self.number or 0) // step + by) * step, self.setting.low), self.setting.high)
        self._show()
        self.edited.emit()

    def keyPressEvent(self, event) -> None:
        if event.key() in (Qt.Key.Key_Up, Qt.Key.Key_Down):
            self._step(1 if event.key() == Qt.Key.Key_Up else -1)
        else:
            super().keyPressEvent(event)

    def wheelEvent(self, event) -> None:
        if self.hasFocus() and event.angleDelta().y():
            self._step(1 if event.angleDelta().y() > 0 else -1)
        else:
            event.ignore()                                  # it scrolls the page

    def focusInEvent(self, event) -> None:
        super().focusInEvent(event)
        if event.reason() in (Qt.FocusReason.TabFocusReason, Qt.FocusReason.BacktabFocusReason):
            self.selectAll()


class Names(QLineEdit):
    """Names with commas between them, as the player has typed them."""
    edited = Signal()

    def __init__(self, setting: Setting):
        super().__init__(maxLength=300)
        self.setting, self.before = setting, ""
        self.setAccessibleName(setting.short or setting.title)
        self.editingFinished.connect(self._done)
        self.put("")

    def put(self, value: str) -> None:
        self.before = value
        self.setText(value)
        self.setPlaceholderText(f"For example: {self.setting.zero}")

    def put_mixed(self) -> None:
        self.before = None
        self.clear()
        self.setPlaceholderText(MIXED)

    def get(self) -> str:
        return ", ".join(name for name in map(str.strip, self.text().split(",")) if name)

    def _done(self) -> None:
        if self.get() != (self.before or ""):
            self.put(self.get())
            self.edited.emit()


class OnOff(Switch):
    """A setting that is on or off. In the table it stands without its words."""
    edited = Signal()

    def __init__(self, setting: Setting, words: bool = True):
        super().__init__(setting.title if words else "")
        self.setAccessibleName(setting.title)
        self.clicked.connect(self._done)

    def put(self, value: bool) -> None:
        with QSignalBlocker(self):
            self.setChecked(value)
        self.show_mixed(False)

    def put_mixed(self) -> None:
        self.put(False)                                     # a click turns it on for all
        self.show_mixed(True)

    def get(self) -> bool:
        return self.isChecked()

    def _done(self) -> None:
        self.show_mixed(False)
        self.edited.emit()


class Segments(QFrame):
    """Buttons in a row, one of which is chosen."""
    edited = Signal()

    def __init__(self, options, name: str = ""):
        super().__init__(objectName="segments")
        self.setAccessibleName(name)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        row = QHBoxLayout(self)
        row.setContentsMargins(3, 3, 3, 3)
        row.setSpacing(3)
        self.group = QButtonGroup(self)
        for value, text in options:
            button = QPushButton(text, objectName="segment", checkable=True)
            button.setProperty("value", value)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            self.group.addButton(button)
            row.addWidget(button, 1)
        self.group.idToggled.connect(lambda _, on: on and self.edited.emit())      # by a click or by a screen reader

    def buttons(self) -> list[QPushButton]:
        return self.group.buttons()

    def put(self, value) -> None:
        with QSignalBlocker(self.group):
            for button in self.buttons():
                if button.property("value") == value:
                    button.setChecked(True)

    def get(self):
        button = self.group.checkedButton()
        return button and button.property("value")


class Pick(QComboBox):
    """The same as a list that opens, for the table."""
    edited = Signal()

    def __init__(self, setting: Setting):
        super().__init__()
        self.setAccessibleName(setting.title)
        self.setPlaceholderText(MIXED)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.setMinimumContentsLength(4)
        for value, text in setting.options:
            self.addItem(text, value)
        self.activated.connect(lambda _: self.edited.emit())

    def put(self, value) -> None:
        self.setCurrentIndex(self.findData(value))

    def put_mixed(self) -> None:
        self.setCurrentIndex(-1)

    def get(self):
        return self.currentData()

    def wheelEvent(self, event) -> None:
        event.ignore()


class Clock(QTimeEdit):
    """A time of day, in minutes since midnight."""
    edited = Signal()

    def __init__(self, setting: Setting):
        super().__init__(displayFormat="h:mm AP")
        self.setAccessibleName(setting.title)
        self.setButtonSymbols(self.ButtonSymbols.NoButtons)
        self.before = None
        self.editingFinished.connect(self._done)

    def put(self, value: int) -> None:
        self.before = value
        with QSignalBlocker(self):
            self.setTime(QTime(value // 60, value % 60))
        self._dim(False)

    def put_mixed(self) -> None:
        self.before = None
        self._dim(True)

    def _dim(self, yes: bool) -> None:
        self.setStyleSheet(f"color: {AMBER if yes else INK};")
        self.setToolTip("Not the same for all accounts" if yes else "")

    def get(self) -> int:
        return self.time().hour() * 60 + self.time().minute()

    def _done(self) -> None:
        if self.get() != self.before and (self.before is not None or self.hasFocus()):
            self.put(self.get())
            self.edited.emit()

    def wheelEvent(self, event) -> None:
        super().wheelEvent(event) if self.hasFocus() else event.ignore()


class Order(QWidget):
    """What the loot goes into, one below the other, each with its switch. The first one comes first. Two arrows move it."""
    edited = Signal()

    def __init__(self, switches: dict[str, OnOff]):
        super().__init__()
        self.names, self.rows = list(switches), {}
        self.column = QVBoxLayout(self)
        self.column.setContentsMargins(0, 0, 0, 0)
        self.column.setSpacing(6)
        for name, switch in switches.items():
            frame = QFrame(objectName="place")
            frame.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
            line, words = QHBoxLayout(frame), QVBoxLayout()
            line.setContentsMargins(12, 6, 9, 6)
            line.setSpacing(10)
            number = label("", "number")
            number.setFixedWidth(13)
            words.setSpacing(0)
            words.addWidget(switch)
            says = Line(UPGRADES[name][1], "caption")
            says.setContentsMargins(46, 0, 0, 0)
            words.addWidget(says)
            line.addWidget(number)
            line.addLayout(words, 1)
            arrows = []
            for text, by, where in (("\u2191", -1, "up"), ("\u2193", 1, "down")):
                arrow = QPushButton(text, objectName="move")
                arrow.setAccessibleName(f"Move {UPGRADES[name][0]} {where}")
                arrow.clicked.connect(lambda _, name=name, by=by: self._move(name, by))
                line.addWidget(arrow)
                arrows.append(arrow)
            self.rows[name] = frame, number, arrows
            self.column.addWidget(frame)
        self._show()

    def get(self) -> str:
        return " ".join(self.names)

    def put(self, order: str) -> None:
        self.names = order.split()
        self._show()

    def _move(self, name: str, by: int) -> None:
        at = self.names.index(name)
        self.names.insert(at + by, self.names.pop(at))
        self._show()
        self.edited.emit()

    def _show(self) -> None:
        for place, name in enumerate(self.names):
            frame, number, (up, down) = self.rows[name]
            if self.column.indexOf(frame) != place:
                self.column.insertWidget(place, frame)
            number.setText(str(place + 1))
            up.setEnabled(place > 0)
            down.setEnabled(place < len(self.names) - 1)


def field(name: str, small: bool = False):
    """The field for this setting. `small`: for the table with all accounts."""
    setting = SETTINGS[name]
    if setting.kind == "switch":
        return OnOff(setting, words=not small)
    if setting.kind == "choice" and not small:
        return Segments(setting.options, setting.title)
    made = {"number": Number, "time": Clock, "choice": Pick, "names": Names}[setting.kind](setting)
    if small:
        made.setProperty("small", True)
        made.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
    return made


def named(made: QWidget, title: str) -> QVBoxLayout:
    """A field with its name above it."""
    box = QVBoxLayout()
    box.setSpacing(4)
    box.addWidget(label(title, "caption", True))
    box.addWidget(made)
    return box


def beside(*those) -> QHBoxLayout:
    """Fields side by side."""
    row = QHBoxLayout()
    row.setSpacing(12)
    for one in those:
        (row.addLayout if hasattr(one, "addWidget") else row.addWidget)(one, 1)
    return row
