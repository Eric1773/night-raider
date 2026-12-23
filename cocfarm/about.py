"""The page App: what is good to know, the version, and the accounts that the app knows."""
from PySide6.QtCore import QSignalBlocker, Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from . import NAME, VERSION
from .config import App
from .look import CYAN, Button, Panel, Switch, clear, label, rule
from .past import head
from .update import Updater

GOOD = ("Supercell can permanently ban accounts that use bots, and this one does not hide. Use an account you can afford to lose.",
        "The game must be in English. Its windows can have any shape and be behind others. While one is minimized, the bot in it "
        "waits.",
        "It farms in up to four windows at once, one for each account. While you play in one of them, the bots in the others wait.",
        "The log folder has a table of all your attacks (attacks.csv), and a picture of the screen if the bot stops where it should "
        "not.")
FIRST = "This is version {}. A new one comes straight from the public source code of the app."
LATER = "It is installed between two battles. Then all accounts go on farming for the rest of their time."


class About(QWidget):
    """`changed` is emitted when the player has changed whether new versions are installed by themselves, `forget` with the
    account that they want to forget."""
    changed, folder, forget = Signal(), Signal(), Signal(object)

    def __init__(self, app: App, updater: Updater):
        super().__init__()
        self.app, self.updater, self.known = app, updater, None
        outer, row, right = QVBoxLayout(self), QHBoxLayout(), QVBoxLayout()
        outer.setContentsMargins(0, 0, 0, 0)
        for box in (outer, row, right):
            box.setSpacing(12)
        outer.addLayout(head("APP", f"{NAME} {VERSION}, free and open source.")[0])
        row.addWidget(self._good(), 1)
        right.addWidget(self._versions())
        right.addWidget(self._accounts(), 1)
        row.addLayout(right, 1)
        outer.addLayout(row, 1)

    def _good(self) -> Panel:
        made, folder, line = Panel(), Button("Open log folder"), QHBoxLayout()
        made.box.addWidget(label("GOOD TO KNOW", "heading"))
        for text in GOOD:
            made.box.addWidget(label(text, "muted", True))
        folder.clicked.connect(self.folder)
        line.addWidget(folder)
        line.addStretch()
        made.box.addStretch()
        made.box.addLayout(line)
        return made

    def _versions(self) -> Panel:
        made, line = Panel(accent=CYAN), QHBoxLayout()
        made.box.addWidget(label("NEW VERSIONS", "heading"))
        self.says = label("", "", True)
        self.says.setTextFormat(Qt.TextFormat.PlainText)
        self.button = Button()
        self.button.clicked.connect(self._pressed)
        self.by_itself = Switch("Install new versions by itself")
        self.by_itself.clicked.connect(self._turn)
        line.addWidget(self.button)
        line.addStretch()
        for one in (self.says, label(LATER, "caption", True)):
            made.box.addWidget(one)
        made.box.addLayout(line)
        made.box.addWidget(self.by_itself)
        return made

    def _accounts(self) -> Panel:
        made, self.box = Panel(), QVBoxLayout()
        made.box.addWidget(label("ACCOUNTS THAT THE APP KNOWS", "heading"))
        made.box.addWidget(label("Each one keeps its settings, also while it is not open. Forget those that you do not need.",
                                 "muted", True))
        self.box.setSpacing(6)
        made.box.addLayout(self.box)
        made.box.addStretch()
        return made

    def _pressed(self) -> None:
        self.updater.install() if self.updater.newer else self.updater.look()
        self.show_versions()

    def _turn(self) -> None:
        self.app.updates = self.by_itself.isChecked()
        self.changed.emit()

    def show_versions(self) -> None:
        u = self.updater
        self.says.setText(u.says or FIRST.format(VERSION))
        self.button.setText(f"Install {u.newer}" if u.newer else "Look for a new version")
        self.button.set_kind("main" if u.newer else "quiet")
        self.button.setEnabled(bool(u.program) and not u.busy and not u.new)
        self.by_itself.setEnabled(bool(u.program))
        with QSignalBlocker(self.by_itself):
            self.by_itself.setChecked(self.app.updates)

    def show_accounts(self, accounts: list, is_open) -> None:
        """Each with a button to forget it, if it is not open now."""
        now = [(one.number, one.name, one.level, is_open(one)) for one in accounts]
        if now == self.known:
            return
        self.known = now
        clear(self.box)
        for one, (*_, there) in zip(accounts, now):
            line, title = QHBoxLayout(), f"{one.name}, level {one.level}".lstrip(", ")
            line.addWidget(label(title), 1)
            if there:
                line.addWidget(label("open now", "caption"))
            else:
                button = Button("Forget")
                button.setAccessibleName(f"Forget {title}")
                button.clicked.connect(lambda _, one=one: self.forget.emit(one))
                line.addWidget(button)
            self.box.addLayout(line)
