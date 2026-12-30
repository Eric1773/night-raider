"""Every setting of an account: what it is called, and the field in which the player changes it. The pages of an account and
the table with all accounts are made of the same ones."""
import re
from dataclasses import dataclass

from PySide6.QtCore import QSignalBlocker, Qt, QTime, Signal
from PySide6.QtWidgets import (QButtonGroup, QComboBox, QFrame, QHBoxLayout, QLineEdit, QPushButton, QSizePolicy, QTimeEdit,
                               QVBoxLayout, QWidget)

from .config import ASK, BACK
from .look import AMBER, INK, Switch, label

MIXED = "mixed"             # what stands in a field for several accounts that have different settings
MINUTES = " min"


@dataclass(frozen=True)
class Setting:
    name: str               # as in config.py
    title: str
    kind: str = "number"    # or "switch", "choice"
    step: int = 1
    high: int = 0
    low: int = 0
    zero: str = ""          # what 0 means
    suffix: str = ""
    options: tuple = ()     # of a choice: (value, text)
    short: str = ""         # the title in the table with all accounts, where it differs
    also: tuple = ()        # other names in config.py that always get the same value
    on: float = 0           # a switch for a number: that it is when it is on

    def of(self, cfg):
        """What stands in its field."""
        value = getattr(cfg, self.name)
        return bool(value) if self.kind == "switch" else value

    def sets(self, value) -> dict:
        """What the player has set, with the names of config.py."""
        return dict.fromkeys((self.name, *self.also), self.on * value if self.on else value)


# There are only a few, on purpose: whatever the bot can decide by itself is no setting. See config.simple().
GROUPS = {
    "Home village": (
        Setting("min_gold", "Attack a base with this much gold or elixir", step=50_000, high=20_000_000, also=("min_elixir",),
                short="Loot in a base, at least"),
        Setting("deploy", "Drop troops", "choice", options=(("all_sides", "All around"), ("loot_side", "Near the loot"))),
        Setting("request_minutes", "Ask the clan for troops", "switch", on=ASK),
        Setting("heroes", "Heroes", "switch", short="Upgrade heroes"),
        Setting("lab", "Laboratory", "switch", short="Use the laboratory"),
        Setting("buildings", "Buildings", "switch", short="Upgrade buildings"),
        Setting("walls", "Walls", "switch", short="Upgrade walls"),
        Setting("pets", "Pets", "switch", short="Upgrade pets"),
        Setting("equipment", "Hero equipment", "switch", short="Upgrade equipment"),
        Setting("walls_keep", "Walls leave this much gold and elixir", step=500_000, high=100_000_000, short="Walls leave gold and elixir"),
        Setting("stop_at_gold", "Or when storages have", step=500_000, high=100_000_000, zero="Off", also=("stop_at_elixir",), short="Stop when both storages have")),
    "Builder Base": (
        Setting("builder_lab", "Star Laboratory", "switch", short="Use the Star Laboratory"),
        Setting("builder_buildings", "Buildings", "switch", short="Upgrade buildings"),
        Setting("builder_walls", "Walls", "switch", short="Upgrade walls"),
        Setting("builder_walls_keep", "Walls leave this much gold and elixir", step=100_000, high=100_000_000, zero="Nothing",
                short="Walls leave gold and elixir"),
        Setting("builder_stop_gold", "Or when storages have", step=100_000, high=100_000_000, zero="Off",
                also=("builder_stop_elixir",), short="Stop when both storages have")),
    "Time": (
        Setting("auto", "Play by itself: come back for every upgrade", "switch", short="Play by itself"),
        Setting("max_minutes", "Stop after", step=15, high=10_000, zero="No limit", suffix=MINUTES, also=("builder_minutes",)),
        Setting("stop_walls", "Stop when no wall is left to upgrade", "switch", also=("builder_stop_walls",), short="Stop when no wall is left"),
        Setting("resume_minutes", "Take the game back a minute after another device", "switch", on=BACK, short="Take the game back")),
}
REPORTS = Setting("reports", "Report this account in Discord", "switch")        # on the page with the reports
SETTINGS = {setting.name: setting for group in GROUPS.values() for setting in group}
UPGRADES = "heroes", "lab", "buildings", "walls", "pets", "equipment"           # in the order of their switches
NIGHT_UPGRADES = "builder_lab", "builder_buildings", "builder_walls"
SHORT = *UPGRADES, *NIGHT_UPGRADES, "stop_at_gold", "builder_stop_gold"      # their titles need what stands beside them in the app, so elsewhere `short` is shown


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


def field(name: str, small: bool = False):
    """The field for this setting. `small`: for the table with all accounts."""
    setting = SETTINGS[name]
    if setting.kind == "switch":
        return OnOff(setting, words=not small)
    if setting.kind == "choice" and not small:
        return Segments(setting.options, setting.title)
    made = {"number": Number, "choice": Pick}[setting.kind](setting)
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
