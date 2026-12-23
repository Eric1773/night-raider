"""From one page of the game to the next, without waiting any longer than the game takes.

To read a page takes about half a second. But each page has one button that leads on, which is always at the same place and
always looks the same. So once a page was read, the bot knows it again by the picture of that button, as soon as it shows up.
What it does not know again, it reads as before: nothing but the time depends on this.
"""
from . import screen
from .screen import ARMY, BATTLE, DIALOG, ENDS, HOME, MENU, RESULTS, SCOUT, UNKNOWN, Seen
from .stop import Unseen

NEXT = {HOME: MENU, MENU: ARMY, ARMY: SCOUT, SCOUT: SCOUT, BATTLE: ENDS, ENDS: RESULTS, RESULTS: HOME}  # where the buttons lead
ANOTHER = "another page"    # where all other buttons lead
REACTS, FINDS = 2, 4        # seconds at most that it waits for the next page, and for the next base, until it reads what is there
GLANCES = 1                 # and the seconds from then on, between two times that it reads it
LOADS = 3, 10               # so many seconds after a press, a page without anything it knows is most likely one that loads
OFTEN, CALMLY = 0.1, 0.25   # seconds between two pictures, right after a press, and for what comes by itself
LOOT = 0, 0.1, 0.13, 0.28   # where a base says what it has: that has to stand still, too
BUTTON = 0.045, 0.025       # around the text of a button, to the sides and up and down: this part of it is compared


def page(seen) -> str:
    return seen.reason or seen.state


def _button(image, at):
    (x, y), (wide, high) = at, BUTTON
    return screen.part(image, (max(0, x - wide), max(0, y - high), min(1, x + wide), min(1, y + high)))


class Pages:
    def __init__(self, bot):
        self.bot = bot
        self.known = {}             # {page: (where its button is, what that looks like)}
        self.next = None            # the page that comes now
        self.gone = False           # the one from before is gone, so if it has the same button, this is the next one
        self.before = None          # the picture from before the last press
        self.pressed = -max(LOADS)  # and when that press was

    def learn(self, seen) -> None:
        """The bot has read the whole page."""
        if page(seen) in NEXT:
            self.known[page(seen)] = seen.button, _button(self.bot.frame, seen.button).copy()
        if seen.state != UNKNOWN:
            self.next = None

    def turn(self, seen) -> None:
        """Press the button of this page. arrived() waits for the next one."""
        before = self.bot.frame
        self.bot.tap(seen.button)
        self.next, self.before, self.pressed = NEXT.get(page(seen), ANOTHER), before, self.bot.clock()
        self.gone = self.next != page(seen)

    def expect(self, page: str) -> None:
        """This page can come at any moment by itself, without a press."""
        self.next, self.before, self.gone = page, None, True

    @property
    def reacting(self) -> bool:
        """The last press was a moment ago. A second one would be for the page that comes."""
        return self.bot.clock() - self.pressed < REACTS

    @property
    def loading(self) -> bool:
        return self.bot.clock() - self.pressed < LOADS[self.next == SCOUT]

    def arrived(self) -> Seen | None:
        """Wait for the page that comes now. None if the bot has to read what is there: it does not know that page yet, it did not
        come, or there is more on it than a button."""
        if self.next is None:
            return None
        by_itself = self.before is None
        most = max(GLANCES, self.pressed + (FINDS if self.next == SCOUT else REACTS) - self.bot.clock())
        try:
            if self.next not in self.known:
                self.bot.wait(most) if by_itself else self.settle(self.before, most)
                return None
            (at, looks), last, end = self.known[self.next], None, self.bot.clock() + most
            while self.bot.clock() < end:
                self.bot.wait(CALMLY if by_itself else OFTEN)
                image = self.bot.game.grab()
                there = screen.same(looks, _button(image, at))
                if there and self.gone:
                    if self.next in (MENU, ARMY, ENDS, RESULTS):
                        self.bot.frame, name, self.next, self.pressed = image, self.next, None, -max(LOADS)
                        return self.bot.saw(Seen(DIALOG, at, [], ENDS) if name == ENDS else Seen(name, at))
                    if last is not None and screen.same(image, last) and screen.same(image, last, LOOT):
                        break                   # the loot of a base has to be read, and the village can have a window in front of it
                self.gone, last = self.gone or not there, image
        except Unseen:                          # the next look waits for the window
            pass
        return None

    def settle(self, before, most: float) -> None:
        """Wait until the game shows something else than this picture and stands still, for so many seconds at most."""
        last, end = None, self.bot.clock() + most
        while self.bot.clock() < end:
            self.bot.wait(OFTEN)
            image = self.bot.game.grab()
            if last is not None and screen.same(image, last) and not screen.same(image, before):
                return
            last = image

    def shows(self, name: str) -> bool:
        """The last picture shows this page."""
        at, looks = self.known.get(name, (None, None))
        return bool(at) and screen.same(looks, _button(self.bot.frame, at))

    def steady(self, seen) -> bool:
        """The button of the page that was read stands still. While a page comes in, it moves, and a press would miss it. Some
        buttons shine all the time, so this only counts for a moment after a press."""
        if not seen.button or not self.reacting:
            return True
        self.bot.wait(OFTEN)
        before, self.bot.frame = self.bot.frame, self.bot.game.grab()
        return screen.same(_button(before, seen.button), _button(self.bot.frame, seen.button))
