"""Runs the bot in the background for the app: one session for each window of the game. The interface only reads the plain
attributes here."""
import csv
import sys
import threading
import time
from collections import deque

from . import VERSION, reports, screen
from .accounts import Accounts
from .bot import ENOUGH, STOPPED, Bot
from .comeback import UNDER_WAY
from .config import DATA, Config
from .history import History, total
from .marks import Marks


SENDING = "Sending"
MISSED = "I wanted to start farming, but: {}"
WRITING = threading.Lock()              # the log and the table of the attacks belong to all sessions


def open_windows() -> dict[int, str]:
    """The windows of the game, with their titles."""
    if sys.platform != "win32":
        return {}
    from .window import find_windows
    return find_windows()


def areas(windows) -> list[tuple[int, int, int, int]]:
    """Where these windows of the game are on the screen: left, top, width, height."""
    if sys.platform != "win32":
        return []
    from .window import area_of
    return [area_of(window) for window in windows]


def open_window(find):
    """`find()` returns the window of the game to work in."""
    if sys.platform != "win32":
        raise RuntimeError("This bot needs Windows with Google Play Games.")
    from .window import GameWindow, at_full_speed, stop_key_pressed
    at_full_speed()
    return GameWindow(find), stop_key_pressed


def stay_awake(yes: bool) -> None:
    """The PC does not go to sleep by itself for as long as the thread that called this runs."""
    if sys.platform == "win32":
        from .window import keep_awake
        keep_awake(yes)


def player_in(title: str) -> str:
    """Who plays in a window: "Clash of Clans - Somebody"."""
    return title.partition(" - ")[2].strip()


def hand_out(sessions, windows: dict[int, str]) -> list[int]:
    """Each window of the game belongs to one session for as long as it is open. A new one goes to a session whose window is
    gone. If the bot runs there, it only takes a window with the same player in it. Returns the windows that need a new
    session."""
    for session in sessions:
        if session.window in windows:
            session.title = windows[session.window]
        else:
            session.window = None
    left = []
    for window in set(windows) - {session.window for session in sessions}:
        player = player_in(windows[window])
        same = {id(s): player_in(s.title) == player for s in sessions}
        free = [s for s in sessions if s.window is None
                and (same[id(s)] or not s.busy or not player or not player_in(s.title))]
        if free:
            taker = max(free, key=lambda s: (same[id(s)], s.busy))
            taker.window, taker.title = window, windows[window]
        else:
            left.append(window)
    return sorted(left)


class Session:
    """`number`: 1 is the first one, and the lines of the others in the log begin with their number. `window`: where it works,
    with its `title`, or None while the game is not open."""

    def __init__(self, connect=open_window, make_reader=screen.Reader, bot_options=None, number=1, accounts=None):
        self._connect, self._make_reader, self._options = connect, make_reader, bot_options or {}
        self.number, self.window, self._title = number, None, ""
        self._reader = self._worker = self._watcher = None
        self._stop, self._watched, self._every = threading.Event(), False, 0.1
        self.lines: deque = deque()             # (time, message) waiting to be shown
        self.bot, self.frame, self.state = None, None, None
        self.live = None                        # the game as it looks now, while the app shows it
        self.last = ""                          # what the bot said last
        self.reason = ""                        # why the last run is over, if it ended as it should
        self.reports = self.ending = None       # the reports of this run, and those of the last one
        self.tested = ""                        # how the test of the reports went
        self.accounts, self._glance = accounts or Accounts(DATA / "accounts.json"), None
        self.mode = "idle"                      # idle, starting, running, checking, stopping
        self.until = None                       # the moment at which a run ends by itself, after the battle that is on
        self.address = ""                       # where the reports go, if there are any
        self.phone = lambda message: None       # tells it to the phone of the player
        self.started = self.ended = 0.0

    @property
    def busy(self) -> bool:
        return self._worker is not None and self._worker.is_alive()

    @property
    def title(self) -> str:
        return self._title

    @title.setter
    def title(self, title: str) -> None:
        self._title, self.accounts.window = title, player_in(title)

    def note(self, message: str) -> None:
        """A line for the player at the PC."""
        self.lines.append((time.strftime("%H:%M:%S"), message))
        self.trace(message)

    def log(self, message: str) -> None:
        self.note(message)
        self.last = message
        if not message.startswith(reports.SMALL_TALK):
            self._report(message)

    def trace(self, message: str) -> None:
        """A line for the log file only."""
        whose = f"[{self.number}] " * (self.number > 1)
        try:
            DATA.mkdir(parents=True, exist_ok=True)
            with WRITING, open(DATA / "log.txt", "a", encoding="utf-8") as f:
                f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}  {whose}{message}\n")
        except OSError:
            pass                                # a full or locked disk must not stop the farming

    def keep_picture(self, name: str, frame) -> None:
        """Save the screen the bot could not handle, so that the cause can be found."""
        import cv2
        if self.number > 1:
            name = name.replace(".", f"_{self.number}.")
        try:
            DATA.mkdir(parents=True, exist_ok=True)
            cv2.imencode(".png", frame)[1].tofile(str(DATA / name))   # imwrite fails on non-English paths
        except OSError:
            return
        self.note("A picture of that screen is in the log folder (page App).")

    def keep_record(self, row: dict) -> None:
        """A line about one attack in a table that a spreadsheet can open. Whatever a new version adds is its last column, so
        that the lines from before stay as they are."""
        row = {"time": time.strftime("%Y-%m-%d %H:%M"), **row}
        names = ",".join(row) + "\r\n"
        try:
            DATA.mkdir(parents=True, exist_ok=True)
            with WRITING, open(DATA / "attacks.csv", "a+", encoding="utf-8", newline="") as f:
                f.seek(0)
                if f.readline() != names:
                    lines = f.read()
                    f.truncate(0)
                    f.write(names + lines)
                csv.writer(f).writerow(row.values())
        except OSError:
            pass                                # open in a spreadsheet: that attack is only in the log

    def _launch(self, mode: str, job) -> None:
        if self.busy:
            return
        self._stop.clear()
        self.mode = mode

        def work():
            if self._glance:
                self._glance.join()             # the reader works for one at a time
            try:
                job()
            except RuntimeError as error:       # messages written for the player
                self.log(str(error))
            except Exception as error:
                self.log(f"Unexpected problem: {error!r}")
            finally:
                self.ended, self.mode = time.time(), "idle"

        self._worker = threading.Thread(target=work, daemon=True)
        self._worker.start()

    def reader(self):
        if self._reader is None:
            self._reader = self._make_reader()
        return self._reader

    def _find(self):
        """The window of the game, which the app has given to this session: see hand_out()."""
        if self.window is None:
            raise RuntimeError("Clash of Clans is not open in Google Play Games. Open it and try again.")
        return self.window

    def another(self, number: int, window: int, title: str) -> "Session":
        """A session for one more window of the game."""
        made = Session(self._connect, self._make_reader, self._options, number, self.accounts.beside())
        made.window, made.title = window, title
        return made

    def start(self, cfg: Config, on_time: bool = False, spent=(0, 0), visit: float | None = None) -> None:
        """`on_time`: nobody has pressed Start, it is the time of day for it. So nobody may see that the game is not open.
        `spent`: attacks and seconds of the run that goes on with this one. `visit`: see comeback.Notes."""
        def job():
            stay_awake(True)
            if on_time:
                self.log("It is time, so I start by myself.")
            try:
                game, key_pressed = self._connect(self._find)
            except RuntimeError as error:
                if on_time:
                    self.phone(MISSED.format(error))
                if on_time and self.address:
                    missed = reports.Reports(self.address, self.note)
                    missed.call(MISSED.format(error))
                    missed.end()
                raise
            self.bot, self.started, self.last, self.reason = None, time.time(), "", ""
            reader = self.reader()
            self.bot = Bot(game, reader, cfg, self.log, lambda: self._stop.is_set() or key_pressed(),
                           trace=self.trace, keep_picture=self.keep_picture, keep_record=self.keep_record,
                           call=self._call, accounts=self.accounts, time_is_up=self._time_is_up, spent=spent, marks=Marks(DATA / "marks"), visit=visit,
                           **self._options)
            if self.mode == "starting":
                self.mode = "running"
            self.report_to(self.address)
            self.log(f"Started, version {VERSION}.{" I farm in the Builder Base." * (cfg.builder == "only")}")
            try:
                reason = self.reason = self.bot.run()
            except RuntimeError as error:
                self._report_end(str(error), call=True)
                raise
            self._report_end(self.last, call=reason not in (STOPPED, ENOUGH, UNDER_WAY))
            if self.bot.problem:
                self.keep_picture("last_problem.png", self.bot.frame)
        self._launch("starting", job)

    def _time_is_up(self) -> bool:
        return self.until is not None and time.time() >= self.until

    # --- reports -----------------------------------------------------------------------------------------------
    def report_to(self, address: str) -> None:
        """The reports go to this address from now on, or nowhere if it is empty."""
        self.address = address
        if self.reports:
            self.reports.end()
        self.reports = reports.Reports(address, self.note) if address and self.mode in ("starting", "running") else None
        if self.last:
            self._report(self.last)

    def _report(self, message: str) -> None:
        if self.reports:
            self.reports.show(reports.card(self.bot, self.started, message, time.time()))

    def _call(self, message: str) -> None:
        if self.reports:
            self.reports.call(reports.whose(self.bot, after=": ").capitalize() + message)
        self.phone(message)

    def _report_end(self, message: str, call: bool) -> None:
        """The last words of a run. The player hears about it, unless they stopped it themselves."""
        if self.reports:
            past = History(DATA / "log.txt", self.accounts.same)
            while past.read():
                pass
            self.reports.show(reports.card(self.bot, self.started, message, time.time(), reports.STOPPED, total(past.runs)))
        if call:
            self._call(message)
        else:
            self.phone(message)                 # they may have stopped it with their phone
        if self.reports:
            self.reports.end()
        self.ending, self.reports = self.reports, None

    def finish(self, seconds: float) -> None:
        """Before the app closes: let the run end and its last report go out."""
        until = time.time() + seconds
        if self._worker:
            self._worker.join(seconds)
        if self.ending:
            self.ending.worker.join(max(0, until - time.time()))

    def test_reports(self, address: str) -> None:
        self.tested = SENDING

        def send():
            self.tested = reports.test(address)
        threading.Thread(target=send, daemon=True).start()

    def check(self) -> None:
        """Look at the game once and click nothing."""
        def job():
            game, _ = self._connect(self._find)
            image = game.grab()
            seen = screen.classify(self.reader().words(image))
            self.bot, self.frame, self.state = None, image, seen.state
            extra = ""
            if seen.state in (screen.SCOUT, screen.BATTLE):
                loot = screen.loot(seen.words)
                extra = f" Loot: {loot[0]:,} gold, {loot[1]:,} elixir." if loot else " The loot could not be read."
            if seen.state == screen.UNKNOWN:
                extra = " Text on it: " + (", ".join(w.text for w in seen.words[:12]) or "none")
            self.log(f"Checked: {screen.LABELS[seen.state]}.{extra}")
        self._launch("checking", job)

    def look_who(self) -> None:
        """Find out whose village the game shows, if it shows one, for the settings of that account. Clicks nothing."""
        def job():
            try:
                game, reader = self._connect(self._find)[0], self.reader()
                if screen.classify(reader.words(game.grab())).state == screen.HOME:
                    if player := screen.read_player(reader, game.grab, time.sleep):
                        self.accounts.meet(player)
            except RuntimeError:
                pass                            # no game, or its window is minimized
        if not self.busy and not (self._glance and self._glance.is_alive()):
            self._glance = threading.Thread(target=job, daemon=True)
            self._glance.start()

    def stop(self) -> None:
        if self.busy:
            self.mode = "stopping"
        self._stop.set()

    @property
    def last_one(self) -> bool:
        """It stops after the next battle."""
        return self.bot is not None and self.bot.enough

    def stop_after_battle(self, yes: bool) -> None:
        if self.bot:
            self.bot.enough = yes

    def watch(self, yes: bool, every: float = 0.1) -> None:
        """Whether the app shows this window of the game now. While it does, it gets pictures of its own, one `every` so many
        seconds: the bot takes one only when it has to look at something."""
        self._watched, self._every = yes, every
        if yes and not (self._watcher and self._watcher.is_alive()):
            self._watcher = threading.Thread(target=self._watch, daemon=True)
            self._watcher.start()

    def _watch(self) -> None:
        game = None
        while self._watched:
            began = time.monotonic()
            try:
                game = game or self._connect(self._find)[0]
                self.live = game.grab()
            except RuntimeError:
                game = self.live = None         # it is not open, or its window is minimized
            took = time.monotonic() - began
            time.sleep(max(self._every - took, took))       # a slow PC has something else to do, too
        self.live = None

    def view(self) -> tuple:
        """(picture, screen): the game now, or as the bot has last seen it, and which screen the bot has last seen."""
        frame, state = (self.bot.frame, self.bot.state) if self.bot else (self.frame, self.state)
        return frame if self.live is None else self.live, state
