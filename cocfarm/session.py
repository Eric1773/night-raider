"""Runs the bot in the background for the app. The interface only reads the plain attributes here."""
import csv
import sys
import threading
import time
from collections import deque

from . import VERSION, reports, screen
from .accounts import Accounts
from .bot import ENOUGH, STOPPED, Bot
from .config import DATA, Config
from .history import History, total


SENDING = "Sending"


def open_window():
    if sys.platform != "win32":
        raise RuntimeError("This bot needs Windows with Google Play Games.")
    from .window import GameWindow, keep_awake, stop_key_pressed
    keep_awake()
    return GameWindow(), stop_key_pressed


class Session:
    def __init__(self, connect=open_window, make_reader=screen.Reader, bot_options=None):
        self._connect, self._make_reader, self._options = connect, make_reader, bot_options or {}
        self._reader = self._worker = None
        self._stop = threading.Event()
        self.lines: deque = deque()             # (time, message) waiting to be shown
        self.bot, self.frame, self.state = None, None, None
        self.last = ""                          # what the bot said last
        self.reports = self.ending = None       # the reports of this run, and those of the last one
        self.tested = ""                        # how the test of the reports went
        self.accounts, self._glance = Accounts(DATA / "accounts.json"), None
        self.mode = "idle"                      # idle, starting, running, checking, stopping
        self.started = self.ended = 0.0

    @property
    def busy(self) -> bool:
        return self._worker is not None and self._worker.is_alive()

    def _note(self, message: str) -> None:
        """A line for the player at the PC."""
        self.lines.append((time.strftime("%H:%M:%S"), message))
        self.trace(message)

    def log(self, message: str) -> None:
        self._note(message)
        self.last = message
        if not message.startswith(reports.SMALL_TALK):
            self._report(message)

    def trace(self, message: str) -> None:
        """A line for the log file only."""
        try:
            DATA.mkdir(parents=True, exist_ok=True)
            with open(DATA / "log.txt", "a", encoding="utf-8") as f:
                f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}  {message}\n")
        except OSError:
            pass                                # a full or locked disk must not stop the farming

    def keep_picture(self, name: str, frame) -> None:
        """Save the screen the bot could not handle, so that the cause can be found."""
        import cv2
        try:
            DATA.mkdir(parents=True, exist_ok=True)
            cv2.imencode(".png", frame)[1].tofile(str(DATA / name))   # imwrite fails on non-English paths
        except OSError:
            return
        self._note("A picture of that screen is in the log folder (Settings).")

    def keep_record(self, row: dict) -> None:
        """A line about one attack in a table that a spreadsheet can open."""
        row = {"time": time.strftime("%Y-%m-%d %H:%M"), **row}
        try:
            DATA.mkdir(parents=True, exist_ok=True)
            with open(DATA / "attacks.csv", "a", encoding="utf-8", newline="") as f:
                table = csv.DictWriter(f, row)
                if not f.tell():
                    table.writeheader()
                table.writerow(row)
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

    def start(self, cfg: Config, on_time: bool = False) -> None:
        """`on_time`: nobody has pressed Start, it is the time of day for it. So nobody may see that the game is not open."""
        def job():
            if on_time:
                self.log("It is time, so I start by myself.")
            try:
                game, key_pressed = self._connect()
            except RuntimeError as error:
                if on_time and cfg.discord:
                    missed = reports.Reports(cfg.discord, self._note)
                    missed.call(f"I wanted to start farming, but: {error}")
                    missed.end()
                raise
            self.bot, self.started, self.last = None, time.time(), ""
            reader = self.reader()
            self.bot = Bot(game, reader, cfg, self.log, lambda: self._stop.is_set() or key_pressed(),
                           trace=self.trace, keep_picture=self.keep_picture, keep_record=self.keep_record,
                           call=self._call, accounts=self.accounts, **self._options)
            if self.mode == "starting":
                self.mode = "running"
            self.report_to(cfg.discord)
            self.log(f"Started, version {VERSION}.")
            try:
                reason = self.bot.run()
            except RuntimeError as error:
                self._report_end(str(error), call=True)
                raise
            self._report_end(self.last, call=reason not in (STOPPED, ENOUGH))
            if self.bot.problem:
                self.keep_picture("last_problem.png", self.bot.frame)
        self._launch("starting", job)

    # --- reports -----------------------------------------------------------------------------------------------
    def report_to(self, address: str) -> None:
        """The reports of this run go to this address from now on, or nowhere if it is empty."""
        if self.reports:
            self.reports.end()
        self.reports = reports.Reports(address, self._note) if address else None
        if self.last:
            self._report(self.last)

    def _report(self, message: str) -> None:
        if self.reports:
            self.reports.show(reports.card(self.bot, self.started, message, time.time()))

    def _call(self, message: str) -> None:
        if self.reports:
            self.reports.call(message)

    def _report_end(self, message: str, call: bool) -> None:
        """The last words of a run. The player hears about it, unless they stopped it themselves."""
        if self.reports:
            past = History(DATA / "log.txt")
            while past.read():
                pass
            self.reports.show(reports.card(self.bot, self.started, message, time.time(), reports.STOPPED, total(past.runs)))
        if call:
            self._call(message)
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
            game, _ = self._connect()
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
                game, reader = self._connect()[0], self.reader()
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

    def view(self) -> tuple:
        """(picture, screen) as last seen."""
        return (self.bot.frame, self.bot.state) if self.bot else (self.frame, self.state)
