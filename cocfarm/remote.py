"""The page Phone: the switch for it, the address that the phone needs, and what can be written there."""
from PySide6.QtCore import QSignalBlocker, Qt, Signal
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import QApplication, QFrame, QGridLayout, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from . import NAME, phone
from .config import App
from .look import CYAN, Button, Panel, Switch, label, rule
from .past import head

SQUARE = 5                              # pixels for each square of the code
OFF = "Off: nobody can reach the app. Turn it on to get an address for your phone."
STEPS = ("Open the address on your phone: scan the code with its camera, or send yourself the link.",
         "Press \u201cSubscribe\u201d there. With the free app ntfy, your phone also announces what the bots tell you.",
         "Write \u201cstatus\u201d. Below the answer are buttons to start and to stop.")
WORDS = (("status", "How all accounts are doing."), ("start", "Farm in all of them."), ("stop", "Stop after the battle that is on."),
         ("stop now", "Stop at once."), ("stop 2", "Only the second account. Its name works, too."),
         ("report", "What each account did in the last 24 hours."), ("update", "Install the newest version between two battles."))
SAMPLE = ("1. Raven, level 142\nFarming, 40 attacks, 88.7 million loot, 44.4 million an hour.\n140 walls left at 4 million, about 13 h.\n"
          "5 h 54 min left.")


class Remote(QWidget):
    """`app` keeps whether the app listens to the phone, and in which channel. `changed` is emitted when the player has changed
    one of both."""
    changed = Signal()

    def __init__(self, app: App):
        super().__init__()
        self.app = app
        outer, row = QVBoxLayout(self), QHBoxLayout()
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(12)
        row.setSpacing(12)
        outer.addLayout(head("PHONE", "Start and stop your accounts from anywhere.")[0])
        row.addWidget(self._setup(), 1)
        row.addWidget(self._words(), 1)
        outer.addLayout(row, 1)
        self.show_state(None)

    def _setup(self) -> Panel:
        made = Panel(11, accent=CYAN)
        made.box.addWidget(label("CONTROL FROM YOUR PHONE", "heading"))
        self.on = Switch("Listen to my phone")
        self.on.setAccessibleName("Listen to my phone")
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
        self.code.setAccessibleName("The address as a QR code")
        steps.addWidget(self.code, 4, 0, 1, 2)
        self.show_code, copy, new = Button("Show the code"), Button("Copy the link"), Button("New link")
        self.show_code.setCheckable(True)
        self.show_code.clicked.connect(self._show_code)
        copy.clicked.connect(lambda: QApplication.clipboard().setText(phone.address(self.app.channel)))
        new.clicked.connect(self._renew)
        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        for button in (self.show_code, copy, new):
            buttons.addWidget(button)
        buttons.addStretch()
        steps.addLayout(buttons, 5, 0, 1, 2)
        made.box.addWidget(self.steps)
        made.box.addStretch()
        return made

    def _words(self) -> Panel:
        made, words = Panel(11), QGridLayout()
        made.box.addWidget(label("WHAT YOU CAN WRITE", "heading"))
        words.setHorizontalSpacing(14)
        words.setVerticalSpacing(8)
        words.setColumnStretch(1, 1)
        for n, (word, meaning) in enumerate(WORDS):
            words.addWidget(label(word, "number"), n, 0, Qt.AlignmentFlag.AlignTop)
            words.addWidget(label(meaning, "", True), n, 1)
        made.box.addLayout(words)
        made.box.addWidget(label("The answer to \u201cstatus\u201d, with made-up numbers:", "muted", True))
        made.box.addWidget(self._sample())
        made.box.addWidget(label("The app also writes by itself when a bot has stopped or needs you.", "muted", True))
        made.box.addWidget(rule())
        made.box.addWidget(label("WHO ELSE CAN SEE IT", "heading"))
        made.box.addWidget(label("The messages go through ntfy.sh, a free service. Whoever has your link can read them and write all "
                                 "of the above, but nothing else: no settings and no upgrades. After \u201cNew link\u201d, the old one "
                                 "does nothing any more.", "muted", True))
        made.box.addStretch()
        return made

    def _sample(self) -> QFrame:
        frame = QFrame(objectName="card")
        box = QVBoxLayout(frame)
        box.setContentsMargins(14, 12, 14, 12)
        box.setSpacing(8)
        box.addWidget(label(NAME, "heading"))
        box.addWidget(label(SAMPLE, "", True))
        box.addWidget(label("  \u00b7  ".join(text for text, _ in phone.BUTTONS), "caption"))
        return frame

    # --- what the player does ----------------------------------------------------------------------------------
    def _turn(self) -> None:
        self.app.phone_on = self.on.isChecked()
        if not self.app.channel:
            self.app.channel = phone.new_channel()
        self.show_code.setChecked(False)
        self._show_code()
        self.changed.emit()

    def _renew(self) -> None:
        self.app.channel = phone.new_channel()
        self._show_code()
        self.changed.emit()

    def _show_code(self) -> None:
        """Only when they ask for it: somebody may see their screen."""
        shown = self.show_code.isChecked()
        self.show_code.setText("Hide the code" if shown else "Show the code")
        self.code.setVisible(shown)
        if shown:
            squares = phone.code(phone.address(self.app.channel))
            high, wide = squares.shape
            image = QImage(squares.tobytes(), wide, high, wide, QImage.Format.Format_Grayscale8)
            self.code.setPixmap(QPixmap.fromImage(image.scaled(wide * SQUARE, high * SQUARE)))
        else:
            self.code.clear()

    # --- what it shows -----------------------------------------------------------------------------------------
    def show_state(self, listener: phone.Phone | None) -> None:
        with QSignalBlocker(self.on):
            self.on.setChecked(self.app.phone_on)
        self.steps.setVisible(self.app.phone_on)
        self.state.setText(OFF if not listener else "Listening." if listener.connected else
                           f"No connection: {listener.problem}. I try again." if listener.problem else "Connecting...")
