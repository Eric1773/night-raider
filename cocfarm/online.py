"""The page Web: the switch for it, and the link that opens the accounts in the browser of another device."""
from PySide6.QtCore import QSignalBlocker, Qt, Signal
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import QApplication, QGridLayout, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from . import anywhere, phone
from .config import App
from .look import AMBER, CYAN, MAGENTA, Button, Panel, Switch, label, rule
from .past import head

SQUARE = 5                              # pixels for each square of the code
OFF = "Off: nobody can reach the app from another device."
STEPS = ("Open the link on your other device: scan the code with its camera, or send yourself the link.",
         "That browser remembers it. Close the page and come back whenever you like.",
         "The link changes when this PC starts again. Then take the new one from here.")
CAN = (("See", "The game as it looks now, the numbers, the storages and the log of each account."),
       ("Start", "Farm in the home village or in the Builder Base."), ("Stop", "At once, or after the battle that is on."),
       ("Set", "Every setting of each account."), ("Update", "Install the newest version between two battles."))


class Online(QWidget):
    """`app` keeps whether the page is open to other devices, and its key. `changed` is emitted when the player has changed one
    of both."""
    changed = Signal()

    def __init__(self, app: App):
        super().__init__()
        self.app, self.link, self.coded = app, "", ""
        outer, row = QVBoxLayout(self), QHBoxLayout()
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(12)
        row.setSpacing(12)
        outer.addLayout(head("WEB", "Your accounts in the browser of any other device.")[0])
        row.addWidget(self._setup(), 1)
        row.addWidget(self._words(), 1)
        outer.addLayout(row, 1)
        self.show_state("", "")

    def _setup(self) -> Panel:
        made = Panel(11, accent=CYAN)
        made.box.addWidget(label("NIGHT RAIDER IN THE BROWSER", "heading"))
        self.on = Switch("Open it to my other devices")
        self.on.setAccessibleName("Open it to my other devices")
        self.on.clicked.connect(self._turn)
        made.box.addWidget(self.on)
        self.state = label("", "caption", True)
        made.box.addWidget(self.state)
        self.steps = QWidget()
        steps = QGridLayout(self.steps)
        steps.setContentsMargins(0, 0, 0, 0)
        steps.setHorizontalSpacing(12)
        steps.setVerticalSpacing(9)
        steps.setColumnStretch(1, 1)
        for number, text in enumerate(STEPS, 1):
            steps.addWidget(label(f"{number}", "number"), number, 0, Qt.AlignmentFlag.AlignTop)
            steps.addWidget(label(text, "", True), number, 1)
        self.code = QLabel(alignment=Qt.AlignmentFlag.AlignCenter)
        self.code.setAccessibleName("The link as a QR code")
        steps.addWidget(self.code, 4, 0, 1, 2)
        self.show_code, self.copy, new = Button("Show the code"), Button("Copy the link"), Button("New key")
        self.show_code.setCheckable(True)
        self.show_code.clicked.connect(self._show_code)
        self.copy.clicked.connect(lambda: QApplication.clipboard().setText(self.link))
        new.setToolTip("Locks out every device that has the link. They need the new one.")
        new.clicked.connect(self._renew)
        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        for button in (self.show_code, self.copy, new):
            buttons.addWidget(button)
        buttons.addStretch()
        steps.addLayout(buttons, 5, 0, 1, 2)
        made.box.addWidget(self.steps)
        made.box.addStretch()
        return made

    def _words(self) -> Panel:
        made, words = Panel(11, accent=MAGENTA), QGridLayout()
        made.box.addWidget(label("WHAT YOU CAN DO THERE", "heading"))
        words.setHorizontalSpacing(14)
        words.setVerticalSpacing(8)
        words.setColumnStretch(1, 1)
        for n, (word, meaning) in enumerate(CAN):
            words.addWidget(label(word, "number"), n, 0, Qt.AlignmentFlag.AlignTop)
            words.addWidget(label(meaning, "", True), n, 1)
        made.box.addLayout(words)
        made.box.addWidget(label("The bot and the game stay on this PC. Leave it on, with both open.", "muted", True))
        made.box.addWidget(rule())
        made.box.addWidget(label("WHO ELSE CAN SEE IT", "heading"))
        warns = label("Whoever has the link can do all of the above. Do not post it anywhere.", "", True)
        warns.setStyleSheet(f"color: {AMBER};")
        made.box.addWidget(warns)
        made.box.addWidget(label("The way goes through Cloudflare, with a program that the app fetches once. Without the key in the "
                                 "link, the page shows nothing. After \u201cNew key\u201d, the old link does nothing any more.", "muted", True))
        made.box.addStretch()
        return made

    # --- what the player does ----------------------------------------------------------------------------------
    def _turn(self) -> None:
        self.app.web_on = self.on.isChecked()
        if not self.app.web_key:
            self.app.web_key = anywhere.new_key()
        self.show_code.setChecked(False)
        self.changed.emit()

    def _renew(self) -> None:
        self.app.web_key = anywhere.new_key()
        self.changed.emit()

    def _show_code(self) -> None:
        """Only when they ask for it: somebody may see their screen."""
        shown = self.show_code.isChecked() and bool(self.link)
        self.show_code.setText("Hide the code" if shown else "Show the code")
        self.code.setVisible(shown)
        coded = self.link if shown else ""
        if coded == self.coded:
            return
        self.coded = coded
        if shown:
            squares = phone.code(self.link)
            high, wide = squares.shape
            image = QImage(squares.tobytes(), wide, high, wide, QImage.Format.Format_Grayscale8)
            self.code.setPixmap(QPixmap.fromImage(image.scaled(wide * SQUARE, high * SQUARE)))
        else:
            self.code.clear()

    # --- what it shows -----------------------------------------------------------------------------------------
    def show_state(self, address: str, says: str) -> None:
        self.link = anywhere.link(address, self.app.web_key) if address else ""
        with QSignalBlocker(self.on):
            self.on.setChecked(self.app.web_on)
        self.steps.setVisible(self.app.web_on)
        self.state.setText(says if self.app.web_on else OFF)
        for button in (self.show_code, self.copy):
            button.setEnabled(bool(self.link))
        self._show_code()
