"""The Builder Base in the window of the app. It has a dashboard of its own, in charcoal, orange and copper, so that one look is
enough to tell it from the home village."""
from PySide6.QtCore import QPointF, QRectF, QSignalBlocker, QSize, Qt, Signal
from PySide6.QtGui import QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QButtonGroup, QHBoxLayout, QPushButton, QSizePolicy, QToolTip, QVBoxLayout, QWidget

from .dates import time_of
from .look import (CYAN, DIM, ELIXIR, FORGE, GOLD, HOME, INK, MAGENTA, MUTED, VIOLET, ByKey, Panel, colour, cut, dress, figures, glow,
                   label, titles, wear)
from .plots import clock, short
from .reports import count

WHOLE = 200                                     # percent that an attack can destroy: two bases
LAST = 60                                       # attacks in the chart, at most
VILLAGE, BUILDER = "HOME VILLAGE", "BUILDER BASE"
LEFT, RIGHT, MIDDLE = Qt.AlignmentFlag.AlignLeft, Qt.AlignmentFlag.AlignRight, Qt.AlignmentFlag.AlignVCenter


class Way(ByKey, QPushButton):
    """One of the two bases. It always has the colours of that base, whatever is around it."""

    def __init__(self, text: str, look: dict):
        super().__init__(text, checkable=True)
        self.look, self.says = look, ""
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def sizeHint(self) -> QSize:
        return QSize(200, 44)

    def show_words(self, text: str) -> None:
        if text != self.says:
            self.says = text
            self.setAccessibleDescription(text)
            self.update()

    def paintEvent(self, _) -> None:
        dress(self)
        p, on = QPainter(self), self.isChecked()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        area = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        fill = QLinearGradient(area.topLeft(), area.topRight())
        fill.setColorAt(0, colour("#6D35F0", 0.95 if on else 0.16 if self.underMouse() else 0.07))
        fill.setColorAt(1, colour("#C13BE8", 0.95 if on else 0.1 if self.underMouse() else 0.03))
        p.setPen(QPen(colour(CYAN if on else VIOLET, 0.9 if on else 0.55), 1))
        p.setBrush(fill)
        p.drawPath(cut(area, 10))
        if self.ringed():
            p.setPen(QPen(colour(INK, 0.9), 1, Qt.PenStyle.DotLine))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(cut(area.adjusted(3, 3, -3, -3), 8))
        self._sign(p, QPointF(area.left() + 29, area.center().y()), "#FFFFFF" if on else MUTED)
        words = area.adjusted(56, 4, -12, -4)
        p.setFont(titles(15, 700, 1.4))
        p.setPen(colour("#FFFFFF" if on else INK))
        p.drawText(words, LEFT | (Qt.AlignmentFlag.AlignTop if self.says else MIDDLE), self.text())
        p.setFont(titles(12, 500))
        p.setPen(colour("#FFFFFF" if on else MUTED))
        p.drawText(words, LEFT | Qt.AlignmentFlag.AlignBottom,
                   p.fontMetrics().elidedText(self.says, Qt.TextElideMode.ElideRight, int(words.width())))

    def _sign(self, p: QPainter, at: QPointF, ink: str) -> None:
        """A house, or a hammer."""
        p.save()
        p.translate(at)
        p.setPen(QPen(colour(ink), 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        shape = QPainterPath()
        if self.look is HOME:
            for n, (x, y) in enumerate(((-11, 0), (0, -10), (11, 0))):
                shape.lineTo(x, y) if n else shape.moveTo(x, y)
            for n, (x, y) in enumerate(((-7, -2), (-7, 10), (7, 10), (7, -2))):
                shape.lineTo(x, y) if n else shape.moveTo(x, y)
            p.drawPath(shape)
        else:
            p.rotate(45)
            p.drawRoundedRect(QRectF(-9, -12, 18, 8), 2, 2)
            p.drawLine(QPointF(0, -3), QPointF(0, 13))
        p.restore()


class Bases(QWidget):
    """Which of the two bases the page shows. `edited` is emitted when the player has chosen the other one."""
    edited = Signal()

    def __init__(self):
        super().__init__()
        self.setAccessibleName("Which base")
        row, self.group = QHBoxLayout(self), QButtonGroup(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(10)
        self.home, self.forge = Way(VILLAGE, HOME), Way(BUILDER, FORGE)
        for one in (self.home, self.forge):
            self.group.addButton(one)
            row.addWidget(one, 1)
        self.home.setChecked(True)
        self.group.idToggled.connect(lambda _, on: on and self.edited.emit())      # by a click or by a screen reader

    def builder(self) -> bool:
        return self.forge.isChecked()

    def put(self, builder: bool) -> None:
        with QSignalBlocker(self.group):
            (self.forge if builder else self.home).setChecked(True)


class Vault(QWidget):
    """One storage: how much is in it, and how full it is."""

    def __init__(self, name: str, ink: str):
        super().__init__()
        self.name, self.ink, self.state = name, ink, (None, None, "")
        self.setMinimumHeight(108)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def sizeHint(self) -> QSize:
        return QSize(300, 108)

    def show_state(self, stored: int | None, filled: float | None, says: str) -> None:
        """`filled`: 0 to 1, or None for as long as nobody knows."""
        if (stored, filled, says) != self.state:
            self.state = stored, filled, says
            self.setAccessibleName(f"{self.name.capitalize()}: {self._much()}, {says}")
            self.update()

    def _much(self) -> str:
        return "\u2013" if self.state[0] is None else f"{self.state[0]:,}"

    def paintEvent(self, _) -> None:
        dress(self)
        _, filled, says = self.state
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        area = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        shape = cut(area, 13)
        glass = QLinearGradient(area.topLeft(), area.bottomRight())
        glass.setColorAt(0, colour("#1B1038", 0.95))
        glass.setColorAt(1, colour("#0C0719", 0.95))
        p.setPen(QPen(colour(self.ink, 0.45), 1))
        p.setBrush(glass)
        p.drawPath(shape)
        p.save()
        p.setClipPath(shape)
        glow(p, QPointF(area.right() - 40, area.top()), 170, self.ink, 0.16)
        p.restore()
        inside = area.adjusted(18, 10, -18, -10)
        p.setFont(titles(12, 600, 1.8))
        p.setPen(colour(MUTED))
        p.drawText(inside, LEFT | Qt.AlignmentFlag.AlignTop, self.name)
        p.setFont(titles(30, 700))
        p.setPen(colour(self.ink))
        p.drawText(QRectF(inside.left(), inside.top() + 15, inside.width(), 38), LEFT | MIDDLE, self._much())
        if filled is not None:
            p.setPen(colour(INK))
            p.setFont(titles(24, 700))
            p.drawText(QRectF(inside.left(), inside.top() + 15, inside.width(), 38), RIGHT | MIDDLE, f"{min(1, filled):.0%}")
        many, gap, bar = 20, 3, QRectF(inside.left(), inside.top() + 53, inside.width(), 13)
        wide = (bar.width() - gap * (many - 1)) / many
        for n in range(many):
            one = QRectF(bar.left() + n * (wide + gap), bar.top(), wide, bar.height())
            p.fillRect(one, colour(VIOLET, 0.2))
            lit = max(0.0, min(1.0, (filled or 0) * many - n))
            if lit:
                p.fillRect(QRectF(one.left(), one.top(), wide * lit, one.height()), colour(self.ink, 0.55 + 0.45 * (n + 1) / many))
        p.setFont(titles(12, 500))
        p.setPen(colour(MUTED))
        p.drawText(inside, LEFT | Qt.AlignmentFlag.AlignBottom, p.fontMetrics().elidedText(
            says, Qt.TextElideMode.ElideRight, int(inside.width())))


class Raids(QWidget):
    """What each attack has destroyed, the last one on the right: 100 percent is the first base, 200 are both."""
    LEFT, BOTTOM, TOP = 44, 6, 8

    def __init__(self):
        super().__init__()
        self.raids, self.over = [], None                # (time, percent, stars, gold)
        self.setMinimumHeight(64)
        self.setMouseTracking(True)
        self.setAccessibleName("What each attack has destroyed")

    def show_raids(self, raids) -> None:
        raids = list(raids)[-LAST:]
        if raids != self.raids:
            self.raids, self.over = raids, None
            self.update()

    def _room(self) -> float:
        return (self.width() - self.LEFT - 4) / max(24, len(self.raids))

    def paintEvent(self, _) -> None:
        dress(self)
        p = QPainter(self)
        width, height = self.width() - self.LEFT - 4, self.height() - self.BOTTOM - self.TOP
        p.setFont(titles(12, 500))
        for percent in (0, 100, 200):
            y = self.TOP + height * (1 - percent / WHOLE)
            p.fillRect(QRectF(self.LEFT, round(y), width, 1), colour(VIOLET, 0.6 if percent == 0 else 0.28))
            p.setPen(colour(DIM))
            p.drawText(QRectF(0, y - 10, self.LEFT - 8, 20), RIGHT | MIDDLE, f"{percent}%")
        if not self.raids:
            p.setPen(colour(MUTED))
            p.drawText(QRectF(self.LEFT, self.TOP, width, height), Qt.AlignmentFlag.AlignCenter, "Each attack gets a bar here")
            return
        room, floor = self._room(), self.TOP + height
        bar = min(22, room - 2)
        for n, (_, percent, *_) in enumerate(self.raids):
            x, tall = self.LEFT + room * n + (room - bar) / 2, max(2.0, height * (percent or 0) / WHOLE)
            best = percent == WHOLE
            if n == self.over:
                p.fillRect(QRectF(self.LEFT + room * n, self.TOP, room, height), colour(CYAN, 0.14))
            beam = QLinearGradient(0, floor - tall, 0, floor)
            beam.setColorAt(0, colour(GOLD if best else CYAN, 1))
            beam.setColorAt(1, colour(MAGENTA, 0.55))
            p.fillRect(QRectF(x, floor - tall, bar, tall), beam)

    def mouseMoveEvent(self, event) -> None:
        n = int((event.position().x() - self.LEFT) // self._room())
        over = n if 0 <= n < len(self.raids) else None
        if over != self.over:
            self.over = over
            self.update()
        QToolTip.hideText() if over is None else QToolTip.showText(event.globalPosition().toPoint(), says(self.raids[over]), self)

    def leaveEvent(self, _) -> None:
        self.over = None
        self.update()


def in_all(farms) -> dict:
    """The numbers of these accounts in the Builder Base, added up."""
    made = [farm.forge() for farm in farms]
    many = sum(one["attacks"] for one in made)
    return {name: sum(one[name] for one in made) for name in ("gold", "elixir", "attacks", "perfect", "an_hour")} | {
        "percent": sum(one["percent"] * one["attacks"] for one in made) / max(1, many)}


def says(raid) -> str:
    """An attack in a few words."""
    at, percent, stars, gold = raid
    return "<br>".join((f"<b>{time_of(at)}</b>", "Not read" if percent is None else f"{percent}% destroyed",
                        *[count(stars, "star", "stars")] * bool(stars), *[f"{gold:,} builder gold"] * bool(gold)))


class Dashboard(QWidget):
    """The Builder Base of one account as it is now. `view` and `feed` are the picture of the game and the list of what happens."""

    def __init__(self, view: QWidget, feed: QWidget):
        super().__init__()
        self.view, self.feed = view, feed
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(12)
        row, self.vaults = QHBoxLayout(), (Vault("BUILDER GOLD", GOLD), Vault("BUILDER ELIXIR", ELIXIR))
        row.setSpacing(12)
        for one in self.vaults:
            row.addWidget(one, 1)
        box.addLayout(row)

        numbers = Panel(8, margins=(16, 11, 16, 12), accent=MAGENTA)
        line, self.stats = figures((("attacks", "ATTACKS", INK), ("percent", "DESTROYED", CYAN), ("stars", "STARS", CYAN),
                                    ("perfect", "BOTH BASES", CYAN), ("gold", "GOLD WON", GOLD), ("elixir", "ELIXIR WON", ELIXIR),
                                    ("walls", "WALLS", INK), ("an_hour", "GOLD AN HOUR", GOLD), ("time", "RUNNING", INK)), small=True)
        self.stats["percent"].setToolTip("What an attack destroys on average. 200% are both bases.")
        self.stats["stars"].setToolTip("What an attack brings on average. Six are the most.")
        self.stats["perfect"].setToolTip("Attacks that have destroyed both bases")
        numbers.box.addLayout(line)
        self.held = label("", "", True)
        self.held.hide()
        numbers.box.addWidget(self.held)
        self.upgrades = label("", "caption", True)
        self.upgrades.hide()
        numbers.box.addWidget(self.upgrades)
        numbers.box.addWidget(label("EACH ATTACK", "tag"))
        self.raids = Raids()
        numbers.box.addWidget(self.raids)
        self.raids.setMaximumHeight(110)
        box.addWidget(numbers, 1)

        self.lower = QHBoxLayout()
        self.lower.setSpacing(12)
        self.picture, self.list = QVBoxLayout(), Panel(4, margins=(14, 11, 8, 11), accent=CYAN)
        self.picture.addWidget(view, 1000)
        self.picture.addStretch(1)
        self.list.box.addWidget(label("ACTIVITY", "tag"))
        self.list.box.addWidget(feed)
        self.lower.addLayout(self.picture, 3)
        self.lower.addWidget(self.list, 2)
        box.addLayout(self.lower, 1000)

    def show_held(self, text: str) -> None:
        self.held.setText(text)
        self.held.setVisible(bool(text))

    def refresh(self, now: dict) -> None:
        """`now`: Farm.forge()"""
        for vault, stored, filled, text in zip(self.vaults, now["stored"], now["filled"], now["to_go"]):
            vault.show_state(stored, filled, text)
        many = now["attacks"]
        for name, text in (("attacks", f"{many:,}"), ("percent", f"{now["percent"]:.0f}%" if many else "\u2013"),
                           ("stars", f"{now["stars"]:.1f}" if now["stars"] is not None else "\u2013"), ("perfect", f"{now["perfect"]:,}"),
                           ("gold", short(now["gold"])), ("elixir", short(now["elixir"])), ("walls", f"{now["walls"]:,}"), ("an_hour", short(now["an_hour"])),
                           ("time", clock(now["seconds"]))):
            self.stats[name].setText(text)
        self.raids.show_raids(now["raids"])
        self.upgrades.setText(now["upgrades"])
        self.upgrades.setVisible(bool(now["upgrades"]))


def dye(widget: QWidget, builder: bool, painted: bool = False) -> None:
    """The colours of this base for a widget and all in it."""
    wear(widget, FORGE if builder else HOME, painted)
