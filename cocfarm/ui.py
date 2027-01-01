"""The application window: the way to all pages on the left, the page on the right."""
import re
import sys
import time
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

from PySide6.QtCore import QEvent, QLocale, QRect, QRectF, QSize, Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QFont, QIcon, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import (QApplication, QButtonGroup, QFrame, QGridLayout, QHBoxLayout, QLineEdit, QMainWindow,
                               QMessageBox, QPushButton, QSizePolicy, QStackedWidget, QVBoxLayout, QWidget)

from . import NAME, VERSION, anywhere, history, phone, reports, schedule, story, update
from .about import About
from .accounts import Account
from .board import Board, free_quarter
from .bot import ENOUGH
from .config import DATA, App, Config, bring_along
from . import comeback
from .control import Control, Table
from .dates import DAY
from .farm import HOUR, Farm, coming
from .fields import REPORTS as REPORTED, OnOff
from .forge import dye
from .look import (CYAN, DIM, FORGE, HOME, INK, LILAC, MAGENTA, MUTED, STYLE, VIOLET, Backdrop, Button, ByKey, Light, Panel, clear, colour,
                   cut, dress, label, load_fonts, rule, titles)
from .online import Online
from .past import Life, Past, head
from .planner import Planner, Player
from .plots import short
from .remote import Remote
from .session import SENDING, Session, areas, hand_out, open_windows, stay_awake
from .village import TABS, Village

ICON = Path(__file__).with_name("icon.ico")
CONTROL, PLAN, EVERY, HISTORY, LIFETIME = "Control", "Schedule", "All settings", "History", "Lifetime"
REPORTS, PHONE, WEB, APP = "Reports", "Phone", "Web", "App"
CLOSING = 5             # seconds at most until the app is closed: the last report may still be on its way
AGAIN = 10                                      # seconds until the next try, if another program has the port of the page Web
AWAY = 1                                        # seconds from one picture to the next for a browser somewhere else
PICTURES = 10                                   # of the game in a second, of all accounts together
MOST = 4                                        # accounts at once
SETTLED = 3000                                  # milliseconds until it is clear that a new version works
SOON = 120                                      # seconds: no new version if an account starts by itself before that
SEARCH, LOOK = 2, 10                            # seconds from one search for windows of the game to the next, and from one
                                                # look for the name of the account in them to the next


class Way(ByKey, QPushButton):
    """A line on the left that leads to a page. With a `light`, it is an account. Its second line says what the bot does there
    and what it has brought so far, the loot in short on the right."""

    def __init__(self, text: str, light: Light | None = None):
        super().__init__(text, checkable=True)
        self.light, self.says, self.loot = light, "", ""
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        if light:
            light.setParent(self)

    def sizeHint(self) -> QSize:
        return QSize(150, 50 if self.light else 34)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self.light:
            self.light.move(4, (self.height() - self.light.height()) // 2)

    def paintEvent(self, _) -> None:
        dress(self)
        p, on, over = QPainter(self), self.isChecked(), self.underMouse()
        area = QRectF(self.rect())
        if on or over:
            fill = QLinearGradient(0, 0, area.width(), 0)
            fill.setColorAt(0, colour(VIOLET, 0.42 if on else 0.18))
            fill.setColorAt(1, colour(VIOLET, 0))
            p.fillRect(area, fill)
        if on:
            p.fillRect(QRectF(0, 0, 2, area.height()), colour(CYAN))
        if self.ringed():
            p.setPen(QPen(colour(CYAN, 0.7), 1, Qt.PenStyle.DotLine))
            p.drawRect(area.adjusted(3, 2, -3, -3))
        first = self.text().partition("\n")[0]
        room = area.adjusted(34 if self.light else 16, 0, -10, 0)
        p.setPen(colour("#FFFFFF" if on else INK if self.light or over else MUTED))
        p.setFont(titles(13, 600, 0.4 if self.light else 1.1))
        words = p.fontMetrics().elidedText(first.rpartition(", level")[0] or first, Qt.TextElideMode.ElideRight, int(room.width()))
        if not self.light:
            p.drawText(room, Qt.AlignmentFlag.AlignVCenter, words.upper())
            return
        p.drawText(room.adjusted(0, 8, 0, 0), Qt.AlignmentFlag.AlignTop, words)
        small, below = QFont(self.font()), room.adjusted(0, 0, 0, -9)
        small.setPixelSize(12)
        p.setFont(titles(12, 600))
        p.setPen(colour(CYAN if on or over else LILAC))
        p.drawText(below, Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignRight, self.loot)
        free = room.width() - (p.fontMetrics().horizontalAdvance(self.loot) + 8 if self.loot else 0)
        p.setFont(small)
        p.setPen(colour(MUTED))
        p.drawText(below, Qt.AlignmentFlag.AlignBottom,
                   p.fontMetrics().elidedText(self.says, Qt.TextElideMode.ElideRight, int(free)))


class Logo(QWidget):
    """The name of the app, with light behind it."""

    def __init__(self):
        super().__init__()
        self.setFixedHeight(66)
        self.setAccessibleName(f"{NAME} {VERSION}")
        self.icon = QIcon(str(ICON)).pixmap(64, 64)

    def paintEvent(self, _) -> None:
        dress(self)
        p, frame = QPainter(self), cut(QRectF(14.5, 13.5, 37, 37), 8)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        p.save()
        p.setClipPath(frame)
        p.drawPixmap(QRect(14, 13, 38, 38), self.icon)
        p.restore()
        p.setPen(QPen(colour(VIOLET, 0.8), 1))
        p.drawPath(frame)
        first, _, last = NAME.upper().partition(" ")
        p.setFont(titles(16, 700, 2.2))
        for text, y, ink in ((first, 12, INK), (last, 29, LILAC)):
            p.setPen(colour(ink))
            p.drawText(QRectF(60, y, self.width() - 60, 18), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, text)
        p.setFont(titles(10, 500, 1))
        p.setPen(colour(DIM))
        p.drawText(QRectF(60, 47, self.width() - 60, 14), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, f"VERSION {VERSION}")


class Side(QFrame):
    """The left side of the window."""

    def paintEvent(self, _) -> None:
        dress(self)
        p = QPainter(self)
        p.fillRect(self.rect(), colour("#0A0618", 0.72))
        edge = QLinearGradient(0, 0, 0, self.height())
        for part, name, much in ((0, MAGENTA, 0.8), (0.4, VIOLET, 0.6), (1, CYAN, 0.25)):
            edge.setColorAt(part, colour(name, much))
        p.fillRect(QRectF(self.width() - 1, 0, 1, self.height()), edge)


class Window(QMainWindow):
    """`windows()` returns the windows of the game that are open, with their titles. In each of them is an account, with pages
    and settings of its own. `cfg`: the settings for the first one, for as long as nobody knows which account it is."""

    def __init__(self, session: Session, cfg: Config, app: App | None = None, problem: str = "", windows=open_windows, updater=None):
        super().__init__()
        self.app, self.windows, self.searched = app or App(), windows, 0.0
        self.updater = updater or update.Updater(DATA / "update")
        self.asked, self.going = [], {}                 # those that stop for a new version, and those that go on after it
        self.changing = False                           # it closes for a new version
        self.dues, self.late = {}, ""                   # when accounts are to start whose game is not open, and what was said then
        self.setWindowTitle(f"{NAME} {VERSION}")
        self.setWindowIcon(QIcon(str(ICON)))
        self.resize(1000, 860)
        self.history, self.told = history.History(DATA / "log.txt", session.accounts.same), None
        self.farms: list[Farm] = []
        self.villages, self.ways = {}, {}               # the pages of each account, and the way to them

        root, self.dyed = Backdrop(), False
        self.root = root
        self.setCentralWidget(root)
        self.board = Board(self.farms)
        self.board.closed.connect(lambda: self.change_size(False))
        outer = QHBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        self.pages, self.choice = QStackedWidget(), QButtonGroup(self)
        self.control, self.table, self.past, self.life = Control(self.farms), Table(self.farms), Past(), Life()
        self.planner = Planner(self._players, self._keep_plan, self._let)
        self.remote, self.phone, self.about = Remote(self.app), None, About(self.app, self.updater)
        self.online, self.server, self.tunnel, self.away, self.opened = Online(self.app), None, None, "", 0.0
        self.awake = None                           # whether the PC was asked not to go to sleep
        self.desk = anywhere.Desk(self.farms, self._changed, self._new_version, lambda: self.updater.says, self.planner)
        for page in (self.control, self.planner, self.table, self.past, self.life, self._reports_page(), self.remote, self.online, self.about):
            self.pages.addWidget(page)
        self.whole = self._side(), QWidget()
        inside = QVBoxLayout(self.whole[1])
        inside.setContentsMargins(18, 14, 18, 16)
        inside.addWidget(self.pages)
        outer.addWidget(self.whole[0])
        outer.addWidget(self.whole[1], 1)
        outer.addWidget(self.board, 1)
        self._show_parts()
        self._connect()
        self.farm = Farm(session, cfg, self._address)
        self._add(self.farm)
        self._listen()
        self._open_up()
        if problem:
            session.log(problem)
        self.go(CONTROL)

        self.timer, self.eye = QTimer(self, interval=200), QTimer(self, interval=1000 // PICTURES)
        self.timer.timeout.connect(self.refresh)
        self.eye.timeout.connect(self._show_pictures)
        self.timer.start()
        self.eye.start()
        self.refresh()

    # --- building ----------------------------------------------------------------------------------------------
    def _side(self) -> Side:
        side = Side()
        side.setFixedWidth(184)
        box = QVBoxLayout(side)
        box.setContentsMargins(0, 4, 1, 10)
        box.setSpacing(2)
        box.addWidget(Logo())
        self.accounts_box = QVBoxLayout()
        self.accounts_box.setSpacing(2)
        for text in (CONTROL, PLAN, EVERY, None, HISTORY, LIFETIME, REPORTS, PHONE, WEB, APP):
            if text:
                self.ways[text] = Way(text)
                self.choice.addButton(self.ways[text])
                box.addWidget(self.ways[text])
                continue
            for name in ("ACCOUNTS", "ALL TIME"):
                tag = label(name, "tag")
                tag.setContentsMargins(16, 14, 0, 4)
                box.addWidget(tag)
                if name == "ACCOUNTS":
                    box.addLayout(self.accounts_box)
        box.addStretch()
        smaller = Button("Small window")
        smaller.setToolTip("Big numbers that can be read from far away, or on a phone in a stream of this screen")
        smaller.clicked.connect(lambda: self.change_size(True))
        line = QHBoxLayout()
        line.setContentsMargins(14, 0, 14, 8)
        line.addWidget(smaller)
        box.addLayout(line)
        hint = label("F8 stops all bots from\nanywhere", "caption")
        hint.setContentsMargins(16, 0, 6, 4)
        box.addWidget(hint)
        return side

    def _connect(self) -> None:
        pages = {CONTROL: self.control, PLAN: self.planner, EVERY: self.table, HISTORY: self.past, LIFETIME: self.life,
                 REPORTS: self.reports_page, PHONE: self.remote, WEB: self.online, APP: self.about}
        for name, page in pages.items():
            self.ways[name].toggled.connect(lambda on, page=page: on and self._show(page))
        self.control.opened.connect(self.go)
        self.table.changed.connect(self._changed)
        self.planner.changed.connect(self._changed)
        for picker in (self.past.period.edited, self.past.whose.chosen, self.life.whose.chosen):
            picker.connect(self._again)
        self.life.changed.connect(self._goal_changed)
        self.remote.changed.connect(lambda: (self.save(), self._listen()))
        self.online.changed.connect(lambda: (self.save(), self._open_up()))
        self.about.changed.connect(self.save)
        self.about.folder.connect(self.open_folder)
        self.about.forget.connect(lambda account: self.farms[0].session.accounts.forget(account))

    def _reports_page(self) -> QWidget:
        page = self.reports_page = QWidget()
        outer, row = QVBoxLayout(page), QHBoxLayout()
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(12)
        row.setSpacing(12)
        outer.addLayout(head("REPORTS", "The bot tells you on your phone how it is doing.")[0])
        setup, sample = Panel(11, accent=CYAN), Panel(11)
        setup.box.addWidget(label("REPORTS IN DISCORD", "heading"))
        setup.box.addWidget(label("The bot can write into a channel of your own Discord server.", "muted", True))
        steps = QGridLayout()
        steps.setHorizontalSpacing(12)
        steps.setVerticalSpacing(9)
        steps.setColumnStretch(1, 1)
        for number, text in enumerate((
                "In Discord, open the settings of a channel: the gear beside its name.",
                "Choose \u201cIntegrations\u201d, then \u201cWebhooks\u201d, then \u201cNew Webhook\u201d.",
                "Press \u201cCopy Webhook URL\u201d and paste it here."), 1):
            steps.addWidget(label(f"{number}", "number"), number, 0, Qt.AlignmentFlag.AlignTop)
            steps.addWidget(label(text, "", True), number, 1)
        setup.box.addLayout(steps)
        self.discord = QLineEdit(self.app.discord, echoMode=QLineEdit.EchoMode.Password, placeholderText="Address of the webhook")
        self.discord.setAccessibleName("Address of the webhook")
        self.discord.textChanged.connect(self._address_changed)
        self.test = Button("Send a test")
        self.test.clicked.connect(lambda: self.farm.session.test_reports(self.discord.text()))
        line = QHBoxLayout()
        line.setSpacing(10)
        line.addWidget(self.discord, 1)
        line.addWidget(self.test)
        setup.box.addLayout(line)
        self.tested = label("", "", True)
        setup.box.addWidget(self.tested)
        setup.box.addWidget(label("Whoever has this address can write into that channel. The app keeps it on this PC and gives "
                                  "it to nobody but Discord. To stop the reports, clear the field.", "muted", True))
        setup.box.addWidget(rule())
        setup.box.addWidget(label("WHICH ACCOUNTS", "heading"))
        self.reported = QVBoxLayout()
        self.reported.setSpacing(6)
        setup.box.addLayout(self.reported)
        setup.box.addStretch()

        sample.box.addWidget(label("WHAT YOU GET", "heading"))
        sample.box.addWidget(label("One message for each account that keeps itself up to date while the bot farms:", "muted", True))
        sample.box.addWidget(self._sample())
        sample.box.addWidget(label("And a new one, which your phone announces, when the bot has reached a limit, when a problem "
                                   "does not go away, or when the game window is minimized or closed.", "muted", True))
        sample.box.addWidget(label("If your phone stays silent, set the notifications of that channel to \u201cAll Messages\u201d "
                                   "in Discord.", "muted", True))
        sample.box.addStretch()
        row.addWidget(setup, 1)
        row.addWidget(sample, 1)
        outer.addLayout(row, 1)
        return page

    def _sample(self) -> QFrame:
        """A report as Discord shows it, with made-up numbers."""
        bot = SimpleNamespace(gold=34_250_000, elixir=35_810_000, dark=231_400, attacks=33, skipped=45, walls_built=6,
                              upgrades_started=2, idle=0, stored=(17_600_000, 18_100_000),
                              account=SimpleNamespace(level=120))
        news = "Battle 33 over: 1,240,000 gold, 1,185,000 elixir, 7,150 dark elixir, bonus included."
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

    # --- pages -------------------------------------------------------------------------------------------------
    @property
    def village(self) -> Village:
        """The pages of the account that was opened last."""
        return self.villages[self.farm]

    def go(self, where, tab: str = "") -> None:
        """Open a page by its name, or the pages of an account."""
        self.ways[where].setChecked(True)
        if isinstance(where, Farm) and tab in TABS:
            self.villages[where].open_tab(tab)

    def _show(self, page: QWidget) -> None:
        """Its line was pressed, by hand or by a program that reads the screen aloud."""
        for farm, village in self.villages.items():
            if village is page:
                self.farm = farm
        self.pages.setCurrentWidget(page)
        self._again()

    def _again(self) -> None:
        """What is on the page has to be written again."""
        self.told = None
        if self.isVisible():
            self.refresh()

    def _stay_awake(self) -> None:
        """The PC does not go to sleep while an account has set times or plays by itself, also between its visits. Its settings can
        change at many places, and when the game shows who plays, so this is asked again and again."""
        awake = any(farm.cfg.plan or farm.cfg.auto for farm in self.farms)
        if awake != self.awake:
            self.awake = awake
            stay_awake(awake)

    def refresh(self) -> None:
        if time.monotonic() - self.searched >= SEARCH:
            self._find_games()
        while self.history.read():
            if self.history.read_to % history.PIECE == 0:           # a long log: the rest comes with the next look
                break
        self.planner.runs = self.history.runs
        self._stay_awake()
        for farm in self.farms:
            if news := farm.news():
                self.villages[farm].add_news(news)
                self.control.add_news(farm, news)
                self.board.add_news(farm, news)
            if farm.recognise():
                self._arrange()
            if farm.session.accounts.open and farm.account and (due := self.dues.pop(farm.account.number, 0)) and farm.due:
                farm.due = min(farm.due, due)                   # it was to start, but its game was not open
            farm.on_time()
            farm.look_back(self.history.runs)
            way, now = self.ways[farm], farm.forge() if farm.there else farm.results()
            dye(way, self.villages[farm].builder if way.isChecked() else farm.there, painted=True)
            way.loot = short(now["gold"] + now["elixir"]) if now["attacks"] else ""
            says = farm.says().removeprefix("Farming, ").removeprefix("In the ")        # there is little room, and its light shows that it farms
            way.says = says[:1].upper() + says[1:]
            way.setText(f"{farm.title}\n{farm.tells()}")
            way.setToolTip(way.text())
            way.light.show_state(farm.light())
        for text in self.phone.heard() if self.phone else ():
            self.phone.say(phone.obey(text, self.farms, self._new_version, self._report))
        if self.server:
            self.server.work()
        elif self.away and time.monotonic() - self.opened > AGAIN:
            self._open_up()
        self._go_on()
        self._renew()
        if self.app.small:
            self.board.refresh(self.history.runs)
            self._show_pictures()
            return
        page = self.pages.currentWidget()
        if page is self.control:
            page.refresh()
        elif page is self.table:
            page.load()
        elif page is self.planner:
            page.refresh()
        elif isinstance(page, Village):
            page.refresh()
        elif page is self.remote:
            page.show_state(self.phone)
        elif page is self.online:
            page.show_state(self.tunnel.address if self.tunnel else "", self.away or (self.tunnel.state if self.tunnel else ""))
        elif page is self.about:
            self.about.show_versions()
            self.about.show_accounts(self._known(), lambda account: bool(self._farm_of(account)))
        self.tested.setText(self.farm.session.tested)
        self.test.setEnabled(self.farm.session.tested != SENDING and bool(reports.clean(self.discord.text())))
        self._dye(page)
        self._show_pictures()
        self._show_history(page)

    def _dye(self, page: QWidget) -> None:
        """The whole window has the colours of the base that it shows."""
        builder = isinstance(page, Village) and page.builder
        if builder != self.dyed:
            self.dyed = builder
            dye(self.root, builder)
            paint_title(self, builder)

    def _show_pictures(self) -> None:
        """The windows of the game as they look now, while somebody can see them here or in their browser."""
        page, looking = self.pages.currentWidget(), self.isVisible() and not self.isMinimized() and not self.app.small
        shown = [farm for farm in self.farms if looking and (page is self.control or page is self.villages[farm]
                                                             and page.tabs.get() == TABS[0])]
        for farm in self.farms:
            farm.session.watch(farm in shown or self.desk.watches(farm), len(shown) / PICTURES if farm in shown else AWAY)
        if self.app.small:
            return
        if page is self.control:
            page.show_pictures()
        elif isinstance(page, Village):
            page.show_picture()

    def _show_history(self, page: QWidget) -> None:
        """Write the page again if what is new in the log changes a number on it."""
        if page not in (self.control, self.planner, self.past, self.life) and not isinstance(page, Village):
            return
        runs = self.history.runs
        now = page, len(runs), [farm.session.busy for farm in self.farms], int(time.time() // 60), sum(
            len(run.battles) + len(run.walls) + len(run.upgrades) + len(run.accounts) + bool(run.reason) for run in runs)
        if page is self.control:
            page.show_battles(runs)                                 # they move to the left all the time
            return
        if isinstance(page, Village):
            page.show_limits(runs)                                  # the limits on the page may be new
        if now == self.told:
            return
        self.told = now
        if isinstance(page, Village):
            page.show_upgrades(runs)
            return
        if page is self.planner:
            page.show_runs(runs)
            return
        names = {known.number: f"{known.name}, level {known.level}".lstrip(", ") for known in self._known()}
        page.whose.show_accounts([(number, names[number]) for number in history.by_account(runs) if number in names])
        if page is self.past:
            page.show_runs(runs, {known.number: known.name for known in self._known() if known.name},
                           [farm.number for farm in self.farms if farm.session.busy])
        else:
            page.show_runs(runs, names)
            account = next((one for one in self._known() if one.number == page.whose.number()), None)
            page.show_goal(runs, self._settings_of(account) if account else None, page.whose.number())

    # --- accounts ----------------------------------------------------------------------------------------------
    def _known(self) -> list[Account]:
        return [*self.farms[0].session.accounts.all]

    def _farm_of(self, account: Account) -> Farm | None:
        return next((farm for farm in self.farms if farm.account is account), None)

    def _settings_of(self, account: Account) -> Config:
        farm = self._farm_of(account)
        return farm.cfg if farm else self.farms[0].session.accounts.settings(account) or Config()

    def _players(self) -> list[Player]:
        """All that can have a schedule: the open ones first, also those that nobody has recognised yet, and then the others."""
        there = [Player(farm.account.number if farm.account else -farm.number, farm.name, farm.cfg, farm.visits()) for farm in self.farms]
        return there + [Player(one.number, one.name or f"Level {one.level}", self._settings_of(one), self._visits(one)) for one in self._known()
                        if not self._farm_of(one)]

    def _visits(self, account: Account) -> list[comeback.Visit]:
        """Those of an account whose game is not open."""
        cfg = self._settings_of(account)
        return comeback.visits(account.notes, cfg, {}, time.time()) if cfg.auto else []

    def _let(self, key: int, on: bool) -> None:
        """This account plays by itself from now on, or not any more."""
        farm = next((farm for farm in self.farms if key == (farm.account.number if farm.account else -farm.number)), None)
        account = next((one for one in self._known() if one.number == key), None)
        if farm:
            farm.use(auto=on)
        elif account:
            new = dict.fromkeys(comeback.ALL_OF_IT, True) if on else {}
            self.farms[0].session.accounts.keep(account, replace(self._settings_of(account), **new, auto=on))

    def _keep_plan(self, key: int, plan: tuple) -> None:
        farm = next((farm for farm in self.farms if key == (farm.account.number if farm.account else -farm.number)), None)
        account = next((one for one in self._known() if one.number == key), None)
        if farm:
            farm.use(plan=plan)
        elif account:
            self.farms[0].session.accounts.keep(account, replace(self._settings_of(account), plan=plan))

    def _goal_changed(self, goal: float) -> None:
        account = next((one for one in self._known() if one.number == self.life.whose.number()), None)
        if account and goal != self._settings_of(account).goal:
            farm, new = self._farm_of(account), {"goal": goal, "goal_since": time.time()}
            if farm:
                farm.use(**new)
            else:
                cfg = self._settings_of(account)
                cfg.goal, cfg.goal_since = new.values()
                self.farms[0].session.accounts.keep(account, cfg)
        self._again()

    def _changed(self) -> None:
        """The player has changed a setting: all pages show the same."""
        for village in self.villages.values():
            village.load()
        self.table.load()
        for farm, switch in self.report_switches.items():
            switch.put(farm.cfg.reports)
        self._again()

    # --- the windows of the game --------------------------------------------------------------------------------
    def _add(self, farm: Farm) -> None:
        self.farms.append(farm)
        self.farms.sort(key=lambda farm: farm.number)
        farm.session.phone = lambda message: self.phone and self.phone.say(f"{farm.title}: {message}")
        village, way = Village(farm), Way(farm.title, Light(8))
        self.villages[farm], self.ways[farm] = village, way
        way.toggled.connect(lambda on: on and self._show(village))
        village.changed.connect(self._changed)
        village.planned.connect(lambda: self.go(PLAN))
        self.choice.addButton(way)
        self.accounts_box.insertWidget(self.farms.index(farm), way)
        self.pages.addWidget(village)
        village.refresh()
        self._arrange()

    def _remove(self, farm: Farm) -> None:
        """Its window is closed, and nothing goes on there."""
        way, village = self.ways.pop(farm), self.villages.pop(farm)
        self.farms.remove(farm)
        if self.farm is farm:
            self.farm = self.farms[0]
        if way.isChecked():
            self.go(CONTROL)
        self.choice.removeButton(way)
        self.pages.removeWidget(village)
        for widget in (way, village):
            widget.hide()
            widget.deleteLater()
        self._arrange()

    def _arrange(self) -> None:
        """The accounts are others than before, or have other names."""
        self.control.arrange()
        self.table.arrange()
        self.ways[EVERY].setVisible(len(self.farms) > 1)            # there is nothing to compare with only one
        if len(self.farms) == 1 and self.ways[EVERY].isChecked():
            self.go(CONTROL)
        clear(self.reported)
        self.report_switches = {}
        for farm in self.farms:
            switch = self.report_switches[farm] = OnOff(REPORTED)
            switch.setText(farm.title)
            switch.put(farm.cfg.reports)
            switch.edited.connect(lambda farm=farm, switch=switch: (farm.use(reports=switch.get()), self._changed()))
            self.reported.addWidget(switch)

    def _find_games(self) -> None:
        """Each window of the game that is open has a place here."""
        self.searched, windows = time.monotonic(), self.windows()
        for window in hand_out([farm.session for farm in self.farms], windows)[:MOST - len(self.farms)]:
            taken = {farm.number for farm in self.farms}
            number = next(n for n in range(1, len(taken) + 2) if n not in taken)
            self._add(Farm(self.farms[0].session.another(number, window, windows[window]), Config(), self._address))
        for farm in sorted(self.farms, key=lambda farm: farm is self.farm):
            if farm.session.window is None and not farm.session.busy and len(self.farms) > 1:
                self._remove(farm)
        for farm in self.farms:
            if farm.session.window is not None and farm.session.accounts.open is None and self.searched - farm.looked > LOOK:
                farm.looked = self.searched
                farm.session.look_who()
        self.control.show_waiting(self._look_ahead())

    def _look_ahead(self) -> str:
        """What to say about accounts that are to start by themselves while their game is not open. If it is opened within an hour
        after that time, they start then."""
        now, before, waiting = time.time(), self.dues, []
        self.dues = {}
        for account in self._known():
            farm, due = self._farm_of(account), before.get(account.number, 0)
            if not farm and (visits := self._visits(account)) and now < visits[0].start < now + DAY:
                waiting.append((account.name or f"Level {account.level}", visits[0].start))
            if farm or not (plan := self._settings_of(account).plan):
                if farm and due:
                    self.dues[account.number] = due                 # refresh() takes it as soon as its village shows up
                continue
            late = due <= now < due + HOUR and (on := schedule.on(plan, due)) and now < on.end
            self.dues[account.number] = due = due if late else (comes := schedule.following(plan, now)) and comes.start
            if due and due < now + DAY:
                waiting.append((account.name or f"Level {account.level}", due))
        late = coming([one for one in waiting if one[1] <= now])
        if late and late != self.late:
            self.farm.session.log(late)
            if self.phone:
                self.phone.say(late)
        self.late = late
        return coming(waiting)

    # --- new versions ------------------------------------------------------------------------------------------
    def _new_version(self) -> str:
        """The player asks for it from somewhere else. Their phone also gets to know what has come out of it."""
        self.updater.look(install=True, tell=lambda says: self.phone and self.phone.say(says))
        return self.updater.says

    def _report(self) -> str:
        """The player asks with their phone what all accounts did in the last 24 hours."""
        names = {known.number: known.name for known in self._known() if known.name}
        farming = [farm.account.number for farm in self.farms if farm.account and farm.session.busy]
        return "\n\n".join(f"{name}\n{says}" for _, name, says in story.of_each(
            self.history.runs, names, time.time() - DAY, farming)) or "Nothing has been farmed in the last 24 hours."

    def _renew(self) -> None:
        """A new version that is ready is installed as soon as nothing goes on any more. For that, all stop after their battle."""
        if self.app.updates and time.monotonic() - self.updater.asked > update.EVERY:
            self.updater.look(install=True, by_itself=True)
        if not self.updater.new:
            return
        for farm in self.farms:
            if farm.mode == "running" and not farm.session.last_one and farm not in self.asked:
                self.asked.append(farm)                 # only once: the player may want it to go on
                farm.renews = True
                farm.session.stop_after_battle(True)
        if any(farm.session.busy or farm.due and farm.due - time.time() < SOON for farm in self.farms):
            return
        going = {farm.account.number: farm.spent for farm in self.asked if farm.account and farm.session.reason == ENOUGH
                 and farm.session.bot.notes.visit is None}          # one that came back for an upgrade does so again by itself
        self.asked = []
        if self.updater.change(going):
            self.changing = True                        # the address for the browser stays
            self.close()
        else:
            self.going = going

    def settle(self) -> None:
        """The window works. If this is a new version, the accounts that farmed before it go on."""
        going = self.updater.arrived()
        if going is not None:
            self.farm.session.note(self.updater.says)
            self.going = going
            QTimer.singleShot(update.LATE * 1000, going.clear)
            if self.phone:
                self.phone.say(self.updater.says)

    def _go_on(self) -> None:
        for farm in self.farms:
            if farm.session.window is not None and farm.account and (spent := self.going.pop(farm.account.number, None)):
                farm.start(spent=spent)

    # --- the app -----------------------------------------------------------------------------------------------
    def _address(self) -> str:
        return self.app.discord

    def _address_changed(self, text: str) -> None:
        """A new address counts at once, also while the bot is farming."""
        address = reports.clean(text)
        wrong = text.strip() and not address
        self.farm.session.tested = "This is not the address of a Discord webhook. That one begins with " \
                                   "discord.com/api/webhooks/ and is about 120 characters long." if wrong else ""
        if not wrong and address != self.app.discord:
            self.app.discord = address
            self.save()
            for farm in self.farms:
                farm.report()

    def _listen(self) -> None:
        """To the phone of the player, if they want that."""
        if self.phone:
            self.phone.end()
        self.phone = phone.Phone(self.app.channel) if self.app.phone_on and self.app.channel else None
        self.remote.show_state(self.phone)

    def _open_up(self) -> None:
        """To the browser of other devices, if the player wants that."""
        if self.server and self.app.web_on and self.app.web_key:
            self.server.key = self.app.web_key          # nothing else is new
            return
        self._shut()
        self.opened = time.monotonic()
        if self.app.web_on and self.app.web_key:
            try:
                self.server = anywhere.Server(self.app.web_key, self.desk)
                self.tunnel = anywhere.Tunnel(DATA / "web")
            except OSError as problem:                  # another program has this port
                self.away = f"It does not work here: {problem}."

    def _shut(self) -> None:
        self.away = ""
        if self.tunnel:
            self.tunnel.leave() if self.changing else self.tunnel.end()
        if self.server:
            self.server.end()
        self.server = self.tunnel = None

    def save(self) -> None:
        """What belongs to the app. The settings of an account are saved whenever one changes."""
        try:
            self.app.save()
        except OSError as error:
            self.farm.session.log(f"The settings of the app could not be saved: {error}")

    def place(self) -> None:
        """Where the window was the last time, if there is still a screen. The small one has a place of its own."""
        try:
            area = QRect(*(self.app.small_place if self.app.small else self.app.place))
        except TypeError:
            area = QRect()
        full = self.app.full and not self.app.small
        if area.width() > 300 and any(screen.availableGeometry().contains(area.center()) for screen in QApplication.screens()):
            edge = area.height() // 8 if full else 0                # a window that fills the screen can be made smaller
            self.setGeometry(area.adjusted(edge, edge, -edge, -edge))
            if full:
                self.setWindowState(Qt.WindowState.WindowMaximized)
        elif self.app.small:
            self._find_place()

    def _find_place(self) -> None:
        """The small window begins in a free quarter beside the games, or else where the whole one is."""
        screens, inner, frame = QApplication.screens(), self.geometry(), self.frameGeometry()
        sharp = any(screen.devicePixelRatio() != 1 for screen in screens)       # then Windows counts other pixels
        free = None if sharp else free_quarter([screen.availableGeometry() for screen in screens],
                                               [QRect(*area) for area in areas(self.windows())])
        self.setGeometry(free.adjusted(inner.left() - frame.left(), inner.top() - frame.top(), inner.right() - frame.right(),
                                       inner.bottom() - frame.bottom()) if free else QRect(inner.topLeft(), QSize(720, 387)))

    def _keep_place(self) -> None:
        if not self.isVisible() or self.isMinimized():
            return
        now = [*self.geometry().getRect()]
        if self.app.small:
            self.app.small_place = now
        else:
            self.app.place, self.app.full = now, self.isMaximized()

    def change_size(self, small: bool) -> None:
        """Show only the big numbers, in a small window, or everything again."""
        self._keep_place()
        self.app.small = small
        if self.isMaximized():
            self.showNormal()
        self._show_parts()
        self.place()
        self.save()
        self.refresh()
        self.setFocus()

    def _show_parts(self) -> None:
        for part in self.whole:
            part.setVisible(not self.app.small)
        self.board.setVisible(self.app.small)
        for box in (self.centralWidget().layout(), self.layout()):
            box.activate()                                          # now, so that the window may be as small as this one needs

    def open_folder(self) -> None:
        DATA.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(DATA)))

    def changeEvent(self, event) -> None:
        if event.type() == QEvent.Type.ActivationChange and self.isActiveWindow():
            for farm in self.farms:
                farm.session.look_who()
        super().changeEvent(event)

    def closeEvent(self, event) -> None:
        self._keep_place()
        self.save()
        for farm in self.farms:
            farm.session.watch(False)
            farm.session.stop()
        self.hide()
        end = time.monotonic() + CLOSING
        for farm in self.farms:
            farm.session.finish(max(0, end - time.monotonic()))
        if self.phone:
            self.phone.end()
        self._shut()
        event.accept()


def create_app() -> QApplication:
    if sys.platform == "win32":         # its own taskbar button and icon instead of Python's
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(NAME.replace(" ", ""))
    QLocale.setDefault(QLocale(QLocale.Language.English, QLocale.Country.UnitedStates))
    app = QApplication(sys.argv)
    app.setApplicationName(NAME)
    app.setStyle("Fusion")
    load_fonts()
    app.setFont(QFont("Segoe UI" if sys.platform == "win32" else "Inter"))
    app.setStyleSheet(STYLE)
    return app


def paint_title(window: QWidget, builder: bool = False) -> None:
    """The title bar in the colours of the app, where Windows can do that."""
    if sys.platform == "win32":
        from .window import paint_frame
        look = FORGE if builder else HOME
        paint_frame(int(window.winId()), *(look.get(name, name) for name in ("#0D0620", INK, "#4A2F9E")))


def already_open() -> bool:
    """True if another copy runs: two bots would click over each other."""
    if sys.platform != "win32":
        return False
    import ctypes
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateMutexW(None, False, "ClashFarmBotIsOpen")        # the same in all versions; freed when the app ends
    return ctypes.get_last_error() == 183                           # ERROR_ALREADY_EXISTS


def main() -> int:
    qt = create_app()
    if already_open():
        QMessageBox.information(None, NAME, f"{NAME} is already open.")
        return 0
    bring_along()
    (app, before), session = App.load(), Session()
    window = Window(session, session.accounts.bring_along(before), app)
    window.place()
    paint_title(window)
    window.show()
    QTimer.singleShot(SETTLED, window.settle)
    return qt.exec()
