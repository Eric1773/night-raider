"""The application window."""
import html
import re
import sys
import time
from bisect import bisect_right
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

from PySide6.QtCore import QEvent, QLocale, QPointF, QRectF, QSignalBlocker, Qt, QTime, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QFont, QIcon, QImage, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QButtonGroup, QCheckBox, QDoubleSpinBox, QFrame,
                               QGridLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMainWindow, QMessageBox,
                               QPlainTextEdit, QPushButton, QSizePolicy, QSpinBox, QStackedWidget, QTableWidget,
                               QTableWidgetItem, QTimeEdit, QToolTip, QVBoxLayout, QWidget)

from . import NAME, VERSION, history, limits, reports, screen
from .accounts import SHARED
from .config import DAILY, DATA, Config, bring_along
from .history import amount
from .session import PICTURES, SENDING, Session, hand_out, open_windows, player_in, stay_awake

ICON = Path(__file__).with_name("icon.ico")
CHECK_MARK = Path(__file__).with_name("check.svg").as_posix()
INK, MUTED, GOLD, ELIXIR = "#F3EDFF", "#A99FC4", "#F2B632", "#E27BE0"
PAGES = "Farm", "Upgrades", "History", "Lifetime", "Settings", "Reports"
CLOSING = 5             # seconds at most until the app is closed: the last report may still be on its way
PURPLE, LILAC = "#7440F0", "#A57BFF"          # what one presses, and what shows where one is
GOLD_BAR, ELIXIR_BAR, GRID = "#C58A1A", "#D964D0", "#2C2446"
HOUR, DAY = 3600, 86400
KEPT = "goal_since",                            # settings that have no field of their own
AT_ONCE = "What you change counts at once, also while the bot is farming."
UPGRADES = {"heroes": ("Heroes", "A hero does not fight while it is being upgraded."),
            "lab": ("Laboratory", "Troops, spells and siege machines."),
            "buildings": ("Buildings", "Traps too, but never the Town Hall."),
            "walls": ("Walls", "The cheapest first, several at once."),
            "pets": ("Pets", "The Pet House needs dark elixir, like most heroes.")}
SHOWN = 100                                     # upgrades on their page, the last ones
WORTH = 1.03                                    # other limits have to bring so much more to be worth a word
SEARCH, LOOK = 2, 10                            # seconds from one search for windows of the game to the next, and from one
                                                # look for the name of the account in them to the next

STYLE = f"""
* {{ color: {INK}; font-size: 14px; }}
QMainWindow, #root {{ background: #0B0911; }}
QLabel {{ background: transparent; }}
#title {{ font-size: 17px; font-weight: 600; }}
#muted, #caption {{ color: {MUTED}; }}
#caption, #statName {{ font-size: 13px; }}
#statName {{ color: {MUTED}; }}
#statValue {{ font-size: 24px; font-weight: 600; }}
#ever {{ font-size: 46px; font-weight: 700; }}
#heading {{ font-size: 15px; font-weight: 600; }}
#panel {{ background: #171226; border-radius: 10px; }}
#rule {{ background: #2C2446; max-height: 1px; min-height: 1px; border: 0; }}
QPushButton {{ background: #251D3D; border: 1px solid #41356A; border-radius: 7px; padding: 8px 16px; }}
QPushButton:hover {{ background: #30264F; }}
QPushButton:focus {{ border-color: {LILAC}; }}
QPushButton:disabled {{ color: #7D7399; background: #1A152A; border-color: #2A2341; }}
#start {{ background: {PURPLE}; border-color: {PURPLE}; color: #FFFFFF; font-size: 16px; font-weight: 700; padding: 11px 0; }}
#start:hover {{ background: #7C4DFF; }}
#start:focus {{ border-color: {INK}; }}
#start[running="true"] {{ background: #B5304A; border-color: #B5304A; color: #FFFFFF; }}
#start[running="true"]:hover {{ background: #C73A56; }}
#start:disabled {{ background: #2F2454; border-color: #2F2454; color: #A99FC4; }}
#nav {{ background: transparent; border: 0; border-radius: 0; border-bottom: 2px solid transparent;
        color: {MUTED}; padding: 8px 4px; }}
#nav:hover {{ color: {INK}; }}
#nav:checked {{ color: {INK}; border-bottom-color: {LILAC}; }}
#nav:focus {{ color: {LILAC}; }}
#segment {{ padding: 7px 0; border-radius: 6px; background: transparent; border: 1px solid transparent; color: {MUTED}; }}
#segment:checked {{ background: #3A2D63; color: {INK}; }}
#segment:focus {{ border-color: {LILAC}; }}
#segments {{ background: #100C1B; border-radius: 8px; }}
QSpinBox, QDoubleSpinBox, QLineEdit, QTimeEdit {{ background: #100C1B; border: 1px solid #41356A; border-radius: 7px;
        padding: 7px 10px; selection-background-color: {PURPLE}; selection-color: #FFFFFF; }}
QSpinBox:focus, QDoubleSpinBox:focus, QLineEdit:focus, QTimeEdit:focus {{ border-color: {LILAC}; }}
QSpinBox:disabled, QDoubleSpinBox:disabled, QLineEdit:disabled, QTimeEdit:disabled {{ color: #857AA3;
        border-color: #2A2341; }}
#link {{ background: transparent; border: 0; border-radius: 4px; color: {LILAC}; font-size: 13px; padding: 2px 0;
        text-align: left; }}
#link:hover {{ color: {INK}; }}
#link:focus {{ color: {INK}; }}
#link:disabled {{ color: #7D7399; }}
#soon:checked {{ background: #3A2D63; border-color: {LILAC}; }}
#farm {{ background: #171226; border-color: transparent; border-radius: 10px; padding: 7px 16px; text-align: left; color: {MUTED};
        font-size: 13px; }}
#farm:hover {{ background: #211A35; }}
#farm:checked {{ background: #2C2150; border-color: {LILAC}; color: {INK}; }}
#farm:focus {{ border-color: {INK}; }}
#place {{ background: #100C1B; border-radius: 8px; }}
#number {{ color: {LILAC}; font-size: 17px; font-weight: 600; }}
#move {{ padding: 0; min-width: 28px; max-width: 28px; min-height: 24px; max-height: 24px; border-radius: 6px; font-size: 13px; }}
#card {{ background: #100C1B; border-left: 4px solid {PURPLE}; border-radius: 4px; }}
QCheckBox {{ spacing: 10px; background: transparent; }}
QCheckBox::indicator {{ width: 18px; height: 18px; border-radius: 5px; border: 1px solid #6B5D96; background: #100C1B; }}
QCheckBox::indicator:checked {{ background: {PURPLE}; border-color: {LILAC}; image: url("{CHECK_MARK}"); }}
QCheckBox::indicator:focus {{ border-color: {INK}; }}
QPlainTextEdit {{ background: transparent; border: 0; color: #DAD2EE; font-size: 13px;
        selection-background-color: {PURPLE}; selection-color: #FFFFFF; }}
QTableWidget {{ background: transparent; border: 0; font-size: 13px; selection-background-color: #2C2150;
        selection-color: {INK}; }}
QTableWidget::item {{ border-bottom: 1px solid #241C3B; padding: 0 8px; }}
QHeaderView, QTableCornerButton::section {{ background: transparent; }}
QHeaderView::section {{ background: transparent; border: 0; color: {MUTED}; font-size: 13px; padding: 4px 11px 6px; }}
QToolTip {{ background: #251D3D; color: {INK}; border: 1px solid #41356A; padding: 5px 7px; }}
QScrollBar:vertical {{ background: transparent; width: 10px; }}
QScrollBar::handle:vertical {{ background: #41356A; border-radius: 5px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
"""


def label(text: str, name: str = "", wrap: bool = False) -> QLabel:
    made = QLabel(text)
    made.setObjectName(name)
    made.setWordWrap(wrap)
    return made


def panel(spacing: int = 10) -> tuple[QFrame, QVBoxLayout]:
    frame = QFrame()
    frame.setObjectName("panel")
    box = QVBoxLayout(frame)
    box.setContentsMargins(18, 16, 18, 18)
    box.setSpacing(spacing)
    return frame, box


def figures(cells) -> tuple[QHBoxLayout, dict[str, QLabel]]:
    """Large numbers side by side, each with its name below."""
    row, values = QHBoxLayout(), {}
    for name, title, colour in cells:
        cell = QVBoxLayout()
        cell.setSpacing(0)
        value = label("0", "statValue")
        value.setStyleSheet(f"color: {colour};")
        cell.addWidget(value)
        cell.addWidget(label(title, "statName"))
        row.addLayout(cell, 1)
        values[name] = value
    return row, values


def segments(options) -> tuple[QFrame, QButtonGroup]:
    """Buttons in a row, one of which is chosen."""
    frame = QFrame(objectName="segments")
    row = QHBoxLayout(frame)
    row.setContentsMargins(3, 3, 3, 3)
    row.setSpacing(3)
    group = QButtonGroup(frame)
    for value, text in options:
        button = QPushButton(text, objectName="segment", checkable=True)
        button.setProperty("value", value)
        group.addButton(button)
        row.addWidget(button, 1)
    return frame, group


def clock(seconds: float) -> str:
    return f"{int(seconds) // 3600}:{int(seconds) // 60 % 60:02}:{int(seconds) % 60:02}"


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


class Plot(QWidget):
    """Loot in millions over a grid. The mouse shows the numbers."""
    LEFT, BOTTOM, TOP = 44, 24, 10

    def __init__(self):
        super().__init__()
        self.over = None                            # what is under the mouse
        self.setMinimumHeight(150)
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
        width, height = self.width() - self.LEFT - 4, self.height() - self.BOTTOM - self.TOP
        most, step = self.scale()
        for n in range(round(most / step) + 1):
            y = self.TOP + height - height * n * step / most
            p.fillRect(QRectF(self.LEFT, round(y), width, 1), QColor(MUTED if n == 0 else GRID))
            p.setPen(QColor(MUTED))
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

    def paintEvent(self, _):
        p = QPainter(self)
        width, height, most = self._grid(p)
        if not self.bars:
            return
        room = width / len(self.bars)
        bar = min(24, room * 0.62)
        for n, (name, _, loot) in enumerate(self.bars):
            x, floor = self.LEFT + room * (n + 0.5) - bar / 2, self.TOP + height
            if n == self.over:
                p.fillRect(QRectF(self.LEFT + room * n, self.TOP, room, height), QColor("#211A36"))
            parts = [(part * height / most, colour) for part, colour in ((loot.gold, GOLD_BAR), (loot.elixir, ELIXIR_BAR))
                     if part]
            for k, (tall, colour) in enumerate(parts):
                last = k == len(parts) - 1
                area = QRectF(x, floor - tall, bar, tall).adjusted(0, 0 if last else min(2, tall / 2), 0, 0)
                floor -= tall
                path = QPainterPath()
                if last and tall > 4:                               # only the end of a bar is round
                    path.moveTo(area.bottomLeft())
                    path.lineTo(x, area.top() + 4)
                    path.quadTo(area.topLeft(), area.topLeft() + QPointF(4, 0))
                    path.lineTo(area.topRight() - QPointF(4, 0))
                    path.quadTo(area.topRight(), area.topRight() + QPointF(0, 4))
                    path.lineTo(area.bottomRight())
                else:
                    path.addRect(area)
                p.fillPath(path, QColor(colour))
            if name:
                self._name(p, self.LEFT + room * (n + 0.5), name)

    def says(self, number: int) -> str:
        _, name, loot = self.bars[number]
        return f"<b>{name}</b><br>" + ("No attack" if not loot.attacks else
                                       f"{loot.gold:,} gold<br>{loot.elixir:,} elixir<br>"
                                       f"{reports.count(loot.attacks, 'attack', 'attacks')}")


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

    def paintEvent(self, _):
        p = QPainter(self)
        width, height, most = self._grid(p)
        if not self.points or self.times[-1] <= self.times[0]:
            return
        floor, start, whole = self.TOP + height, self.times[0], self.times[-1] - self.times[0]
        across = [self.LEFT + min(width, 2 * n) for n in range(int(width / 2) + 2)]
        sums = [self.until(start + (x - self.LEFT) / width * whole) for x in across]
        below = [QPointF(x, floor) for x in across]
        for colour, tops in ((GOLD_BAR, [gold for gold, _ in sums]), (ELIXIR_BAR, [gold + elixir for gold, elixir in sums])):
            edge = [QPointF(x, floor - top * height / most) for x, top in zip(across, tops)]
            line, area = QPainterPath(edge[0]), QPainterPath(edge[0])
            for point in edge[1:]:
                line.lineTo(point)
                area.lineTo(point)
            for point in reversed(below):
                area.lineTo(point)
            shade = QColor(colour)
            shade.setAlphaF(0.4)
            p.fillPath(area, shade)
            p.strokePath(line, QPen(QColor(colour), 2))
            below = edge
        for at, text in self.names():
            x = self.LEFT + (at - start) / whole * width
            if 24 < x < self.LEFT + width - 20:
                self._name(p, x, text)
        if self.over is not None:
            p.fillRect(QRectF(self.LEFT + (self.over - start) / whole * width, self.TOP, 1, height), QColor(INK))

    def says(self, moment: float) -> str:
        gold, elixir = self.until(moment)
        return f"<b>Up to {minute_of(moment)}</b><br>{gold:,} gold<br>{elixir:,} elixir"


class Shares(QWidget):
    """How much of the loot is gold and how much is elixir."""

    def __init__(self):
        super().__init__()
        self.gold = 0.5
        self.setFixedHeight(10)

    def show_gold(self, share: float) -> None:
        self.gold = share
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(QRectF(self.rect()), 5, 5)
        p.setClipPath(path)
        end = self.width() * self.gold
        p.fillRect(QRectF(0, 0, end - 1, self.height()), QColor(GOLD_BAR))
        p.fillRect(QRectF(end + 1, 0, self.width() - end, self.height()), QColor(ELIXIR_BAR))


class Way(QWidget):
    """How far it is to the goal."""

    def __init__(self):
        super().__init__()
        self.done = 0.0
        self.setFixedHeight(10)

    def show_done(self, part: float) -> None:
        self.done = part
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        for wide, colour in ((1, GRID), (self.done, LILAC)):
            if wide:
                p.setBrush(QColor(colour))
                p.drawRoundedRect(QRectF(0, 0, max(10, self.width() * wide), 10), 5, 5)


def table(name: str, titles, numbers) -> QTableWidget:
    """`numbers`: the columns with numbers, which stand below each other on the right."""
    made = QTableWidget(0, len(titles))
    made.setAccessibleName(name)
    made.setProperty("numbers", list(numbers))
    made.setHorizontalHeaderLabels(titles)
    for n in range(len(titles)):
        made.horizontalHeaderItem(n).setTextAlignment(side(made, n))
    made.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    made.horizontalHeader().setSectionsClickable(False)
    made.verticalHeader().hide()
    made.verticalHeader().setDefaultSectionSize(32)
    made.setShowGrid(False)
    made.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    made.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    made.setFocusPolicy(Qt.FocusPolicy.TabFocus)
    return made


def side(made: QTableWidget, column: int) -> Qt.AlignmentFlag:
    right = column in made.property("numbers")
    return (Qt.AlignmentFlag.AlignRight if right else Qt.AlignmentFlag.AlignLeft) | Qt.AlignmentFlag.AlignVCenter


def fill(made: QTableWidget, rows) -> None:
    made.setRowCount(len(rows))
    for row, cells in enumerate(rows):
        for column, text in enumerate(cells):
            item = QTableWidgetItem(text)
            item.setTextAlignment(side(made, column))
            made.setItem(row, column, item)


def legend() -> QHBoxLayout:
    line = QHBoxLayout()
    line.setSpacing(8)
    for name, colour in (("Gold", GOLD_BAR), ("Elixir", ELIXIR_BAR)):
        key = QFrame()
        key.setFixedSize(12, 12)
        key.setStyleSheet(f"background: {colour}; border-radius: 3px;")
        line.addWidget(key)
        line.addWidget(label(name, "caption"))
    return line


class View(QWidget):
    """The game as it looks now, 16:9."""

    def __init__(self):
        super().__init__()
        self.image, self.shown = None, None
        self.message = ""
        self.setMinimumSize(400, 225)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def show_frame(self, frame, message: str, keep: bool) -> None:
        """`keep` the last picture while there is no new one."""
        if frame is self.shown and message == self.message and (frame is not None or keep or self.image is None):
            return
        self.shown, self.message = frame, message
        if frame is not None:
            h, w = frame.shape[:2]
            self.image = QImage(frame.data, w, h, w * 3, QImage.Format.Format_BGR888).copy()
        elif not keep:
            self.image = None
        self.setAccessibleName(message)
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        area = QRectF(self.rect())
        path = QPainterPath()
        path.addRoundedRect(area, 10, 10)
        p.setClipPath(path)
        p.fillRect(area, QColor("#06050A"))
        if self.image is None:
            p.setPen(QColor(MUTED))
            p.drawText(area.adjusted(40, 20, -40, -20), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
                       "Open Clash of Clans in Google Play Games.\nOther windows may cover it, but do not minimize it.")
            return
        scale = min(area.width() / self.image.width(), area.height() / self.image.height())
        w, h = self.image.width() * scale, self.image.height() * scale
        p.drawImage(QRectF((area.width() - w) / 2, (area.height() - h) / 2, w, h), self.image)


class Order(QWidget):
    """What the loot goes into, one below the other. The first one comes first. Two arrows on each move it."""
    changed = Signal()

    def __init__(self, boxes: dict[str, QCheckBox]):
        super().__init__()
        self.names, self.rows = list(boxes), {}
        self.column = QVBoxLayout(self)
        self.column.setContentsMargins(0, 0, 0, 0)
        self.column.setSpacing(8)
        for name, box in boxes.items():
            frame = QFrame(objectName="place")
            frame.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
            line, words = QHBoxLayout(frame), QVBoxLayout()
            line.setContentsMargins(14, 8, 10, 8)
            line.setSpacing(12)
            number = label("", "number")
            number.setFixedWidth(14)
            words.setSpacing(1)
            words.addWidget(box)
            says = label(UPGRADES[name][1], "caption")
            says.setContentsMargins(28, 0, 0, 0)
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

    def value(self) -> str:
        return " ".join(self.names)

    def setValue(self, order: str) -> None:
        self.names = order.split()
        self._show()

    def _move(self, name: str, by: int) -> None:
        at = self.names.index(name)
        self.names.insert(at + by, self.names.pop(at))
        self._show()
        self.changed.emit()

    def _show(self) -> None:
        for place, name in enumerate(self.names):
            frame, number, (up, down) = self.rows[name]
            if self.column.indexOf(frame) != place:
                self.column.insertWidget(place, frame)
            number.setText(str(place + 1))
            up.setEnabled(place > 0)
            down.setEnabled(place < len(self.names) - 1)


class Farm:
    """One window of the game: what goes on there, and the settings of the account in it."""

    def __init__(self, session: Session, cfg: Config):
        self.session, self.cfg = session, cfg
        self.account = None                             # whose settings they are
        self.activity = QPlainTextEdit(readOnly=True, maximumBlockCount=1000)
        self.activity.setAccessibleName("Activity")
        self.activity.setPlaceholderText("Skipped bases, attacks and loot are listed here.")
        self.tab = QPushButton(objectName="farm", checkable=True)
        self.tab.setToolTip("While you play in one window of the game, the bot waits in the others.")
        self.looked = 0.0                               # when it last looked for the name of the account

    @property
    def name(self) -> str:
        account = self.session.accounts.open
        if account:
            return f"{account.name}, level {account.level}".lstrip(", ")
        return player_in(self.session.title) or f"Window {self.session.number}"

    def says(self) -> str:
        """What goes on there, for its tab."""
        s, bot = self.session, self.session.bot
        if not s.busy or s.mode == "checking":
            return "Not farming"
        does = bot and bot.resting or "Farming"
        if not bot or not bot.attacks:
            return does
        return f"{does}, {reports.count(bot.attacks, 'attack', 'attacks')}, {amount(bot.gold + bot.elixir)} loot"


def chosen(name: str) -> property:
    """What the farm that the pages are about has under this name."""
    return property(lambda self: getattr(self.farm, name), lambda self, value: setattr(self.farm, name, value))


class Window(QMainWindow):
    """`windows()` returns the windows of the game that are open, with their titles. Each of them is a farm, and when there
    are several, each has a tab. The pages are about the chosen one."""
    session, cfg, account, activity = map(chosen, ("session", "cfg", "account", "activity"))

    def __init__(self, session: Session, cfg: Config, problem: str = "", windows=open_windows):
        super().__init__()
        self.windows, self.farms, self.searched = windows, [], 0.0
        self.farm = Farm(session, cfg)
        self.setWindowTitle(f"{NAME} {VERSION}")
        self.setWindowIcon(QIcon(str(ICON)))
        self.resize(1080, 720)
        self.fields, self.kept, self.loading = {}, {}, False
        self.due = None                                 # when it starts by itself the next time

        root = QWidget(objectName="root")
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(22, 14, 22, 22)
        outer.setSpacing(16)
        self.pages = QStackedWidget()
        outer.addLayout(self._header())
        self.tabs, self.choice = QWidget(), QButtonGroup(self)
        row = QHBoxLayout(self.tabs)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(12)
        outer.addWidget(self.tabs)
        outer.addWidget(self.pages, 1)
        self.pages.addWidget(self._farm_page())
        self.pages.addWidget(self._upgrades_page())
        self.pages.addWidget(self._history_page())
        self.pages.addWidget(self._lifetime_page())
        self.pages.addWidget(self._settings_page())
        self.pages.addWidget(self._reports_page())
        self._add(self.farm)
        self._load(cfg)
        self._show_whose()
        self._plan()
        for name, field in self.fields.items():
            if name not in ("discord", "goal"):         # these two have something of their own to do
                signal = field.buttonToggled if isinstance(field, QButtonGroup) else field.toggled \
                    if isinstance(field, QCheckBox) else field.changed if isinstance(field, Order) else field.editingFinished
                signal.connect(lambda *_: self.loading or self._changed())
        if problem:
            self.session.log(problem)

        self.timer, self.eye = QTimer(self, interval=200), QTimer(self, interval=1000 // PICTURES)
        self.timer.timeout.connect(self.refresh)
        self.eye.timeout.connect(self._show_picture)
        self.timer.start()
        self.eye.start()
        self.refresh()

    # --- building ----------------------------------------------------------------------------------------------
    def _header(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(20)
        row.addWidget(label(f"{NAME} {VERSION}", "title"))
        row.addSpacing(8)
        self.header = QButtonGroup(self)
        for i, text in enumerate(PAGES):
            tab = QPushButton(text, objectName="nav", checkable=True, checked=i == 0)
            tab.toggled.connect(lambda on, i=i: on and self.pages.setCurrentIndex(i))
            self.header.addButton(tab)
            row.addWidget(tab)
        row.addStretch()
        self.status = label("", "muted")
        row.addWidget(self.status)
        return row

    def _farm_page(self) -> QWidget:
        page = QWidget()
        row = QHBoxLayout(page)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(18)

        left = QVBoxLayout()
        left.setSpacing(12)
        self.view = View()
        left.addWidget(self.view, 5)
        self.seen = label("", "caption")
        left.addWidget(self.seen)
        stats, self.stats = figures((("gold", "Gold taken", GOLD), ("elixir", "Elixir taken", ELIXIR),
                                     ("attacks", "Attacks", INK), ("skipped", "Bases skipped", INK),
                                     ("walls_built", "Walls upgraded", INK), ("time", "Running for", INK)))
        left.addLayout(stats)
        self.activities = QStackedWidget()              # one for each window of the game
        frame, box = panel(4)
        box.setContentsMargins(14, 10, 8, 10)
        box.addWidget(self.activities)
        left.addWidget(frame, 3)
        row.addLayout(left, 1)

        side, box = panel(8)
        side.setFixedWidth(300)
        box.addWidget(label("Attack a base when it has", "heading"))
        box.addLayout(self._pair(self._field("min_gold", "Gold, at least", 50_000, 20_000_000),
                                 self._field("min_elixir", "Elixir, at least", 50_000, 20_000_000)))
        box.addWidget(self._segments("loot_rule", (("either", "Either one"), ("both", "Both"))))
        self.advice, self.use, self.weighed = label("", "caption", True), QPushButton("", objectName="link"), None
        self.use.clicked.connect(self._use_limit)
        box.addWidget(self.advice)
        box.addWidget(self.use)
        box.addSpacing(3)
        box.addWidget(QFrame(objectName="rule"))
        box.addSpacing(3)
        box.addWidget(label("Stop after", "heading"))
        box.addLayout(self._pair(self._field("max_attacks", "Attacks", 5, 10_000, zero="No limit"),
                                 self._field("max_minutes", "Time", 15, 10_000, zero="No limit", suffix=" min")))
        box.addSpacing(3)
        box.addWidget(QFrame(objectName="rule"))
        box.addSpacing(3)
        box.addWidget(label("Every day", "heading"))
        both = []
        for daily, at, does in (("daily", "daily_at", "Start"), ("daily_stop", "daily_until", "Stop")):
            self.fields[daily], self.fields[at] = QCheckBox(f"{does} at"), QTimeEdit(displayFormat="h:mm AP")
            self.fields[daily].setAccessibleName(f"{does} by itself every day")
            self.fields[at].setButtonSymbols(QTimeEdit.ButtonSymbols.NoButtons)
            self.fields[at].setAccessibleName(f"Time of day at which it {does.lower()}s by itself")
            both.append(QVBoxLayout())
            both[-1].setSpacing(6)
            both[-1].addWidget(self.fields[daily])
            both[-1].addWidget(self.fields[at])
        box.addLayout(self._pair(*both))
        self.plan = label("", "caption", True)
        box.addWidget(self.plan)
        box.addStretch()
        self.check = QPushButton("Check screen")
        self.check.setToolTip("Look at the game once without clicking anything")
        self.check.clicked.connect(lambda: self.session.check())
        box.addWidget(self.check)
        self.soon = QPushButton("Stop after this battle", objectName="soon", checkable=True)
        self.soon.toggled.connect(lambda yes: self.session.stop_after_battle(yes))
        box.addWidget(self.soon)
        self.start = QPushButton("Start farming", objectName="start")
        self.start.clicked.connect(self.toggle)
        box.addWidget(self.start)
        self.hint = label("", "caption")
        self.hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        box.addWidget(self.hint)
        row.addWidget(side)
        return page

    def _upgrades_page(self) -> QWidget:
        page = QWidget()
        row = QHBoxLayout(page)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(18)

        first, box = panel()
        box.addWidget(label("What the loot goes into", "heading"))
        box.addWidget(label("Between two attacks, the bot goes down this list and starts what it can pay for. It never spends "
                            "gems.", "muted", True))
        boxes = {name: QCheckBox(title) for name, (title, _) in UPGRADES.items()}
        self.fields |= boxes
        self.fields["order"] = Order(boxes)
        box.addWidget(self.fields["order"])
        box.addWidget(label("", "rule"))
        self.fields["equipment"] = QCheckBox("Hero equipment, with ores")
        box.addWidget(self.fields["equipment"])
        says = label("It needs no builder and no loot, so it has no place in the list.", "caption")
        says.setContentsMargins(28, 0, 0, 0)
        box.addWidget(says)
        left, right = QVBoxLayout(), QVBoxLayout()
        left.setSpacing(12)
        right.setSpacing(12)
        crew, box2 = panel()
        box2.addWidget(label("Builders and storages", "heading"))
        box2.addLayout(self._pair(self._field("builders_free", "Builders always free", 1, 6, zero="None"),
                                  self._field("heroes_at_once", "Heroes at a time, at most", 1, 6, zero="No limit")))
        box2.addWidget(label("Heroes and buildings never take these builders. Walls need one, but only for a moment. A hero does "
                             "not fight while it is being upgraded.", "muted", True))
        box2.addWidget(label("Heroes, laboratory, buildings and pets leave at least", "caption", True))
        box2.addLayout(self._pair(self._field("upgrades_keep", "Gold and elixir", 500_000, 100_000_000),
                                  self._field("dark_keep", "Dark elixir", 10_000, 1_000_000)))
        walls, box3 = panel()
        box3.addWidget(label("Walls", "heading"))
        box3.addWidget(label("Pay for them with", "caption"))
        box3.addWidget(self._segments("walls_with", (("gold", "Gold"), ("elixir", "Elixir"), ("either", "Either one"))))
        box3.addLayout(self._field("walls_keep", "Walls leave at least this much gold and elixir", 500_000, 100_000_000))
        box3.addWidget(label("What they leave is there for the other upgrades.", "muted", True))
        did, box4 = panel(4)
        box4.addWidget(label("Upgrades so far", "heading"))
        self.none_yet = label("When the bot starts an upgrade, it is listed here.", "muted")
        box4.addWidget(self.none_yet)
        box4.addStretch()
        self.upgraded = table("Upgrades so far", ("When", "Upgrade", "Paid"), ())
        self.upgraded.horizontalHeader().setVisible(False)
        self.upgraded.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        box4.addWidget(self.upgraded, 1)
        left.addWidget(first)
        left.addWidget(did, 1)
        right.addWidget(crew)
        right.addWidget(walls)
        right.addStretch()
        row.addLayout(left, 6)
        row.addLayout(right, 5)
        return page

    def _history_page(self) -> QWidget:
        page = QWidget()
        box = QVBoxLayout(page)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(16)
        self.history, self.told = history.History(DATA / "log.txt", self.session.accounts.same), None
        choice, self.period = segments((("hours", "24 hours"), ("week", "7 days"), ("all", "All")))
        self.period.buttons()[0].setChecked(True)
        self.period.buttonToggled.connect(lambda _, on: on and self._show_history())
        choice.setFixedWidth(300)
        box.addWidget(choice)
        row, self.sums = figures((("gold", "Gold taken", GOLD), ("elixir", "Elixir taken", ELIXIR),
                                  ("attacks", "Attacks", INK), ("walls", "Walls upgraded", INK),
                                  ("time", "Farmed for", INK), ("an_hour", "Loot an hour", INK)))
        box.addLayout(row)

        frame, inside = panel(8)
        line = QHBoxLayout()
        self.chart_title = label("", "heading")
        line.addWidget(self.chart_title)
        line.addStretch()
        line.addLayout(legend())
        inside.addLayout(line)
        self.chart = Chart()
        inside.addWidget(self.chart, 1)
        box.addWidget(frame, 3)

        frame, inside = panel(4)
        inside.setContentsMargins(10, 8, 8, 10)
        self.runs = table("All runs", ("Started", "Level", "Farmed for", "Attacks", "Gold", "Elixir", "Walls", "Loot an hour",
                                       "Stopped because"), range(1, 8))
        self.runs.horizontalHeader().setSectionResizeMode(8, QHeaderView.ResizeMode.Stretch)
        inside.addWidget(self.runs)
        box.addWidget(frame, 4)
        return page

    def _lifetime_page(self) -> QWidget:
        page = QWidget()
        box = QVBoxLayout(page)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(16)
        top = QHBoxLayout()
        top.setSpacing(36)
        left = QVBoxLayout()
        left.setSpacing(4)
        self.since = label("", "muted")
        self.ever = label("0", "ever")
        self.shares = Shares()
        left.addWidget(self.since)
        left.addWidget(self.ever)
        left.addSpacing(2)
        left.addWidget(self.shares)
        line, self.kinds = QHBoxLayout(), {}
        for name, colour in (("gold", GOLD), ("elixir", ELIXIR)):
            self.kinds[name] = label("")
            self.kinds[name].setStyleSheet(f"color: {colour}; font-weight: 600;")
            line.addWidget(self.kinds[name])
            if name == "gold":
                line.addStretch()
        left.addLayout(line)
        top.addLayout(left, 5)
        right, self.all_time = QVBoxLayout(), {}
        right.setSpacing(12)
        for cells in ((("attacks", "Attacks", INK), ("walls", "Walls upgraded", INK), ("time", "Farmed for", INK)),
                      (("an_attack", "Loot an attack", INK), ("an_hour", "Loot an hour", INK),
                       ("skipped", "Bases skipped", INK))):
            row, values = figures(cells)
            self.all_time |= values
            right.addLayout(row)
        top.addLayout(right, 6)
        box.addLayout(top)
        box.addWidget(self._goal())

        middle = QHBoxLayout()
        middle.setSpacing(18)
        frame, inside = panel(8)
        line = QHBoxLayout()
        line.addWidget(label("All loot so far, in millions", "heading"))
        line.addStretch()
        line.addLayout(legend())
        inside.addLayout(line)
        self.curve = Curve()
        inside.addWidget(self.curve, 1)
        middle.addWidget(frame, 9)
        frame, inside = panel(6)
        inside.addWidget(label("Records", "heading"))
        self.records = {}
        for name, title in (("attack", "Best attack"), ("hour", "Best hour"), ("day", "Best day"),
                            ("walls", "Most walls in a day"), ("run", "Longest run")):
            line, words, when, value = QHBoxLayout(), QVBoxLayout(), label("", "caption"), label("", "heading")
            words.setSpacing(0)
            words.addWidget(label(title))
            words.addWidget(when)
            line.addLayout(words, 1)
            line.addWidget(value)
            inside.addLayout(line)
            self.records[name] = when, value
        inside.addWidget(label("", "rule"))
        for name, title in (("mined", "From mines and collectors"), ("paid", "Paid for walls")):
            line, self.all_time[name] = QHBoxLayout(), label("", "heading")
            line.addWidget(label(title), 1)
            line.addWidget(self.all_time[name])
            inside.addLayout(line)
        inside.addStretch()
        middle.addWidget(frame, 5)
        box.addLayout(middle, 5)

        frame, inside = panel(4)
        inside.setContentsMargins(10, 8, 8, 10)
        self.villages = table("Your accounts", ("Account", "Attacks", "Gold", "Elixir", "Walls", "Farmed for",
                                                "Loot an hour", "Last open"), range(1, 7))
        self.villages.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        inside.addWidget(self.villages)
        box.addWidget(frame, 3)
        return page

    def _goal(self) -> QFrame:
        """How much the player still wants to get, and how long that takes."""
        frame, box = panel(8)
        box.setContentsMargins(18, 12, 18, 12)
        line = QHBoxLayout()
        line.setSpacing(12)
        goal = QDoubleSpinBox(decimals=0, maximum=1e12, singleStep=1e8, groupSeparatorShown=True, specialValueText="None")
        goal.setButtonSymbols(goal.ButtonSymbols.NoButtons)
        goal.setAccessibleName("Your goal: gold and elixir that you still want to get")
        goal.setFixedWidth(170)
        goal.editingFinished.connect(self._goal_changed)
        self.fields["goal"] = goal
        self.way, self.so_far, self.to_go = Way(), label("", "caption"), label("", "caption")
        line.addWidget(label("Your goal", "heading"))
        line.addWidget(goal)
        words = QVBoxLayout()
        words.setSpacing(6)
        words.addWidget(self.way)
        beside = QHBoxLayout()
        beside.addWidget(self.so_far)
        beside.addStretch()
        beside.addWidget(self.to_go)
        words.addLayout(beside)
        line.addLayout(words, 1)
        box.addLayout(line)
        return frame

    def _goal_changed(self) -> None:
        if self.fields["goal"].value() != self.cfg.goal:
            self.kept["goal_since"] = time.time()
            self.save()
            self.told = None                        # the page has to be written again

    def _show_goal(self) -> None:
        goal, since, now, runs = self.cfg.goal, self.cfg.goal_since, time.time(), self.history.runs
        number, week = self.account.number if self.account else None, max(7 * DAY, 1)
        own = lambda start: history.by_account(runs, start).get(number) or history.Sum()
        self.way.setVisible(bool(goal))
        if not goal:
            self.so_far.setText("How much gold and elixir do you still want to get, both together? The app tells you how long "
                                "that takes.")
            self.to_go.setText("")
            return
        got, lately = own(since), own(now - week)
        have = got.loot + got.mined
        self.way.show_done(min(1, have / goal))
        self.so_far.setText(f"{have:,} since {day_of(since)}, {min(100, int(100 * have / goal))}%")
        left = max(0, goal - have)
        if not left:
            self.to_go.setText("You have it all.")
        elif not lately.loot:
            self.to_go.setText(f"{left:,.0f} to go")
        else:
            seconds = left / lately.an_hour * HOUR
            first = max(now - week, min(run.start for run in runs))
            a_day = lately.seconds / max(1, (now - first) / DAY)
            self.to_go.setText(f"{reports.count(round(seconds / HOUR) or 1, 'hour', 'hours')} of farming to go, at the pace of "
                               f"the last days: about {day_of(now + seconds / a_day * DAY)}")

    def _read_history(self, show) -> None:
        """What is new in the log, and the page again if that changes a number on it."""
        while self.history.read():
            if self.history.read_to % history.PIECE == 0:           # a long log: the rest comes with the next look
                break
        now = show, len(self.history.runs), [farm.session.busy for farm in self.farms], int(time.time() // 60), sum(
            len(run.battles) + len(run.walls) + len(run.upgrades) + len(run.accounts) + bool(run.reason)
            for run in self.history.runs)
        if now != self.told:
            self.told = now
            show()

    def _show_upgrades(self) -> None:
        """Those of the account that the page is about."""
        done = [one for run in self.history.runs for number, start, end in run.parts() for one in run.upgrades
                if start <= one[0] < end and (self.account is None or number in (None, self.account.number))]
        self.none_yet.setVisible(not done)
        self.upgraded.setVisible(bool(done))
        fill(self.upgraded, [(minute_of(at), what, paid) for at, what, paid in reversed(done[-SHOWN:])])

    def _show_history(self) -> None:
        kind, runs, now = self.period.checkedButton().property("value"), self.history.runs, time.time()
        today = time.localtime(now)
        midnight = lambda back: time.mktime((today.tm_year, today.tm_mon, today.tm_mday - back, 0, 0, 0, 0, 0, -1))
        if kind == "hours":
            hour = now // HOUR * HOUR
            edges = [hour - HOUR * back for back in range(23, -2, -1)]
            bars = [(hour_of(a) if n % 3 == 2 else "", f"{hour_of(a)} to {hour_of(b)}", history.total(runs, a, b))
                    for n, (a, b) in enumerate(zip(edges, edges[1:]))]
        else:
            days = 7 if kind == "week" or not runs else max(7, int((midnight(0) - runs[0].start) // DAY) + 2)
            wide = 1 if days <= 31 else 7                           # days to a bar
            edges = [midnight(back) for back in range((days - 1) // wide * wide, -1, -wide)] + [midnight(-1)]
            every = -(-len(edges) // 10)
            bars = [(day_of(a) if n % every == 0 else "", day_of(a) if wide == 1 else f"From {day_of(a)} on",
                     history.total(runs, a, b)) for n, (a, b) in enumerate(zip(edges, edges[1:]))]
        every = "hour" if kind == "hours" else "day" if wide == 1 else "week"
        self.chart_title.setText(f"Loot of each {every}, in millions")
        self.chart.show_bars(bars)
        made = history.total(runs, edges[0])
        for name in ("gold", "elixir", "attacks", "walls"):
            self.sums[name].setText(f"{getattr(made, name):,}")
        self.sums["time"].setText(clock(made.seconds))
        self.sums["an_hour"].setText(amount(made.an_hour))
        last = {run.farm: run for run in runs}                  # of each window of the game
        still = [last.get(farm.session.number) for farm in self.farms if farm.session.busy]
        rows = []
        for run in reversed(runs):
            if run.end >= edges[0]:
                whole = history.total([run])
                levels = dict.fromkeys(str(level) for *_, level in run.accounts)
                rows.append((minute_of(run.start), ", ".join(levels), clock(whole.seconds), f"{whole.attacks:,}",
                             f"{whole.gold:,}", f"{whole.elixir:,}", f"{whole.walls:,}", amount(whole.an_hour), run.reason or (
                                 "It is still farming." if any(run is one for one in still)
                                 else "The app or the PC was shut down.")))
        fill(self.runs, rows)

    def _show_lifetime(self) -> None:
        runs, now = self.history.runs, time.time()
        made, best = history.total(runs), history.records(runs)
        start = runs[0].start if runs else now
        self.since.setText(f"Loot since {day_of(start)}, {time.localtime(start).tm_year}" if runs else
                           "All your loot will be counted here")
        self.ever.setText(f"{made.loot:,}")
        self.shares.show_gold(made.gold / made.loot if made.loot else 0.5)
        for name, text in self.kinds.items():
            text.setText(f"{getattr(made, name):,} {name}")
        for name in ("attacks", "walls", "skipped"):
            self.all_time[name].setText(f"{getattr(made, name):,}")
        for name in ("an_attack", "an_hour", "mined", "paid"):
            self.all_time[name].setText(amount(getattr(made, name)))
        self.all_time["time"].setText(clock(made.seconds))
        self.curve.show_growth(start, max(run.end for run in runs) if runs else now, history.growth(runs))
        for name, (when, value) in self.records.items():
            at, much = getattr(best, name)
            when.setText({"attack": minute_of, "run": minute_of, "day": day_of, "walls": day_of}.get(
                name, lambda at: f"{day_of(at)}, {hour_of(at)} to {hour_of(at + HOUR)}")(at) if much else "None yet")
            value.setText({"run": clock, "walls": "{:,}".format}.get(name, amount)(much) if much else "")
        self._show_goal()
        names = {known.number: f"{known.name}, level {known.level}".lstrip(", ") for known in [*self.session.accounts.all]}
        seen = {}
        for run in runs:
            for at, number, level in run.accounts or [(run.start, None, 0)]:
                seen[number] = names.get(number, f"Account {number}, level {level}" if number else
                                         "Before version 1.9.1"), at
        fill(self.villages, [(seen[number][0], f"{one.attacks:,}", f"{one.gold:,}", f"{one.elixir:,}", f"{one.walls:,}",
                              clock(one.seconds), amount(one.an_hour), day_of(seen[number][1]))
                             for number, one in history.by_account(runs).items()])

    def _settings_page(self) -> QWidget:
        page = QWidget()
        grid = QGridLayout(page)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(12)

        self.whose = label("", "muted", True)
        army, box = panel()
        box.addWidget(label("Attacking", "heading"))
        box.addWidget(label("The bot uses the army that is loaded in the game.", "muted", True))
        box.addWidget(label("Drop troops on", "caption"))
        box.addWidget(self._segments("deploy", (("loot_side", "The side with the loot"), ("one_side", "Any side"),
                                                ("all_sides", "All sides"))))
        for name, text in (("spells", "Cast spells where the troops fight"),
                           ("end_early", "End a battle when a new one brings more loot")):
            self.fields[name] = QCheckBox(text)
            box.addWidget(self.fields[name])
        box.addLayout(self._pair(
            self._field("hero_ability_seconds", "Use hero abilities after", 1, 120, zero="Never", suffix=" s"),
            self._field("end_when_idle_seconds", "End when nothing is destroyed for", 5, 180, zero="Never", suffix=" s")))
        box.addStretch()

        stop, box2 = panel()
        box2.addWidget(label("Stopping", "heading"))
        box2.addLayout(self._field("max_skips", "Stop after skipping this many bases in a row", 10, 1000, low=1))
        box2.addWidget(label("Stop when both storages reach", "muted", True))
        box2.addLayout(self._pair(self._field("stop_at_gold", "Gold", 500_000, 100_000_000, zero="Off"),
                                  self._field("stop_at_elixir", "Elixir", 500_000, 100_000_000, zero="Off")))
        box2.addLayout(self._field("resume_minutes", "When you open the game on another device, go on after", 5, 1440,
                                   zero="Never, just stop", suffix=" min"))
        self.fields["keep_trying"] = QCheckBox("When something goes wrong, try again after 3 minutes, all night")
        box2.addWidget(self.fields["keep_trying"])
        box2.addStretch()

        village, box4 = panel()
        box4.addWidget(label("Between attacks", "heading"))
        self.fields["collect"] = QCheckBox("Empty the mines, collectors and drills")
        box4.addWidget(self.fields["collect"])
        box4.addWidget(label("What the loot goes into, and how much of it stays in your storages, is on the page Upgrades.",
                             "muted", True))
        box4.addStretch()

        about, box3 = panel(6)
        box3.addWidget(label("Good to know", "heading"))
        box3.addWidget(label(
            "Supercell can permanently ban accounts that use bots, and this one does not hide. Use an account you "
            "can afford to lose.", "muted", True))
        box3.addWidget(label("The game must be in English. Its window can have any shape and be behind others. While it "
                             "is minimized, the bot waits.", "muted", True))
        box3.addWidget(label("The log folder has a table of all your attacks (attacks.csv), and a picture of the screen if "
                             "the bot stops where it should not.", "muted", True))
        box3.addSpacing(6)
        folder = QPushButton("Open log folder")
        folder.clicked.connect(self.open_folder)
        row = QHBoxLayout()
        row.addWidget(folder)
        row.addStretch()
        box3.addStretch()
        box3.addLayout(row)
        grid.addWidget(self.whose, 0, 0, 1, 2)
        grid.addWidget(army, 1, 0)
        grid.addWidget(village, 1, 1)
        grid.addWidget(stop, 2, 0)
        grid.addWidget(about, 2, 1)
        grid.setRowStretch(3, 1)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        return page

    def _reports_page(self) -> QWidget:
        page = QWidget()
        row = QHBoxLayout(page)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(18)

        setup, box = panel(12)
        box.addWidget(label("Reports in Discord", "heading"))
        box.addWidget(label("The bot can write into a channel of your own Discord server, so you see on your phone how it "
                            "is doing.", "muted", True))
        steps = QGridLayout()
        steps.setHorizontalSpacing(12)
        steps.setVerticalSpacing(10)
        steps.setColumnStretch(1, 1)
        for number, text in enumerate((
                "In Discord, open the settings of a channel: the gear beside its name.",
                "Choose “Integrations”, then “Webhooks”, then “New Webhook”.",
                "Press “Copy Webhook URL” and paste it here."), 1):
            steps.addWidget(label(f"{number}", "heading"), number, 0, Qt.AlignmentFlag.AlignTop)
            steps.addWidget(label(text, "", True), number, 1)
        box.addLayout(steps)
        address = QLineEdit(echoMode=QLineEdit.EchoMode.Password, placeholderText="Address of the webhook")
        address.setAccessibleName("Address of the webhook")
        address.textChanged.connect(self._address_changed)
        self.fields["discord"] = address
        self.test = QPushButton("Send a test")
        self.test.clicked.connect(lambda: self.session.test_reports(address.text()))
        line = QHBoxLayout()
        line.setSpacing(12)
        line.addWidget(address, 1)
        line.addWidget(self.test)
        box.addLayout(line)
        self.tested = label("", "", True)
        box.addWidget(self.tested)
        box.addWidget(label("Whoever has this address can write into that channel. The app keeps it on this PC and gives "
                            "it to nobody but Discord. To stop the reports, clear the field.", "muted", True))
        box.addStretch()

        sample, box2 = panel(12)
        box2.addWidget(label("What you get", "heading"))
        box2.addWidget(label("One message that keeps itself up to date while the bot farms:", "muted", True))
        box2.addWidget(self._sample())
        box2.addWidget(label("And a new one, which your phone announces, when the bot has reached a limit, when a problem "
                             "does not go away, or when the game window is minimized or closed.", "muted", True))
        box2.addWidget(label("If your phone stays silent, set the notifications of that channel to “All Messages” in "
                             "Discord.", "muted", True))
        box2.addStretch()
        row.addWidget(setup, 1)
        row.addWidget(sample, 1)
        return page

    def _sample(self) -> QFrame:
        """A report as Discord shows it, with made-up numbers."""
        bot = SimpleNamespace(gold=34_250_000, elixir=35_810_000, attacks=33, skipped=45, walls_built=6, upgrades_started=2,
                              stored=(17_600_000, 18_100_000), account=SimpleNamespace(level=120))
        news = "Battle 33 over: 1,240,000 gold, 1,185,000 elixir, bonus included."
        sent = reports.card(bot, 0, news, 80 * 60)["embeds"][0]
        text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", re.sub("<t:.*?>", "2 minutes ago", sent["description"]))
        frame = QFrame(objectName="card")
        box = QVBoxLayout(frame)
        box.setContentsMargins(14, 12, 14, 12)
        box.setSpacing(8)
        box.addWidget(label(sent["title"], "heading"))
        box.addWidget(label(text.replace("\n", "<br>"), "", True))
        box.addWidget(label(sent["footer"]["text"] + " today at 10:45 PM", "caption", True))
        return frame

    def _address_changed(self, text: str) -> None:
        """A new address counts at once, also while the bot is farming."""
        address = reports.clean(text)
        wrong = text.strip() and not address
        self.session.tested = "This is not the address of a Discord webhook. That one begins with " \
                              "discord.com/api/webhooks/ and is about 120 characters long." if wrong else ""
        if not wrong and address != self.cfg.discord:
            self.save()
            for farm in self.farms:
                if farm.session.mode == "running":
                    farm.session.report_to(address)

    def _field(self, name, text, step, high, zero="", suffix="", low=0) -> QVBoxLayout:
        spin = QDoubleSpinBox(decimals=0) if isinstance(getattr(Config(), name), float) else QSpinBox()
        spin.setRange(low, high)
        spin.setSingleStep(step)
        spin.setGroupSeparatorShown(True)
        spin.setSuffix(suffix)
        spin.setSpecialValueText(zero)
        spin.setButtonSymbols(spin.ButtonSymbols.NoButtons)
        spin.setAccessibleName(text)
        self.fields[name] = spin
        box = QVBoxLayout()
        box.setSpacing(4)
        box.addWidget(label(text, "caption", True))
        box.addWidget(spin)
        return box

    def _pair(self, left, right) -> QHBoxLayout:
        """Two fields side by side."""
        row = QHBoxLayout()
        row.setSpacing(12)
        row.addLayout(left, 1)
        row.addLayout(right, 1)
        return row

    def _segments(self, name, options) -> QFrame:
        frame, self.fields[name] = segments(options)
        return frame

    # --- settings ----------------------------------------------------------------------------------------------
    def _load(self, cfg: Config, without=()) -> None:
        self.loading = True
        for name, field in self.fields.items():
            if name in without:
                continue
            value = getattr(cfg, name)
            if isinstance(field, QButtonGroup):
                for button in field.buttons():
                    button.setChecked(button.property("value") == value)
            elif isinstance(field, QCheckBox):
                field.setChecked(value)
            elif isinstance(field, QLineEdit):
                field.setText(value)
            elif isinstance(field, QTimeEdit):
                field.setTime(QTime(value // 60, value % 60))
            else:
                field.setValue(value)
        self.kept |= {name: getattr(cfg, name) for name in KEPT if name not in without}
        self.loading = False

    def settings(self) -> Config:
        data = dict(self.kept)
        for name, field in self.fields.items():
            if isinstance(field, QButtonGroup):
                data[name] = field.checkedButton().property("value")
            elif isinstance(field, QCheckBox):
                data[name] = field.isChecked()
            elif isinstance(field, QLineEdit):
                data[name] = field.text()
            elif isinstance(field, QTimeEdit):
                data[name] = field.time().hour() * 60 + field.time().minute()
            else:
                if hasattr(field, "interpretText"):
                    field.interpretText()
                data[name] = field.value()
        return Config(**data)

    def _show_accounts(self) -> None:
        """The settings for each window of the game are those of the account that is open there."""
        for farm in self.farms:
            s, account, shown = farm.session, farm.session.accounts.open, farm is self.farm
            if account is None or account is farm.account:
                continue
            now = self.settings() if shown else farm.cfg
            if s.busy and s.bot:
                if s.bot.account is not account:
                    continue                                # it is still looking up the settings of this account
                cfg = s.bot.cfg
            else:
                if farm.account:
                    s.accounts.keep(farm.account, now)
                cfg = s.accounts.settings(account, now)
            farm.account = account
            if cfg:
                farm.cfg = sharing(cfg, now)
                if shown:
                    self._load(farm.cfg)
            if shown:
                self._show_whose()

    def _show_whose(self) -> None:
        account = self.account
        self.whose.setText((f"Settings for <b>{html.escape(account.name) or "your account"}</b>, level {account.level}. Each of "
                            f"your accounts has its own. " if account else "Each of your accounts gets settings of its own, as "
                            "soon as the game shows its village. ") + AT_ONCE)

    def save(self) -> None:
        try:
            self.cfg = self.settings()
            self.cfg.save()
            if self.account:
                self.session.accounts.keep(self.account, self.cfg)
        except OSError as error:
            self.session.log(f"Your settings could not be saved: {error}")
        for farm in self.farms:
            farm.cfg = sharing(farm.cfg, self.cfg)

    def open_folder(self) -> None:
        DATA.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(DATA)))

    # --- when and how it farms ---------------------------------------------------------------------------------
    def _changed(self) -> None:
        """A new setting counts at once, also while the bot is farming."""
        before, bot = self.cfg, self.session.bot
        self.save()
        if any(getattr(before, name) != getattr(self.cfg, name) for name in DAILY):
            self._plan()
        if self.session.busy and bot and self.account in (None, bot.account):
            bot.cfg = self.cfg

    def _plan(self) -> None:
        """When it starts and stops by itself the next time, in all windows of the game."""
        self.due = next_time(self.cfg.daily_at) if self.cfg.daily else None
        for farm in self.farms:
            farm.session.until = next_time(self.cfg.daily_until) if self.cfg.daily_stop else None
        stay_awake(self.cfg.daily)

    def _show_plan(self) -> None:
        """What comes next, the stop of this run or the start of the next one."""
        due, until, limit, busy = self.due, self.session.until, self.cfg.max_minutes * 60, self.session.busy
        self.plan.setVisible(bool(due or until))
        if busy:
            text = f"Stops on {minute_of(until)}, after the battle that is on." if until else ""
            text += f" Next run on {minute_of(due)}." if due else ""
        elif due:
            until = until and until + DAY * (until < due)           # the run that it ends is still to come
            text = f"Next run{" in all windows" * (len(self.farms) > 1)}: {minute_of(due)}" \
                   f"{f" to {minute_of(until)}" if until else ""}. Leave the app and the game open."
            text += " The time limit above ends it earlier." if until and 0 < limit < until - due else ""
        else:
            text = "If it is farming then, it stops after the battle that is on."
        self.plan.setText(text.strip())

    def _on_time(self) -> None:
        """Start in every window of the game in which it does not farm already, if it is the time for it. An hour later is too
        late: the PC was asleep."""
        now, sessions = time.time(), [farm.session for farm in self.farms]
        for s in sessions:
            if s.until and now >= s.until and not s.busy:
                s.until = next_time(self.cfg.daily_until)       # it has stopped, or there was nothing to stop
        if self.due is None or now < self.due or any(s.mode == "checking" for s in sessions):
            return
        late, self.due = now - self.due > HOUR, next_time(self.cfg.daily_at)
        for farm in self.farms:
            if not farm.session.busy and not late:
                self._begin(farm, on_time=True)

    def _show_limits(self) -> None:
        """Whether other limits would bring more, by the bases that the bot has seen lately."""
        gold, elixir = self.fields["min_gold"].value(), self.fields["min_elixir"].value()
        rule, whose = self.fields["loot_rule"].checkedButton().property("value"), self.account and self.account.number
        known = sum(len(run.seen) for run in self.history.runs), whose, gold, elixir, rule
        if known == self.weighed:
            return
        self.weighed = known
        learned = limits.learn(self.history.runs, whose)
        self.advice.setVisible(learned is not None)
        self.use.setVisible(False)
        if learned:
            limit, most = learned.best(rule)
            brings = learned.an_hour(gold, elixir, rule)
            better = most > brings * WORTH
            self.advice.setText(f"By your last {len(learned.bases)} bases, this brings about {amount(brings)} an hour"
                                + (f", and {limit:,} of each would bring {amount(most)}." if better else ". It fits well."))
            self.use.setVisible(better)
            self.use.setText(f"Set both to {limit:,}")
            self.use.setProperty("limit", limit)

    def _use_limit(self) -> None:
        for name in ("min_gold", "min_elixir"):
            self.fields[name].setValue(self.use.property("limit"))
        self._changed()

    # --- running -----------------------------------------------------------------------------------------------
    def _begin(self, farm: Farm, on_time: bool = False) -> None:
        if farm is self.farm:
            self.save()
        farm.session.start(farm.cfg, on_time)

    def toggle(self) -> None:
        """Start or stop farming in the window of the game that is chosen."""
        farm = self.farm
        if farm.session.busy:
            farm.session.stop()
        else:
            self._find_games()                          # it may have been opened a moment ago
            if farm is self.farm:
                self._begin(farm)
        self.refresh()

    # --- the windows of the game --------------------------------------------------------------------------------
    def _add(self, farm: Farm) -> None:
        self.farms.append(farm)
        self.activities.addWidget(farm.activity)
        self.choice.addButton(farm.tab)
        self.tabs.layout().addWidget(farm.tab, 1)
        farm.tab.setChecked(farm is self.farm)
        farm.tab.toggled.connect(lambda on: on and self._open(farm))
        self.tabs.setVisible(len(self.farms) > 1)

    def _remove(self, farm: Farm) -> None:
        """Its window is closed, and nothing goes on there."""
        self.farms.remove(farm)
        if farm is self.farm:
            self._choose(self.farms[0])
        self.choice.removeButton(farm.tab)
        for widget in (farm.tab, farm.activity):
            widget.hide()
            widget.deleteLater()
        self.tabs.setVisible(len(self.farms) > 1)

    def _open(self, farm: Farm) -> None:
        """Its tab was pressed, by hand or by a program that reads the screen aloud."""
        if farm is not self.farm:
            self._choose(farm)
            self.refresh()

    def _choose(self, farm: Farm) -> None:
        """From now on, the pages are about this window of the game."""
        if farm is not self.farm:
            self._changed()                             # what stands in the fields is for the one before
            self.farm.session.watch(False)
            self.farm = farm
            self._load(farm.cfg)
            self._show_whose()
            self.activities.setCurrentWidget(farm.activity)
            self.view.image = self.told = None
        farm.tab.setChecked(True)

    def _find_games(self) -> None:
        """Each window of the game that is open gets a tab, when there are several."""
        self.searched, windows = time.monotonic(), self.windows()
        for window in hand_out([farm.session for farm in self.farms], windows):
            taken = {farm.session.number for farm in self.farms}
            number = next(n for n in range(1, len(taken) + 2) if n not in taken)
            self._add(Farm(self.session.another(number, window, windows[window]), self.cfg))
        for farm in sorted(self.farms, key=lambda farm: farm is self.farm):
            if farm.session.window is None and not farm.session.busy and len(self.farms) > 1:
                self._remove(farm)
        for farm in self.farms:
            if len(self.farms) > 1 and farm.session.accounts.open is None and self.searched - farm.looked > LOOK:
                farm.looked = self.searched
                farm.session.look_who()

    def _show_picture(self) -> None:
        """The chosen window of the game as it looks now, while somebody can see it here."""
        s, looking = self.session, self.isVisible() and not self.isMinimized() and self.pages.currentIndex() == 0
        for farm in self.farms:
            farm.session.watch(looking and farm is self.farm)
        frame, state = s.view()
        text = screen.LABELS[state] if state and frame is not None and (s.busy or s.live is None) else ""
        self.view.show_frame(frame, text, keep=s.busy)
        self.seen.setText(f"The bot sees: {text}" if text else "")

    def refresh(self) -> None:
        if time.monotonic() - self.searched >= SEARCH:
            self._find_games()
        for farm in self.farms:
            while farm.session.lines:
                at, message = farm.session.lines.popleft()
                farm.activity.appendPlainText(f"{at}   {message}")
        self._show_accounts()
        self._on_time()
        for farm in self.farms:
            farm.tab.setText(f"{farm.name}\n{farm.says()}")
        s = self.session
        mode = s.mode if s.busy else "idle"
        farming = mode in ("starting", "running")
        self.status.setText({"idle": "Not running", "starting": "Starting", "running": "Farming",
                             "checking": "Checking the screen", "stopping": "Stopping"}[mode]
                            + ", until this battle is over" * (mode == "running" and s.last_one))
        self.start.setText({"starting": "Stop", "running": "Stop", "stopping": "Stopping"}.get(mode, "Start farming"))
        self.start.setEnabled(mode not in ("checking", "stopping"))
        if self.start.property("running") != farming:
            self.start.setProperty("running", farming)
            self.start.style().unpolish(self.start)
            self.start.style().polish(self.start)
        self.check.setVisible(not farming)
        self.check.setEnabled(mode == "idle")
        self.soon.setVisible(farming)
        self.soon.setEnabled(mode == "running")
        with QSignalBlocker(self.soon):
            self.soon.setChecked(farming and s.last_one)
        self._show_plan()
        self.hint.setText("F8 stops the bot from anywhere" + ", in all windows" * (len(self.farms) > 1))
        self.tested.setText(s.tested)
        self.test.setEnabled(s.tested != SENDING and bool(reports.clean(self.fields["discord"].text())))
        self._show_picture()
        bot = s.bot
        for name in ("gold", "elixir", "attacks", "skipped", "walls_built"):
            self.stats[name].setText(f"{getattr(bot, name) if bot else 0:,}")
        self.stats["time"].setText(clock((time.time() if farming or mode == "stopping" else s.ended) - s.started
                                         if bot else 0))
        page = PAGES[self.pages.currentIndex()]
        if show := {"Farm": self._show_limits, "Upgrades": self._show_upgrades, "History": self._show_history,
                    "Lifetime": self._show_lifetime}.get(page):
            self._read_history(show)
        if page == "Farm":
            self._show_limits()                         # the limits on the page may be new

    def changeEvent(self, event) -> None:
        if event.type() == QEvent.Type.ActivationChange and self.isActiveWindow():
            for farm in self.farms:
                farm.session.look_who()
        super().changeEvent(event)

    def closeEvent(self, event) -> None:
        if not self.session.busy:
            self.save()
        for farm in self.farms:
            farm.session.watch(False)
            farm.session.stop()
        self.hide()
        end = time.monotonic() + CLOSING
        for farm in self.farms:
            farm.session.finish(max(0, end - time.monotonic()))
        event.accept()


def sharing(cfg: Config, other: Config) -> Config:
    """These settings, but what all accounts share is as in the other ones."""
    return replace(cfg, **{name: getattr(other, name) for name in SHARED})


def next_time(minutes: int) -> float:
    """The next moment at which the clock shows this time of day, in minutes since midnight."""
    now = time.time()
    day = time.localtime(now)
    times = [time.mktime((day.tm_year, day.tm_mon, day.tm_mday + later, *divmod(minutes, 60), 0, 0, 0, -1)) for later in (0, 1)]
    return next(at for at in times if at > now)


def create_app() -> QApplication:
    if sys.platform == "win32":         # its own taskbar button and icon instead of Python's
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(NAME.replace(" ", ""))
    QLocale.setDefault(QLocale(QLocale.Language.English, QLocale.Country.UnitedStates))
    app = QApplication(sys.argv)
    app.setApplicationName(NAME)
    app.setStyle("Fusion")
    app.setFont(QFont("Segoe UI" if sys.platform == "win32" else "Inter"))
    app.setStyleSheet(STYLE)
    return app


def already_open() -> bool:
    """True if another copy runs: two bots would click over each other."""
    if sys.platform != "win32":
        return False
    import ctypes
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateMutexW(None, False, "ClashFarmBotIsOpen")        # the same in all versions; freed when the app ends
    return ctypes.get_last_error() == 183                           # ERROR_ALREADY_EXISTS


def main() -> int:
    app = create_app()
    if already_open():
        QMessageBox.information(None, NAME, f"{NAME} is already open.")
        return 0
    bring_along()
    problem = ""
    try:
        cfg = Config.load()
    except (ValueError, TypeError) as error:
        cfg, problem = Config(), f"Your saved settings had a mistake, so the defaults are loaded. ({error})"
    window = Window(Session(), cfg, problem)
    window.show()
    return app.exec()
