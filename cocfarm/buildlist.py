"""The Build menu of the village: four pages on the right side of the screen, with a card for everything that can be
upgraded. A tap on a card opens the window that asks whether to upgrade it.

`walls.py` and `upgrades.py` look for what they want in it. Whatever they press, they look at the screen before and after.
"""
import difflib
import re
import time
from dataclasses import dataclass

import cv2

from . import screen

STEP = 0.65                 # how far one drag moves the list, in parts of the screen's height
PAUSE = 0.3                 # seconds between two pictures while a window opens or closes
SCROLLS = 25                # drags through the list before it gives up on finding something: enough for down and up again

# Parts of the screen that are read on their own. On the whole screen, small text is sometimes missed.
CORNER = (0.86, 0.72, 1, 0.99)          # the Build button, with the number of free builders above it
SIDE = (0.73, 0, 0.98, 0.9)             # the list, without its coins, which look like a 0
ROWS = (0.76, 0.1, 0.98, 0.87)          # its rows
ALL = (0, 0, 1, 1)
GROUND = (0.55, 0.4)                    # somewhere in the village: a click there and nothing is selected any more

VILLAGE, ARMY, EQUIPMENT, PETS = "Buildings & Heroes", "Army Upgrades", "Hero Equipment", "Hero Pets"      # their titles
PAGES = {VILLAGE: ("building", 0.7645), ARMY: ("army", 0.8325), EQUIPMENT: ("equip", 0.8995), PETS: ("pets", 0.9665)}
NIGHT_PAGES = {VILLAGE: ("building", 0.799), ARMY: ("", 0.934)}      # the Builder Base has two wide tabs
TITLE, TABS, TAB_COUNT = (0.79, 0.012, 0.95, 0.052), 0.925, (0.0215, 0.945, 0.973)
CREW = (0.908, 0.942), (0.948, 0.984), (0.796, 0.8225)      # above the Build button: the builders, and the laboratory
NAMES_FROM, PRICES_TO, COINS = (0.765, 0.812), (0.89, 0.9805), (0.9805, 0.9935)      # on a card, from left to right
RUNNING = 0.733, 0.755                  # where the names of upgrades that are running begin
CARDS = 0.083, 0.1, 0.845               # the name of the first card in full view, the same with three prices, the last one
WINDOW_TITLE, WINDOW_BUTTONS = (0.16, 0.042, 0.86, 0.095), (0.46, 0.68, 0.9, 1)
KINDS = "gold", "elixir", "dark elixir"
FILTER, FILTERS = (0.764, 0.032), (0.4, 0.09, 0.79, 0.63)       # the button beside the title, and the window that it opens
SEARCHES = 100_000                      # gold that nothing is ever bought with: the game takes some for each base it shows
ORES = "shiny ore", "glowy ore", "starry ore"
BLUE, PINK, ORANGE = (88, 112), (135, 168), (8, 34)            # the hues of the ores. An elixir drop is pink too
VIOLET = 124, 168                       # and that of the Builder Base is anything from here on
LIGHT = {BLUE: dict(saturation=110, value=150), PINK: dict(saturation=110), ORANGE: dict(saturation=150, value=170)}


class Unsure(Exception):
    """The screen is not what it should be, so nothing more is pressed."""


@dataclass(frozen=True)
class Card:
    name: str
    at: tuple[float, float]             # where to tap
    costs: dict[str, int]               # what it costs, by the kind of loot
    enough: bool                        # there is so much of it: else the game writes the price in red
    worn: bool = False                  # equipment that a hero has on


@dataclass(frozen=True)
class Offer:
    """The window that asks whether to upgrade something."""
    name: str
    level: int
    costs: dict[str, int]
    at: tuple[float, float]             # its Confirm


def _price(text: str) -> int:
    """The number on a button or a card, 0 if it is something else, such as a time."""
    digits = re.sub(r"[ .,'’]", "", text)
    return int(digits.translate(screen.LOOKS_LIKE)) if re.fullmatch(r"[\doODQCilISB]*\d[\doODQCilISB]*", digits) else 0


def _kind(image, box, night=False) -> str | None:
    """What is drawn here: a coin, a drop, a dark drop, or one of the three ores. `night`: in the Builder Base, where there are only
    a coin and a drop, which is more blue."""
    if night and screen.share(image, box, VIOLET, **LIGHT[PINK]) > 0.12:
        return "elixir"
    if screen.share(image, box, (18, 34), saturation=150, value=170) > 0.2:
        return "gold"
    if screen.share(image, box, BLUE, **LIGHT[BLUE]) > 0.2:
        return "shiny ore"
    if screen.share(image, box, PINK, **LIGHT[PINK]) > 0.12:
        return "elixir"
    if screen.share(image, box, ORANGE, **LIGHT[ORANGE]) > 0.05:
        return "starry ore"
    return "dark elixir" if screen.share(image, box, (0, 180), saturation=0, value=0, most=75) > 0.3 else None


def _ore_prices(reader, image, box) -> dict[str, int]:
    """The prices in this line, by the ore behind each of them. Read piece by piece: side by side they look like one number."""
    (x0, y0, x1, y1), wide, costs = box, image.shape[1], {}
    places = {}
    for kind, hues in zip(ORES, (BLUE, PINK, ORANGE)):
        columns = [i for i in range(int(x0 * wide), int(x1 * wide))
                   if screen.share(image, (i / wide, y0, i / wide, y1), hues, **LIGHT[hues]) > 0.25]
        if len(columns) > 0.01 * wide:
            places[kind] = columns[0] / wide, columns[-1] / wide
    for kind, (left, right) in sorted(places.items(), key=lambda place: place[1]):
        costs[kind] = _price(reader.line(screen.part(image, (x0, y0, left, y1)), 0))
        x0 = right + 0.004
    return costs if all(costs.values()) else {}


def cards(reader, image, words, ores=False, night=False) -> list[Card]:
    """The cards that are in full view and have a price, on the page for equipment in `ores`. That leaves out upgrades that
    are running, or that are locked."""
    names = sorted((w for w in words if NAMES_FROM[0] < w.x - w.w / 2 < NAMES_FROM[1] and w.y > 0.06
                    and sum(c.isalpha() for c in w.text) > 2), key=lambda w: w.y)
    found = []
    for name in names:
        if not CARDS[ores] < name.y < CARDS[2] or any(0 < name.y - other.y < 0.035 for other in names):
            continue                                                        # cut off, or the line below a name
        costs, enough = {}, True
        for w in words:
            if not _price(w.text) or w.x + w.w / 2 < 0.965 or not -0.015 < w.y - name.y < 0.05:
                continue
            kind = _kind(image, (COINS[0], w.y - 0.012, COINS[1], w.y + 0.012), night)
            if ores and kind == "elixir":
                kind = "glowy ore"                                          # both are pink
            # Read once more on its own: one of the two can miss a digit.
            again = _price(reader.line(screen.part(image, (PRICES_TO[0], w.y - 0.0135, PRICES_TO[1], w.y + 0.0135)), 0))
            costs[kind] = max(_price(w.text), again)
            red = screen.share(image, (w.x - w.w / 2, w.y - 0.01, w.x + w.w / 2, w.y + 0.01), (0, 8), (172, 180),
                               saturation=90, value=180)
            enough = enough and red < 0.1
        if costs and set(costs) <= set(ORES if ores else KINDS):
            line = sorted((w for w in words if abs(w.y - name.y) < 0.012 and name.x <= w.x < 0.92), key=lambda w: w.x)
            worn = any(w.key.startswith("equip") and 0.01 < w.y - name.y < 0.04 for w in words)
            found.append(Card(" ".join(w.key for w in line), (name.x, name.y), costs, enough, worn))
    return found


def running(words) -> dict[str, int]:
    """What is being upgraded, and for how many more seconds, 0 if that cannot be read. These come first on each page, on a
    green bar, and their names begin further to the left."""
    found = {}
    for name in sorted(words, key=lambda w: w.y):
        if RUNNING[0] < name.x - name.w / 2 < RUNNING[1] and name.y > 0.06 and sum(c.isalpha() for c in name.text) > 2:
            left = time_left([w for w in words if w.x > 0.92 and abs(w.y - name.y) < 0.02])
            found[name.key] = min(left, found.get(name.key, left)) or max(left, found.get(name.key, 0))    # of two Cannons, the next one
    return found


# How long an upgrade takes, in one or two halves. Without a unit between them, it is two if there are more than two digits.
UNITS = {"d": 86400, "h": 3600, "m": 60, "s": 1}
DIGITS = str.maketrans("il|obzgqs", "111082695")
TIME = re.compile(r"(?:([\dil|obzgqs]{1,2})[^\d]{1,2}?|([\dil|obzgqs]{1,2}?)(?=[\dil|obzgqs]{2}[hms]))?([\dil|obzgqs]{1,2})([dhms])")


def time_left(words) -> int:
    """The time in one row. Its two halves can have been read as two words."""
    return max((seconds(text) for text in (*(w.text for w in words), " ".join(w.text for w in sorted(words, key=lambda w: w.x)))), default=0)


def seconds(text: str) -> int:
    """The time in "1d 3h", "19h 52m" or "4m 10s". In the game's font a digit can look like a letter. The unit of the first half
    can too, but the second one tells it: without that, "2h 18m" would be only 18 minutes."""
    found = TIME.fullmatch(text.lower().replace(" ", ""))
    if not found:
        return 0
    first, last, unit = found[1] or found[2], found[3], found[4]
    much = _number(last, unit) * UNITS[unit]
    if first is None:
        return much
    larger = {"h": "d", "m": "h", "s": "m"}.get(unit)
    return _number(first, larger) * UNITS[larger] + much if larger else 0


def _number(text: str, unit: str) -> int:
    """The thin 1 of "1D 23H" can be read twice. With 11 days nobody can tell, so it counts as one: to look too early does no harm, but
    a builder would stand idle for ten days."""
    number = int(text.translate(DIGITS))
    return 1 if unit == "d" and number == 11 else number


def _counter(reader, image, box):
    """A "1/6" there. On a small window a "1" is thin, and the reader is not sure of it. There is nothing but a counter there, so
    a number that it is less sure of counts too, and then what looks like a 1 is one."""
    small = screen.part(image, box)
    large = cv2.resize(small, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)      # the laboratory's one in the Builder Base needs this
    for picture, sure in ((small, 0.8), (screen.just_white(small), 0.8), (small, 0.5), (screen.just_white(large), 0.5)):
        if found := re.fullmatch(r"([\doOfilIíì|]).([\dfilIíì|])", reader.line(picture, sure)):
            return [int(re.sub(r"\D", "1", re.sub("[oO]", "0", n))) for n in found.groups()]
    return None


def crew(reader, image, night=False, goblin=0) -> dict[str, int | None]:
    """How many builders are free, and whether the laboratory and the pet house are: the "1/6" and the "0/1" above the Build
    button or, while the menu is open, on its tabs. The pet house has one only there. `goblin`: with so many builders, one is the goblin
    of an event. "all": how many builders there are, "counted": how many
    of them are free as the game counts them."""
    left, top, bottom = TAB_COUNT
    if screen.list_open(image):
        tabs = NIGHT_PAGES if night else PAGES
        places = {name: (tabs[page][1] - left, top, tabs[page][1] + left, bottom)
                  for name, page in (("builders", VILLAGE), ("laboratory", ARMY), ("pet house", PETS)) if page in tabs}
    else:
        top, bottom = CREW[2]
        places = {name: (x0, top, x1, bottom) for name, (x0, x1) in zip(("builders", "laboratory"), CREW)}
    found = {}
    for name, box in places.items():
        counter = _counter(reader, image, box)
        free, there = counter or (1, 0)
        if name == "builders" and counter:
            found["all"], found["counted"] = there, free
        if name == "laboratory" and there > 1 or name == "builders" and there in (goblin or -1, screen.BUILDERS + 1):
            free -= free <= there                   # during an event, a goblin is counted there too. It works for gems only
        found[name] = max(0, free) if free <= there else None               # else a digit was read wrong
    return found


def _title(reader, image) -> str:
    """It ends with a level. That number can get lost in the wide empty line, and then the line is read word by word."""
    text = reader.line(screen.part(image, WINDOW_TITLE), 0.6)
    if not re.search(r"\d\W*$", text):
        text = " ".join(w.text for w in sorted(screen.read_part(reader, image, WINDOW_TITLE), key=lambda w: w.x)) or text
    return " ".join(text.lower().split())


def begun(reader, image) -> tuple[str, int | None] | None:
    """After Confirm, the window can go on with the upgrade that has begun: "Upgrading Haste Spell to Level 4". Equipment is
    done at once, and it only says "Flame Blower Level 4". The name and the level, which can be unreadable, or None if it does
    not say either."""
    title = screen.window_open(image) and re.fullmatch(r"(upgrading )?(?!upgrade)(.+?) ?(?:to ?)?level ?(\d*)", _title(reader, image))
    return (title[2], int(title[3]) if title[3] else None) if title else None


def offer(reader, image, night=False) -> Offer | None:
    """The window "Upgrade ... to Level ...?" with its price. The same window can have a second Confirm on the left, which
    would use up a hammer: only the green one with the price counts. The old price below it, crossed out, does not."""
    if not screen.window_open(image):
        return None
    title = re.search(r"upgrade ?(.+?) ?to ?level ?(\d+)", _title(reader, image))
    words = screen.read_part(reader, image, WINDOW_BUTTONS)
    confirm = screen.find(words, "confirm", x=(0.65, 0.85), y=(0.8, 0.87))
    if not title or not confirm:
        return None
    x, y = confirm
    if screen.share(image, (x - 0.05, y + 0.01, x + 0.05, y + 0.095), (35, 62), saturation=90, value=120) < 0.3:
        return None                                                         # it is not green
    if x > 0.74:                                                            # the wider button for equipment
        costs = _ore_prices(reader, image, (x - 0.115, y + 0.036, x + 0.12, y + 0.066))
    else:                                                                   # the coin has its place at the right end
        prices = [w for w in words if 0.02 < w.y - y < 0.07 and abs(w.x - x) < 0.08 and _price(w.text)]
        kind = _kind(image, (x + 0.05, y + 0.041, x + 0.068, y + 0.065), night)
        costs = {kind: _price(min(prices, key=lambda w: w.y).text)} if prices and kind else {}
    return Offer(title[1], int(title[2]), costs, confirm) if costs else None


class BuildList:
    def __init__(self, bot):
        self.bot = bot
        self.last = None, None, []      # the last picture, the part of it that was read, and its words
        self.page = ""                  # the one that is open
        self.jobs = {}                  # {name: when it is done} of what the builders are working on
        self.told = False               # the player knows that a filter hides upgrades
        self.shown = None               # what was in the storages in the last look after a payment

    def read(self, part=ALL) -> list[screen.Word]:
        """The words on this part of the last picture."""
        if self.last[0] is not self.bot.frame or self.last[1] != part:
            self.last = self.bot.frame, part, screen.read_part(self.bot.reader, self.bot.frame, part)
            jobs = running(self.last[2]) if part == SIDE and self.page == VILLAGE else {}
            if jobs:                                        # they are at the top of the list
                self.jobs = {name: time.time() + left for name, left in jobs.items() if left}
        return self.last[2]

    def until(self, check, part=ALL, seconds=3):
        """What `check` makes of the words on this part of the screen, as soon as nothing moves there. While that is nothing, it
        looks again, for so many seconds. Without a part, it reads for itself."""
        last, end = self.bot.frame, self.bot.clock() + seconds
        while True:
            self.bot.wait(PAUSE)
            self.bot.frame, late = self.bot.game.grab(), self.bot.clock() >= end
            if late or screen.same(last, self.bot.frame, part or ALL):
                if found := check(self.read(part) if part else []):
                    return found
            if late:
                return None
            last = self.bot.frame

    def counted(self, now) -> bool:
        """The storages show the same as in the last look. After a payment, they count down for a moment."""
        before, self.shown = self.shown, now
        return now == before

    def open(self) -> bool:
        """Open the list. True if it was closed: then it starts at its top."""
        back = 2 if self.bot.hung >= 2 else 4               # it does not have to find out each time that only this key helps
        for number in range(5):                             # the first press can go to closing another window
            if screen.list_open(self.bot.frame):
                self.bot.hung += number > back
                return number > 0
            if number > 1:
                self._clear(number == back)
            button = screen.find(self.read(CORNER), "build")
            if button is None and screen.window_open(self.bot.frame):
                self.bot.trace("The window of an upgrade is in the way. The game took a drag for a tap. I close it.")
                self.close()
                button = screen.find(self.read(CORNER), "build")
            if button is None and self._clear():
                continue
            if button is None:
                raise Unsure("I did not find the Build button.")
            self.bot.tap((button[0], button[1] - 0.05))
            self.bot.wait(0.5)
            self.settle()
        if not screen.list_open(self.bot.frame):
            raise Unsure("the Build list did not open.")
        self.bot.hung += 1
        return True

    def _clear(self, back: bool = False) -> bool:
        """Build did nothing. A message can have come up a few seconds after the village, for example about the star bonus. Or the
        game ignores presses, and then the back key can help. In front of the village it only asks whether to quit. True if a
        message was there."""
        self.bot.game.wake()
        if back:
            self.bot.press("back")
            self.bot.wait(2)
            self.bot.frame = self.bot.game.grab()
        seen = screen.classify(self.read())
        if seen.state == screen.DIALOG and seen.button:
            self.bot.trace("A message is in front of the Build button. I answer it.")
            self.bot.tap(seen.button)
            self.bot.wait(2)
            self.bot.frame = self.bot.game.grab()
            return True
        if back:                                            # that has closed an offer, and what was selected behind it still is
            self.bot.tap(GROUND)
            self.bot.wait(0.5)
            self.bot.frame = self.bot.game.grab()
        return False

    def show(self, page: str, night: bool = False) -> bool | None:
        """Open the menu on this page. True if it is at its top for sure, None if there is no such page in this village."""
        at_top, tabs = self.open(), NIGHT_PAGES if night else PAGES
        if page not in tabs:
            return None
        word, x = tabs[page]
        for _ in range(3):
            title = self._title()
            if not any(known in title for known, _ in PAGES.values()):      # misread, or it was still moving
                self.bot.wait(0.3)
                self.bot.frame = self.bot.game.grab()
                title = self._title()
            if word in title if word else self._other(title):
                self.page = page
                self.unfilter()
                return at_top
            self.bot.tap((x, TABS))
            self.bot.wait(0.5)
            self.settle()
            at_top = False                                  # it may be where it was left
        return None

    def unfilter(self) -> bool:
        """The game keeps the filters of its Build menu, also those that the player has set on another device. They hide the walls
        and other upgrades, so the bot switches them off. How the list is sorted stays as it is. True if it has done that."""
        if not screen.filtered(self.bot.frame) or self.told or not screen.find(self.read(SIDE), "filtered"):
            return False
        self.bot.tap(FILTER)
        for _ in range(3):
            on = self.until(lambda words: self._filters(words), FILTERS)
            if on is None or not on[0]:
                break
            for at in on[0]:
                self.bot.tap(at)
                self.bot.wait(0.4)
        if on is not None:
            self.bot.tap(FILTER)                            # the same button closes the window
            self.bot.wait(0.5)
        self.bot.frame = self.bot.game.grab()
        self.settle()
        if on is not None and not on[0]:
            self.bot.log("The Build list was filtered in the game, and that can hide walls and other upgrades. I switched the filter off.")
            return True
        self.told = True
        self.bot.keep_picture("filter_problem.png", self.bot.frame)
        message = "The Build list is filtered in the game, and that can hide walls and other upgrades. Please switch the filter off " \
                  "with the button beside the title of the list."
        self.bot.log(message)
        self.bot.call(message)
        return False

    def _filters(self, words) -> tuple | None:
        on = screen.filters_on(self.bot.frame, words)
        return None if on is None else (on,)

    def _other(self, title: str) -> bool:
        """This is not the title of the first page, nor a bad look at it."""
        return len(title) > 3 and difflib.SequenceMatcher(None, title, "buildings  heroes").ratio() < 0.6

    def _title(self) -> str:
        return screen.plain(self.bot.reader.line(screen.part(self.bot.frame, TITLE), 0))

    def scroll(self, by: float) -> bool:
        """Move on in the list, up if `by` is below 0. False if it did not move: that was its end."""
        before = self.bot.frame
        self.bot.drag((0.87, 0.5 + by / 2), (0.87, 0.5 - by / 2))
        self.settle()
        return not screen.same(before, self.bot.frame, ROWS) or self.unfilter()

    def skip(self, steps: int) -> float:
        """Move down so many steps without looking at what is there. Returns how far that is."""
        for _ in range(steps):
            self.bot.drag((0.87, 0.5 + STEP / 2), (0.87, 0.5 - STEP / 2), quick=True)
        self.settle()
        return steps * STEP

    def settle(self) -> bool:
        """Take pictures until the list stands still, for two seconds at most. True if it already did."""
        for number in range(8):
            before = self.bot.frame
            self.bot.wait(0.2)
            self.bot.frame = self.bot.game.grab()
            if screen.same(before, self.bot.frame, ROWS):
                return number == 0
        return False

    def close(self) -> None:
        """Close what is still open, with its red X only: beside it, in the village, is the way to the gem shop. An offer
        to buy gold for gems is not touched at all, the back key closes it."""
        for _ in range(5):
            self.bot.frame = self.bot.game.grab()
            words = self.read()
            at = screen.close_button(self.bot.frame, words)
            if screen.offers_gems(words):
                self.bot.press("back")
            elif at:
                self.bot.tap(at)
            else:
                return
            self.bot.pages.settle(self.bot.frame, 1)
