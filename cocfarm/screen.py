"""Turns a picture of the game into: which screen is this, where are the buttons, what are the numbers.

Everything is read as text with OCR, so there are no button images to calibrate. The game must be in English.
All coordinates are fractions of the game area (0..1).
"""
import os
import re
from dataclasses import dataclass, field, replace
from difflib import SequenceMatcher
from typing import NamedTuple

import cv2
import numpy as np

HOME, MENU, ARMY, SCOUT, BATTLE, RESULTS, DIALOG, LOST, BLOCKED, BUILDER_BASE, BUILDER_MENU, UNKNOWN = (
    "home", "menu", "army", "scout", "battle", "results", "dialog", "lost", "blocked", "builder base", "builder menu", "unknown")
AWAY = "away"           # not a screen: the window of the game is minimized or closed

LABELS = {HOME: "Your village", MENU: "Battle menu", ARMY: "Army screen", SCOUT: "Looking at a base",
          BATTLE: "In battle", RESULTS: "Battle results", DIALOG: "A message", LOST: "Connection lost",
          BLOCKED: "A message for you", BUILDER_BASE: "The Builder Base", BUILDER_MENU: "Battle menu of the Builder Base",
          UNKNOWN: "Loading, or a screen I do not know", AWAY: "Nothing, the game window is not open"}

# Screens where the right thing to do is stop and leave the decision to the player.
OTHER_DEVICE, COUNTDOWN, LOGIN = "another device", "countdown", "login"
BREAKS = {"take a break": 2, "personal break": 2, "break time": 2, "maintenance": 10}
PASSING = {**BREAKS, LOGIN: 1}          # over after a while: look again after this many minutes
BLOCKED_WORDS = (*BREAKS, OTHER_DEVICE, "banned", "suspended", "update available")
# Nothing is ever pressed on a page with these. The village is behind it, so the buttons there can still be read.
LOGIN_WORDS = re.compile(r"verification code|login instructions|log ?in (with|to)\b|enter (your|the) (e-?mail|code)")
# The game went offline. It has a button to load it again.
LOST_WORDS = ("inactive", "inactivity", "connection lost", "connection error", "out of sync", "try again", "reload")
# Never press anything on a dialog that talks about spending.
MONEY_WORDS = ("gem", "buy", "purchase", "price", "missing resources", "not enough")
CURRENCY = re.compile(r"[$€£¥](?! ?[a-z]{3})|\b(usd|cad|eur|gbp)\b", re.IGNORECASE)     # not the "&" of "Buildings & Heroes"
BUSY = "extragems|laborator[a-z]{1,3}isbusy|buildersarebusy|completetheprevious|startthisone"
OFFER = re.compile("youneedmore|buythemissing|" + BUSY)     # what it says when something costs more than there is,
#                             or when only the goblin is free to do the work, who wants gems for it. Without spaces
GOBLIN = re.compile(BUSY)
SEVERAL = "upgradetheselected"      # in the question about several walls, without spaces: only walls.py says yes to it
ENDING = re.compile("wantto(end|surrender)|endthefight")        # in the question whether to end a battle, without spaces
MONEY, NO_CONNECTION = "a message about gems or missing resources", "the connection is lost"
ENDS = "whether to end the battle"
LEAVES = ("open pack", "not now", "later", "maybe later", "no thanks", "skip", "close", "dismiss", "got it", "tap to continue", "tap anywhere to continue",
          "cancel", "back")        # the words that lead away from a message. The pack is a present
SALE = re.compile(r"[$€£¥]\s?\d+[.,]\d\d|\d[.,]\d\d\s?[€£$]")          # a price in real money
COLLECTED = "rewardscollected"          # the page that says so has the word "gems", and its Continue costs nothing
NEWS = "news of the game"         # it only tells something, like the results of the raid weekend on several pages, or asks to be
#                                 allowed to: whether to turn on notifications
DAILY = "the reward of the day"          # its window. The back key closes it: its X is grey, and close to the way to the gem shop
# Your own gold and elixir, up to their coin and drop, which can look like one more digit: from left to right, the middles
# of the two lines, and half their height. Then where the last digit begins at the earliest. The open Build list moves them
# to the left.
STORAGES, BORDER, LAST_DIGIT, LIST_WIDTH = ((0.857, 0.963), (0.0443, 0.1006), 0.017), 0.02, 0.935, 0.27
DARK = 0.1573                   # the middle of the line below them, with the dark elixir
# The corner at the top left, up to here: a player and their clan. Their names can hold any word or sign.
NAMES = (0.25, 0.13)
BAR, HALF = (0.8, 0.95), 0.54    # where the counters of the troop bar are, and how wide a half of it is
PLAYER, NAME = (0, 0, 0.3, 0.16), 0.081     # the own level and name in the village, and the line with the name
BADGE = (0.0083, 0.026, 0.044, 0.066)   # the star with the level
MOST_LEVEL = 500
COUNTER = (0.031, 0.007), 0.853, 0.882      # on the troop bar: from its last digit to the left and right, top and bottom
RESULT = (0.36, 0.4, 0.62, 0.66), (0.64, 0.4, 0.87, 0.66)       # after a battle: what it has brought, and the bonus
LINE = 48                   # pixels: how high a line of text is for the reader
LOOKS_LIKE = str.maketrans("oOdDqQcCiIlsSbB", "000000001115588")     # letters that a digit is taken for in the font of the game
DIGITS = r"\dodqcilsb"      # what a digit can be in a key
MOST_LOOT = 5_000_000       # no base offers that much gold or elixir: such a number was read with a digit too many
MOST_BONUS = 1_000_000      # the same for the bonus after a battle, gold and elixir together
MOST_DARK = 100_000         # and for the dark elixir of a battle
NIGHT_BAR = 0.819, 0.965, 0.978         # of the storages in the Builder Base: its left end, what can be seen on the right, and the
NIGHT_BARS = ((0.060, 0.0645), (18, 32)), ((0.1175, 0.122), (125, 150))     # right end. The rows below the digits, and the hues
NIGHT_STARS = (0.873, 0.896, 0.9185), 0.79
MOST_STARS = 20             # more than the bonus of the day in the Builder Base takes
EVENT = 3                   # an event can bring this many times as much
LARGE = 996                 # pixels: the height of the game in a large window
THREADS = 4, 8              # of the processor for reading: a quarter of them, but at least and at most so many


def plain(text: str) -> str:
    """Small letters, digits and spaces only."""
    return re.sub(r"[^a-z0-9 ]", "", text.lower()).strip()


@dataclass(frozen=True)
class Word:
    text: str
    x: float
    y: float
    w: float = 0        # its width

    @property
    def key(self) -> str:
        return plain(self.text)


@dataclass
class Seen:
    state: str
    button: tuple[float, float] | None = None      # what moves this screen forward
    words: list[Word] = field(default_factory=list)
    reason: str = ""


class Reader:
    """OCR over a BGR image."""

    def __init__(self):
        from rapidocr import RapidOCR
        there, (least, most) = os.cpu_count() or 2, THREADS
        threads = min(max(there // 4, least), most, there // 2) or 1        # never more than half of them: the game needs it too
        self._ocr = RapidOCR(params={"Global.log_level": "error", "EngineConfig.onnxruntime.inter_op_num_threads": 1,
                                     "EngineConfig.onnxruntime.intra_op_num_threads": threads})

    def words(self, image) -> list[Word]:
        h, w = image.shape[:2]
        out = self._ocr(image, use_det=True, use_cls=False)     # it remembers what it was told last
        if out.boxes is None:
            return []
        return [Word(t, float(b[:, 0].mean()) / w, float(b[:, 1].mean()) / h, float(b[:, 0].max() - b[:, 0].min()) / w)
                for b, t in zip(out.boxes, out.txts)]

    def line(self, image, sure=0.8) -> str:
        """The text on a picture that shows one line of it, or "" if it is not as sure as this. On a small window, words()
        cuts off a digit where the colour behind the number changes, or misses the number."""
        scale = LINE / image.shape[0]
        image = cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC if scale > 1 else cv2.INTER_AREA)
        out = self._ocr(image, use_det=False, use_cls=False)
        return out.txts[0] if out.txts and out.scores[0] > sure else ""


def enlarged(image):
    """This picture of a small window, as high as in a large one."""
    scale = LARGE / image.shape[0]
    return cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)


def part(image, box):
    """One part (x0, y0, x1, y1) of the image."""
    (x0, y0, x1, y1), (h, w) = box, image.shape[:2]
    return image[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)]


def read_part(reader, image, box: tuple[float, float, float, float]) -> list[Word]:
    """The words in one part of the image. On the whole image, small text is sometimes missed."""
    x0, y0, x1, y1 = box
    return [Word(v.text, x0 + v.x * (x1 - x0), y0 + v.y * (y1 - y0), v.w * (x1 - x0))
            for v in reader.words(part(image, box))]


def _bar_again(h: int, w: int):
    """Where the troop bar is on a picture of this size (its top and bottom), and how it is put below the picture once
    more: how much larger, and for each half the left edge in the picture and the top below it."""
    scale, top, bottom = min(LARGE / h, 1.85), round(BAR[0] * h), round(BAR[1] * h)
    tall, wide = round((bottom - top) * scale) + 8, round(HALF * w)
    return top, bottom, scale, tall, ((0, h), (w - wide, h + tall))


def read_battle(reader, image) -> list[Word]:
    """The words on the picture of a battle. The counters on the troop bar of a small window are too small to be read, so
    the two halves of the bar are read as large as in a large window, together with the picture."""
    h, w = image.shape[:2]
    if h >= LARGE:
        return reader.words(image)
    top, bottom, scale, tall, halves = _bar_again(h, w)
    whole = np.zeros((h + 2 * tall, w, 3), np.uint8)
    whole[:h] = image
    for left, below in halves:
        half = cv2.resize(image[top:bottom, left:left + round(HALF * w)], None, fx=scale, fy=scale,
                          interpolation=cv2.INTER_CUBIC)[:tall, :w]
        whole[below:below + half.shape[0], :half.shape[1]] = half
    words = []
    for word in reader.words(whole):
        x, y = word.x * w, word.y * whole.shape[0]
        if y < h:
            if not top <= y < bottom:
                words.append(replace(word, y=y / h))
            continue
        left, below = halves[y >= h + tall]
        x = (left + x / scale) / w
        if (x < 0.5) == (left == 0):                        # the middle is on both halves
            words.append(Word(word.text, x, (top + (y - below) / scale) / h, word.w / scale))
    return words


def same(image, other, box=(0, 0, 1, 1)) -> bool:
    """Nothing moved in this part between two pictures. Small animations and a pressed row do not count."""
    return image.shape == other.shape and cv2.absdiff(part(image, box), part(other, box)).mean() < 8


def said(words) -> list[Word]:
    """What the game says: all words but the names of players."""
    return [w for w in words if w.x > NAMES[0] or w.y > NAMES[1]]


def _together(words) -> str:
    """All letters and digits in a row. Between small words the spaces often get lost."""
    return "".join(w.key.replace(" ", "") for w in words)


def _own(word: Word) -> bool:
    """One of the player's own amounts at the top right, which the open Build list moves to the left. A digit in it can be
    taken for a dollar sign."""
    (left, right), lines, _ = STORAGES
    return (any(abs(word.y - y) < BORDER for y in (*lines, DARK))
            and any(left < word.x + aside < right for aside in (0, LIST_WIDTH)))


def about_money(words) -> bool:
    words = said(words)
    return any(m in " ".join(w.key for w in words) for m in MONEY_WORDS) \
        or any(CURRENCY.search(w.text) for w in words if not _own(w))


def _says(pattern, words) -> bool:
    """A window in the middle, also if the words of a menu beside it stand on the same lines."""
    words = said(words)
    return any(pattern.search(_together(some)) for some in (words, [w for w in words if 0.25 < w.x < 0.72 and w.key != "x"]))


def offers_gems(words) -> bool:
    """The game says that there is too little gold or elixir, and offers to sell what is missing for gems."""
    return _says(OFFER, words)


def wants_gems_for_work(words) -> bool:
    """Nobody is free but the goblin of an event, who works for gems."""
    return _says(GOBLIN, words)


def find_all(words, *labels, x=(0, 1), y=(0, 1)) -> list[tuple[float, float]]:
    """Centres of these labels inside the given area. OCR may return a label in two parts, side by side or on two
    lines ("Return" above "Home"), so neighbouring words are also tried together."""
    wanted = {label.replace(" ", "") for label in labels}
    named = [(w, w.key.replace(" ", "")) for w in words if w.key]
    found = [(w.x, w.y) for w, key in named if key in wanted]
    for a, first in named:
        for b, second in named:
            dx, dy = b.x - a.x, b.y - a.y
            neighbours = (abs(dy) < 0.015 and 0 < dx < 0.12) or (abs(dx) < 0.04 and 0 < dy < 0.05)
            if neighbours and first + second in wanted:
                found.append(((a.x + b.x) / 2, (a.y + b.y) / 2))
    return [at for at in found if x[0] <= at[0] <= x[1] and y[0] <= at[1] <= y[1]]


def find(words, *labels, x=(0, 1), y=(0, 1)) -> tuple[float, float] | None:
    return next(iter(find_all(words, *labels, x=x, y=y)), None)


def _normal_match(words) -> tuple[float, float] | None:
    """The "Find a Match" of the normal battle. The ranked card beside it has a button with the same label, and
    pressing that one would use up a ranked attack."""
    for at in find_all(words, "find a match", "find match", x=(0, 0.25)):
        card = [w.key for w in words if abs(w.x - at[0]) < 0.1 and 0 < at[1] - w.y < 0.25]
        if not any("ranked" in key for key in card):
            return at
    return None


def classify(words: list[Word]) -> Seen:
    text = " ".join(w.key for w in said(words))

    def seen(state, at=None, reason=""):
        return Seen(state, at, words, reason)

    if LOGIN_WORDS.search(text):
        return seen(BLOCKED, reason=LOGIN)
    # When the connection is lost, the game says so on top of any screen, and nothing else on it can be pressed.
    middle = {"x": (0.25, 0.75), "y": (0.4, 0.95)}
    load = find(words, "reload", "reload game", **middle)
    again = load or find(words, "try again", **middle)
    # Only in the middle: while it searches, the game has a small "Return Home" in the corner that cancels the search.
    if (at := find(words, "return home", x=(0.35, 0.65), y=(0.6, 1))) and not again:
        return seen(RESULTS, at)
    # During an event, its chest comes first: the page then has "Claim Reward" in that place, and costs nothing.
    if (at := find(words, "claim reward", "claim rewards", x=(0.35, 0.65), y=(0.75, 0.95))) and not again and not about_money(words):
        return seen(RESULTS, at)
    if "turnonnotifications" in _together(said(words)) and not again:
        return seen(DIALOG, find(words, "not now", y=(0.55, 0.8)), NEWS)
    if "raidweekendresults" in _together(said(words)) and not again:
        return seen(DIALOG, reason=NEWS)
    # Pages to look through have a "Next" in the same place, and a "Back" beside it.
    if (at := find(words, "next", x=(0.75, 1), y=(0.6, 0.95))) and not again and not find(words, "back", y=(at[1] - 0.03, at[1] + 0.03)):
        return seen(SCOUT, at)
    okay = find(said(words), "okay", "ok", "continue")
    end = find(words, "surrender", "end battle", x=(0, 0.25), y=(0.6, 0.95))
    if end and not okay and not again:
        return seen(BATTLE, end)
    if okay and not again and ENDING.search(_together(said(words))):
        return seen(DIALOG, okay, ENDS)         # the bot's own question, which costs nothing, whatever is read behind it
    money = about_money(words)
    if okay and not again and COLLECTED in _together(said(words)) and not for_sale(words):
        return seen(DIALOG, okay)
    for phrase in BLOCKED_WORDS:
        if phrase in text:
            return seen(BLOCKED, again or (None if money else okay), phrase)
    if again or any(phrase in text for phrase in LOST_WORDS):
        at = again or okay                      # to load the game again costs nothing, also when an offer is behind it
        return seen(LOST, at) if load or at and not money else seen(BLOCKED, reason=NO_CONNECTION)
    if okay and (re.search(r"\b(quit|exit)\b", text) or SEVERAL in _together(words)) and (cancel := find(words, "cancel", "no")):
        return seen(DIALOG, cancel)
    if okay:
        return seen(BLOCKED, reason=MONEY) if money else seen(DIALOG, okay)
    if for_sale(words):                         # the village can be read behind it, and its buttons must not be pressed there
        return seen(DIALOG, reason=NEWS)
    if at := find(words, "attack", x=(0.6, 1), y=(0.6, 1)):
        return seen(ARMY, at)
    if "attackavail" in _together(words):       # the battle menu, while a battle that was cut off is still going on
        return seen(UNKNOWN, reason=COUNTDOWN)
    if at := find(words, "find now"):
        return seen(BUILDER_MENU, at)
    if find(words, "find a match", "find match"):
        at = _normal_match(words)
        return seen(MENU, at) if at else seen(UNKNOWN)
    # The reward for playing every day costs nothing. Its window lies over the village, whose buttons can still be read.
    if "dailyreward" in _together(said(words)) and not money:
        return seen(DIALOG, find(words, "claim", y=(0.5, 0.9)), DAILY)
    home = find(words, "attack", "battle", x=(0, 0.2), y=(0.75, 1))
    # The star bonus: a chest to tap open, in the middle below the word "Tap!", then its reward. The village can often be
    # read behind it. A mine that is selected there has a "Collect" of its own, in a row with "Info" and "Upgrade". With the Build
    # menu open, the button of the village is not there.
    mine = [w.y for w in words if w.key in ("info", "upgrade")]
    prompt = next((w for w in words if re.match(r"(tap|claim|collect)\b", w.key) and not
                   (home and (w.key.startswith("collect") or not 0.35 < w.x < 0.65)
                    or w.key.startswith("collect") and any(abs(w.y - y) < 0.02 for y in mine))), None)
    if prompt and not money:
        return seen(DIALOG, (0.5, 0.5) if prompt.key.startswith("tap") else (prompt.x, prompt.y))
    # The Builder Base has the same buttons, and above "Battle" it counts the stars of the day, like 0/7.
    if home and stars_of_the_day(words):
        return seen(BUILDER_BASE, home)
    return seen(HOME, home) if home else seen(UNKNOWN)


def for_sale(words) -> bool:
    """An offer for real money, like the Gold Pass at the beginning of a season, fills the middle of the screen."""
    return any(SALE.search(w.text) for w in words if 0.25 < w.x < 0.75 and 0.15 < w.y < 0.95) \
        or "getgoldpass" in _together(said(words))


def stars_of_the_day(words) -> tuple[int, int] | None:
    """In the Builder Base: how many stars count for the bonus of the day so far, and how many it takes: up to 12."""
    found = [re.search(rf"([{DIGITS}]+)/([{DIGITS}]+)$", w.text, re.IGNORECASE)
             for w in words if w.x < 0.12 and 0.75 < w.y < 0.87]
    counts = [tuple(int(n.translate(LOOKS_LIKE)) for n in at.groups()) for at in found if at and re.search(r"\d", at[0])]
    return next(((have, need) for have, need in counts if have <= need <= MOST_STARS and need), None)


def read_stars(reader, image) -> tuple[int, int] | None:
    """The same from close up: in a small window, that counter gets lost."""
    x0, y0, x1, y1 = box = (0, 0.75, 0.13, 0.87)
    large = cv2.resize(part(image, box), None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)
    return stars_of_the_day([replace(w, x=x0 + w.x * (x1 - x0), y=y0 + w.y * (y1 - y0)) for w in reader.words(large)])


def _number(text: str) -> int | None:
    """The number in this word. A snowflake behind it can add a dot or a dash, and between digits, a letter is a digit that
    looks like it."""
    digits = re.sub(r"[^\w/%+]", "", text.replace("O", "0").replace("o", "0")).removeprefix("+")
    if sum(map(str.isdecimal, digits)) >= max(3, 0.7 * len(digits)):
        digits = digits.translate(LOOKS_LIKE)
    return int(digits) if digits.isdecimal() else None


def _rows(words: list[Word]) -> list[int]:
    """Numbers from top to bottom. Pieces on one line ('553' '706') are one number."""
    rows: list[list[Word]] = []
    for w in sorted((w for w in words if _number(w.text) is not None), key=lambda w: w.y):
        if rows and abs(rows[-1][0].y - w.y) < 0.015:
            rows[-1].append(w)
        else:
            rows.append([w])
    return [_number("".join(w.text for w in sorted(r, key=lambda w: w.x))) for r in rows]


def _prices(words: list[Word]) -> list[Word]:
    """The numbers among these words, from left to right. Pieces of one number, side by side, are put together."""
    found: list[Word] = []
    for w in sorted((w for w in words if _number(w.text) is not None), key=lambda w: w.x):
        for i, n in enumerate(found):
            left, right = n.x - n.w / 2, w.x + w.w / 2
            if abs(n.y - w.y) < 0.012 and w.x - w.w / 2 - (n.x + n.w / 2) < 0.01:
                found[i] = Word(n.text + w.text, (left + right) / 2, n.y, right - left)
                break
        else:
            found.append(w)
    return found


def loot(words: list[Word]) -> tuple[int, int] | None:
    """(gold, elixir) offered by the enemy base, or None if it cannot be read. While the loot is tripled, the game says
    "Loot Available 3x:" instead of "Available Loot:", with a "3x" behind each number."""
    label = next((w for w in words if re.search("available ?loot|loot ?available", w.key)), None)
    if label is None:
        return None
    rows = _rows([replace(w, text=re.sub(r"\W*\d ?x$", "", w.text)) for w in words
                  if w.x < 0.125 and label.y < w.y < label.y + 0.16])
    most = MOST_LOOT * (EVENT if label.key.startswith("loot") else 1)
    return (rows[0], rows[1]) if len(rows) >= 2 and None not in rows[:2] and max(rows[:2]) < most else None


class Won(NamedTuple):
    """What a battle has brought, the bonus included."""
    gold: int
    elixir: int
    bonus: int = 0              # how much of these two was the bonus
    dark: int = 0               # dark elixir


def winnings(words: list[Word]) -> Won | None:
    """What was won, from the results screen: gold, elixir and dark elixir one below the other, and to the right of them the
    bonus in the same order."""
    got, bonus = (_rows([w for w in words if left < w.x < right and 0.42 < w.y < 0.62]) for left, _, right, _ in RESULT)
    if len(got) < 2 or None in (*got[:3], *bonus[:3]):      # with a full storage, there can be other things on a line
        return None
    gold, elixir, dark = zip(*((rows + [0, 0, 0])[:3] for rows in (got, bonus)))
    return Won(sum(gold), sum(elixir), gold[1] + elixir[1], sum(dark) if sum(dark) < MOST_DARK else 0)


def read_winnings(reader, image) -> Won | None:
    """The same from close up: on the whole image, a digit of the small numbers gets lost now and then."""
    return winnings([word for box in RESULT for word in read_part(reader, image, box)])


def just_white(image, light=170):
    """Only what is as white as a number."""
    mask = cv2.inRange(cv2.cvtColor(image, cv2.COLOR_BGR2HSV), (0, 0, light), (180, 60, 255))
    return cv2.cvtColor(mask, cv2.COLOR_GRAY2BGR)


def rests(cost: int, *amounts: int) -> list[int]:
    """What is left of these amounts when so much has been paid. Not where that would be the end of the same number: with
    500,000 of 10,500,000 left, the first digits may only be hidden."""
    return [left for amount in amounts if (left := amount - cost) > 999 and not str(amount).endswith(str(left))]


def _begin(line) -> int:
    """The column where the number on this line begins: from its last digit to the left, as long as something as bright follows
    closely. What shines through beside it, such as the time of an upgrade in the village, is duller."""
    light = line.min(axis=2).max(axis=0)                    # a colour is dark in one of its three parts
    bright = np.flatnonzero(light >= 0.8 * light.max())
    gaps = np.flatnonzero(np.diff(bright) > 0.7 * len(line))
    return max(0, bright[gaps[-1] + 1 if len(gaps) else 0] - len(line) // 10)


def _stored(reader, image, y, likely=()) -> int | None:
    """The amount on this line of your own storages. What is behind the line can add digits to the left of it, so it is read
    from where the number begins, and once as it is. If that is not the same, the white alone decides. A line that ends with
    one of the `likely` amounts is that one."""
    (left, right), _, half = STORAGES
    aside = LIST_WIDTH * list_open(image)

    def line(start) -> np.ndarray:
        return part(image, (start - aside, y - half, right - aside, y + half))

    wide = line(left)
    number, all_of_it = (_number(reader.line(cut, 0.8)) for cut in (wide[:, _begin(wide):], wide))
    read = {number, all_of_it} - {None}
    if not read:
        alone = reader.line(line(LAST_DIGIT), 0.5)          # one digit alone, such as 0, gets lost in the wide picture
        return _number(alone) if len(alone) == 1 else None
    for amount in likely:
        if any(str(one).endswith(str(amount)) for one in read):
            return amount
    if len(read) == 1:
        return read.pop()
    white = _number(reader.line(just_white(wide, 195), 0.8))
    return white if white in read else number if str(all_of_it).endswith(str(number)) else None


def read_storages(reader, image) -> tuple[int, int] | None:
    """(gold, elixir) in your own storages."""
    gold, elixir = (_stored(reader, image, y) for y in STORAGES[1])
    return None if gold is None or elixir is None else (gold, elixir)


def read_dark(reader, image) -> int | None:
    """The dark elixir there."""
    return _stored(reader, image, DARK)


def read_one(reader, image, kind: str, likely=()) -> int | None:
    """Only one kind of loot there, since another one can be hidden. It is `likely` one of these amounts."""
    return _stored(reader, image, dict(zip(("gold", "elixir", "dark elixir"), (*STORAGES[1], DARK)))[kind], likely)


def _digits(star):
    """The part of the star that has the number of the level: white pieces as high as digits, side by side."""
    hsv, (high, wide) = cv2.cvtColor(star, cv2.COLOR_BGR2HSV), star.shape[:2]
    pieces = cv2.connectedComponentsWithStats(cv2.inRange(hsv, (0, 0, 186), (180, 39, 255)), connectivity=4)[2][1:]
    groups = [[0, 0]]
    for x, w in sorted((x, w) for x, _, w, h, _ in pieces.tolist() if h > high / 3 and x + w < wide):
        if groups[-1][1] and x - groups[-1][1] <= max(3, wide // 8):
            groups[-1][1] = x + w
        else:
            groups.append([x, x + w])
    left, right = max(groups, key=lambda group: group[1] - group[0])
    return star[:, max(0, left - 2):right + 2] if right else star


def _level(reader, image) -> int:
    """The level of the player, 0 if it cannot be read. A tip of the star beside a short number can look like one more digit."""
    star = part(image, BADGE)
    text = reader.line(star, 0.95) or reader.line(_digits(star), 0.9) or reader.line(star)
    level = int(re.sub(r"\D", "", text) or 0)
    return level if level <= MOST_LEVEL else level // 10


def player(reader, image) -> tuple[int, str] | None:
    """The level and the name at the top left of the village. The name can be "": some cannot be read."""
    level = _level(reader, image)
    names = [w for w in read_part(reader, image, PLAYER) if w.x - w.w / 2 > 0.05] if level else []
    # the clan is on the line below, and the timers of buildings can shine through on the lines above
    return (level, " ".join(w.text for w in names if abs(w.y - NAME) < 0.013)) if level else None


def read_player(reader, grab, wait) -> tuple[int, str] | None:
    """Whose village this is, if two pictures in a row say the same: a coin that flies by can hide a letter or a digit."""
    last = player(reader, grab())
    for _ in range(3):
        wait(0.5)
        now = player(reader, grab())
        if last and now and last[0] == now[0] and not another_player(last, now):
            return now
        last = now
    return None


def _letters(name: str) -> str:
    return re.sub(r"[\W_]", "", name.lower())


def alike(one: str, other: str) -> bool:
    """Whether these are probably two readings of the same name."""
    names = _letters(one), _letters(other)
    return bool(names[0]) and names[0] == names[1] or min(map(len, names)) > 2 and SequenceMatcher(None, *names).ratio() > 0.6


def another_player(one, other) -> bool:
    """Whether these two are different accounts. Many people give all their accounts nearly the same name, and some names
    can hardly be read, so the levels have to fit, too."""
    names = [_letters(name) for _, name in (one, other)]
    apart = abs(one[0] - other[0])
    if all(len(name) > 2 and name.isascii() for name in names):
        if SequenceMatcher(None, *names).ratio() <= 0.35:
            return True
        if names[0] == names[1]:
            return apart > 10                           # it can have gone up some levels without the bot
    return apart > 2


def counters(reader, image, places=()) -> dict[float, int]:
    """What is left on the troop bar: where each "x12" counter ends -> its number. Used-up cards are left out. `places` are
    those that are known already. The others are found by their white digits."""
    (left, right), top, bottom = COUNTER
    h, w = image.shape[:2]
    white = (image[int(0.857 * h):int(0.9 * h)].min(axis=2) > 170).astype(np.uint8)
    white -= cv2.morphologyEx(white, cv2.MORPH_OPEN, np.ones((1, int(0.014 * w)), np.uint8))        # the light line above a card
    framed = white.mean(axis=0) > 0.9                       # the chosen card has a white frame
    columns = np.flatnonzero(white[:int(0.028 * h)].any(axis=0) & ~framed) / w
    groups = np.split(columns, np.flatnonzero(np.diff(columns) > 0.008) + 1) if len(columns) else []
    new = [float(group[-1]) for group in groups if 0.009 < group[-1] - group[0] < 0.045]
    found = {}
    for at in [*places, *(at for at in new if all(abs(at - known) > 0.02 for known in places))]:
        counter = part(image, (at - left, top, at + right, bottom))
        for picture in (counter, just_white(counter)):              # an unsure number can get clear without what is behind it
            if text := re.fullmatch(r"[x×]([\dil|]{1,3})\W*", reader.line(picture, sure=0.7).lower()):
                if n := int(re.sub(r"\D", "1", text[1])):       # a 1 can look like a letter
                    found[at] = n
                break
    return dict(sorted(found.items()))


def bar_counts(words: list[Word]) -> dict[float, int]:
    """The same as counters(), from the words on the picture. It finds most of the counters, also on the chosen card."""
    left = {}
    for w in sorted(words, key=lambda w: w.x):
        counter = re.fullmatch(r"[x×](\d+)", w.text.lower().replace(" ", ""))
        if w.y > 0.8 and counter and int(counter[1]):
            left[w.x + w.w / 2] = int(counter[1])
    return left


def moved(before, after) -> tuple[float, float] | None:
    """How far the map has moved from one picture of a battle to the next: right and down, as parts of the picture. Pieces of
    the first picture are looked for in the second. None when too few of them are found again at the same distance."""
    wide, high = 480, 270
    first, then = (cv2.cvtColor(cv2.resize(im, (wide, high), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
                   for im in (before, after))
    steps = []
    for x in range(110, 350, 40):                           # between the texts and buttons on both sides
        for y in range(30, 185, 30):
            found = cv2.matchTemplate(then[24:216, x - 12:x + 52], first[y:y + 28, x:x + 40], cv2.TM_CCOEFF_NORMED)
            _, sure, _, (right, down) = cv2.minMaxLoc(found)
            if sure > 0.7:
                steps.append((right - 12, down + 24 - y))
    if not steps:
        return None
    best = max(steps, key=lambda at: sum(abs(at[0] - x) < 3 and abs(at[1] - y) < 3 for x, y in steps))
    near = [step for step in steps if abs(step[0] - best[0]) < 3 and abs(step[1] - best[1]) < 3]
    return tuple(float(np.mean(way)) / size for way, size in zip(zip(*near), (wide, high))) if len(near) > 3 else None


def reward(words: list[Word]) -> tuple[str, tuple[float, float]] | None:
    """What to take when the game lets you pick a reward in a battle: the most gold or elixir. Without any, the card in
    the middle: until one is picked, the game can hold up the results for half a minute."""
    if not any("pick a reward" in w.key for w in words):
        return None
    offers = []
    for w in words:
        if w.key in ("gold", "elixir") and 0.5 < w.y < 0.8:
            above = [o for o in words if abs(o.x - w.x) < 0.09 and o.y < w.y]
            amount = max((_number(o.text) or 0 for o in above if w.y - o.y < 0.12), default=0)
            if not any(o.key == "full" for o in above):
                offers.append((amount, w.key, (w.x, w.y)))
    return max(offers)[1:] if offers else ("the middle card", (0.5, 0.5))


def damage(words: list[Word]) -> int | None:
    """Percent destroyed, from the "Overall Damage" on the right."""
    return next((int(w.text[:-1]) for w in words if w.x > 0.9 and 0.7 < w.y < 0.87
                 and re.fullmatch(r"\d{1,3}%", w.text)), None)


def league(words: list[Word]) -> int | None:
    """The number of the league on the badge in the top left corner. Players who do not fight for a league have none."""
    return next((int(w.text) for w in words if w.x < 0.05 and w.y < 0.09 and re.fullmatch(r"\d{1,2}", w.text)), None)


# --- the fight --------------------------------------------------------------------------------------------------
# Health bars: the colours, and the least width. Green ones are above your troops, purple ones above what they attack.
HEALTH = (((22, 190, 120), (62, 255, 255), 6), ((128, 215, 130), (153, 255, 255), 3))


def fight(image) -> list[tuple[float, float]]:
    """Where your troops fight. Troops and buildings that were hit have a small health bar above them for a moment: an
    even strip of colour in a dark frame, 25 x 5 pixels on a picture 996 high."""
    high, wide = image.shape[:2]
    frame, bright, found = round(25 * high / 996), image.max(axis=2), []
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    for low, top, least in HEALTH:
        strips = cv2.connectedComponentsWithStats(cv2.inRange(hsv, low, top), connectivity=4)[2]
        w, h, area = strips[:, 2], strips[:, 3], strips[:, 4]
        fits = (w >= least) & (w <= 2 * frame) & (h >= 2) & (h <= 1 + frame / 5) & (area >= 0.8 * w * h)
        for x, y, w, h, _ in strips[fits].tolist():
            at = (x + frame / 2) / wide, y / high + 0.035       # what it belongs to is below the bar
            if y < 3 or abs(at[0] - 0.5) / 0.42 + abs(at[1] - 0.46) / 0.56 > 1:
                continue                                        # not on the map of the base
            strip = image[y:y + h, x:x + w].astype(int)
            uneven = abs(strip[:, 1:] - strip[:, :-1]).mean()
            dark = 0.62 * bright[y:y + h, x:x + w].mean()
            rims = [bright[a:b, max(0, x - 1):x - 1 + frame].mean(axis=1).min() for a, b in ((y - 3, y), (y + h, y + h + 3))]
            if uneven < 6 and min(rims) < dark and max(rims) < 1.6 * dark:
                found.append(at)
    return found


# --- where the loot is ------------------------------------------------------------------------------------------
def elixir_storages(image) -> list[tuple[float, float]]:
    """Where the elixir storages of a base are, with the camera zoomed all the way out: large pink globes."""
    high, wide = image.shape[:2]
    scale, found = high / 996, []
    pink = cv2.inRange(cv2.cvtColor(image, cv2.COLOR_BGR2HSV), (143, 90, 120), (158, 255, 255))
    pink = cv2.morphologyEx(pink, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (round(5 * scale) or 1,) * 2))
    for x, y, w, h, area in cv2.connectedComponentsWithStats(pink, connectivity=4)[2][1:].tolist():
        x, y = (x + w / 2) / wide, (y + h / 2) / high
        on_the_map = abs(x - 0.5) / 0.4 + abs(y - 0.44) / 0.52 < 1
        if on_the_map and 26 < w / scale < 75 and 14 < h / scale < 70 and 0.7 < w / h < 2.6 and area > 0.55 * w * h:
            found.append((x, y))
    return found


# --- mines and collectors ---------------------------------------------------------------------------------------
LIGHT = (0, 0, 125), (179, 120, 255)                    # the box of a bubble
IN_BUBBLE = {"gold": ((17, 150, 140), (33, 255, 255)), "elixir": ((140, 120, 60), (170, 255, 255)),
             "dark elixir": ((0, 0, 0), (179, 255, 75))}
NIGHT_BUBBLE = {"gold": IN_BUBBLE["gold"], "elixir": ((128, 120, 60), (170, 255, 255))}
CART_BUBBLE = 0.55, 0.56, 0.042         # that of the cart is to the right of this and above this, and so far above the cart


def _in_village(x: float, y: float) -> bool:
    """Away from the edges, where the game has buttons of its own in front of the village: the chat and the clan war on
    the left, the player at the top left, the way to the gem shop at the top right, Battle, the shop and Build below."""
    return 0.09 < x < 0.91 and 0.07 < y < 0.84 and not (y < 0.26 and x > 0.78) and not (y < 0.15 and x < 0.3)


def bubbles(image, night=False) -> dict[str, list[tuple[float, float]]]:
    """Where a mine, a collector or a drill in the village has something to collect: a light box with a coin or a drop
    in it, by what is in it. When the storage is full the box is orange, and it is not among these. `night`: in the Builder
    Base, where the elixir is more blue, and where there are boxes with something else, "" here."""
    scale = LARGE / image.shape[0]                      # the sizes below are for a picture this high
    if scale < 0.99:
        image = cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    elif scale > 1.01:
        image = enlarged(image)
    hsv, found = cv2.cvtColor(image, cv2.COLOR_BGR2HSV), {}
    boxes = cv2.connectedComponentsWithStats(cv2.inRange(hsv, *LIGHT), connectivity=4)[2]
    for x, y, w, h, area in boxes[1:].tolist():
        if 32 <= w <= 50 and 0.8 < w / h < 1 and area > 0.3 * w * h:
            cx, cy, r = x + w // 2, y + int(w * 0.45), int(w * 0.32)
            inside = hsv[cy - r:cy + r, cx - r:cx + r]
            at = cx / image.shape[1], cy / image.shape[0]
            kinds = [kind for kind, colours in (NIGHT_BUBBLE if night else IN_BUBBLE).items()
                     if cv2.countNonZero(cv2.inRange(inside, *colours)) > 0.4 * (2 * r) ** 2]
            for kind in (kinds or [""] * night) * _in_village(*at):
                found.setdefault(kind, []).append(at)
    return found


def night_cart(image) -> tuple[float, float] | None:
    """Where the elixir cart is in the Builder Base, by the bubble above it: with elixir, or with axes while there is not much
    in it yet. A collector there has the same bubble, but it is further down."""
    found = bubbles(image, night=True)
    for kind in ("elixir", ""):
        if near := [(y, x) for x, y in found.get(kind, ()) if x > CART_BUBBLE[0] and y < CART_BUBBLE[1]]:
            y, x = min(near)
            return x, y + CART_BUBBLE[2]
    return None


# --- the way to the Builder Base --------------------------------------------------------------------------------
# The lower edge of a sign: light blue, with a point in its middle. The sea can have nearly the same colour, and then the two become one
# large area. So it is looked for with narrower ranges, too.
TIPS = ((86, 55, 165), (108, 200, 255)), ((88, 80, 165), (103, 200, 255)), ((90, 100, 165), (102, 200, 255)), ((90, 55, 195), (102, 200, 255))
PALE = (0, 0, 165), (180, 80, 255)


def boat(image) -> tuple[float, float] | None:
    """The sign above the boat in the village: a small ship with a red sail on a light ground, always on the left. With the
    camera zoomed all the way out, it is 26 pixels wide on a picture 700 high."""
    high, wide = image.shape[:2]
    scale, found, hsv = high / 700, [], cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    close = np.ones((round(5 * scale) | 1,) * 2, np.uint8)
    tips = [cv2.morphologyEx(cv2.inRange(hsv, *tip), cv2.MORPH_CLOSE, close) for tip in TIPS]
    for x, y, w, h, area in (row for one in tips for row in cv2.connectedComponentsWithStats(one, connectivity=8)[2][1:].tolist()):
        if not (20 < w / scale < 31 and 7 < h / scale < 13 and area > 0.35 * w * h and x < 0.45 * wide):
            continue
        above = hsv[max(0, y - round(0.7 * w)):y, x:x + w].copy()
        if above.shape[0] < 0.6 * w:
            continue
        pale = cv2.countNonZero(cv2.inRange(above, *PALE)) / (above.shape[0] * w)
        above[..., 0] = (above[..., 0].astype(int) + 8) % 180       # red is at both ends of the hues
        red = cv2.countNonZero(cv2.inRange(above, (0, 100, 110), (17, 255, 255))) / (above.shape[0] * w)
        if red > 0.02 and pale > 0.12:
            found.append((red, ((x + w / 2) / wide, (y - 0.3 * w) / high)))
    return max(found)[1] if found else None


# --- walls ------------------------------------------------------------------------------------------------------
# The button at the bottom left has a sword in the village and two axes in the Builder Base. This is how light 12 x 8 points of it are.
BATTLE_ICON = 0.017, 0.848, 0.094, 0.940
SWORD = """
195 195 195 195 196 196 196 193 164 175 180 195
194 194 195 196 197 198 186 176 248 200 152 194
194 197 200 203 205 184 192 250 198 144 167 194
195 202 208 181 166 182 232 184 146 166 201 195
198 209 215 160 215 192 164 139 186 215 208 197
199 212 215 138 184 159 124 204 217 216 211 198
195 180 171 136 114 145 170 215 214 212 206 195
190 165 140 137 208 182 208 208 206 202 196 190"""
AXES = """
195 195 195 173 177 196 196 174 172 195 195 195
194 194 153 121 143 179 174 132 133 156 194 194
186 165 140 137 127 141 118 128 144 151 175 190
194 142 140 130 103 119 110 106 130 146 150 195
198 180 128 118 193 97 115 190 120 134 183 197
199 212 213 182 140 112 114 149 182 214 211 198
195 206 212 144 107 190 184 109 150 212 206 195
190 196 202 168 159 209 209 154 173 202 196 190"""
ICONS = {HOME: SWORD, BUILDER_BASE: AXES}
NIGHT_X = 0.8, 0.13, 0.9, 0.25          # around the red X of the pages behind Attack! in the Builder Base
FILTERED, SELECTED = (0.765, 0.07, 0.975, 0.6), ((16, 150, 200), (26, 255, 255))      # see filtered
LIST_X, WINDOW_X = (0.984, 0.032), (0.884, 0.077)       # the red X of the Build list, and of the window to upgrade
LAB_X = 0.824, 0.068                                        # of the one for a troop in the Star Laboratory
NIGHT_WINDOW_X, NIGHT_TITLE = (0.782, 0.137), re.compile(r"upgradetolevel")     # of the one for a wall in the Builder Base


BUILDERS = 6                # a village has no more than that, so a seventh is the goblin


def free_builders(words: list[Word], goblin: int = 0) -> int | None:
    """Without the goblin of an event, if he is one of so many. From the "1/6" above the Build button. The "0/1" to the right of it is the laboratory's: the two can be read
    as one word, but the laboratory's alone says nothing about builders."""
    for w in words:
        counter = re.match(r"([\dOo])/(\d)", w.text)
        if 0.88 < w.x < 0.955 and 0.75 < w.y < 0.87 and counter:
            free = int(counter[1]) if counter[1].isdigit() else 0
            return max(0, free - (int(counter[2]) in (goblin, BUILDERS + 1)))
    return None


def list_rows(words: list[Word]) -> list[Word]:
    return [w for w in words if w.x > 0.76 and 0.1 < w.y < 0.87]


def names_wall(words: list[Word]) -> bool:
    """There is a wall in the Build list, with or without a price that can be read."""
    return any(re.match("[wv]+ ?a", name.key) for name in list_rows(words))


def wall_rows(words: list[Word]) -> list[tuple[int, tuple[float, float], int]]:
    """(price, place, how many) of every wall level in the Build list: "Wall x 137", or just "Wall" for one."""
    rows = []
    for name in list_rows(words):
        if one := re.fullmatch(rf"walls?( ?x? ?([{DIGITS}][{DIGITS} ]*))?", name.key):
            beside = [w for w in list_rows(words) if w.x > name.x and -0.02 < w.y - name.y < 0.05]
            prices = [p for p in (_number(w.text) for w in _prices([_clear(w) for w in beside])) if p >= 1000]
            if prices:
                rows.append((prices[0], (name.x, name.y), _count(one[2]) if one[2] else 1))
    return rows


def _clear(word: Word) -> Word:
    """The same word, but if it is a long number, without the letters that some of its digits look like: "4 0D0 000"."""
    text = word.text.translate(LOOKS_LIKE)
    return replace(word, text=text) if len(re.findall(r"\d", word.text)) > 3 and re.fullmatch(r"[\d .,']+", text) else word


def _price(word: Word) -> Word:
    """The same word, but if it can only be a number, without its letters, however many there are: "BOD 000". For places where
    there is nothing but prices."""
    text = word.text.translate(LOOKS_LIKE)
    return replace(word, text=text) if re.fullmatch(r"\d[\d .,']+", text) else word


def like_price(number: int | None, price: int) -> bool:
    """This is the price, or a bad look at it: as many digits, and those that differ are easily taken for each other. Which
    price is asked for is known, so this only has to tell its button from others."""
    read, right = str(number), str(price)
    return len(read) == len(right) and all(a == b or {a, b} <= set("0368") for a, b in zip(read, right)) \
        and 2 * sum(a == b for a, b in zip(read, right)) >= len(right)


def _count(text: str) -> int:
    """A small number in which some digits can look like letters."""
    return int(text.translate(LOOKS_LIKE).replace(" ", ""))


def selected_walls(words: list[Word], price: int = 0) -> int | None:
    """How many walls are selected after "Upgrade More". If one costs `price`: from what all of them cost, the number on two
    buttons. Or else from the line above, "Wall (Level 9) x 12", which is hard to read between walls."""
    many = None
    for title in words:
        if title.key.startswith("wall") and title.y < 0.75:
            line = sorted((w for w in words if abs(w.y - title.y) < 0.015), key=lambda w: w.x)
            text = re.sub(r"[^a-z\d]", "", "".join(w.text for w in line).lower().replace("×", "x"))
            if found := re.search(rf"level.{{1,3}}x([{DIGITS}]+)$", text):
                many = _count(found[1])
    if many is None and not add_wall(words) and not find(words, "remove", "remove wall", y=(0.75, 0.9)):
        return None                                         # the buttons of a single wall
    costs = [str(_number(w.text)) for w in _prices([w for w in words if 0.7 < w.y < 0.8 and 0.2 < w.x < 0.8])]
    if len(costs) == 1:                                     # both were read as one number
        costs = [costs[0][:len(costs[0]) // 2], costs[0][len(costs[0]) // 2:]]
    if price and len(costs) == 2 and costs[0] == costs[1] and int(costs[0] or 1) % price == 0:
        many = int(costs[0]) // price
    return many


def add_wall(words: list[Word]) -> list[tuple[float, float]]:
    """The buttons that select more walls: for ten of them, if there are so many, and for one."""
    both = find(words, "add wall add wall", y=(0.75, 0.9))
    if both:                                                # their words were read as one
        return [(both[0] - 0.04, both[1]), (both[0] + 0.04, both[1])]
    return sorted(find_all(words, "add wall", y=(0.75, 0.9)))


def walls_question(words: list[Word], price: int, kind: str) -> tuple[float, float] | None:
    """Where Okay is, if the game asks "Do you really want to upgrade the selected Walls for ... Elixir?", for exactly this
    much gold or elixir. Signs of buildings beside that window do not belong to it."""
    middle = sorted((w for w in words if 0.3 < w.x < 0.7 and 0.38 < w.y < 0.58), key=lambda w: (round(w.y * 40), w.x))
    asked = re.search(r"selectedwallsfor(.+?)(?:builder)?(gold|elixir)$", _together(middle))
    if asked is None or _number(asked[1]) != price or asked[2] != kind:
        return None
    return find(words, "okay", x=(0.5, 0.7), y=(0.5, 0.75))


def share(image, box, *hues, saturation=140, value=130, most=255) -> float:
    """How much of a box (x0, y0, x1, y1) has one of these hues, 0..1."""
    h, w = image.shape[:2]
    x0, y0, x1, y1 = (max(0.0, min(1.0, v)) for v in box)
    area = image[int(y0 * h):int(y1 * h) + 1, int(x0 * w):int(x1 * w) + 1]
    hsv = cv2.cvtColor(area, cv2.COLOR_BGR2HSV)
    masks = [cv2.inRange(hsv, (low, saturation, value), (high, 255, most)) for low, high in hues]
    return sum(int(cv2.countNonZero(m)) for m in masks) / (area.shape[0] * area.shape[1])


def _money(image, x0: float, x1: float, y: float, high=0.018) -> str | None:
    """What is drawn on this line: a gold coin, an elixir drop, or neither (a gem, an item, nothing)."""
    box = (x0, y - high, x1, y + high)
    gold = share(image, box, (18, 34), saturation=150, value=170)
    elixir = share(image, box, (135, 168), saturation=110)
    return "gold" if gold > 0.03 > elixir else "elixir" if elixir > 0.03 > gold else None


def pay_buttons(image, words: list[Word], price: int) -> dict[str, tuple[float, float]]:
    """The Upgrade buttons of the selected wall, by what they cost: the price is at the top of each button, with its
    coin or drop on the right, further out behind a long price. Beside the button are golden walls. Upgrade More has no
    price, and the button for a wall ring has neither coin nor drop."""
    line = _prices([_price(w) for w in words if 0.7 < w.y < 0.8 and 0.2 < w.x < 0.8])
    line = [w for w in line if str(price) in str(_number(w.text))       # two prices can be read as one word
            or like_price(_number(w.text), price)]
    y, found = line[0].y if line else 1, {}
    for w in words:
        if w.key == "upgrade" and y < w.y < y + 0.12 and any(abs(p.x - w.x) < p.w / 2 + 0.01 for p in line):
            kind = next((k for end in (0.03, 0.036) if (k := _money(image, w.x + 0.018, w.x + end, y, high=0.01))), None)
            found.setdefault(kind, []).append((w.x, y + 0.045))
    return {kind: places[0] for kind, places in found.items() if kind and len(places) == 1}


def wall_window(image, words: list[Word], price: int, kind: str) -> tuple[float, float] | None:
    """Where Confirm is, if this is the window to upgrade a wall for exactly this price in gold or elixir. While walls are
    on sale, the price is as yellow as a coin, and the old one is below it, crossed out: only what comes behind them counts."""
    title = " ".join(w.key for w in words if w.y < 0.15)
    confirm = find(words, "confirm", x=(0.5, 0.9), y=(0.7, 1))
    if confirm is None or "upgrade wall" not in title or "gem" in " ".join(w.key for w in words):
        return None
    x, y = confirm
    costs = sorted(_prices([w for w in words if abs(w.x - x) < 0.08 and 0 < w.y - y < 0.1]), key=lambda w: w.y)
    if len(costs) not in (1, 2) or _number(costs[0].text) != price:
        return None
    end = max(w.x + w.w / 2 for w in costs) + 0.003
    return confirm if _money(image, end, end + 0.042, (costs[0].y + costs[-1].y) / 2) == kind else None


def night_window_open(image, words: list[Word]) -> bool:
    """The window to upgrade a wall in the Builder Base is open. It says "Upgrade to level 5?" at its top, without a name, and
    its red X has another place than that of the village."""
    return bool(NIGHT_TITLE.search(_together([w for w in words if 0.3 < w.x < 0.7 and 0.08 < w.y < 0.19]))) \
        and _red_x(image, *NIGHT_WINDOW_X)


def lab_window_open(image, words: list[Word]) -> bool:
    """The window for a troop in the Star Laboratory is open. It says "Upgrade to level 7?", without the name of the troop, or
    "Upgrade Units" once the upgrade has begun."""
    (x, y), says = LAB_X, _together([w for w in words if 0.3 < w.x < 0.7 and 0.04 < w.y < 0.1])
    red = share(image, (x - 0.016, y - 0.028, x + 0.016, y + 0.028), (0, 8), (172, 180), saturation=70) > 0.4
    return ("level" in says or "upgradeunits" in says) and (red or _red_x(image, x, y))


def lab_begun(image, words: list[Word]) -> tuple[str, int] | None:
    """That window goes on with "Upgrading: Bomber (Level 7)" once the upgrade has begun: (the name, the level). A green button
    beside that takes gems, and a book lies below it: only the red X may be pressed then."""
    if not lab_window_open(image, words) or "upgrading" not in _together([w for w in words if 0.25 < w.x < 0.5 and 0.13 < w.y < 0.19]):
        return None
    line = " ".join(w.key for w in sorted((w for w in words if 0.25 < w.x < 0.6 and 0.187 < w.y < 0.235), key=lambda w: w.x))
    found = re.search(rf"(.+?) ?level ?([{DIGITS}]+)", line)
    return (found[1], _count(found[2])) if found else None


def lab_payment(image, words: list[Word]) -> tuple[int, str, tuple[float, float], int] | None:
    """(price, kind of loot, where to pay, the new level) in that window. Its only button is green, with just the price on it. Once
    the upgrade has begun, a button in its place takes gems: that has neither a coin nor a drop."""
    title = re.search(r"upgradetolevel(\d+)", _together([w for w in words if 0.3 < w.x < 0.7 and 0.04 < w.y < 0.1]))
    if not title or not lab_window_open(image, words) or "gem" in " ".join(w.key for w in words):
        return None
    costs = _prices([_price(w) for w in words if 0.66 < w.x < 0.84 and 0.82 < w.y < 0.92])
    if len(costs) != 1:
        return None
    cost = costs[0]
    end = cost.x + cost.w / 2 + 0.003
    green = share(image, (cost.x - cost.w / 2, cost.y - 0.03, end, cost.y + 0.03), (35, 62), saturation=90, value=120) > 0.3
    kind = _money(image, end, end + 0.055, cost.y)
    return (_number(cost.text), kind, (cost.x + 0.015, cost.y), int(title[1])) if green and kind else None


def night_wall_window(image, words: list[Word], price: int, kind: str) -> tuple[float, float] | None:
    """Where to pay, if this is the window to upgrade walls in the Builder Base for exactly this price in its gold or elixir.
    Its only button is green and has no word on it, just the price with a coin or a drop behind it."""
    if not any(w.key.startswith("wall") and w.x < 0.45 and 0.17 < w.y < 0.3 for w in words):
        return None
    pays = night_payment(image, words)
    good = pays and pays[1] == kind and pays[0] <= price and like_price(pays[0], price)     # more than the list says is refused
    return pays[2] if good else None


def night_payment(image, words: list[Word]) -> tuple[int, str, tuple[float, float]] | None:
    """(price, kind of loot, where to pay) in that window, whatever it is about."""
    if not night_window_open(image, words) or "gem" in " ".join(w.key for w in words):
        return None
    costs = _prices([_price(w) for w in words if 0.4 < w.x < 0.6 and 0.77 < w.y < 0.86])
    if len(costs) != 1:
        return None
    cost = costs[0]
    end = cost.x + cost.w / 2 + 0.003
    green = share(image, (cost.x - cost.w / 2, cost.y - 0.03, end, cost.y + 0.03), (35, 62), saturation=90, value=120) > 0.3
    kind = _money(image, end, end + 0.05, cost.y)
    return (_number(cost.text), kind, (cost.x + 0.015, cost.y)) if green and kind else None


def night_subject(words: list[Word]) -> tuple[str, int] | None:
    """What that window is about, by the name at its top left, and the level that it would have."""
    level = re.search(r"upgradetolevel(\d+)", _together([w for w in words if 0.3 < w.x < 0.7 and 0.08 < w.y < 0.19]))
    names = [w for w in words if w.x < 0.45 and 0.17 < w.y < 0.3 and sum(c.isalpha() for c in w.text) > 2]
    if not level or not names:
        return None
    top = min(w.y for w in names)
    return " ".join(w.key for w in sorted(names, key=lambda w: w.x) if w.y < top + 0.02), int(level[1])


def _red_x(image, x: float, y: float) -> bool:
    return share(image, (x - 0.012, y - 0.02, x + 0.012, y + 0.02), (0, 8), (172, 180), saturation=70) > 0.25


def list_open(image) -> bool:
    """The Build list on the right side is open: its red X is in its corner."""
    return _red_x(image, *LIST_X)


def filtered(image) -> bool:
    """The player has set a filter in the Build menu, and the game keeps it: there is an orange bar as wide as the list above its
    first cards, or below what is being upgraded. What is written on it is still to be read."""
    left, top, right, bottom = FILTERED
    hsv = cv2.cvtColor(part(image, FILTERED), cv2.COLOR_BGR2HSV)
    rows = (cv2.inRange(hsv, *SELECTED) > 0).mean(axis=1) > 0.6
    return bool(rows.any()) and _longest(rows) > 0.02 / (bottom - top) * rows.size


def _longest(flags) -> int:
    longest = run = 0
    for flag in flags:
        run = run + 1 if flag else 0
        longest = max(longest, run)
    return longest


def filters_on(image, words) -> list[tuple[float, float]] | None:
    """The filters that are selected in the window behind the button beside the title of the Build menu: a kind of loot, or a type
    of upgrade. None if that window is not open. Its last part only sorts the list."""
    end = find(words, "sorting", x=(0.42, 0.5))
    if not end or not find(words, "cost max", "cost min", y=(end[1], 1)):
        return None
    top = min((y for _, y in find_all(words, "resource", y=(0, end[1] - 0.2))), default=end[1] - 0.344)      # its first title
    places = [(x, top + 0.065) for x in (0.477, 0.597)] + [(w.x, w.y) for w in words if top + 0.16 < w.y < end[1] - 0.03]
    return [(x, y) for x, y in places if share(image, (x - 0.049, y - 0.015, x - 0.037, y + 0.015), (16, 26), saturation=150, value=200) > 0.7]


def which_base(image) -> str | None:
    """HOME or BUILDER_BASE, by the button that starts an attack, or None if it cannot be seen. A page can be open in front."""
    points = cv2.resize(cv2.cvtColor(part(image, BATTLE_ICON), cv2.COLOR_BGR2GRAY), (12, 8), interpolation=cv2.INTER_AREA).ravel()
    if points.std() < 5:
        return None
    for state, icon in ICONS.items():
        if np.corrcoef(points, np.array(icon.split(), float))[0, 1] > 0.7:
            return state
    return None


def night_bars(image) -> tuple[float | None, float | None]:
    """How full the storages of gold and elixir are in the Builder Base, 0 to 1. Their bars fill from the right. None for what
    cannot be seen: the first part of it is behind the coin and the drop."""
    made, (left, right, zero) = [], NIGHT_BAR
    for (top, bottom), (low, high) in NIGHT_BARS:
        piece = part(image, (left, top, right, bottom))
        if not piece.size:                      # a tiny window of the game
            made.append(None)
            continue
        hsv = cv2.cvtColor(piece, cv2.COLOR_BGR2HSV)
        filled = (cv2.inRange(hsv, (low, 150, 70), (high, 255, 255)) > 0).mean(axis=0) > 0.5
        lit = np.cumsum(filled[::-1]) / np.arange(1, filled.size + 1) > 0.95        # from the right up to each column
        many = int(np.flatnonzero(lit & filled[::-1]).max(initial=-1)) + 1
        made.append(min(1.0, (zero - right + many / filled.size * (right - left)) / (zero - left)) if many > 2 else None)
    return tuple(made)


def night_stars(image) -> int | None:
    """The stars of the battle that is on in the Builder Base, beside "Overall Damage": gold ones on the first base, and silver
    ones in their place on the second one."""
    marks = [share(image, (x - 0.004, NIGHT_STARS[1] - 0.007, x + 0.004, NIGHT_STARS[1] + 0.007), hue, saturation=low, value=170) > 0.6
             for hue, low in (((90, 115), 30), ((12, 30), 130)) for x in NIGHT_STARS[0]]
    silver, gold = sum(marks[:3]), sum(marks[3:])
    return 3 + silver if silver else gold


def night_base(image) -> tuple[float, float] | None:
    """The middle of the base that is attacked in the Builder Base, by the warm colours of its buildings: the ground, trees and
    walls have none. Asked before the first troop, since it finds something on any other page, too. None: it cannot tell."""
    high, wide = image.shape[:2]
    warm = cv2.inRange(cv2.cvtColor(image, cv2.COLOR_BGR2HSV), (8, 130, 150), (32, 255, 255))
    y, x = np.ogrid[:high, :wide]
    warm[abs(x / wide - 0.51) / 0.38 + abs(y / high - 0.43) / 0.43 > 1] = 0             # beside the map
    warm[int(0.8 * high):] = 0
    warm[:int(0.1 * high), int(0.42 * wide):int(0.58 * wide)] = 0                       # the clock
    _, _, stats, centres = cv2.connectedComponentsWithStats(cv2.morphologyEx(warm, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8)))
    spots = np.array([(cx / wide, cy / high, area ** 0.5) for (*_, area), (cx, cy) in zip(stats[1:], centres[1:])
                      if area >= 12 * (wide / 1239) ** 2])
    if len(spots) < 15:
        return None
    middle = []
    for line in (0, 1):
        order = np.argsort(spots[:, line])
        part_of = np.cumsum(spots[order, 2]) / spots[:, 2].sum()
        ends = [spots[order[min(len(order) - 1, np.searchsorted(part_of, end))], line] for end in (0.03, 0.97)]     # without lamps far away
        middle.append(float(sum(ends) / 2))
    return tuple(middle) if 0.3 < middle[0] < 0.75 and 0.35 < middle[1] < 0.65 else None


def night_x(image) -> tuple[float, float] | None:
    """The red X of the page with "Find Now!", or of the one with the army behind it."""
    high, wide = image.shape[:2]
    hsv = cv2.cvtColor(part(image, NIGHT_X), cv2.COLOR_BGR2HSV)
    red = ((hsv[..., 0] <= 8) | (hsv[..., 0] >= 172)) & (hsv[..., 1] > 150) & (hsv[..., 2] > 100)
    red = cv2.morphologyEx(red.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((max(3, round(0.015 * high)),) * 2, np.uint8))
    _, _, stats, centres = cv2.connectedComponentsWithStats(red)
    for (_, _, w, h, _), (x, y) in sorted(zip(stats[1:], centres[1:]), key=lambda found: -found[0][4]):
        if 0.03 < w / high < 0.09 and 0.03 < h / high < 0.09:
            return NIGHT_X[0] + x / wide, NIGHT_X[1] + y / high
    return None


def window_open(image) -> bool:
    """A window like the one to upgrade a wall is open."""
    return _red_x(image, *WINDOW_X)


def way_home(words: list[Word]) -> tuple[float, float] | None:
    """The "Return Home" at the bottom left of a page that is not for farming, such as the one of the clan war."""
    at = find(words, "return home", x=(0, 0.15), y=(0.85, 1))
    return at and (at[0], at[1] - 0.03)                 # the words are at the lower edge of the button


def any_x(image) -> tuple[float, float] | None:
    """The red X in the corner of a window that nobody knows: a red square with something white in its middle, in the upper right.
    The largest one counts."""
    x0, y0, x1, y1 = box = (0.5, 0, 1, 0.5)
    high, wide = image.shape[:2]
    piece = part(image, box)
    hsv = cv2.cvtColor(piece, cv2.COLOR_BGR2HSV)
    red = ((hsv[..., 0] <= 8) | (hsv[..., 0] >= 172)) & (hsv[..., 1] > 70) & (hsv[..., 2] > 100)
    white = (hsv[..., 1] < 60) & (hsv[..., 2] > 190)
    _, _, stats, _ = cv2.connectedComponentsWithStats(red.astype(np.uint8))
    found = []
    for x, y, w, h, area in stats[1:]:
        if 0.03 < h / high < 0.1 and 0.75 < w / h < 1.35 and area > 0.4 * w * h:
            inside = white[y + h // 4:y + h - h // 4, x + w // 4:x + w - w // 4]
            if 0.12 < inside.mean() < 0.85:
                found.append((w * h, (x0 + (x + w / 2) / wide, y0 + (y + h / 2) / high)))
    return max(found)[1] if found else None


def dismissal(words: list[Word]) -> tuple[float, float] | None:
    """What to press to get rid of a message that nobody knows: "Later", for example. Or what the helper of the game says: he goes on
    with a press on his words. Nothing if it is about money."""
    if about_money(words):
        return None
    for label in LEAVES:
        if at := find(said(words), label):
            return at
    chief = next(((w.x, w.y) for w in said(words) if re.search(r"\bchief\b", w.key) and 0.05 < w.y < 0.95), None)
    return chief or _helper(words)


def _helper(words) -> tuple[float, float] | None:
    """The first line of what the helper says: some lines close together, to the left of the middle, where the village has no words."""
    lines = sorted((w for w in words if 0.24 < w.x < 0.4 and 0.4 < w.y < 0.8 and w.w > 0.12 and sum(c.isalpha() for c in w.text) > 8),
                   key=lambda w: w.y)
    for first, *more in (lines[n:n + 3] for n in range(len(lines) - 2)):
        if all(0.01 < b.y - a.y < 0.035 and abs(b.x - a.x) < 0.03 for a, b in zip([first, *more], more)):
            return first.x, first.y
    return None


def close_button(image, words: list[Word]) -> tuple[float, float] | None:
    """The red X of an open window, or else of the Build list. The question about several walls has a Cancel instead."""
    if SEVERAL in _together(words):
        return find(words, "cancel")
    if lab_window_open(image, words):
        return LAB_X
    places = [(w.x, w.y) for w in words if w.key == "x" and w.x > 0.6 and w.y < 0.3] + [WINDOW_X, LIST_X]
    places += [NIGHT_WINDOW_X] * night_window_open(image, words)
    return next((at for at in sorted(places) if _red_x(image, *at)), None)
