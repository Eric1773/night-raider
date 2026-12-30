"""How the app looks: its colours and letters, and the painted parts that all pages are made of.

It has two looks: HOME, black and purple, for the home village, and FORGE, charcoal with orange and copper, for the Builder Base.
All colours are written down as those of HOME. A widget that wears FORGE, and all in it, get those of FORGE in their place."""
import math
import re
from pathlib import Path

from PySide6.QtCore import QEvent, QPointF, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import (QColor, QFont, QFontDatabase, QFontMetrics, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap,
                           QRadialGradient)
from PySide6.QtWidgets import QCheckBox, QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget

HERE = Path(__file__).parent
DEEP, NIGHT, FIELD = "#05030B", "#0D0819", "#0A0615"            # behind everything, on a panel, in a field
INK, MUTED, DIM = "#F0EBFF", "#A79CCB", "#8A7EB9"               # letters, from what matters to what does not
VIOLET, LILAC, MAGENTA, CYAN = "#8B5CF6", "#B9A2FF", "#FF4FD8", "#2CE6FF"
GOLD, ELIXIR, DARK, AMBER, RED = "#FFC940", "#FF7BEA", "#A58BFF", "#FFB547", "#FF4470"      # DARK: dark elixir
LINE = "#2B2050"                                                 # hairlines
TITLES = "Oxanium"                                               # the letters of titles and numbers. See fonts/OFL.txt
IDLE, LIVE, WAITS, ENDS = DIM, CYAN, AMBER, RED                  # what a light says: nothing, farming, waiting, stopping
HOME: dict[str, str] = {}
FORGE = {
    DEEP: "#0B0806", NIGHT: "#17110C", FIELD: "#120D09", LINE: "#443019",
    INK: "#FFF2E2", MUTED: "#CDB294", DIM: "#AB8F72",
    VIOLET: "#C9692A", LILAC: "#F2AC6E", MAGENTA: "#FF5A1F", CYAN: "#FF8C1A", AMBER: "#FFE08A",
    "#07040F": "#0A0705", "#070412": "#0D0906", "#0A0618": "#120B06", "#0C0719": "#130D08", "#0D0620": "#1F1208",   # behind things
    "#1B1038": "#2A1C11", "#1A1033": "#2A1C11", "#1C1436": "#2B1E12", "#1F1739": "#2B1E12", "#221A40": "#33241A",
    "#2B1C62": "#5A3212", "#3B2584": "#6B3A12", "#3A2C6B": "#6A4524", "#3A2F62": "#5C432C", "#4A2F9E": "#A85418",   # edges
    "#5D45AB": "#A5672F", "#D5CCF2": "#EFDCC6",
    "#6D35F0": "#C2410C", "#9A4DF5": "#E06A12", "#C13BE8": "#E8711A",                                               # buttons
    "#6D28FF": "#FF6A00", "#C026D3": "#C2410C", "#0891B2": "#A3580E",                                               # lights
}
_worn = HOME                                                     # by the widget that is being painted


def dress(widget) -> None:
    """Asked first by everything that paints itself: which look it wears, or what it is in."""
    global _worn
    while widget is not None and getattr(widget, "look", None) is None:
        widget = widget.parentWidget()
    _worn = HOME if widget is None else widget.look


def dress_in(look: dict) -> None:
    """From now on in this painter, for what belongs to another base than the rest."""
    global _worn
    _worn = look


def colour(name: str, alpha: float = 1.0) -> QColor:
    made = QColor(_worn.get(name, name))
    made.setAlphaF(alpha)
    return made


def load_fonts() -> None:
    for file in sorted((HERE / "fonts").glob("*.ttf")):
        QFontDatabase.addApplicationFont(str(file))


def titles(size: int, weight: int = QFont.Weight.DemiBold, spacing: float = 0) -> QFont:
    """The letters of titles and numbers, `size` pixels high."""
    font = QFont(TITLES)
    font.setPixelSize(size)
    font.setWeight(QFont.Weight(weight))
    font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, spacing)
    return font


STYLE = f"""
* {{ color: {INK}; font-size: 13px; }}
QMainWindow {{ background: {DEEP}; }}
QLabel, QScrollArea, #clear {{ background: transparent; border: 0; }}
#title {{ font-family: {TITLES}; font-size: 21px; font-weight: 700; letter-spacing: 2px; }}
#heading {{ font-family: {TITLES}; font-size: 14px; font-weight: 600; letter-spacing: 1px; }}
#tag {{ font-family: {TITLES}; font-size: 11px; font-weight: 600; letter-spacing: 2px; color: {DIM}; }}
#muted, #caption {{ color: {MUTED}; }}
#caption {{ font-size: 12px; }}
#figure {{ font-family: {TITLES}; font-size: 22px; font-weight: 600; }}
#small {{ font-family: {TITLES}; font-size: 16px; font-weight: 600; }}
#ever {{ font-family: {TITLES}; font-size: 44px; font-weight: 700; }}
#rule {{ background: {LINE}; max-height: 1px; min-height: 1px; border: 0; }}
#segments {{ background: {FIELD}; border: 1px solid {LINE}; border-radius: 4px; }}
#segment {{ font-family: {TITLES}; font-size: 13px; font-weight: 500; color: {MUTED}; background: transparent; border: 0;
        border-radius: 3px; padding: 6px 8px; }}
#segment:hover {{ color: {INK}; }}
#segment:checked {{ color: #FFFFFF; background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #6D35F0, stop:1 #9A4DF5); }}
#segment:focus {{ border: 1px solid {LILAC}; }}
#day {{ font-family: {TITLES}; font-size: 13px; font-weight: 500; color: {MUTED}; background: {FIELD}; border: 1px solid #3A2C6B;
        border-radius: 4px; padding: 6px 2px; }}
#day:hover {{ color: {INK}; border-color: #5D45AB; }}
#day:checked {{ color: #FFFFFF; background: #6D35F0; border-color: #9A4DF5; }}
#day:focus {{ border-color: {CYAN}; }}
QLineEdit, QTimeEdit, QComboBox {{ font-family: {TITLES}; font-size: 14px; font-weight: 500;
        background: {FIELD}; border: 1px solid #3A2C6B; border-radius: 4px; padding: 6px 9px;
        selection-background-color: {VIOLET}; selection-color: #FFFFFF; }}
QLineEdit:hover, QTimeEdit:hover, QComboBox:hover {{ border-color: #5D45AB; }}
QLineEdit:focus, QTimeEdit:focus, QComboBox:focus {{ border-color: {CYAN}; }}
QLineEdit:disabled, QTimeEdit:disabled, QComboBox:disabled {{ color: {DIM};
        border-color: #221A40; }}
QComboBox::drop-down {{ border: 0; width: 18px; }}
QLineEdit[small="true"], QTimeEdit[small="true"] {{ font-size: 13px; padding: 5px 7px; }}
QComboBox[small="true"] {{ font-size: 13px; padding: 5px 0 5px 7px; }}
QComboBox[small="true"]::drop-down {{ width: 15px; }}
QComboBox::down-arrow {{ image: url("{(HERE / "down.svg").as_posix()}"); width: 9px; height: 9px; }}
QComboBox QAbstractItemView {{ background: {NIGHT}; border: 1px solid #5D45AB; outline: 0; padding: 3px;
        selection-background-color: #3B2584; }}
#link {{ background: transparent; border: 0; color: {CYAN}; font-size: 12px; padding: 2px 0; text-align: left; }}
#link:hover, #link:focus {{ color: {INK}; }}
#link:disabled {{ color: {DIM}; }}
#place {{ background: {FIELD}; border: 1px solid {LINE}; border-radius: 4px; }}
#number {{ font-family: {TITLES}; color: {CYAN}; font-size: 16px; font-weight: 700; }}
#move {{ background: transparent; border: 1px solid #3A2C6B; border-radius: 3px; color: {LILAC}; font-size: 13px; padding: 0;
        min-width: 26px; max-width: 26px; min-height: 22px; max-height: 22px; }}
#move:hover {{ border-color: {CYAN}; color: {CYAN}; }}
#move:focus {{ border-color: {CYAN}; }}
#move:disabled {{ color: #3A2F62; border-color: #1F1739; }}
#band {{ background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 rgba(44, 230, 255, 26), stop:1 rgba(139, 92, 246, 22));
        border: 1px solid rgba(44, 230, 255, 46); border-radius: 5px; }}
#card {{ background: {FIELD}; border: 0; border-left: 3px solid {CYAN}; }}
QPlainTextEdit {{ background: transparent; border: 0; color: #D5CCF2; font-size: 12px;
        selection-background-color: {VIOLET}; selection-color: #FFFFFF; }}
QTableWidget {{ background: transparent; border: 0; font-size: 12px; selection-background-color: #2B1C62; selection-color: {INK}; }}
QTableWidget::item {{ border-bottom: 1px solid #1C1436; padding: 0 4px; }}
QHeaderView, QTableCornerButton::section {{ background: transparent; }}
QHeaderView::section {{ font-family: {TITLES}; background: transparent; border: 0; color: {DIM}; font-size: 12px;
        padding: 4px 7px 6px; }}
QToolTip {{ background: #1A1033; color: {INK}; border: 1px solid #5D45AB; padding: 5px 7px; }}
QScrollBar:vertical {{ background: transparent; width: 8px; }}
QScrollBar::handle:vertical {{ background: #3A2C6B; border-radius: 4px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: #5D45AB; }}
QScrollBar:horizontal {{ height: 0; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
""" + "".join(f'QLabel[ink="{name[1:]}"] {{ color: {name}; }}\n' for name in (
    INK, MUTED, DIM, VIOLET, LILAC, MAGENTA, CYAN, GOLD, ELIXIR, DARK, AMBER, RED))
FORGED = re.sub("#[0-9A-F]{6}", lambda found: FORGE.get(found[0], found[0]), STYLE).replace(
    "rgba(44, 230, 255,", "rgba(255, 140, 26,").replace("rgba(139, 92, 246,", "rgba(201, 105, 42,").replace(
    "down.svg", "down_forge.svg")


def wear(widget: QWidget, look: dict, painted: bool = False) -> None:
    """Give a widget, and all in it, one of the two looks. `painted`: it draws all of itself."""
    if getattr(widget, "look", None) is look:
        return
    widget.look = look
    if not painted:
        widget.setStyleSheet(FORGED if look is FORGE else "")
    for one in (widget, *widget.findChildren(QWidget)):
        QWidget.update(one)                     # lists and tables have an update() of their own that wants to know which line


def cut(area: QRectF, corner: float, all_four: bool = False) -> QPainterPath:
    """A rectangle whose corners at the top right and the bottom left are cut off, or all four."""
    left, top, right, bottom, c = area.left(), area.top(), area.right(), area.bottom(), corner
    other = c if all_four else 0
    path = QPainterPath(QPointF(left + other, top))
    for x, y in ((right - c, top), (right, top + c), (right, bottom - other), (right - other, bottom), (left + c, bottom),
                 (left, bottom - c), (left, top + other)):
        path.lineTo(x, y)
    path.closeSubpath()
    return path


def glow(p: QPainter, at: QPointF, size: float, name: str, alpha: float) -> None:
    """Light that fades away around a point."""
    light = QRadialGradient(at, size)
    for part, much in ((0, alpha), (0.35, alpha * 0.45), (0.7, alpha * 0.1), (1, 0)):
        light.setColorAt(part, colour(name, much))
    p.fillRect(QRectF(at.x() - size, at.y() - size, 2 * size, 2 * size), light)


class Backdrop(QWidget):
    """The night behind all pages: a fine grid that fades out, and light from two corners."""
    look = HOME

    def __init__(self):
        super().__init__(objectName="root")
        self.drawn, self.shows = QPixmap(), HOME

    def paintEvent(self, _) -> None:
        dress(self)
        ratio = self.devicePixelRatioF()
        if self.drawn.size() != self.size() * ratio or self.shows is not _worn:
            self.shows = _worn
            self.drawn = QPixmap(self.size() * ratio)
            self.drawn.setDevicePixelRatio(ratio)
            self._draw()
        QPainter(self).drawPixmap(0, 0, self.drawn)

    def _draw(self) -> None:
        w, h = self.width(), self.height()
        p = QPainter(self.drawn)
        sky = QLinearGradient(0, 0, 0, h)
        for part, name in ((0, "#0D0620"), (0.5, "#070412"), (1, DEEP)):
            sky.setColorAt(part, colour(name))
        p.fillRect(self.rect(), sky)
        glow(p, QPointF(w * 0.32, -60), 560, "#6D28FF", 0.42)
        glow(p, QPointF(w + 40, h * 0.62), 420, "#C026D3", 0.17)
        glow(p, QPointF(w * 0.2, h + 80), 420, "#0891B2", 0.18)
        fade = QLinearGradient(0, 0, 0, h)
        fade.setColorAt(0, colour(VIOLET, 0.15))
        fade.setColorAt(0.75, colour(VIOLET, 0.03))
        fade.setColorAt(1, colour(CYAN, 0.07))
        p.setPen(QPen(fade, 1))
        for x in range(0, w, 34):
            p.drawLine(x, 0, x, h)
        for y in range(0, h, 34):
            p.drawLine(0, y, w, y)


class Panel(QFrame):
    """A dark glass plate with two cut corners. `accent`: the colour of the short light at its top."""

    def __init__(self, spacing: int = 10, margins=(16, 14, 16, 15), accent: str = VIOLET, corner: int = 13):
        super().__init__(objectName="panel")
        self.accent, self.corner = accent, corner
        self.box = QVBoxLayout(self)
        self.box.setContentsMargins(*margins)
        self.box.setSpacing(spacing)

    def set_accent(self, name: str) -> None:
        if name != self.accent:
            self.accent = name
            self.update()

    def paintEvent(self, _) -> None:
        dress(self)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        area = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        shape = cut(area, self.corner)
        glass = QLinearGradient(area.topLeft(), area.bottomRight())
        glass.setColorAt(0, colour("#1B1038", 0.93))
        glass.setColorAt(1, colour("#0C0719", 0.93))
        edge = QLinearGradient(area.topLeft(), area.bottomRight())
        edge.setColorAt(0, colour(self.accent, 0.75))
        edge.setColorAt(0.35, colour(VIOLET, 0.28))
        edge.setColorAt(1, colour(VIOLET, 0.16))
        p.setPen(QPen(edge, 1))
        p.setBrush(glass)
        p.drawPath(shape)
        light = QLinearGradient(area.left(), 0, area.left() + 130, 0)
        light.setColorAt(0, colour(self.accent, 1))
        light.setColorAt(1, colour(self.accent, 0))
        p.fillRect(QRectF(area.left(), area.top(), 130, 2), light)


class ByKey:
    """The ring that shows where the keyboard is stays away from those who use the mouse."""
    ring = False

    def focusInEvent(self, event) -> None:
        if event.reason() != Qt.FocusReason.ActiveWindowFocusReason:
            self.ring = event.reason() in (Qt.FocusReason.TabFocusReason, Qt.FocusReason.BacktabFocusReason,
                                           Qt.FocusReason.ShortcutFocusReason)
        super().focusInEvent(event)

    def ringed(self) -> bool:
        return self.ring and self.hasFocus()


class Button(ByKey, QPushButton):
    """`kind`: "main" for what one is here for, "stop" to end something, or "quiet" for all others."""
    KINDS = {"main": ("#6D35F0", "#C13BE8", "#FFFFFF"), "stop": ("#D31F52", "#FF4470", "#FFFFFF"), "quiet": (None, None, INK)}

    def __init__(self, text: str = "", kind: str = "quiet", large: bool = False, checkable: bool = False):
        super().__init__(text, checkable=checkable)
        self.kind, self.large = kind, large
        self.setFont(titles(16 if large else 13, spacing=1.2 if large else 0.6))
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)

    def set_kind(self, kind: str) -> None:
        if kind != self.kind:
            self.kind = kind
            self.update()

    def sizeHint(self) -> QSize:
        return QSize(QFontMetrics(self.font()).horizontalAdvance(self.text()) + (44 if self.large else 30), 42 if self.large else 32)

    minimumSizeHint = sizeHint

    def paintEvent(self, _) -> None:
        dress(self)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        area = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        shape = cut(area, 9 if self.large else 7)
        first, last, ink = self.KINDS[self.kind]
        over, down = self.underMouse() and self.isEnabled(), self.isDown()
        if not self.isEnabled():
            p.setPen(QPen(colour(VIOLET, 0.22), 1))
            p.setBrush(colour("#1B1038", 0.6))
            ink = DIM
        elif first:
            fill = QLinearGradient(area.topLeft(), area.topRight())
            fill.setColorAt(0, colour(first).lighter(118 if over else 100))
            fill.setColorAt(1, colour(last).lighter(112 if over else 100))
            p.setPen(QPen(colour(last, 0.9).lighter(135), 1))
            p.setBrush(fill)
        else:
            on = self.isChecked()
            p.setPen(QPen(colour(CYAN if on else LILAC, 0.95 if on or over else 0.45), 1))
            p.setBrush(colour(CYAN, 0.16) if on else colour(VIOLET, 0.34 if down else 0.24 if over else 0.12))
            ink = CYAN if on else INK
        p.drawPath(shape)
        if self.ringed():
            p.setPen(QPen(colour(CYAN, 0.9), 1, Qt.PenStyle.DotLine))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(cut(area.adjusted(3, 3, -3, -3), 6))
        p.setPen(colour(ink))
        p.setFont(self.font())
        p.drawText(area, Qt.AlignmentFlag.AlignCenter,
                   p.fontMetrics().elidedText(self.text(), Qt.TextElideMode.ElideRight, int(area.width()) - 14))


class Switch(ByKey, QCheckBox):
    """On or off. Over several accounts it can also be `mixed`: on for some of them. A click makes it the same for all."""
    WIDE, HIGH = 34, 18

    def __init__(self, text: str = ""):
        super().__init__(text)
        self.mixed = False
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)

    def show_mixed(self, yes: bool) -> None:
        self.mixed = yes
        self.update()

    def sizeHint(self) -> QSize:
        words = QFontMetrics(self.font()).horizontalAdvance(self.text())
        return QSize(self.WIDE + 4 + (words + 11 if words else 0), 24)

    minimumSizeHint = sizeHint

    def hitButton(self, at) -> bool:
        return self.rect().contains(at)

    def paintEvent(self, _) -> None:
        dress(self)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        area = QRectF(1.5, (self.height() - self.HIGH) / 2, self.WIDE, self.HIGH)
        on, able = self.isChecked() and not self.mixed, self.isEnabled()
        name = (CYAN if on else AMBER if self.mixed else DIM) if able else "#3A2F62"
        p.setPen(QPen(colour(name, 1 if self.underMouse() else 0.8), 1))
        p.setBrush(colour(name, 0.22 if on or self.mixed else 0.07))
        p.drawPath(cut(area, 6))
        knob = area.center().x() if self.mixed else area.right() - 10 if on else area.left() + 10
        if on and able:
            glow(p, QPointF(knob, area.center().y()), 13, CYAN, 0.55)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(colour(name if on or self.mixed else MUTED if able else name))
        p.drawPath(cut(QRectF(knob - 5.5, area.center().y() - 5.5, 11, 11), 3.5))
        if self.text():
            p.setPen(colour(INK if able else DIM))
            p.setFont(self.font())
            p.drawText(QRectF(self.rect()).adjusted(self.WIDE + 13, 0, 0, 0), Qt.AlignmentFlag.AlignVCenter, self.text())
        if self.ringed():
            p.setPen(QPen(colour(CYAN, 0.6), 1, Qt.PenStyle.DotLine))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5))


class Light(QWidget):
    """A small lamp that says what an account does. It breathes while the bot is farming."""

    def __init__(self, size: int = 9):
        super().__init__()
        self.lamp, self.name, self.step = size, IDLE, 0
        self.setFixedSize(size * 3, size * 3)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.timer = QTimer(self, interval=90)
        self.timer.timeout.connect(self._breathe)

    def show_state(self, name: str) -> None:
        if name != self.name:
            self.name = name
            (self.timer.start if name == LIVE else self.timer.stop)()
            self.update()

    def _breathe(self) -> None:
        self.step += 1
        if self.isVisible():
            self.update()

    def paintEvent(self, _) -> None:
        dress(self)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        middle, bright = QPointF(self.width() / 2, self.height() / 2), 0.7
        if self.name == LIVE:
            bright = 0.6 + 0.3 * math.sin(self.step * 0.2)
        if self.name != IDLE:
            glow(p, middle, self.lamp * 1.5, self.name, bright)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(colour(self.name))
        p.drawEllipse(middle, self.lamp / 2 - 0.5, self.lamp / 2 - 0.5)


class Meter(QWidget):
    """How much of something is done, in small steps, as on an instrument."""

    def __init__(self, name: str = CYAN, height: int = 6):
        super().__init__()
        self.done, self.name = 0.0, name
        self.setFixedHeight(height)

    def show_done(self, part: float) -> None:
        if abs(part - self.done) > 0.001:
            self.done = max(0.0, min(1.0, part))
            self.update()

    def paintEvent(self, _) -> None:
        dress(self)
        p = QPainter(self)
        room, wide = 6, 4
        many = max(1, self.width() // room)
        for n in range(many):
            lit = (n + 0.5) / many <= self.done
            p.fillRect(QRectF(n * room, 0, wide, self.height()), colour(self.name, 0.95) if lit else colour(VIOLET, 0.2))


class Line(QLabel):
    """One line of text that ends with dots when there is no room for all of it."""

    def __init__(self, text: str = "", name: str = ""):
        super().__init__(text, objectName=name)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)

    def minimumSizeHint(self) -> QSize:
        return QSize(20, super().minimumSizeHint().height())

    def paintEvent(self, _) -> None:
        dress(self)
        area = self.contentsRect()
        text = self.fontMetrics().elidedText(self.text(), Qt.TextElideMode.ElideRight, area.width())
        self.style().drawItemText(QPainter(self), area, int(self.alignment()), self.palette(), self.isEnabled(), text,
                                  self.foregroundRole())


def label(text: str = "", name: str = "", wrap: bool = False) -> QLabel:
    made = QLabel(text, objectName=name)
    made.setWordWrap(wrap)
    return made


def rule() -> QFrame:
    return QFrame(objectName="rule")


def clear(box) -> None:
    """Take everything out of a layout."""
    while item := box.takeAt(0):
        if item.widget():
            item.widget().hide()
            item.widget().deleteLater()
        elif item.layout():
            clear(item.layout())


def figures(cells, small: bool = False, spacing: int = 8) -> tuple[QHBoxLayout, dict[str, QLabel]]:
    """Large numbers side by side, each with its name above."""
    row, values = QHBoxLayout(), {}
    row.setSpacing(spacing)
    for name, title, ink in cells:
        cell = QVBoxLayout()
        cell.setSpacing(1)
        value = label("0", "small" if small else "figure")
        value.setProperty("ink", ink[1:])
        cell.addWidget(label(title, "tag"))
        cell.addWidget(value)
        row.addLayout(cell, 1)
        values[name] = value
    return row, values
