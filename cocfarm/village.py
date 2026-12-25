"""The pages of one account: the game as it looks now, and everything that can be set for this account and for no other."""
import time

from PySide6.QtCore import QPointF, QRectF, QSignalBlocker, Qt, Signal
from PySide6.QtGui import QImage, QPainter, QPen
from PySide6.QtWidgets import (QGridLayout, QHBoxLayout, QHeaderView, QPlainTextEdit, QPushButton, QScrollArea, QSizePolicy, QStackedWidget,
                               QVBoxLayout, QWidget)

from .dates import DAY, lately, minute_of
from .farm import HOUR, Farm, lasting
from .fields import UPGRADES, OnOff, Order, Segments, beside, field, named
from .forge import Bases, Dashboard
from .history import amount
from .look import (AMBER, CYAN, DARK, ELIXIR, GOLD, INK, MAGENTA, MUTED, VIOLET, Button, Light, Line, Meter, Panel, clear, colour,
                   cut, dress, figures, label, rule, titles)
from .plots import clock, fill, short, table

TABS = "Live", "Attack", "Upgrades", "Time"      # of the home village
NIGHT_TABS = "Dashboard", "Attack", "Upgrades", "Time"      # of the Builder Base
WATCHED = TABS[0], NIGHT_TABS[0]                # where the game is shown as it looks now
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
    """`changed` is emitted after the player has changed a setting here."""
    changed = Signal()

    def __init__(self, farm: Farm):
        super().__init__()
        self.farm, self.edition, self.fields, self.kept = farm, -1, {}, {}
        self.weighed = self.told = self.was_there = None
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(12)
        outer.addLayout(self._header())
        self.bases = Bases()
        self.bases.edited.connect(self._turn)
        outer.addWidget(self.bases)
        self.rows = {builder: Segments([(name, name) for name in names], "Pages of this account")
                     for builder, names in ((False, TABS), (True, NIGHT_TABS))}
        for builder, row in self.rows.items():
            row.put((NIGHT_TABS if builder else TABS)[0])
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
        made = ((self._live(), self._attack(), rolled(self._upgrades()), self._time()),
                (self.dashboard, self._night_attack(), self._night_upgrades(), self._night_time()))
        self.leaves = {(builder, name): page for builder, names in ((False, TABS), (True, NIGHT_TABS))
                       for name, page in zip(names, made[builder])}
        for page in self.leaves.values():
            self.pages.addWidget(page)
        outer.addWidget(self.pages, 1)
        for name, one in self.fields.items():
            one.edited.connect(lambda name=name: self._changed(name))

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
        box.addWidget(frame, 1)
        return page

    @staticmethod
    def _feed(empty: str) -> Feed:
        made = Feed(1000)
        made.setAccessibleName("Activity")
        made.setPlaceholderText(empty)
        return made

    def _field(self, name: str, title: str = ""):
        """The field for this setting, with its name above it, or beside it if it is a switch."""
        made = self.fields[name] = field(name)
        return made if isinstance(made, OnOff) else named(made, title)

    def _attack(self) -> QWidget:
        page = QWidget()
        grid = QGridLayout(page)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(12)

        bases = Panel(accent=GOLD)
        bases.box.addWidget(label("ATTACK A BASE WHEN IT HAS", "heading"))
        bases.box.addLayout(beside(self._field("min_gold", "Gold, at least"), self._field("min_elixir", "Elixir, at least")))
        bases.box.addLayout(self._field("loot_rule", "Enough is"))
        self.advice, self.better = label("", "caption", True), QPushButton("", objectName="link")
        self.better.setCursor(Qt.CursorShape.PointingHandCursor)
        self.better.clicked.connect(self._use_limit)
        bases.box.addWidget(self.advice)
        bases.box.addWidget(self.better)
        bases.box.addStretch()

        battle = Panel(accent=CYAN)
        battle.box.addWidget(label("IN THE BATTLE", "heading"))
        battle.box.addWidget(label("The bot uses the army that is loaded in the game.", "muted", True))
        battle.box.addLayout(self._field("deploy", "Drop troops on"))
        battle.box.addWidget(self._field("spells"))
        battle.box.addLayout(self._field("hero_ability_seconds", "Use hero abilities after"))
        battle.box.addStretch()

        end = Panel()
        end.box.addWidget(label("END OF A BATTLE", "heading"))
        end.box.addWidget(self._field("end_early"))
        end.box.addLayout(self._field("end_when_idle_seconds", "End it when nothing is destroyed for"))
        end.box.addStretch()

        between = Panel()
        between.box.addWidget(label("BETWEEN ATTACKS", "heading"))
        between.box.addWidget(self._field("collect"))
        between.box.addLayout(self._field("request_minutes", "Ask the clan for troops, at most every"))
        between.box.addLayout(self._field("max_skips", "Stop after skipping this many bases in a row"))
        between.box.addStretch()

        for n, one in enumerate((bases, battle, end, between)):
            grid.addWidget(one, n // 2, n % 2)
        grid.setRowStretch(2, 1)
        for n in (0, 1):
            grid.setColumnStretch(n, 1)
        return page

    def _upgrades(self) -> QWidget:
        page = QWidget()
        row = QHBoxLayout(page)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(12)
        left, right = QVBoxLayout(), QVBoxLayout()

        first = Panel(accent=CYAN)
        first.box.addWidget(label("WHAT THE LOOT GOES INTO", "heading"))
        first.box.addWidget(label("Between two attacks, the bot goes down this list and starts what it can pay for. It never "
                                  "spends gems.", "muted", True))
        switches = {name: self._field(name) for name in UPGRADES}
        self.fields["order"] = Order(switches)
        first.box.addWidget(self.fields["order"])
        first.box.addLayout(self._field("first", "In each of these, start with"))
        self.fields["first"].setToolTip("The names as the game writes them, with commas between them. The bot waits until it can "
                                        "pay for them. Walls have no names: the cheapest ones come first.")
        first.box.addWidget(rule())
        first.box.addWidget(self._field("equipment"))
        says = label("It needs no builder and no loot, so it has no place in the list.", "caption", True)
        says.setContentsMargins(47, 0, 0, 0)
        first.box.addWidget(says)
        first.box.addStretch()

        crew = Panel()
        crew.box.addWidget(label("BUILDERS AND STORAGES", "heading"))
        crew.box.addLayout(beside(self._field("builders_free", "Builders always free"),
                                  self._field("heroes_at_once", "Heroes at a time, at most")))
        crew.box.addWidget(self._field("last_builder"))
        crew.box.addWidget(label("Heroes, laboratory, buildings and pets leave at least", "caption", True))
        crew.box.addLayout(beside(self._field("upgrades_keep", "Gold and elixir"), self._field("dark_keep", "Dark elixir")))
        self.fields["builders_free"].setToolTip("Walls may take these all the same: they need a builder only for a moment")
        walls = Panel(accent=GOLD)
        walls.box.addWidget(label("WALLS", "heading"))
        walls.box.addLayout(self._field("walls_with", "Pay for them with"))
        walls.box.addLayout(self._field("walls_keep", "Leave at least this much gold and elixir"))
        walls.box.addWidget(label("It waits until it can buy four at once, which saves time. 100,000 gold always stay, whatever is "
                                  "set here: the game takes some for each search.", "caption", True))
        did = Panel(4)
        did.box.addWidget(label("UPGRADES SO FAR", "heading"))
        self.jobs = label("", "caption", True)
        did.box.addWidget(self.jobs)
        self.none_yet = label("When the bot starts an upgrade, it is listed here.", "muted", True)
        did.box.addWidget(self.none_yet)
        self.upgraded = table("Upgrades so far", ("When", "Upgrade", "Paid"), ())
        self.upgraded.horizontalHeader().setVisible(False)
        self.upgraded.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.upgraded.setMinimumHeight(40)
        did.box.addWidget(self.upgraded, 1)
        did.box.addStretch()
        for box, those in ((left, (first,)), (right, (crew, walls, did))):
            box.setSpacing(12)
            for one in those:
                box.addWidget(one, 1 if one in (first, did) else 0)
        row.addLayout(left, 1)
        row.addLayout(right, 1)
        return page

    @staticmethod
    def _panels(those) -> QWidget:
        """A page of panels, two beside each other."""
        page = QWidget()
        grid = QGridLayout(page)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(12)
        for n, one in enumerate(those):
            one.box.addStretch()
            grid.addWidget(one, n // 2, n % 2)
        grid.setRowStretch((len(those) + 1) // 2, 1)
        for n in (0, 1):
            grid.setColumnStretch(n, 1)
        return page

    def _night_attack(self) -> QWidget:
        when = Panel(accent=CYAN)
        when.box.addWidget(label("ATTACK IN THE BUILDER BASE", "heading"))
        when.box.addLayout(self._field("builder", "When"))
        when.box.addWidget(label("Now and then: the bot takes the boat between two attacks in the village, and comes back.", "caption", True))
        when.box.addLayout(beside(self._field("builder_attacks", "Attacks in one visit"),
                                  self._field("builder_hours", "Hours to the next visit")))
        when.box.addWidget(self._field("builder_bonus"))

        army = Panel(accent=MAGENTA)
        army.box.addWidget(label("ARMY", "heading"))
        army.box.addWidget(label("The bot uses the army that is loaded there. On the first base the hero comes last, on the second "
                                 "one first.", "muted", True))
        army.box.addLayout(self._field("builder_deploy", "Drop troops on"))
        army.box.addWidget(self._field("builder_pekka"))
        army.box.addWidget(label("With any other army it finishes the battle that has begun, starts no new one and tells you.", "caption",
                                 True))

        battle = Panel(accent=CYAN)
        battle.box.addWidget(label("IN THE BATTLE", "heading"))
        for name in ("builder_ability", "builder_fast"):
            battle.box.addWidget(self._field(name))
        battle.box.addLayout(self._field("builder_idle", "End it when nothing is destroyed for"))

        between = Panel()
        between.box.addWidget(label("BETWEEN ATTACKS", "heading"))
        for name in ("builder_cart", "builder_collect"):
            between.box.addWidget(self._field(name))
        return self._panels((when, army, battle, between))

    def _night_upgrades(self) -> QWidget:
        walls = Panel(accent=GOLD)
        walls.box.addWidget(label("WALLS", "heading"))
        walls.box.addWidget(self._field("builder_walls"))
        walls.box.addLayout(self._field("builder_walls_with", "Pay for them with"))
        walls.box.addLayout(self._field("builder_walls_keep", "Leave at least this much gold and elixir"))
        walls.box.addWidget(label("Between two attacks, the bot buys as many as it can pay for. It never spends gems and never touches "
                                  "the Builder Hall.", "caption", True))

        so_far = Panel()
        so_far.box.addWidget(label("THIS RUN", "heading"))
        self.nights = label("", "muted", True)
        so_far.box.addWidget(self.nights)
        return self._panels((walls, so_far))

    def _night_time(self) -> QWidget:
        visit = Panel(accent=CYAN)
        visit.box.addWidget(label("ONE VISIT", "heading"))
        visit.box.addLayout(self._field("builder_minutes", "Stop after"))
        visit.box.addWidget(label("You can type 2h, or 1h 30m. With \u201cOnly there\u201d, the run ends then.", "caption", True))

        day = Panel(accent=CYAN)
        day.box.addWidget(label("TIME OF DAY", "heading"))
        day.box.addWidget(self._field("builder_daily"))
        day.box.addLayout(beside(self._field("builder_from", "From"), self._field("builder_until", "Until")))
        day.box.addWidget(label("For visits from the village: \u201cNow and then\u201d.", "caption", True))

        full = Panel()
        full.box.addWidget(label("FULL STORAGES", "heading"))
        full.box.addWidget(self._field("builder_full"))
        full.box.addWidget(label("Or stop when both have reached", "caption", True))
        full.box.addLayout(beside(self._field("builder_stop_gold", "Gold"), self._field("builder_stop_elixir", "Elixir")))

        whole = Panel()
        whole.box.addWidget(label("THE WHOLE ACCOUNT", "heading"))
        whole.box.addWidget(label("The daily start and stop, the time limit of a run, and what happens after another device was used count "
                                  "for both bases.", "muted", True))
        there = QPushButton("Open the times of this account", objectName="link")
        there.setCursor(Qt.CursorShape.PointingHandCursor)
        there.clicked.connect(lambda: self.open_tab("Time", builder=False))
        whole.box.addWidget(there)
        return self._panels((visit, day, full, whole))

    def _time(self) -> QWidget:
        page = QWidget()
        grid = QGridLayout(page)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(12)

        limit = Panel(accent=CYAN)
        limit.box.addWidget(label("ONE RUN", "heading"))
        limit.box.addLayout(beside(self._field("max_minutes", "Stop after"), self._field("max_attacks", "Or after so many attacks")))
        limit.box.addWidget(label("You can type 6h, or 6h 30m.", "caption", True))
        limit.box.addWidget(self._field("stop_walls"))
        limit.box.addStretch()

        daily = Panel(accent=CYAN)
        daily.box.addWidget(label("EVERY DAY", "heading"))
        daily.box.addLayout(beside(self._pair("daily", "daily_at"), self._pair("daily_stop", "daily_until")))
        self.plan = label("", "caption", True)
        daily.box.addWidget(self.plan)
        daily.box.addStretch()

        full = Panel()
        full.box.addWidget(label("FULL STORAGES", "heading"))
        full.box.addWidget(label("Stop when both have reached", "caption", True))
        full.box.addLayout(beside(self._field("stop_at_gold", "Gold"), self._field("stop_at_elixir", "Elixir")))
        full.box.addWidget(self._field("rest_full"))
        full.box.addStretch()

        away = Panel()
        away.box.addWidget(label("WHILE YOU ARE AWAY", "heading"))
        away.box.addLayout(self._field("resume_minutes", "If you play on another device, go on here after"))
        for name in ("keep_trying", "reports"):
            away.box.addWidget(self._field(name))
        away.box.addStretch()

        for n, one in enumerate((limit, daily, full, away)):
            grid.addWidget(one, n // 2, n % 2)
        grid.setRowStretch(2, 1)
        for n in (0, 1):
            grid.setColumnStretch(n, 1)
        return page

    def _pair(self, switch: str, at: str) -> QVBoxLayout:
        """A switch with the time of day that belongs to it."""
        box = QVBoxLayout()
        box.setSpacing(5)
        for name in (switch, at):
            self.fields[name] = field(name)
            box.addWidget(self.fields[name])
        return box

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
        """A page by its name, of this base or of the one that is shown. The first one of a base opens where the bot is."""
        if name in WATCHED and builder is None:
            builder = self.farm.there
            name = WATCHED[builder]
        if builder is not None:
            self.bases.put(builder)
        self.tabs.put(name)
        self._turn()

    def _changed(self, name: str) -> None:
        self.farm.use(**{name: self.fields[name].get()})
        self.edition = self.farm.edition
        self.changed.emit()

    def _use_limit(self) -> None:
        limit = self.better.property("limit")
        self.farm.use(min_gold=limit, min_elixir=limit)
        self.changed.emit()

    def toggle(self) -> None:
        """Start or stop farming in this window of the game."""
        (self.farm.stop if self.farm.session.busy else self.farm.start)()
        self.changed.emit()

    # --- what it shows -----------------------------------------------------------------------------------------
    def load(self) -> None:
        """The settings of the account, if any has changed since they were written into the fields."""
        if self.edition != self.farm.edition:
            self.edition = self.farm.edition
            for name, one in self.fields.items():
                value = getattr(self.farm.cfg, name)
                if one.get() != value:
                    one.put(value)

    def refresh(self) -> None:
        farm, mode = self.farm, self.farm.mode
        self.load()
        if farm.there != self.was_there:                # the page goes along with the bot, but not while the player sets something
            self.was_there = farm.there
            if self.tabs.get() in WATCHED:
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
        self.nights.setText(farm.nights())
        forge = farm.forge()
        self.dashboard.refresh(forge)
        self.bases.home.show_words(f"{now["attacks"]:,} attacks, {short(now["gold"] + now["elixir"])} loot" if now["attacks"] else
                                   "The bot does not farm here" if farm.cfg.builder == "only" else "No attack yet")
        self.bases.forge.show_words(f"{forge["attacks"]:,} attacks, {forge["percent"]:.0f}% destroyed" if forge["attacks"] else
                                    "The bot does not go there" if farm.cfg.builder == "never" else "No attack yet")
        self.walls.setText(farm.walls())
        self.walls.setVisible(bool(self.walls.text()))
        self.jobs.setText("The builders work on: " * bool(farm.jobs()) + ", ".join(f"{name} {lasting(left)}" for name, left in farm.jobs()))
        self.jobs.setVisible(bool(self.jobs.text()))
        ends = farm.ends()
        self.meter.show_done(ends[0] if ends else 0)
        self.left.setText(f"{clock(ends[1])} left" if ends else "No time limit" if farm.farming else farm.period())
        self.meter.setVisible(ends is not None)
        self.left.setVisible(bool(self.left.text()))
        self.plan.setText(self._plans())
        self.plan.setVisible(bool(self.plan.text()))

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

    def _plans(self) -> str:
        """What comes next, the stop of this run or the start of the next one."""
        farm = self.farm
        due, until, limit = farm.due, farm.session.until, farm.cfg.max_minutes * 60
        if not due and not until:
            return ""
        if farm.session.busy:
            ends = farm.ends()
            text = f"Stops on {minute_of(time.time() + ends[1])}, after the battle that is on." if ends else ""
            return (text + (f" Next run on {minute_of(due)}." if due else "")).strip()
        if not due:
            return "If it is farming then, it stops after the battle that is on."
        until = until and until + DAY * (until < due)               # the run that it ends is still to come
        text = f"Next run: {minute_of(due)}{f" to {minute_of(until)}" if until else ""}. Leave the app and the game open."
        return text + (" The time limit does not end it earlier." if until and 0 < limit < until - due else "")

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
                                + (f", and {limit:,} of each would bring {amount(most)}." if better else ". It fits well."))
            self.better.setVisible(better)
            self.better.setText(f"Set both to {limit:,}")
            self.better.setProperty("limit", limit)

    def show_upgrades(self, runs) -> None:
        own = self.farm.account and self.farm.account.number
        done = [one for run in runs for number, start, end in run.parts() for one in run.upgrades
                if start <= one[0] < end and (own is None or number in (None, own))]
        if (own, len(done)) == self.told:
            return
        self.told = own, len(done)
        self.none_yet.setVisible(not done)
        self.upgraded.setVisible(bool(done))
        fill(self.upgraded, [(lately(at), what, paid) for at, what, paid, _ in reversed(done[-SHOWN:])])

    def add_news(self, news) -> None:
        for at, message in news:
            for feed in (self.activity, self.dashboard.feed):
                feed.appendPlainText(f"{at}   {message}")
