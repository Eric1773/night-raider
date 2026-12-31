"""Night Raider in the browser of another device. The app itself is a small web server, which only this PC can reach, and it has
one page: page.html. A program of Cloudflare (cloudflared) gives that page an address on the internet, without an account and
without opening anything in the router. The address is new each time that program starts.

Whoever has the link can do what the page can do. So a long random key belongs to it: it stands behind the # of the link, which
no browser sends anywhere, and the page shows it with everything it asks for. Without the key there is nothing but an empty page.
Not on the page: what belongs to the app itself, files, and anything about money or gems."""
import gzip
import hashlib
import hmac
import http.client
import json
import os
import queue
import re
import secrets
import signal
import socketserver
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import NAME, VERSION, web
from .dates import day_of, minute_of
from .history import amount

HERE = Path(__file__).parent
PORT = 47615                            # always the same one: after an update of the app, the address still leads here
KEY = re.compile(r"[A-Za-z0-9_-]{32}")
LONGEST = 10_000                        # bytes of a question
ANSWERS = 10                            # seconds in which the app has to answer
WATCHED = 6                             # seconds after which nobody looks at a picture any more
WIDE, SHARP = 960, 72                   # of the pictures of the game: pixels, and the quality of the JPEG
LINES = 120                             # so many of the last messages
FILES = {"/": ("page.html", "text/html; charset=utf-8"), "/icon.ico": ("icon.ico", "image/x-icon"),
         **{f"/{name}.ttf": (f"fonts/Oxanium-{name}.ttf", "font/ttf") for name in ("Medium", "SemiBold", "Bold")}}
HEADERS = {"X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY", "Referrer-Policy": "no-referrer",
           "X-Robots-Tag": "noindex, nofollow", "Content-Security-Policy":
           "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; font-src 'self'; img-src 'self' blob:; "
           "connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"}
OTHER = "Another account is open in that window now. Look at the page again."


def new_key() -> str:
    return secrets.token_urlsafe(24)


def clean(key) -> str:
    return key if isinstance(key, str) and KEY.fullmatch(key) else ""


# --- the server ----------------------------------------------------------------------------------------------------
class Refused(Exception):
    """What was asked cannot be done. The text is for the player."""


class Server:
    """Hears the page in the background. `work()` answers it, and the app calls that from its own thread: nothing else may touch
    the accounts. `answer(asked)` returns what the page gets: something for JSON, or a picture of the game."""

    def __init__(self, key: str, answer, port: int = PORT):
        self.key, self.answer, self.asked, self.seen = key, answer, queue.SimpleQueue(), 0.0
        self.http = _Http(("127.0.0.1", port), _Handler)
        self.http.app = self
        self.port = self.http.server_address[1]
        self.thread = threading.Thread(target=self.http.serve_forever, args=(0.05,), daemon=True)
        self.thread.start()

    def knows(self, key: str) -> bool:
        return hmac.compare_digest(key.encode(), self.key.encode())

    def ask(self, question: dict):
        """Called by a thread that has a question of the page. Waits for the app."""
        self.seen, box = time.time(), queue.SimpleQueue()
        self.asked.put((question, time.monotonic() + ANSWERS, box))
        try:
            answer = box.get(timeout=ANSWERS)
        except queue.Empty:
            raise Refused(f"{NAME} is busy and did not answer. Try again.") from None
        if isinstance(answer, Refused):
            raise answer
        return answer

    def work(self) -> None:
        while not self.asked.empty():
            question, until, box = self.asked.get()
            if time.monotonic() > until:
                continue                            # the page has been told that it did not work: do nothing now
            try:
                box.put(self.answer(question))
            except Refused as no:
                box.put(no)
            except Exception as problem:            # a page of an older version, or somebody who tries things
                box.put(Refused(f"That did not work: {problem!r}"))

    def end(self) -> None:
        self.http.shutdown()
        self.http.server_close()


class _Http(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = sys.platform != "win32"           # there it would let two programs have the same port

    def server_bind(self) -> None:
        """Without the question what this PC is called, which can take seconds."""
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]

    def handle_error(self, *_) -> None:
        pass                                                # a connection that has gone away


class _Handler(BaseHTTPRequestHandler):
    protocol_version, timeout, server_version, sys_version = "HTTP/1.1", 60, NAME.replace(" ", ""), ""

    def log_message(self, *_) -> None:
        pass

    def do_GET(self) -> None:
        name, kind = FILES.get(self.path.partition("?")[0], ("", ""))
        if not name:
            return self._send(404, b"", "text/plain")
        self._send(200, (HERE / name).read_bytes(), kind, "no-cache" if name == "page.html" else "max-age=86400")

    def do_POST(self) -> None:
        try:
            length = int(self.headers.get("Content-Length", ""))
        except ValueError:
            length = -1
        if self.path != "/ask" or not 0 < length <= LONGEST:
            self.close_connection = True                    # what it has sent is not read
            return self._send(404, b"", "text/plain")
        body = self.rfile.read(length)
        if not self.server.app.knows(self.headers.get("X-Key", "")):
            return self._tell(401, {"problem": "This link does not work any more."})
        try:
            question = json.loads(body)
            answer = self.server.app.ask(question if isinstance(question, dict) else {})
        except ValueError:
            return self._tell(400, {"problem": "I did not understand that."})
        except Refused as no:
            return self._tell(409, {"problem": str(no)})
        if isinstance(answer, dict):
            return self._tell(200, answer)
        self._send(200, small(answer), "image/jpeg")

    def _tell(self, status: int, answer: dict) -> None:
        self._send(status, json.dumps(answer).encode(), "application/json")

    def _send(self, status: int, body: bytes, kind: str, keep: str = "no-store") -> None:
        packed = len(body) > 500 and not kind.startswith("image") and "gzip" in self.headers.get("Accept-Encoding", "")
        body = gzip.compress(body, 5) if packed else body
        self.send_response(status)
        for name, value in {"Content-Type": kind, "Content-Length": str(len(body)), "Cache-Control": keep, **HEADERS}.items():
            self.send_header(name, value)
        if packed:
            self.send_header("Content-Encoding", "gzip")
        self.end_headers()
        self.wfile.write(body)


def small(frame) -> bytes:
    """A picture of the game that does not take long on its way to a phone."""
    import cv2
    high, wide = frame.shape[:2]
    if wide > WIDE:
        frame = cv2.resize(frame, (WIDE, round(high * WIDE / wide)), interpolation=cv2.INTER_AREA)
    return cv2.imencode(".jpg", frame, (cv2.IMWRITE_JPEG_QUALITY, SHARP))[1].tobytes()


# --- what the page gets --------------------------------------------------------------------------------------------
def settings() -> list[dict]:
    """Every setting of an account, for the page to make its fields of."""
    from .fields import GROUPS, SHORT
    return [{"name": group, "settings": [
        {"name": one.name, "title": one.short if one.name in SHORT else one.title, "kind": one.kind,
         "step": one.step, "low": one.low, "high": one.high, "zero": one.zero, "suffix": one.suffix, "options": [list(option) for option in one.options]}
        for one in those]} for group, those in GROUPS.items()]


def in_short(farm) -> dict:
    """An account in the list of all of them."""
    now = farm.forge() if farm.there else farm.results()
    did = f"{now["attacks"]:,} attacks, " + (f"{now["percent"]:.0f}% destroyed" if farm.there else
                                             f"{amount(now["gold"] + now["elixir"])} loot") if now["attacks"] else "No attack yet"
    return {"number": farm.number, "whose": farm.account.number if farm.account else 0, "name": farm.name, "level": farm.level,
            "says": farm.says(), "light": farm.light_name(), "mode": farm.mode, "there": farm.there, "did": did,
            "last_one": bool(farm.farming and farm.session.last_one)}


def in_full(farm) -> dict:
    """All about one account."""
    home, there, ends = farm.results(), farm.forge(), farm.ends()
    here = there if farm.there else home
    return {**in_short(farm), "home": home, "forge": {**there, "raids": [list(one[:4]) for one in there["raids"][-60:]]},
            "seconds": here["seconds"], "walls": _night_walls(farm) if farm.there else farm.walls(), "nights": farm.held(),
            "jobs": [list(job) for job in farm.jobs()], "ends": list(ends) if ends else None, "comes": farm.comes(),
            "period": farm.period(), "news": [list(line) for line in farm.past[-LINES:]],
            "settings": _set(farm.cfg)}


def _night_walls(farm) -> str:
    builder = getattr(farm.session.bot, "builder", None)
    left = builder.walls.to_go() if builder and farm.cfg.builder_walls else None
    return "" if left is None else f"{left[0]:,} walls left at {left[1]:,}" if left[0] else "No wall is left to upgrade"


def _set(cfg) -> dict:
    from .fields import SETTINGS
    return {name: one.of(cfg) for name, one in SETTINGS.items()}


def right(name, value) -> dict:
    """What a setting changes in config.py. Refuses whatever its own field would not take."""
    from .fields import SETTINGS
    one = SETTINGS.get(name)
    if one is None:
        raise Refused("There is no such setting.")
    number = isinstance(value, (int, float)) and not isinstance(value, bool)
    if one.kind == "switch" and isinstance(value, bool):
        return one.sets(value)
    if one.kind == "choice" and value in [option for option, _ in one.options]:
        return one.sets(value)
    if one.kind == "number" and number and one.low <= value <= one.high:
        return one.sets(round(value))
    raise Refused(f"\u201c{one.title}\u201d cannot be set to that.")


class Desk:
    """Answers the page. `farms`: the accounts of the app, `changed()` tells its own pages that a setting is another one now,
    `update()` looks for a new version and `version_says()` what is known about new versions. `planner`: the page Schedule."""

    def __init__(self, farms: list, changed=lambda: None, update=lambda: "", version_says=lambda: "", planner=None):
        self.farms, self.changed, self.update, self.version_says, self.planner = farms, changed, update, version_says, planner
        self.looked = {}                    # when somebody has last looked at the picture of an account

    def watches(self, farm) -> bool:
        return time.time() - self.looked.get(farm.number, 0) < WATCHED

    def __call__(self, asked: dict):
        does = asked.get("does")
        if does == "look":
            return self.look(asked)
        if does == "settings":
            return {"groups": settings()}
        if does == "update":
            return {"says": self.update()}
        if does == "schedule":
            return self.schedule(asked.get("ahead"))
        if does == "plan":
            return self.plan(asked)
        if does in ("start all", "stop all"):
            for farm in self.farms:
                if does == "stop all" and farm.mode == "running" or does == "start all" and farm.mode == "idle":
                    self.press(farm, does.partition(" ")[0], None)
            return self.look(asked)
        farm = next((one for one in self.farms if one.number == asked.get("number")), None)
        if farm is None:
            raise Refused("The game of this account is not open any more.")
        if does == "picture":
            self.looked[farm.number] = time.time()
            frame, says = farm.picture()
            if frame is None:
                raise Refused("There is no picture. The game is closed, or its window is minimized.")
            return frame
        if asked.get("whose") != (farm.account.number if farm.account else 0):
            raise Refused(OTHER)
        if does == "set":
            farm.use(**right(asked.get("name"), asked.get("value")))
            self.changed()
        elif does in ("start", "stop", "stop now", "go on"):
            self.press(farm, does, asked.get("base"))
        else:
            raise Refused("I did not understand that.")
        return self.look(asked)

    def look(self, asked: dict) -> dict:
        farm = next((one for one in self.farms if one.number == asked.get("number")), self.farms[0])
        return {"version": VERSION, "at": time.time(), "accounts": [in_short(one) for one in self.farms], "one": in_full(farm),
                "new": self.version_says()}

    def schedule(self, ahead) -> dict:
        """A week of all accounts: so many weeks from now, or before now."""
        from . import planner, schedule
        if isinstance(ahead, bool) or not isinstance(ahead, int) or abs(ahead) > planner.FURTHEST:
            raise Refused("I cannot show that week.")
        now = time.time()
        week = schedule.monday(now, ahead)
        rows = self.planner.look_ahead(self.planner.players(), now)
        return {"ahead": ahead, "which": planner.which_week(week, ahead), "days": [
                    [schedule.DAYS[day], day_of(schedule.midnight(week, day))] for day in range(7)],
                "today": round((schedule.midnight(now) - week) / 86400), "now": (now - schedule.midnight(now)) / 86400,
                "accounts": [{"key": one.key, "name": one.name, "base": one.cfg.base, "comes": comes, "hours": hours,
                              "week": amount(soon.loot) if soon else "", "month": amount(month.loot) if month else "",
                              "walls": round(month.walls) if month else 0, "plan": [[*block, planner.says(block)] for block in one.cfg.plan],
                              "visits": [f"{visit.what} {minute_of(visit.until)}" for visit in one.visits if visit.what],
                              "bars": [[bar.day, bar.left, bar.right, bar.base, bar.played, planner.about(bar), planner.block_at(one, bar.start)
                                        if not (bar.played or bar.what) else None, bar.what] for bar in self.planner.bars_of(one, week, now)]}
                             for one, comes, hours, soon, month in rows]}

    def plan(self, asked: dict) -> dict:
        """Put a time in, or in the place of the `old` one, or take that one out."""
        from . import planner, schedule
        self.schedule(asked.get("ahead"))
        old, block, key = asked.get("old"), asked.get("block"), asked.get("key")
        try:
            old = (old[0], schedule.blocks([old[1:5]])[0]) if old else None
            block = schedule.blocks([block])[0] if block else None
        except (TypeError, ValueError, IndexError, KeyError):
            raise Refused("There is something wrong with this time.") from None
        players = self.planner.players()
        if block and key not in [one.key for one in players] or not (block or old):
            raise Refused("I do not know this account any more.")
        if why := planner.change(players, self.planner.keep, old, key, block):
            raise Refused(why)
        self.changed()
        return self.schedule(asked.get("ahead"))

    def press(self, farm, does: str, base) -> None:
        """What the buttons of the app do, too."""
        if does == "start":
            if farm.mode != "idle":
                raise Refused(f"{farm.says()}.")
            if base in ("home", "builder"):
                farm.use(builder="only" if base == "builder" else "never")
                self.changed()
            else:
                farm.aim()
            farm.session.note("From your browser: start.")
            farm.start()
        elif does == "stop" and farm.mode == "running":
            farm.session.note("From your browser: stop after this battle.")
            farm.session.stop_after_battle(True)
        elif does == "go on" and farm.mode == "running":
            farm.session.note("From your browser: do not stop after this battle.")
            farm.session.stop_after_battle(False)
        elif does in ("stop", "stop now") and farm.mode not in ("idle", "stopping"):
            farm.session.note("From your browser: stop now.")
            farm.stop()
        else:
            raise Refused(f"{farm.says()}.")


# --- the way to it from the internet -------------------------------------------------------------------------------
class Tunnel:
    """Runs the program of Cloudflare and knows the address that it has got. The program goes on while the app is updated: the
    next version finds it by its status page, and the address stays. `state` is for the player."""
    RELEASE = "2026.12.2"
    SOURCE = f"https://github.com/cloudflare/cloudflared/releases/download/{RELEASE}/cloudflared-windows-amd64.exe"
    CHECKSUM = "6957105acaf646bd45a85f651057bde93738a7124dc41d6324f8abfe530a7264"
    SIZE = 80_000_000                       # bytes at most
    LOOKS = 2, 15                           # seconds between two looks at it, until it is connected and from then on
    PAUSES = 10, 60, 300, 900               # seconds until the next try, the longer the more have failed
    PATIENCE = 60                           # seconds that it has to get an address
    ADDRESS = re.compile(r"[a-z0-9-]+\.trycloudflare\.com")
    QUIET = {"creationflags": 0x08000000 | 0x00000200} if sys.platform == "win32" else {"start_new_session": True}

    def __init__(self, folder: Path, port: int = PORT, get=web.get):
        self.folder, self.port, self.get = folder, port, get
        self.program = folder / ("cloudflared.exe" if sys.platform == "win32" else "cloudflared")
        self.address, self.problem, self.state = "", "", "Connecting..."
        self.over, self.process = threading.Event(), None
        self.thread = threading.Thread(target=self._work, daemon=True)
        self.thread.start()

    # --- in the background ---------------------------------------------------------------------------------------
    def _work(self) -> None:
        failed = 0
        while not self.over.is_set():
            try:
                self._there()
                self._run()
                failed = 0
            except OSError as problem:
                self.address, self.problem = "", str(problem)
                self.state = f"No connection: {problem}. I try again."
                self._kill()
            self.over.wait(self.PAUSES[min(failed, len(self.PAUSES) - 1)])
            failed += 1

    def _there(self) -> None:
        """The program is here, and it is the one that I know."""
        try:
            if hashlib.sha256(self.program.read_bytes()).hexdigest() == self.CHECKSUM:
                return
        except FileNotFoundError:
            pass
        self.state = "Fetching the program that makes the connection, 56 MB, once..."
        got = self.get(self.SOURCE, self.SIZE, follow=True)
        if hashlib.sha256(got).hexdigest() != self.CHECKSUM:
            raise OSError("the program that makes the connection has a wrong checksum, so I do not use it")
        self.folder.mkdir(parents=True, exist_ok=True)
        new = self.program.with_suffix(".new")
        new.write_bytes(got)
        if sys.platform != "win32":
            new.chmod(0o755)
        new.replace(self.program)

    def _run(self) -> None:
        """Until it ends or loses its address."""
        if not self._tells("quicktunnel"):              # else it still runs, from before an update of the app
            self.state, log = "Connecting...", self.folder / "tunnel.log"
            log.unlink(missing_ok=True)
            self.process = subprocess.Popen(
                [str(self.program), "tunnel", "--no-autoupdate", "--url", f"http://127.0.0.1:{self.port}",
                 "--metrics", f"127.0.0.1:{self.port + 1}", "--logfile", str(log)],
                cwd=self.folder, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **self.QUIET)
            (self.folder / "pid").write_text(str(self.process.pid), encoding="utf-8")
        since = time.monotonic()
        while not self.over.is_set():
            if self.process and self.process.poll() is not None:
                raise OSError("the program that makes the connection has ended")
            name, ready = str(self._tells("quicktunnel").get("hostname", "")), self._tells("ready").get("readyConnections", 0)
            if self.ADDRESS.fullmatch(name) and ready:
                self.address, self.problem, self.state, since = f"https://{name}", "", "Connected.", time.monotonic()
            elif self.address:
                self.state = "The connection to the internet is lost. It comes back by itself."
                if not name and time.monotonic() - since > self.PATIENCE:
                    raise OSError("the program that makes the connection does not answer")
            elif time.monotonic() - since > self.PATIENCE:
                raise OSError("Cloudflare gave no address")
            self.over.wait(self.LOOKS[self.state == "Connected."])

    def _tells(self, page: str) -> dict:
        """What its status page says, or nothing."""
        line = http.client.HTTPConnection("127.0.0.1", self.port + 1, timeout=3)
        try:
            line.request("GET", f"/{page}")
            told = json.loads(line.getresponse().read(10_000))
            return told if isinstance(told, dict) else {}
        except (OSError, ValueError, http.client.HTTPException):
            return {}
        finally:
            line.close()

    # --- the end of it -------------------------------------------------------------------------------------------
    def leave(self) -> None:
        """The app closes for a new version: the program goes on, and so does the address."""
        self.over.set()

    def end(self) -> None:
        self.over.set()
        self.address = ""
        self._kill()

    def _kill(self) -> None:
        if self.process:
            if self.process.poll() is None:
                self.process.kill()
                self.process.wait(5)
            self.process = None
        elif self._tells("quicktunnel"):                # from before an update: only its number is known
            try:
                pid = int((self.folder / "pid").read_text(encoding="utf-8"))
                if sys.platform == "win32":             # and only if that number still belongs to it
                    subprocess.run(["taskkill", "/F", "/FI", f"PID eq {pid}", "/FI", f"IMAGENAME eq {self.program.name}"],
                                   capture_output=True, timeout=20, creationflags=0x08000000)
                else:
                    os.kill(pid, signal.SIGKILL)
            except (OSError, ValueError, subprocess.SubprocessError):
                pass


def link(address: str, key: str) -> str:
    """What the player opens. The part behind the # stays in their browser."""
    return f"{address}/#{key}"
