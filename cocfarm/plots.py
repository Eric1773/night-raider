"""The pictures of the loot, and the tables."""
import time
from bisect import bisect_right

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QAbstractItemView, QHBoxLayout, QHeaderView, QTableWidget, QTableWidgetItem, QToolTip, QWidget

from . import history, reports
from .farm import DAY, HOUR
from .history import amount
from .look import CYAN, DIM, INK, MUTED, VIOLET, Panel, colour, cut, label, titles

GOLD_BAR, ELIXIR_BAR = "#E0A21F", "#D44FD0"
QUARTER = HOUR // 4


def plain(text: str) -> str:
    """For places that take HTML."""
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def clock(seconds: float) -> str:
    return f"{int(seconds) // 3600}:{int(seconds) // 60 % 60:02}:{int(seconds) % 60:02}"


def short(loot: float) -> str:
    """1.25 M"""
    return amount(loot).replace(" million", " M").replace(" billion", " B")


def hour_of(moment: float) -> str:
    """5 PM"""
    hour = time.localtime(moment).tm_hour
    return f"{hour % 12 or 12} {'AM' if hour < 12 else 'PM'}"


def day_of(moment: float) -> str:
    """Dec 22"""
    return f"{time.strftime('%b', time.localtime(moment))} {time.localtime(moment).tm_mday}"


def minute_of(moment: float) -> str:
    """Dec 22, 1:45 PM"""
    return f"{day_of(moment)}, {time.strftime('%I:%M %p', time.localtime(moment)).lstrip('0')}"


def lately(moment: float) -> str:
    """The time if it was today, the day if not."""
    return minute_of(moment).partition(", ")[2] if day_of(moment) == day_of(time.time()) else day_of(moment)


class Plot(QWidget):
    """Loot in millions over a grid. The mouse shows the numbers."""
    LEFT, BOTTOM, TOP = 40, 22, 10

    def __init__(self):
        super().__init__()
        self.over = None                            # what is under the mouse
        self.setMinimumHeight(130)
        self.setMouseTracking(True)

    def scale(self) -> tuple[float, float]:
        """The highest line of the grid and how far they are apart."""
        most = self.most() or 1e6
        step = 10 ** (len(str(int(most))) - 1)
        step = next(part * step for part in (0.2, 0.5, 1, 2, 5) if most <= 5 * part * step or part == 5)
        return step * -(-most // step), step

    def _grid(self, p: QPainter) -> tuple[float, float, float]:
        """Draws it. Returns its width and height, and the loot at its top."""
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setFont(titles(12, 500))
        width, height = self.width() - self.LEFT - 4, self.height() - self.BOTTOM - self.TOP
        most, step = self.scale()
        for n in range(round(most / step) + 1):
            y = self.TOP + height - height * n * step / most
            p.fillRect(QRectF(self.LEFT, round(y), width, 1), colour(VIOLET, 0.55 if n == 0 else 0.16))
            p.setPen(QColor(DIM))
            p.drawText(QRectF(0, y - 10, self.LEFT - 8, 20), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                       f"{n * step / 1e6:g}")
        return width, height, most

    def _name(self, p: QPainter, x: float, text: str) -> None:
        """Below the grid."""
        p.setPen(QColor(MUTED))
        p.drawText(QRectF(x - 40, self.height() - self.BOTTOM + 4, 80, 18), Qt.AlignmentFlag.AlignCenter, text)

    def mouseMoveEvent(self, event) -> None:
        part = (event.position().x() - self.LEFT) / (self.width() - self.LEFT - 4)
        over = self.at(part) if 0 <= part < 1 else None
        if over != self.over:
            self.over = over
            self.update()
        if over is None:
            QToolTip.hideText()
        else:
            QToolTip.showText(event.globalPosition().toPoint(), self.says(over), self)

    def leaveEvent(self, _) -> None:
        self.over = None
        self.update()


def shine(name: str, top: float, floor: float) -> QLinearGradient:
    """A colour that is bright at the top and fades towards the floor."""
    made = QLinearGradient(0, top, 0, max(floor, top + 1))
    made.setColorAt(0, QColor(name).lighter(118))
    made.setColorAt(1, colour(name, 0.62))
    return made


class Chart(Plot):
    """The loot of each hour or day: a bar of gold with the elixir on top of it."""

    def __init__(self):
        super().__init__()
        self.bars = []                              # (name below it or "", its full name, its Sum)

    def show_bars(self, bars) -> None:
        self.bars, self.over = bars, None
        self.update()

    def most(self) -> int:
        return max((s.loot for *_, s in self.bars), default=0)

    def at(self, part: float) -> int | None:
        return int(part * len(self.bars)) if self.bars else None

    def paintEvent(self, _) -> None:
        p = QPainter(self)
        width, height, most = self._grid(p)
        if not self.bars:
            return
        room = width / len(self.bars)
        bar = min(22, room * 0.6)
        for n, (name, _, loot) in enumerate(self.bars):
            x, floor = self.LEFT + room * (n + 0.5) - bar / 2, self.TOP + height
            if n == self.over:
                p.fillRect(QRectF(self.LEFT + room * n, self.TOP, room, height), colour(CYAN, 0.08))
            parts = [(part * height / most, name) for part, name in ((loot.gold, GOLD_BAR), (loot.elixir, ELIXIR_BAR)) if part]
            for k, (tall, name_of) in enumerate(parts):
                last = k == len(parts) - 1
                area = QRectF(x, floor - tall, bar, tall).adjusted(0, 0 if last else min(2, tall / 2), 0, 0)
                shape = QPainterPath()
                if last and tall > 5:                               # only the end of a bar has cut corners
                    shape.moveTo(area.bottomLeft())
                    for px, py in ((x, area.top() + 4), (x + 4, area.top()), (x + bar - 4, area.top()), (x + bar, area.top() + 4),
                                   (x + bar, area.bottom())):
                        shape.lineTo(px, py)
                    shape.closeSubpath()
                else:
                    shape.addRect(area)
                p.fillPath(shape, shine(name_of, area.top(), area.bottom()))
                floor -= tall
            if name:
                self._name(p, self.LEFT + room * (n + 0.5), name)

    def says(self, number: int) -> str:
        _, name, loot = self.bars[number]
        parts = [f"{loot.gold:,} gold", f"{loot.elixir:,} elixir", *[f"{loot.dark:,} dark elixir"] * bool(loot.dark),
                 reports.count(loot.attacks, "attack", "attacks")] if loot.attacks else ["No attack"]
        return "<br>".join((f"<b>{name}</b>", *parts))


class Curve(Plot):
    """All loot so far, as it grew: an area of gold with the elixir on top of it."""

    def __init__(self):
        super().__init__()
        self.points, self.times = [], []            # (time, gold, elixir so far), and only the times

    def show_growth(self, start: float, end: float, points) -> None:
        self.points = [(start, 0, 0), *points, (end, *(points[-1][1:] if points else (0, 0)))]
        self.times, self.over = [at for at, *_ in self.points], None
        self.update()

    def most(self) -> int:
        return sum(self.points[-1][1:]) if self.points else 0

    def at(self, part: float) -> float | None:
        return self.times[0] + part * (self.times[-1] - self.times[0]) if self.points else None

    def until(self, moment: float) -> tuple[int, int]:
        """Gold and elixir up to then."""
        return self.points[max(0, bisect_right(self.times, moment) - 1)][1:]

    def names(self) -> list[tuple[float, str]]:
        """(time, what stands below it): some days, or some hours if it all happened in less than two days."""
        start, end = self.times[0], self.times[-1]
        if end - start < 2 * DAY:
            every = 3 * HOUR if end - start < DAY else 6 * HOUR
            first = history.day_start(start)
            marks = [(first + n * every, hour_of(first + n * every)) for n in range(1, 3 * DAY // every)]
        else:
            every = max(1, -(-int((end - start) // DAY) // 7))
            marks = [(day, day_of(day)) for day in (history.day_start(start + n * every * DAY)
                                                    for n in range(1, int((end - start) // DAY // every) + 2))]
        return [(at, text) for at, text in marks if start <= at <= end]

    def paintEvent(self, _) -> None:
        p = QPainter(self)
        width, height, most = self._grid(p)
        if not self.points or self.times[-1] <= self.times[0]:
            return
        floor, start, whole = self.TOP + height, self.times[0], self.times[-1] - self.times[0]
        across = [self.LEFT + min(width, 2 * n) for n in range(int(width / 2) + 2)]
        sums = [self.until(start + (x - self.LEFT) / width * whole) for x in across]
        below = [QPointF(x, floor) for x in across]
        for name, tops in ((GOLD_BAR, [gold for gold, _ in sums]), (ELIXIR_BAR, [gold + elixir for gold, elixir in sums])):
            edge = [QPointF(x, floor - top * height / most) for x, top in zip(across, tops)]
            line, area = QPainterPath(edge[0]), QPainterPath(edge[0])
            for point in edge[1:]:
                line.lineTo(point)
                area.lineTo(point)
            for point in reversed(below):
                area.lineTo(point)
            shade = QLinearGradient(0, self.TOP, 0, floor)
            shade.setColorAt(0, colour(name, 0.55))
            shade.setColorAt(1, colour(name, 0.12))
            p.fillPath(area, shade)
            p.strokePath(line, QPen(colour(name, 0.3), 5))
            p.strokePath(line, QPen(QColor(name).lighter(115), 1.6))
            below = edge
        for at, text in self.names():
            x = self.LEFT + (at - start) / whole * width
            if 24 < x < self.LEFT + width - 20:
                self._name(p, x, text)
        if self.over is not None:
            p.fillRect(QRectF(self.LEFT + (self.over - start) / whole * width, self.TOP, 1, height), QColor(CYAN))

    def says(self, moment: float) -> str:
        gold, elixir = self.until(moment)
        return f"<b>Up to {minute_of(moment)}</b><br>{gold:,} gold<br>{elixir:,} elixir"


class Pulse(Plot):
    """The loot of each battle of the last hour, in the colour of its account. Where nothing is, nobody attacked."""
    LEFT, BOTTOM, TOP, NEAR = 26, 20, 8, 6          # so close to a battle the mouse has to be, in pixels

    def __init__(self):
        super().__init__()
        self.battles, self.now = [], 0.0            # (time, name of the account, its colour, gold, elixir)
        self.setMinimumHeight(60)

    def show_battles(self, battles, now: float) -> None:
        self.battles, self.now = sorted(battles), now
        self.over = self.over if self.over in self.battles else None
        self.update()

    def most(self) -> int:
        return max((gold + elixir for *_, gold, elixir in self.battles), default=0)

    def _part(self, moment: float) -> float:
        """How far to the right this time is: 0 an hour ago, 1 now."""
        return 1 - (self.now - moment) / HOUR

    def at(self, part: float) -> tuple | None:
        near = min(self.battles, key=lambda one: abs(self._part(one[0]) - part), default=None)
        return near if near and abs(self._part(near[0]) - part) * (self.width() - self.LEFT - 4) < self.NEAR else None

    def paintEvent(self, _) -> None:
        p = QPainter(self)
        width, height, most = self._grid(p)
        for at in range(int((self.now - HOUR) // QUARTER + 1) * QUARTER, int(self.now) + 1, QUARTER):
            x = self.LEFT + self._part(at) * width
            p.fillRect(QRectF(round(x), self.TOP, 1, height), colour(VIOLET, 0.16))
            if 20 < x < self.LEFT + width - 14:
                self._name(p, x, minute_of(at).partition(", ")[2])
        if not self.battles:
            p.setPen(QColor(MUTED))
            p.drawText(QRectF(self.LEFT, self.TOP, width, height), Qt.AlignmentFlag.AlignCenter, "No battle in the last hour")
            return
        floor, newest = self.TOP + height, {name: at for at, name, *_ in self.battles}
        for battle in self.battles:
            at, name, shown, gold, elixir = battle
            x, tall = self.LEFT + 2 + self._part(at) * (width - 4), max(3, (gold + elixir) * height / most)
            strong = 1 if battle == self.over or at == newest[name] else 0.62
            beam = QLinearGradient(0, floor - tall, 0, floor)
            beam.setColorAt(0, colour(shown, strong))
            beam.setColorAt(1, colour(shown, 0.06))
            if strong == 1:                                     # the last one of each account glows
                glow = QLinearGradient(0, floor - tall, 0, floor)
                glow.setColorAt(0, colour(shown, 0.34))
                glow.setColorAt(1, colour(shown, 0))
                p.fillRect(QRectF(x - 4.5, floor - tall - 2, 9, tall + 2), glow)
            p.fillRect(QRectF(x - 1.5, floor - tall, 3, tall), beam)
            p.fillRect(QRectF(x - 1.5, floor - tall, 3, 2), QColor(shown).lighter(135) if strong == 1 else colour(shown, 0.95))

    def says(self, battle: tuple) -> str:
        at, name, _, gold, elixir = battle
        return f"<b>{plain(name)}, {minute_of(at).partition(', ')[2]}</b><br>{gold:,} gold<br>{elixir:,} elixir"


class Shares(QWidget):
    """How much of the loot is gold and how much is elixir."""

    def __init__(self):
        super().__init__()
        self.gold = 0.5
        self.setFixedHeight(8)

    def show_gold(self, share: float) -> None:
        self.gold = share
        self.update()

    def paintEvent(self, _) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setClipPath(cut(QRectF(self.rect()), 4))
        end = self.width() * self.gold
        p.fillRect(QRectF(0, 0, end - 1, self.height()), QColor(GOLD_BAR))
        p.fillRect(QRectF(end + 1, 0, self.width() - end, self.height()), QColor(ELIXIR_BAR))


def table(name: str, titled, numbers) -> QTableWidget:
    """`numbers`: the columns with numbers, which stand below each other on the right."""
    made = QTableWidget(0, len(titled))
    made.setAccessibleName(name)
    made.setProperty("numbers", list(numbers))
    made.setHorizontalHeaderLabels(titled)
    for n in range(len(titled)):
        made.horizontalHeaderItem(n).setTextAlignment(side(made, n))
    made.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    made.horizontalHeader().setSectionsClickable(False)
    made.verticalHeader().hide()
    made.verticalHeader().setDefaultSectionSize(28)
    made.setShowGrid(False)
    made.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    made.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    made.setFocusPolicy(Qt.FocusPolicy.TabFocus)
    return made


def side(made: QTableWidget, column: int) -> Qt.AlignmentFlag:
    right = column in made.property("numbers")
    return (Qt.AlignmentFlag.AlignRight if right else Qt.AlignmentFlag.AlignLeft) | Qt.AlignmentFlag.AlignVCenter


def fill(made: QTableWidget, rows) -> None:
    """The mouse shows what has no room in a cell. That of a number of loot shows the whole number."""
    made.setRowCount(len(rows))
    for row, cells in enumerate(rows):
        for column, one in enumerate(cells):
            item = QTableWidgetItem(one if isinstance(one, str) else short(one))
            item.setToolTip(one if isinstance(one, str) else f"{one:,.0f}")
            item.setTextAlignment(side(made, column))
            made.setItem(row, column, item)


class Key(QWidget):
    """A small square of one colour, for the legend."""

    def __init__(self, name: str):
        super().__init__()
        self.name = name
        self.setFixedSize(11, 11)

    def paintEvent(self, _) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillPath(cut(QRectF(self.rect()), 3.5), QColor(self.name))


def legend() -> QHBoxLayout:
    line = QHBoxLayout()
    line.setSpacing(7)
    for name, shown in (("Gold", GOLD_BAR), ("Elixir", ELIXIR_BAR)):
        line.addWidget(Key(shown))
        line.addWidget(label(name, "caption"))
    return line


def titled(name: str, *right, accent: str = VIOLET, spacing: int = 8) -> tuple[Panel, QHBoxLayout]:
    """A panel with a line at its top: its title, and what stands at the right end of it."""
    made, line = Panel(spacing, accent=accent), QHBoxLayout()
    heading = label(name, "heading")
    line.addWidget(heading)
    line.addStretch()
    for one in right:
        (line.addLayout if isinstance(one, QHBoxLayout) else line.addWidget)(one)
    made.box.addLayout(line)
    made.heading = heading
    return made, line
