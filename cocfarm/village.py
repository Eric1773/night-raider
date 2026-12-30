"""The pages of one account: the game as it looks now, and everything that can be set for this account and for no other."""
import time

from PySide6.QtCore import QPointF, QRectF, QSignalBlocker, Qt, Signal
from PySide6.QtGui import QImage, QPainter, QPen
from PySide6.QtWidgets import (QGridLayout, QHBoxLayout, QHeaderView, QPlainTextEdit, QPushButton, QScrollArea, QSizePolicy, QStackedWidget,
                               QVBoxLayout, QWidget)

from . import schedule
from .dates import lately, minute_of, soon
from .farm import HOUR, PLACES, Farm, lasting
from .fields import NIGHT_UPGRADES, SETTINGS, UPGRADES, OnOff, Segments, beside, field, named
from .forge import Bases, Dashboard
from .history import amount
from .look import (AMBER, CYAN, DARK, ELIXIR, GOLD, INK, MAGENTA, MUTED, VIOLET, Button, Light, Line, Meter, Panel, clear, colour,
                   cut, dress, figures, label, titles)
from .planner import says
from .plots import clock, fill, short, table

TABS = "Live", "Settings"                        # of each of the two bases. The first one shows the game as it looks now
SHOWN = 100                                     # upgrades in their list, the last ones
WORTH = 1.03                                    # other limits have to bring so much more to be worth a word


class View(QWidget):
    """The game as it looks now, in a frame like that of a scope."""

    def __init__(self, least: tuple[int, int]):
        super().__init__()
        self.image, self.shown, self.message = None, None, ""
        self.setMinimumSize(*least)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def resizeEvent(self, event) -> None:
        """No higher than the picture: the rest of the page can use the room."""
        super().resizeEvent(event)
        self.setMaximumHeight(max(self.minimumHeight(), round(self.width() * 9 / 16)))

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

    def paintEvent(self, _) -> None:
        dress(self)
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        area = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        if self.image is not None:
            w, h = self.image.width(), self.image.height()
            scale = min(area.width() / w, area.height() / h)
            area = QRectF(area.center().x() - w * scale / 2, area.center().y() - h * scale / 2, w * scale, h * scale)
        p.save()
        p.setClipPath(cut(area, 12))
        p.fillRect(area, colour("#07040F"))
        if self.image is None:
            p.setPen(colour(MUTED))
            p.drawText(area.adjusted(24, 12, -24, -12), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
                       "Open Clash of Clans in Google Play Games.\nOther windows may cover it, but do not minimize it.")
        else:
            p.drawImage(area, self.image)
        if self.message:
            p.setFont(titles(11, spacing=1))
            wide = p.fontMetrics().horizontalAdvance(self.message.upper()) + 22
            box = QRectF(area.left(), area.bottom() - 22, wide, 22)
            p.fillRect(box, colour("#07040F", 0.8))
            p.fillRect(QRectF(box.left(), box.top(), 3, box.height()), colour(CYAN))
            p.setPen(colour(INK))
            p.drawText(box.adjusted(11, 0, 0, 0), Qt.AlignmentFlag.AlignVCenter, self.message.upper())
        p.restore()
        p.setPen(QPen(colour(VIOLET, 0.55), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(cut(area, 12))
        p.setPen(QPen(colour(CYAN), 2))
        left, top, right, bottom, long = area.left() + 1, area.top() + 1, area.right() - 1, area.bottom() - 1, 16
        for x, y, dx, dy in ((left, top, 1, 1), (right, bottom, -1, -1)):       # a light on the two whole corners
            p.drawLine(QPointF(x, y), QPointF(x + dx * long, y))
            p.drawLine(QPointF(x, y), QPointF(x, y + dy * long))


class Feed(QPlainTextEdit):
    """What happens, one line after the other. It stays at the last one, unless the player has moved it up to read."""

    def __init__(self, lines: int):
        super().__init__(readOnly=True, maximumBlockCount=lines)
        self.follows = True
        self.verticalScrollBar().sliderMoved.connect(self._moved)
        self.verticalScrollBar().rangeChanged.connect(self._end)

    def _moved(self, _=None) -> None:
        bar = self.verticalScrollBar()
        self.follows = bar.value() >= bar.maximum() - 1

    def _end(self, *_) -> None:
        if self.follows:
            self.verticalScrollBar().setValue(self.verticalScrollBar().maximum())

    def wheelEvent(self, event) -> None:
        super().wheelEvent(event)
        self._moved()

    def keyPressEvent(self, event) -> None:
        super().keyPressEvent(event)
        self._moved()


def rolled(page: QWidget) -> QScrollArea:
    """A page that is higher than a small window has room for."""
    made = QScrollArea(widgetResizable=True)
    for one in (made.viewport(), page):
        one.setObjectName("clear")
    made.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    made.setWidget(page)
    made.setMinimumSize(page.minimumSizeHint().width(), 200)
    return made


class Village(QWidget):
    """`changed` is emitted after the player has changed a setting here, `planned` when they want to see the schedule."""
    changed, planned = Signal(), Signal()

    def __init__(self, farm: Farm):
        super().__init__()
        self.farm, self.edition, self.fields, self.kept = farm, -1, {}, {}
        self.shared, self.plans = [], {}                    # every field, also the second one for the same setting
        self.weighed = self.told = self.was_there = None
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(12)
        outer.addLayout(self._header())
        self.bases = Bases()
        self.bases.edited.connect(self._turn)
        outer.addWidget(self.bases)
        self.rows = {builder: Segments([(name, name) for name in TABS], "Pages of this account")
                     for builder in (False, True)}
        for builder, row in self.rows.items():
            row.put(TABS[0])
            row.edited.connect(self._turn)
            row.setVisible(not builder)
            outer.addWidget(row)
        self.offer, self.offered, self.models = Panel(8, margins=(16, 11, 16, 12), accent=AMBER), None, QHBoxLayout()
        self.models.setSpacing(8)
        self.offer.box.addWidget(label("This account is new here, and has the standard settings. Take those of another one:", "", True))
        self.offer.box.addLayout(self.models)
        self.offer.hide()
        outer.addWidget(self.offer)
        self.pages = QStackedWidget()
        self.dashboard = Dashboard(View((300, 150)), self._feed("Attacks and loot are listed here."))
        made = (self._live(), rolled(self._settings())), (self.dashboard, rolled(self._night_settings()))
        self.leaves = {(builder, name): page for builder in (False, True) for name, page in zip(TABS, made[builder])}
        for page in self.leaves.values():
            self.pages.addWidget(page)
        outer.addWidget(self.pages, 1)
        for name, one in self.shared:
            one.edited.connect(lambda name=name, one=one: self._changed(name, one))

    # --- building ----------------------------------------------------------------------------------------------
    def _header(self) -> QHBoxLayout:
        row, words = QHBoxLayout(), QVBoxLayout()
        row.setSpacing(9)
        words.setSpacing(0)
        self.light = Light(11)
        self.title, self.status = Line("", "title"), Line("", "muted")
        words.addWidget(self.title)
        words.addWidget(self.status)
        row.addWidget(self.light)
        row.addLayout(words, 1)
        self.check = Button("Check screen")
        self.check.setToolTip("Look at the game once without clicking anything")
        self.check.clicked.connect(lambda: self.farm.session.check())
        self.soon = Button("Stop after this battle", checkable=True)
        self.soon.toggled.connect(lambda yes: self.farm.session.stop_after_battle(yes))
        self.start = Button("Start farming", "main", large=True)
        self.start.clicked.connect(self.toggle)
        for button in (self.check, self.soon, self.start):
            row.addWidget(button)
        return row

    def _live(self) -> QWidget:
        page = QWidget()
        box = QVBoxLayout(page)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(12)
        numbers = Panel(7, margins=(16, 11, 16, 11), accent=MAGENTA)
        row, self.stats = figures((("gold", "GOLD", GOLD), ("elixir", "ELIXIR", ELIXIR), ("dark", "DARK ELIXIR", DARK),
                                   ("an_hour", "AN HOUR", CYAN), ("attacks", "ATTACKS", INK), ("walls_built", "WALLS", INK),
                                   ("skipped", "SKIPPED", INK), ("time", "RUNNING", INK)), small=True)
        numbers.box.addLayout(row)
        line = QHBoxLayout()
        line.setSpacing(12)
        self.meter, self.left = Meter(), label("", "caption")
        line.addWidget(self.meter, 1)
        line.addWidget(self.left)
        numbers.box.addLayout(line)
        self.walls = label("", "caption")
        numbers.box.addWidget(self.walls)
        box.addWidget(numbers)
        self.view = View((420, 236))
        box.addWidget(self.view, 1000)
        frame = Panel(4, margins=(14, 11, 8, 11))
        frame.setMinimumHeight(110)
        frame.box.addWidget(label("ACTIVITY", "tag"))
        self.activity = self._feed("Skipped bases, attacks and loot are listed here.")
        frame.box.addWidget(self.activity)
        did = self.did = Panel(4)
        did.box.addWidget(label("UPGRADES SO FAR", "tag"))
        self.jobs = label("", "caption", True)
        did.box.addWidget(self.jobs)
        self.upgraded = table("Upgrades so far", ("When", "Upgrade", "Paid"), ())
        self.upgraded.horizontalHeader().setVisible(False)
        self.upgraded.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.upgraded.setMinimumHeight(40)
        did.box.addWidget(self.upgraded, 1)
        did.hide()
        below = QHBoxLayout()
        below.setSpacing(12)
        below.addWidget(frame, 3)
        below.addWidget(did, 2)
        box.addLayout(below, 1)
        return page

    @staticmethod
    def _feed(empty: str) -> Feed:
        made = Feed(1000)
        made.setAccessibleName("Activity")
        made.setPlaceholderText(empty)
        return made

    def _field(self, name: str):
        """The field for this setting, with its name above it, or beside it if it is a switch."""
        made = self._made(name)
        return made if isinstance(made, OnOff) else named(made, SETTINGS[name].title)

    def _made(self, name: str):
        """A setting can have a field on the pages of both bases. The one for the village is in `fields`."""
        made = field(name)
        self.shared.append((name, made))
        self.fields.setdefault(name, made)
        return made

    def _settings(self) -> QWidget:
        battle = Panel(accent=GOLD)
        battle.box.addWidget(label("ATTACK", "heading"))
        battle.box.addLayout(self._field("min_gold"))
        self.advice, self.better = label("", "caption", True), QPushButton("", objectName="link")
        self.better.setCursor(Qt.CursorShape.PointingHandCursor)
        self.better.clicked.connect(self._use_limit)
        battle.box.addWidget(self.advice)
        battle.box.addWidget(self.better)
        battle.box.addLayout(self._field("deploy"))
        battle.box.addWidget(self._field("request_minutes"))

        loot = Panel(accent=GOLD)
        loot.box.addWidget(label("UPGRADE", "heading"))
        those = QGridLayout()
        those.setHorizontalSpacing(12)
        those.setVerticalSpacing(8)
        for n, name in enumerate(UPGRADES):
            those.addWidget(self._field(name), n // 2, n % 2)
        loot.box.addLayout(those)
        loot.box.addLayout(self._field("walls_keep"))
        loot.box.addWidget(label("One builder always stays free. The bot never upgrades the Town Hall and never spends gems.", "caption", True))
        return self._panels((battle, loot, self._schedule(False), self._stop("stop_at_gold")),
                            "The bot decides the rest by itself: spells, hero abilities, when a battle ends, and emptying the mines.")

    def _night_settings(self) -> QWidget:
        walls = Panel(accent=GOLD)
        walls.box.addWidget(label("UPGRADE", "heading"))
        those = QGridLayout()
        those.setHorizontalSpacing(12)
        those.setVerticalSpacing(8)
        for n, name in enumerate(NIGHT_UPGRADES):
            those.addWidget(self._field(name), n // 2, n % 2)
        walls.box.addLayout(those)
        walls.box.addLayout(self._field("builder_walls_keep"))
        walls.box.addWidget(label("One builder always stays free, and so does the Battle Machine, to fight. The bot never upgrades the Builder Hall and never "
                                  "spends gems.", "caption", True))
        return self._panels((walls, self._stop("builder_stop_gold"), self._schedule(True)),
                            "The bot attacks with the army that is loaded, all around the base. It uses the hero's ability and 4x speed, and "
                            "empties the mines and the elixir cart.")

    @staticmethod
    def _panels(those, says: str) -> QWidget:
        """A page of panels, two beside each other, and what else there is to know."""
        page = QWidget()
        grid = QGridLayout(page)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(12)
        for n, one in enumerate(those):
            one.box.addStretch()
            grid.addWidget(one, n // 2, n % 2)
        rows = (len(those) + 1) // 2
        grid.addWidget(label(says, "muted", True), rows, 0, 1, 2)
        grid.setRowStretch(rows + 1, 1)
        for n in (0, 1):
            grid.setColumnStretch(n, 1)
        return page

    # An account has one schedule, and one way to stop and to go on. Both bases show them.
    def _schedule(self, builder: bool) -> Panel:
        panel, row, button = Panel(accent=CYAN), QHBoxLayout(), Button("Change the schedule")
        panel.box.addWidget(label("SCHEDULE", "heading"))
        self.plans[builder] = label("", "", True), label("", "caption", True)
        for one in self.plans[builder]:
            panel.box.addWidget(one)
        panel.box.addWidget(self._field("auto"))
        button.clicked.connect(self.planned)
        row.addWidget(button)
        row.addStretch()
        panel.box.addLayout(row)
        return panel

    def _stop(self, full: str) -> Panel:
        """`full`: the setting for the storages of this base."""
        stop = Panel(accent=CYAN)
        stop.box.addWidget(label("WHEN TO STOP", "heading"))
        stop.box.addLayout(beside(self._field("max_minutes"), self._field(full)))
        for name in ("stop_walls", "resume_minutes"):
            stop.box.addWidget(self._field(name))
        return stop

    # --- what the player does ----------------------------------------------------------------------------------
    @property
    def builder(self) -> bool:
        """The page shows the Builder Base, and so has its colours."""
        return self.bases.builder()

    @property
    def tabs(self) -> Segments:
        """Those of the base that is shown."""
        return self.rows[self.builder]

    def _arrange(self) -> None:
        for builder, row in self.rows.items():
            row.setVisible(builder == self.builder)
        self.pages.setCurrentWidget(self.leaves[self.builder, self.tabs.get()])

    def _turn(self) -> None:
        self._arrange()
        self.changed.emit()

    def open_tab(self, name: str, builder: bool | None = None) -> None:
        """A page by its name, of this base or of the one that is shown. The first one opens for the base where the bot is."""
        if name == TABS[0] and builder is None:
            builder = self.farm.there
        if builder is not None:
            self.bases.put(builder)
        self.tabs.put(name)
        self._turn()

    def _changed(self, name: str, made) -> None:
        self.farm.use(**SETTINGS[name].sets(made.get()))
        for other, one in self.shared:
            if other == name and one is not made and one.get() != made.get():
                one.put(made.get())
        self.edition = self.farm.edition
        self.changed.emit()

    def _use_limit(self) -> None:
        limit = self.better.property("limit")
        self.farm.use(**SETTINGS["min_gold"].sets(limit))
        self.changed.emit()

    def toggle(self) -> None:
        """Start farming in the base that is shown here, or stop it."""
        if self.farm.session.busy:
            self.farm.stop()
        else:
            self.farm.use(builder="only" if self.builder else "never")
            self.farm.start()
        self.changed.emit()

    # --- what it shows -----------------------------------------------------------------------------------------
    def load(self) -> None:
        """The settings of the account, if any has changed since they were written into the fields."""
        if self.edition != self.farm.edition:
            self.edition = self.farm.edition
            for name, one in self.shared:
                value = SETTINGS[name].of(self.farm.cfg)
                if one.get() != value:
                    one.put(value)

    def refresh(self) -> None:
        farm, mode = self.farm, self.farm.mode
        self.load()
        if farm.there != self.was_there:                # the page goes along with the bot, but not while the player sets something
            self.was_there = farm.there
            if self.tabs.get() == TABS[0]:
                self.bases.put(farm.there)
                self._arrange()
        self.light.show_state(farm.light())
        self.title.setText(farm.name.upper())
        self.status.setText(" \u00b7 ".join(part for part in (farm.level.capitalize(), farm.says()) if part))
        self._offer(farm.models())
        self.start.setText({"starting": "Stop", "running": "Stop", "stopping": "Stopping"}.get(mode, "Start farming"))
        self.start.setEnabled(mode not in ("checking", "stopping"))
        self.start.set_kind("stop" if farm.farming else "main")
        self.check.setVisible(not farm.farming)
        self.check.setEnabled(mode == "idle")
        self.soon.setVisible(farm.farming)
        self.soon.setEnabled(mode == "running")
        with QSignalBlocker(self.soon):
            self.soon.setChecked(farm.farming and farm.session.last_one)
        now = farm.results()
        for name in ("gold", "elixir", "dark", "attacks", "skipped", "walls_built"):
            self.stats[name].setText(f"{now[name]:,}")
        self.stats["an_hour"].setText(short(now["an_hour"]))
        self.stats["time"].setText(clock(now["seconds"]))
        self.dashboard.show_held(farm.held())
        forge = farm.forge()
        self.dashboard.refresh(forge)
        self.bases.home.show_words(f"{now["attacks"]:,} attacks, {short(now["gold"] + now["elixir"])} loot" if now["attacks"] else
                                   "The bot is in the other base" if farm.farming and farm.there else "No attack yet")
        self.bases.forge.show_words(f"{forge["attacks"]:,} attacks, {forge["percent"]:.0f}% destroyed" if forge["attacks"] else
                                    "The bot is in the other base" if farm.farming and not farm.there else "No attack yet")
        self.walls.setText(farm.walls())
        self.walls.setVisible(bool(self.walls.text()))
        self.jobs.setText("The builders work on: " * bool(farm.jobs()) + ", ".join(f"{name} {lasting(left)}" for name, left in farm.jobs()))
        self.jobs.setVisible(bool(self.jobs.text()))
        self.did.setVisible(bool(self.jobs.text()) or self.upgraded.rowCount() > 0)
        ends = farm.ends()
        self.meter.show_done(ends[0] if ends else 0)
        self.left.setText(f"{clock(ends[1])} left" if ends else "No time limit" if farm.farming else farm.period())
        self.meter.setVisible(ends is not None)
        self.left.setVisible(bool(self.left.text()))
        times = "\n".join(map(says, farm.cfg.plan)) or "This account plays only when you press Start."
        for those in self.plans.values():
            for one, text in zip(those, (times, self._next())):
                one.setText(text)
                one.setVisible(bool(text))

    def _offer(self, models) -> None:
        """A button for each account whose settings this one could take."""
        names = [name for name, _ in models]
        if names == self.offered:
            return
        self.offered = names
        clear(self.models)
        for name in names[:4]:
            button = Button(name)
            button.setToolTip(f"Take all settings of {name}. You can change each of them afterwards.")
            button.clicked.connect(lambda _=False, name=name: self._take(name))
            self.models.addWidget(button)
        self.models.addStretch()
        self.offer.setVisible(bool(names))

    def _take(self, name: str) -> None:
        if cfg := dict(self.farm.models()).get(name):
            self.farm.copy_from(cfg)
            self.changed.emit()

    def show_picture(self) -> None:
        for view in (self.view, self.dashboard.view):
            view.show_frame(*self.farm.picture(), keep=self.farm.session.busy)

    def _next(self) -> str:
        """What comes next, the stop of this run or the start of the next one."""
        farm, due = self.farm, self.farm.next_start()
        stops = farm.session.busy and farm.ends()
        text = f"This run stops on {minute_of(time.time() + stops[1])}, after the battle that is on. " if stops else ""
        if not due:
            return text.strip()
        return f"{text}Next run {soon(due[0])}, in {PLACES[due[1]]}." + \
            " Leave the app and the game open." * (not farm.session.busy)

    def show_limits(self, runs) -> None:
        """Whether other limits would bring more, by the bases that the bot has seen lately."""
        cfg, whose = self.farm.cfg, self.farm.account and self.farm.account.number
        known = sum(len(run.seen) for run in runs), whose, cfg.min_gold, cfg.min_elixir, cfg.loot_rule
        if known == self.weighed:
            return
        self.weighed, found = known, self.farm.better_limits(runs)
        self.advice.setVisible(found is not None)
        self.better.setVisible(False)
        if found:
            learned, limit, most = found
            brings = learned.an_hour(cfg.min_gold, cfg.min_elixir, cfg.loot_rule)
            better = most > brings * WORTH
            self.advice.setText(f"By the last {len(learned.bases)} bases, this brings about {amount(brings)} an hour"
                                + (f", and {limit:,} would bring {amount(most)}." if better else ". It fits well."))
            self.better.setVisible(better)
            self.better.setText(f"Set it to {limit:,}")
            self.better.setProperty("limit", limit)

    def show_upgrades(self, runs) -> None:
        own = self.farm.account and self.farm.account.number
        done = [one for run in runs for number, start, end in run.parts() for one in run.upgrades
                if start <= one[0] < end and (own is None or number in (None, own))]
        if (own, len(done)) == self.told:
            return
        self.told = own, len(done)
        self.upgraded.setVisible(bool(done))
        self.did.setVisible(bool(done) or bool(self.jobs.text()))
        fill(self.upgraded, [(lately(at), what, paid) for at, what, paid, _ in reversed(done[-SHOWN:])])

    def add_news(self, news) -> None:
        for at, message in news:
            for feed in (self.activity, self.dashboard.feed):
                feed.appendPlainText(f"{at}   {message}")
