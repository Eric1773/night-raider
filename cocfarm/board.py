"""The small window: what the accounts bring, in numbers that can be read from far away, or on a phone that shows a stream of
this screen."""
from PySide6.QtCore import QPointF, QRect, QRectF, Qt, Signal
from PySide6.QtGui import QFont, QFontMetricsF, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import QWidget

from .control import colour_of, last_hour, together
from .look import (CYAN, DARK, DIM, ELIXIR, FORGE, GOLD, HOME, INK, LILAC, LIVE, MUTED, VIOLET, Button, colour, cut, dress, dress_in,
                   glow, titles)
from .plots import Pulse, clock, short

WIDE, HIGH = 960, 516           # it is drawn for this size, and as much larger or smaller as the window is
EDGE, GAP, TOP, NEWS = 18, 10, 112, 46          # around everything, between two accounts, all together, what happened last
TALLEST, CHART = 170, 104       # an account gets no more room than this, and the chart comes if so much is left
LEFT, MIDDLE = Qt.AlignmentFlag.AlignLeft, Qt.AlignmentFlag.AlignVCenter


def free_quarter(screens: list[QRect], games: list[QRect]) -> QRect | None:
    """The quarter of the screen with the games that none of them is on, if there is one."""
    def covered(area: QRect) -> int:
        return sum(common.width() * common.height() for game in games if not (common := area & game).isEmpty())

    screen = max(screens, key=covered, default=None)
    if screen is None or not covered(screen):
        return None
    w, h = screen.width() // 2, screen.height() // 2
    best = min((QRect(screen.left() + x * w, screen.top() + y * h, w, h) for y in (0, 1) for x in (0, 1)), key=covered)
    return best if covered(best) < 0.1 * w * h else None


class Board(QWidget):
    """`closed` is emitted when the player wants the whole window back."""
    closed = Signal()

    def __init__(self, farms: list):
        super().__init__()
        self.farms, self.news, self.rows, self.sums = farms, ("", "", INK), [], {}
        self.pulse, self.back = Pulse(), Button("Whole window")
        for part in (self.pulse, self.back):
            part.setParent(self)
        self.back.clicked.connect(self.closed)
        self.setMinimumSize(480, 258)

    def add_news(self, farm, news) -> None:
        for _, message in news:
            if not message.startswith("Skipping: "):
                self.news = farm.name, message, colour_of(farm)

    def refresh(self, runs=()) -> None:
        self.sums, self.rows = together(self.farms), []
        for farm in self.farms:
            ends = farm.ends()
            says = " \u00b7 ".join(filter(None, (farm.says(), f"{clock(ends[1])} left" if ends else farm.comes())))
            self.rows.append((farm, farm.results(), says, farm.walls(), ends[0] if ends else 0))
        self.setAccessibleName("Small window. " + " ".join(
            f"{farm.name}: {says}, {short(made["gold"] + made["elixir"])} loot." for farm, made, says, *_ in self.rows))
        self._arrange()
        if not self.pulse.isHidden():
            self.pulse.show_battles(*last_hour(self.farms, runs))
        self.update()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._arrange()

    def mouseDoubleClickEvent(self, _) -> None:
        self.closed.emit()

    def keyPressEvent(self, event) -> None:
        self.closed.emit() if event.key() == Qt.Key.Key_Escape else super().keyPressEvent(event)

    def _arrange(self) -> None:
        """How much larger or smaller than planned everything is, how tall an account can be, and what else there is room for."""
        scale = self.scale = min(self.width() / WIDE, self.height() / HIGH)
        self.wide, self.high, many = self.width() / scale, self.height() / scale, max(1, len(self.farms))
        room = self.high - TOP - NEWS
        self.each = min(TALLEST, (room - GAP * (many - 1)) / many)
        used = many * (self.each + GAP)
        self.pulse.setVisible(room - used >= CHART)
        self.pulse.setGeometry(*(round(v * scale) for v in (EDGE, TOP + used, self.wide - 2 * EDGE, room - used)))
        self.back.adjustSize()
        self.back.move(self.width() - self.back.width() - 12, 10)

    # --- painting -----------------------------------------------------------------------------------------------
    def paintEvent(self, _) -> None:
        dress(self)
        if not self.sums:
            return
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
        p.scale(self.scale, self.scale)
        self._sums(p, QRectF(EDGE, 12, self.back.x() / self.scale - EDGE - 6, TOP - 18))
        for n, row in enumerate(self.rows):
            self._account(p, QRectF(EDGE, TOP + n * (self.each + GAP), self.wide - 2 * EDGE, self.each), *row)
        dress(self)
        self._news(p, QRectF(EDGE + 4, self.high - NEWS + 2, self.wide - 2 * EDGE - 8, NEWS - 6))

    def _text(self, p, area: QRectF, text: str, size: float, ink: str, bold: bool = True) -> float:
        """One line. A text that is too long gets smaller letters, and dots when that is not enough. Returns its width."""
        size = round(size)
        font = titles(size, QFont.Weight.DemiBold if bold else QFont.Weight.Medium)
        while size > 12 and QFontMetricsF(font).horizontalAdvance(text) > area.width():
            size -= 1
            font.setPixelSize(size)
        seen = QFontMetricsF(font)
        text = seen.elidedText(text, Qt.TextElideMode.ElideRight, area.width())
        p.setFont(font)
        p.setPen(colour(ink))
        p.drawText(area, LEFT | MIDDLE, text)
        return seen.horizontalAdvance(text)

    def _figures(self, p, area: QRectF, *figures) -> None:
        """Numbers with their names above: (name, number, size, colour, where it begins, how wide it is)."""
        tall = min(20, area.height() * 0.28)
        for name, number, size, ink, left, part in figures:
            at, wide = area.left() + left * area.width(), part * area.width()
            self._text(p, QRectF(at, area.top(), wide, tall), name, tall * 0.85, DIM)
            self._text(p, QRectF(at, area.top() + tall, wide, area.height() - tall), number, size, ink)

    def _sums(self, p, area: QRectF) -> None:
        s = self.sums
        glow(p, QPointF(area.left() + 90, area.center().y()), 190, VIOLET, 0.4)
        since = f"LOOT SINCE {s["since"].upper()}" if s["since"] else "LOOT"
        self._figures(p, area, (since, short(s["gold"] + s["elixir"]), 62, INK, 0.0, 0.4),
                      ("AN HOUR", short(s["an_hour"]), 42, CYAN, 0.43, 0.22),
                      ("ATTACKS", f"{s["attacks"]:,}", 42, INK, 0.68, 0.14),
                      ("WALLS", f"{s["walls_built"]:,}", 42, INK, 0.85, 0.15))

    def _account(self, p, area: QRectF, farm, made, says, walls, done) -> None:
        there = farm.there
        dress_in(FORGE if there else HOME)
        on, own, light = farm.farming, colour_of(farm), farm.light()
        glass = QLinearGradient(area.topLeft(), area.bottomRight())
        glass.setColorAt(0, colour("#1B1038", 0.95))
        glass.setColorAt(1, colour("#0C0719", 0.95))
        p.setPen(QPen(colour(own, 0.55 if on else 0.25), 1.2))
        p.setBrush(glass)
        p.drawPath(cut(area, 14))
        p.fillRect(QRectF(area.left(), area.top() + 14, 5, area.height() - 28), colour(own, 1 if on else 0.45))
        if done:
            line = QRectF(area.left() + 5, area.bottom() - 4, area.width() - 6, 3)
            p.fillRect(line, colour(VIOLET, 0.25))
            p.fillRect(QRectF(line.left(), line.top(), line.width() * done, 3), colour(own, 0.9))

        inside, tall = area.adjusted(24, 6, -16, -8), area.height()
        lines = [(farm.name, min(32, tall * 0.3), INK, True), (says, min(21, tall * 0.21), MUTED if on else DIM, False)]
        if walls and tall > 125:
            lines.append((walls, 19, LILAC, False))
        high = inside.height() / len(lines)
        for n, line in enumerate(lines):
            self._text(p, QRectF(inside.left() + 24, inside.top() + n * high, 0.36 * inside.width() - 24, high), *line)
        lamp = QPointF(inside.left() + 6, inside.top() + high / 2)
        if light == LIVE:
            glow(p, lamp, 20, light, 0.8)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(colour(light))
        p.drawEllipse(lamp, 6, 6)

        big, ink, hour = min(46, tall * 0.42), INK if on else MUTED, CYAN if on else LILAC
        if there:
            made = farm.forge()
            self._figures(p, inside, ("BUILDER GOLD", short(made["gold"]), big * 0.8, GOLD, 0.38, 0.19),
                          ("ELIXIR", short(made["elixir"]), big * 0.8, ELIXIR, 0.585, 0.16),
                          ("DESTROYED", f"{made["percent"]:.0f}%", big * 0.8, hour, 0.76, 0.13),
                          ("ATTACKS", f"{made["attacks"]:,}", big * 0.8, ink, 0.9, 0.1))
            return
        if len(self.farms) == 1:                                # its loot and its walls stand above already
            self._figures(p, inside, ("GOLD", short(made["gold"]), big * 0.8, GOLD, 0.38, 0.17),
                          ("ELIXIR", short(made["elixir"]), big * 0.8, ELIXIR, 0.565, 0.17),
                          ("DARK ELIXIR", short(made["dark"]), big * 0.8, DARK, 0.75, 0.14),
                          ("UPGRADES", f"{made["upgrades_started"]:,}", big * 0.8, ink, 0.9, 0.1))
            return
        self._figures(p, inside, ("LOOT", short(made["gold"] + made["elixir"]), big, ink, 0.38, 0.2),
                      ("AN HOUR", short(made["an_hour"]), big * 0.8, hour, 0.6, 0.16),
                      ("ATTACKS", f"{made["attacks"]:,}", big * 0.8, ink, 0.775, 0.11),
                      ("WALLS", f"{made["walls_built"]:,}", big * 0.8, ink, 0.9, 0.1))

    def _news(self, p, area: QRectF) -> None:
        name, message, ink = self.news
        if message:
            wide = self._text(p, QRectF(area.left(), area.top(), area.width() * 0.3, area.height()), name, 20, ink)
            self._text(p, area.adjusted(wide + 12, 0, 0, 0), message, 20, MUTED, bold=False)
