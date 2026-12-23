"""Reports in a Discord channel of the player, through a webhook that they make there. One message keeps itself up to date
while the bot farms. A new one, which their phone announces, comes when the bot stops by itself or waits for them.

There are only numbers and the messages of the app in it, no names from the game."""
import re
import threading
import time

from . import NAME, VERSION, web
from .history import amount

ADDRESS = re.compile(r"https://(?:(?:canary|ptb)\.)?discord(?:app)?\.com/api/(?:v\d+/)?(webhooks/\d+/[\w-]{50,})/?")
PAUSE = 10                      # seconds from one message to the next: Discord takes 30 in a minute
AGAIN = 60                      # seconds until the next try when one did not get through
PACE = 600                      # seconds of a run after which the loot an hour says something
TRIES = 30                      # so many times for the last message of a run
FARMING, STOPPED = ("Farming", 0x7440F0), ("Stopped", 0x857AA3)         # title and colour
SMALL_TALK = "Skipping:", "Could not read the loot"                     # comes too often to be worth a report


def clean(address: str) -> str:
    """The address of a webhook as Discord wants it, or "" if this is none."""
    found = ADDRESS.fullmatch(address.strip())
    return f"https://discord.com/api/{found[1]}" if found else ""


def refusal(status: int) -> str:
    return "" if status < 300 else "Discord does not know this address any more" if status in (401, 403, 404) \
        else f"Discord answered with {status}"


def message(**content) -> dict:
    return {"username": NAME, "allowed_mentions": {"parse": []}, **content}


def test(address: str) -> str:
    """Sends a first message. Returns what the player should know about it."""
    try:
        status, _ = web.request("POST", clean(address), message(content="Your reports will arrive here."))
    except OSError as problem:
        return f"The test did not get through: {problem}."
    return f"The test did not get through: {refusal(status)}." if refusal(status) else "Sent. Look into your channel."


def count(number: int, one: str, many: str) -> str:
    return f"{number:,} {one if number == 1 else many}"


def whose(bot, before="", after="") -> str:
    """The level of the account: several can farm at the same time, each with its own reports."""
    return f"{before}level {bot.account.level}{after}" if bot and bot.account else ""


def card(bot, started: float, news: str, now: float, kind=FARMING, ever=None) -> dict:
    """The message with the numbers of this run and what happened last. `ever`: the sums of all runs."""
    title, colour = kind
    title += whose(bot, ", ")
    lines = [f"**{bot.gold:,}** gold", f"**{bot.elixir:,}** elixir", *[f"**{bot.dark:,}** dark elixir"] * bool(bot.dark),
             ", ".join((count(bot.attacks, "attack", "attacks"), count(bot.skipped, "base skipped", "bases skipped"),
                        count(bot.walls_built, "wall upgraded", "walls upgraded"),
                        *[count(bot.upgrades_started, "other upgrade", "other upgrades")] * bool(bot.upgrades_started)))]
    busy = now - started - bot.idle
    if busy >= PACE and bot.attacks:
        lines.append(f"Loot an hour: {amount((bot.gold + bot.elixir) / busy * 3600)}")
    if bot.stored:
        lines.append("In your storages: {:,} gold, {:,} elixir".format(*bot.stored))
    if ever and ever.attacks > bot.attacks:
        lines.append(f"In all runs: {amount(ever.loot)} loot, {count(ever.attacks, 'attack', 'attacks')}, "
                     + count(ever.walls, "wall upgraded", "walls upgraded"))
    lines += ["", f"<t:{now:.0f}:R>: {news}"]
    return message(embeds=[{"title": title, "color": colour, "description": "\n".join(lines),
                            "footer": {"text": f"{NAME} {VERSION}, started"},
                            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(started))}])


class Reports:
    """The reports of one run. Everything is sent in the background: a slow or missing connection never holds up the
    farming."""

    def __init__(self, address: str, log=lambda text: None, send=None, pause=PAUSE, again=AGAIN):
        self.address, self.log, self.send, self.pause, self.again = clean(address), log, send or web.request, pause, again
        self.kept = None                # the id of the message that is kept up to date
        self.card = self.shown = None   # what it should say, and what it says
        self.calls: list[str] = []      # new messages that are still to be sent
        self.over = False
        self.change = threading.Condition()
        self.worker = threading.Thread(target=self._work, daemon=True)
        self.worker.start()

    def show(self, content: dict) -> None:
        with self.change:
            self.card = content
            self.change.notify()

    def call(self, text: str) -> None:
        with self.change:
            self.calls.append(text)
            self.change.notify()

    def end(self) -> None:
        """Nothing more comes. What is there is still sent."""
        with self.change:
            self.over = True
            self.change.notify()

    @property
    def waiting(self) -> bool:
        return bool(self.calls) or self.card is not self.shown

    def _work(self) -> None:
        failed = 0
        while True:
            with self.change:
                while not self.waiting and not self.over:
                    self.change.wait()
                if not self.waiting or failed > TRIES and self.over:
                    return
            problem = self._send()
            if problem is None:
                return
            if problem and not failed:
                self.log(f"The report did not get through: {problem}. I try again.")
            failed = failed + 1 if problem else 0
            with self.change:           # the last message of a run does not wait for the pause
                self.change.wait_for(lambda: self.over and not failed, self.again if problem else self.pause)

    def _send(self) -> str | None:
        """Sends one message. Returns "" when it got through, what is wrong when it did not, and None when no further one
        will either."""
        with self.change:
            text, content = (self.calls[0], None) if self.calls else (None, self.card)
        try:
            if text is not None:
                status, answer = self.send("POST", self.address, message(content=text))
            elif self.kept is None:
                status, answer = self.send("POST", self.address + "?wait=true", content)
            else:
                status, answer = self.send("PATCH", f"{self.address}/messages/{self.kept}", content)
                if status == 404 and answer.get("code") == 10008:       # the player has deleted it: write a new one
                    self.kept = None
                    return ""
        except OSError as problem:
            return str(problem)
        if status == 429:
            time.sleep(min(60, float(answer.get("retry_after", 5))))
            return ""
        if status in (401, 403, 404):
            self.log(f"No more reports: {refusal(status)}.")
            return None
        if refusal(status):
            return refusal(status)
        with self.change:
            if text is not None:
                self.calls.pop(0)
            else:
                self.kept, self.shown = self.kept or answer["id"], content
        return ""
