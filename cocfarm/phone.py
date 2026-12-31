"""Control from the phone: what the player writes there reaches the app, and the answers go back. Both go through ntfy.sh, a
free service that passes on short messages. A channel there belongs to nobody: whoever knows its name can read it and write
into it. So its name is a long random one, and all that can be done through it is to start, to stop and to see numbers."""
import json
import queue
import re
import secrets
import threading
import time

from . import NAME, web
from .history import amount

SERVER = "https://ntfy.sh"
CHANNEL = re.compile(r"night-raider-[A-Za-z0-9_-]{22}")
OLD = 600                               # what was written so many seconds ago does not count any more
PAUSES = 5, 15, 60, 300                 # seconds until the next try, the longer the more have failed
TRIES = 20                              # so many times for each answer
MOST = 3000                             # letters in one message
VERBS = {"start": "start go farm resume continue", "stop": "stop end pause halt", "status": "status how numbers loot info",
         "report": "report summary", "update": "update install version", "help": "help"}
BUTTONS = ("Status", "status"), ("Stop after battle", "stop"), ("Start", "start")
HELP = ("You can write:\nstatus: how all accounts are doing\nstart: farm in all of them\nstop: stop after the battle that is on\n"
        "stop now: stop at once\nreport: what they did in the last 24 hours\nupdate: install the newest version\n\n"
        "With a number or a name, it is only for that account, like \u201cstop 2\u201d.")


def new_channel() -> str:
    return f"night-raider-{secrets.token_urlsafe(16)}"


def clean(channel) -> str:
    """The name of a channel, or "" if this is none that the app has made."""
    return channel if isinstance(channel, str) and CHANNEL.fullmatch(channel) else ""


def address(channel: str) -> str:
    """What the player opens on their phone."""
    return f"{SERVER}/{channel}"


def code(address: str):
    """An address as a QR code: a gray picture with one pixel for each square."""
    import cv2
    return cv2.QRCodeEncoder.create().encode(address)


# --- what a message means ------------------------------------------------------------------------------------------
def understand(text: str, names: list[str]) -> tuple[str, list[int] | None]:
    """(what to do, with which accounts): None for all of them, or their places on the page Control, none for one that is not
    there. The player means one by its place or by its name."""
    said = text.casefold()
    words = re.findall(r"\w+", said)
    verbs = [verb for verb, signs in VERBS.items() if any(word in signs.split() for word in words)]
    does = verbs[0] if len(verbs) == 1 else ""
    places = [int(word) for word in words if word.isdecimal()]
    meant = [n for n, name in enumerate(names, 1)
             if n in places or name and re.search(rf"(?<!\w){re.escape(name.casefold())}(?!\w)", said)]
    return does + " now" * (does == "stop" and "now" in words), meant or ([] if places else None)


def obey(text: str, farms: list, update=lambda: HELP, report=lambda: HELP) -> str:
    """Does what the player has written. Returns the answer. `update()` looks for a new version, `report()` tells what all
    accounts did in the last 24 hours."""
    does, places = understand(text, [farm.name for farm in farms])
    if does == "update":
        return update()
    if does == "report":
        return report()
    if does not in DOES:
        return HELP
    chosen = [(n, farm) for n, farm in enumerate(farms, 1) if places is None or n in places]
    return "\n\n".join(f"{n}. {farm.title}\n{DOES[does](farm)}" for n, farm in chosen) \
        or f"There is no such account. {len(farms)} {'is' if len(farms) == 1 else 'are'} open now."


def start(farm) -> str:
    if farm.mode != "idle":
        return f"{farm.says()}."
    farm.session.note("Your phone says: start.")
    farm.aim()
    farm.start()
    return "Starts now."


def stop(farm) -> str:
    if farm.mode != "running":
        return stop_now(farm)
    farm.session.note("Your phone says: stop after this battle.")
    farm.session.stop_after_battle(True)
    return "Stops after the battle that is on."


def stop_now(farm) -> str:
    if farm.mode in ("idle", "stopping"):
        return f"{farm.says()}."
    farm.session.note("Your phone says: stop now.")
    farm.stop()
    return "Stops now."


def status(farm) -> str:
    an_hour = farm.farming and farm.results()["an_hour"]
    lines = farm.tells() + (f", {amount(an_hour)} an hour" if an_hour else ""), farm.walls(), farm.comes()
    return "\n".join(f"{line}." for line in lines if line)


DOES = {"start": start, "stop": stop, "stop now": stop_now, "status": status}


# --- the channel ---------------------------------------------------------------------------------------------------
class Phone:
    """Listens and answers in the background: a slow or missing connection holds up nothing."""

    def __init__(self, channel: str, lines=web.lines, send=web.request, pauses=PAUSES):
        self.channel, self.lines, self.send, self.pauses = channel, lines, send, pauses
        self.connected, self.over, self.problem = False, threading.Event(), ""
        self.words, self.answers = queue.SimpleQueue(), queue.SimpleQueue()
        for job in (self._listen, self._speak):
            threading.Thread(target=job, daemon=True).start()

    def heard(self) -> list[str]:
        """What the player has written since the last look."""
        texts = []
        while not self.words.empty():
            texts.append(self.words.get())
        return texts

    def say(self, text: str) -> None:
        self.answers.put(text[:MOST])

    def end(self) -> None:
        self.over.set()
        self.answers.put(None)

    def _listen(self) -> None:
        """One request whose answer goes on and on: a line for each message, and one now and then that says nothing."""
        since, ahead, failed = f"{int(time.time())}", 0.0, 0
        while not self.over.is_set():
            try:
                for line in self.lines(f"{address(self.channel)}/json?since={since}"):
                    if self.over.is_set():
                        return
                    event = json.loads(line)
                    if event["event"] == "open":
                        ahead = event["time"] - time.time()         # the clock of this PC may be wrong
                    self.connected, self.problem, failed = True, "", 0
                    if event["event"] != "message":
                        continue
                    since = event["id"]
                    if not event.get("title") and time.time() + ahead - event["time"] < OLD:       # with a title it is an answer
                        self.words.put(str(event.get("message", ""))[:200])
            except (OSError, ValueError, KeyError, TypeError) as problem:
                self.problem = str(problem) if isinstance(problem, OSError) else "I did not understand the answer"
            self.connected = False
            self.over.wait(self.pauses[min(failed, len(self.pauses) - 1)])
            failed += 1

    def _speak(self) -> None:
        while (text := self.answers.get()) is not None:
            told = {"topic": self.channel, "title": NAME, "message": text, "actions": [
                {"action": "http", "label": label, "url": address(self.channel), "method": "POST", "body": body} for label, body in BUTTONS]}
            for tried in range(TRIES):
                try:
                    if self.send("POST", SERVER, told)[0] < 400:
                        break
                except OSError:
                    pass
                if self.over.wait(self.pauses[min(tried, len(self.pauses) - 1)]):
                    return
