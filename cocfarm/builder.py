"""Farms in the Builder Base: takes the boat there, attacks with the army that is loaded, and comes back.

An attack there has two halves. When the first base is destroyed, a second one follows, against which the troops that are left
fight on, together with a few more. Nothing is stolen from anybody: the game pays for each star. This part of the bot starts no
upgrade there and never presses anything that costs gems.

The army is meant to be all Super P.E.K.K.As (the game also calls them Power P.E.K.K.A). They are so large that each camp holds
one, so there is one card for each, and all of them look alike. The bot cannot fill the camps itself: with another army it finishes
the battle that has begun, starts no other one, and says why.

The cards there have no counters. What the bot goes by was seen in real battles: a card that is there has a picture, a dead troop is
grey, and above a troop that has landed there is a purple strip until its ability is used."""
import math
import re
import time

import cv2

from . import schedule, screen
from .battle import ZOOM
from .comeback import CHECKS, UNDER_WAY
from .marks import HIGH
from .night_upgrades import NightUpgrades
from .screen import BATTLE, BUILDER_BASE, BUILDER_MENU, HOME, MENU, UNKNOWN
from .stop import Problem, Stop
from .walls import KINDS, NightWalls

STAR = 50                               # percent of a base that bring a star, and with it gold
TRIES = 3                               # to find the boat, or problems there, before it stays in the village for this run
CROSSING = 15                           # seconds that the way there may take
HIDDEN = 0.87                           # the lower edge of the village has buttons in front of it
# Looks further down, then left, then right. Each drag begins beside the village: one that begins on a building that is still
# selected, such as the wall that was upgraded last, would move that building.
DRAGS = ((0.13, 0.66), (0.13, 0.31)), ((0.13, 0.3), (0.48, 0.3)), ((0.88, 0.32), (0.38, 0.32))
USELESS = 2                             # attacks in a row without any damage, before it stays away
STARLESS = 3                            # and without a star, which bring no gold
PRESSES = 4                             # of Attack! without a battle that follows, before it stays in the village
PUZZLED = 4                             # seconds after that press, until it keeps a picture of a page that it does not know
HUNG = 45                               # seconds that the game looks for an opponent, before the bot cancels that and tries again.
#                                         With 30, it cancelled every fourth search, and most of those were probably only slow
BLINK = 8                               # seconds without its words, after which it is no longer the same search
SEEKS = re.compile("searchingfor|foropponent")
CANCEL = 0.5, 0.808                     # its button, if only the words above it can be read
BREAK = 60                              # seconds until it goes on after three such searches in a row
FIND = "find now", "find a match", "find match", "find", "search", "battle now"         # what the button there may say
VILLAGE_MENU = "ranked", "multiplayer", "single player", "practice"     # only the page of the village has these
MINES = 3600                            # seconds until it empties the mines there again
DAILY = 8                               # battles at most for the bonus of the day, when there is nothing else to do there
BLANK = 3                               # looks without the counter of the stars: it is gone once the bonus is there

CARTS = 3                               # attacks between two visits to the elixir cart, which gets more with each attack
TO_FIRST = (0.80, 0.70), (0.45, 0.20)   # from the second part of the map to the first one, which has the ship
TO_CART = (0.87, 0.30), (0.87, 0.78)    # from the forest on the right: the cart lies beside the ship, above the picture
FITS = 0.8                              # so much the pier has to look like it did before. Other places reach 0.76, the real one 0.84
PIER = 0.006, -0.169, 0.098, -0.032     # around the pier behind the cart, from the cart: by it the cart is found the next times
SHIP = 0.131, -0.100                    # from the cart to the ship that goes back to the village
BELOW_GEMS = 0.26                       # nothing on the map is pressed on the right side above this height
CART_X = 0.838, 0.100                   # of the window that opens there
BRIM = 0.985                            # so much of its bar, and a storage is full
FULL = 2                                # times that nothing came in, before a storage counts as full

HERO, FIRST, STEP = 0.168, 0.242, 0.0659                        # where the cards are
PRESS = -0.008, 0.885                   # there a card is pressed. Before the first troop is down, two arrows at its lower right, from
                                        # 0.942 on, change the troop of the camp for good, and that button may be larger than it looks
CARDS, CAMPS, MORE = 10, 6, 2           # places on the troop bar; how many are assumed when none can be seen
FACE = 0.02, 0.875, 0.965               # of the picture on a card: half its width, top and bottom
ALIKE = 26                              # the most by which the pictures of two cards of the same troop differ
CHOSEN, CHANGED = 25, 42                # a card that has been selected differs so much from before, one that was used more
STRIP, HERO_STRIP = 0.15, 0.03          # part of the space above a card that is purple when its troop is on the map. A troop that
                                        # is only selected has a little of it, and in front of that of the hero is its health

NUMBERS = 0.13, 0.84, 0.95, 0.885       # the cards of small troops say how many are left, such as "4x"
NUMBER = 0.0145                         # so far to the right of the middle of its card
ONE_NUMBER = 0.001, 0.848, 0.028, 0.880 # from the middle of the card: the place of its number alone, which is read much faster
LEFT = 0.024, 0.0, 0.855, 0.872         # the top of such a card, which turns grey when none is left: from its middle, top and bottom
GREY = 60                               # saturation below which it is grey

MIDST = 0.5, 0.42                       # of most bases
LOW = 0.05                              # the circle lies so much higher than the middle of the base: below it there is less room
ROUND = 0.40, 0.36                      # the circle around the base on which the troops land
ASIDE = 0.07, 0.14, 0.21                # so far to the side of the lowest places, where the red area reaches down to them
INWARDS = 1.15, 1.0, 0.88, 0.76, 0.66, 0.56                     # each place is tried from outside in: the red area is different
SIDES = ((0.91, 0.50), (0.73, 0.73)), ((0.62, 0.06), (0.91, 0.42)), ((0.10, 0.50), (0.26, 0.73)), ((0.13, 0.42), (0.40, 0.06))
DEPTHS = 1.25, 1.1, 0.97, 0.85, 0.74, 0.64
BLIND = 6                               # seconds without any card before it presses where cards usually are
CLOUDS = 45                             # seconds of something else on the screen before it counts as another screen
SECOND = 20                             # seconds that the first base stands at least
MACHINE = 9, 15                         # seconds until the first ability of the hero, and between two: it loads for about 15
TOO_SOON = 2                            # seconds until the next try when the game says that it still loads
FASTER = 0.967, 0.643                   # the button that says 1x or 4x
FASTER_BOX = 0.94, 0.61, 0.99, 0.68
LONGEST = 540                           # seconds that a battle can take with both halves


def cut(image, x: float, half: float, top: float, bottom: float):
    high, wide = image.shape[:2]
    return image[int(top * high):int(bottom * high), max(0, int((x - half) * wide)):int((x + half) * wide)]


def card_at(image, x: float) -> str:
    """What is at this place of the troop bar: a "troop", a "dead" one, or nothing."""
    face = cut(image, x, *FACE)
    grey = cv2.cvtColor(face, cv2.COLOR_BGR2GRAY)
    if grey.std() < 35 or grey.mean() < 65:
        return ""
    return "troop" if cv2.cvtColor(face, cv2.COLOR_BGR2HSV)[..., 1].mean() > 40 else "dead"


def same_troop(image, places) -> bool:
    """All cards at these places of the troop bar show the same picture."""
    faces = [cv2.GaussianBlur(cv2.resize(cut(image, x, *FACE), (24, 24), interpolation=cv2.INTER_AREA), (5, 5), 0) for x in places]
    return all(cv2.absdiff(faces[0], face).mean() < ALIKE for face in faces[1:])


def on_map(image, x: float) -> bool:
    """The troop of this card has landed: the strip of its ability is above it, or, for the hero, its health."""
    hsv = cv2.cvtColor(cut(image, x, 0.025, 0.81, 0.845), cv2.COLOR_BGR2HSV)
    return cv2.inRange(hsv, (138, 110, 150), (158, 255, 255)).mean() / 255 > (HERO_STRIP if x == HERO else STRIP)


def numbers(words) -> dict[float, int]:
    """How many troops are left in each card that says so: its middle, and the number."""
    found = {word.x - NUMBER: how_many(word.text) for word in words}
    return {x: many for x, many in sorted(found.items()) if many is not None}


def how_many(text: str) -> int | None:
    """What "4x" says. The digits can be read as letters."""
    says = re.fullmatch(r"([0-9oil]{1,2})[x×]", text.lower().replace(" ", ""))
    return int(says[1].replace("o", "0").replace("i", "1").replace("l", "1")) if says else None


def none_left(image, x: float) -> bool:
    """The top of a card with a number is grey."""
    high, wide = image.shape[:2]
    top = image[int(LEFT[2] * high):int(LEFT[3] * high), max(0, int((x - LEFT[0]) * wide)):int((x + LEFT[1]) * wide)]
    return cv2.cvtColor(top, cv2.COLOR_BGR2HSV)[..., 1].mean() < GREY


def inside(x: float, y: float) -> tuple[float, float]:
    """No press lands on a button or beside the window."""
    return min(0.93, max(0.13, x)), min(0.7, max(0.09, y))


class Builder:
    def __init__(self, bot):
        self.bot = bot
        self.attacks = self.stars = self.gold = self.elixir = 0         # of this run
        self.shown = set()                              # pictures that were kept
        self.stored, self.filled = (None, None), (None, None)       # gold and elixir there now, and how full (0 to 1) the storages are
        self.best = [(0, None), (0, None)]              # for each: how full it was at the best look, and what it can hold
        self.pier, self.kept, self.misled = None, False, False       # a piece of the map, whether it is from this run, and useless
        self.walls = NightWalls(bot)
        self.upgrades = NightUpgrades(bot, self)
        self.here = False                               # the game shows the Builder Base, or a page or a battle that belongs to it
        self.forget()

    def forget(self) -> None:
        """This is another village than before, or the first one."""
        self.visited, self.visiting = None, False       # when it came back the last time, and whether it is there now
        self.held = ""                                  # why it does not go there any more in this run
        self.slips = self.useless = self.starless = 0   # attacks in a row that have destroyed nothing
        self.walls.forget()
        self.upgrades.forget()
        self._arrive()

    def _arrive(self) -> None:
        self.here, self.battle, self.searching = False, None, None
        self.nobody = 0                                 # searches in a row without an opponent
        self.sought = 0.0                               # when its words were seen last
        self.seeks = None                               # since when the page is there on which the game looks for an opponent
        self.cleared = False                            # it has tried to close a window that it does not know there
        self.pressed, self.pressed_at = 0, 0.0          # times that it has pressed Attack! without a battle, and the last time
        self.fought = self.blank = 0                    # attacks of this visit
        self.fresh = False                              # a battle is over, and nobody has looked yet at what it has brought
        self.collected_at, self.looked = float("-inf"), False
        self.before = self.percent = None               # gold before the attack, and what it has destroyed
        self.known = None                               # stars of the day, as last read
        self.walled = -1                                # attacks of this visit when it has looked after the walls the last time
        # The map has two parts, and the cart is on the first one. The game shows that after a battle and after the way there.
        self.cart_at, self.no_cart = 1, 0               # attacks of this visit when it goes to the cart, and times it was not there
        self.full = [0, 0]                              # times in a row that no gold and no elixir has come in
        self.since = self.bot.clock()                   # the start of this visit

    # --- when it goes there ---------------------------------------------------------------------------------------
    @property
    def only(self) -> bool:
        return self.bot.cfg.builder == "only"

    def due(self) -> bool:
        """Asked in the village, between two attacks."""
        cfg = self.bot.cfg
        if cfg.builder == "never" or self.bot.stranger:
            return False
        if self.held:
            if self.only:
                raise Problem(f"I do not attack in the Builder Base any more: {self.held}", lasting=True)
            return False
        return self.only or cfg.there_now(time.time()) and (
            self.visiting or self.visited is None or self.bot.clock() - self.visited >= cfg.builder_hours * 3600)

    def travel(self) -> None:
        """From the village to the Builder Base. The boat lies at the shore on the left."""
        bot = self.bot
        bot.log("I take the boat to the Builder Base.")
        again = self.visiting                           # the game can lead back to the village in the middle of a visit
        before = self.fought, self.since, self.cart_at, self.walled, self.known
        self._arrive()
        if again:
            self.fought, self.since, self.cart_at, self.walled, self.known = before
        for _ in range(TRIES):
            at = self._find_boat()
            if at is None:
                if bot.look().state not in (HOME, BUILDER_BASE, UNKNOWN):
                    return                              # a message is in front, another device has taken over: the bot answers that first
                continue
            before = bot.frame
            bot.tap(at)
            end = bot.clock() + CROSSING
            bot.wait(3)
            while (seen := bot.look()).state in (HOME, UNKNOWN) and bot.clock() < end and not (
                    seen.state == HOME and self._other_base(before)):
                bot.wait(1)
            if seen.state != HOME or self._other_base(before):
                self.visiting, self.cart_at = True, self.cart_at if again else 0
                self.here = seen.state in (HOME, BUILDER_BASE)
                return
        state, shown = bot.look().state, screen.which_base(bot.frame)
        self.here = BUILDER_BASE in (state, shown) or again and shown != HOME
        if self.here:                                   # the game was loaded again, there and not in the village
            self.visiting = True
            return
        self._show("builder_boat.png")
        if again and self.only:                         # it was there before, so this can only be the picture: try again in a while
            raise Problem("I do not find the boat that goes to the Builder Base.")
        self.hold("I do not find the boat that goes there.")

    def _other_base(self, before) -> bool:
        """The game does not show the village any more. The counter of the stars is only there until the bonus is reached."""
        shown = screen.which_base(self.bot.frame)
        return shown == BUILDER_BASE or shown is None and not screen.same(self.bot.frame, before)

    def _find_boat(self, drags=DRAGS) -> tuple[float, float] | None:
        bot = self.bot
        bot.game.zoom_out()
        bot.wait(1)
        for drag in (None, *drags):
            if drag:
                bot.drag(*drag)
                bot.wait(1)
            bot.frame = bot.game.grab()
            at = screen.boat(bot.frame)
            if at and at[1] < HIDDEN:
                return at
        return None

    def hold(self, why: str) -> None:
        """Stay in the village for the rest of this run."""
        if self.held:
            return
        self.held = why
        self.bot.log(f"I do not attack in the Builder Base any more: {why}")
        if self.only:
            return                                      # the run ends with this message, which calls the player
        self.bot.call(f"I do not attack in the Builder Base any more: {why} I go on in the village.")

    def trouble(self, problem) -> None:
        """Something went wrong. In the Builder Base, that must not end the farming in the village."""
        if self.here or self.battle or self.searching:
            self.slips += 1
            self.battle = self.searching = None
            if self.slips >= TRIES and not self.held:
                self.hold(str(problem))

    def lost(self) -> None:
        """The game is loaded again, and nobody knows yet where it begins."""
        self.here, self.battle, self.searching = False, None, None

    # --- what is on the screen --------------------------------------------------------------------------------------
    def sees(self, seen):
        """The same page, but by what is known here: without the counter of the stars the Builder Base looks like the village, and
        during its battles there may be no button that the bot knows."""
        state = seen.state
        shown = screen.which_base(self.bot.frame) if state in (HOME, BUILDER_BASE) else None
        if shown == HOME and self.here:
            self.here, state = False, HOME
        elif shown == BUILDER_BASE or self.here and state == HOME:
            state = BUILDER_BASE
        elif state == UNKNOWN and self.searching is not None and any(
                part in w.key for w in seen.words for part in ("battle starts", "battle ends", "overall damage")):
            state = BATTLE
        elif self.here and state == MENU and any(word in w.key for w in seen.words for word in VILLAGE_MENU):
            self.here, self.slips = False, self.slips + 1
            if self.slips >= TRIES:
                self.hold("I end up in the village again and again.")
        elif self.here and self.pressed and state in (MENU, UNKNOWN) and self.searching is None and (
                at := screen.find(seen.words, *FIND, y=(0.3, 1))) and not screen.about_money(seen.words):
            seen, state = screen.Seen(MENU, at, seen.words), BUILDER_MENU
        elif self.here and state == UNKNOWN and self.pressed and seen.words and self.bot.clock() - self.pressed_at > PUZZLED:
            self._show("builder_unknown.png")
        if state != seen.state:
            seen = screen.Seen(state, seen.button, seen.words, seen.reason)
            self.bot.saw(seen)
        return seen

    def _show(self, name: str) -> None:
        """Keep one picture of this page, so that the player can look at it when something goes wrong there."""
        if name not in self.shown:
            self.shown.add(name)
            self.bot.keep_picture(name, self.bot.frame)

    # --- in the Builder Base -----------------------------------------------------------------------------------------
    def stays(self) -> bool:
        """Asked when the game shows the Builder Base: the bot has something to do there. If not, it takes the boat back."""
        if self.held and self.only:                     # without a way back to the village, which has nothing to do with it
            raise Problem(f"I do not attack in the Builder Base any more: {self.held}", lasting=True)
        if self.bot.cfg.builder == "never" or self.held or self.bot.stranger:
            return False
        if self.only:
            self.bot.believe()
        return self.visiting or self.only and self.bot.account is not None

    def base(self, seen) -> bool:
        """One look at it: count what the last battle has brought, then attack, or leave. True if the bot has to look again."""
        bot, cfg = self.bot, self.bot.cfg
        self.here = self.visiting = True
        self.searching = None
        stars = self._day(seen.words)
        if self.battle:
            self._count(None)
        if stars is None and not self.looked and screen.which_base(bot.frame) is None:          # that can also be the village, which has the same buttons
            self.looked = True
            if self._find_boat(DRAGS[:1]):
                self.here = False
                return True
        if self.fresh:
            stars = self._gains(stars)
        self.known = stars or self.known
        if reason := bot.ends_now():
            raise Stop(reason)
        if bot.clock() - self.collected_at > MINES:
            self.collected_at = bot.clock()
            if cfg.builder_collect and bot._collect(None):
                return True
        if cfg.builder_cart and self.no_cart < TRIES and self.fought >= self.cart_at:
            self.cart_at = self.fought + CARTS
            self._cart()
            return True
        if self.walled != self.fought:                  # after each battle, and with what the cart has brought
            self.walled = self.fought
            if self._spend():
                return True
        if stars is None and not self.only and cfg.builder_bonus and self.blank < BLANK:
            self.blank += 1
            bot.wait(1)
            return True
        if bot.notes.early(min(self.full) >= FULL):
            bot.notes.leave(schedule.BUILDER, self.upgrades, self.stored)
            raise Stop(UNDER_WAY)
        if bot.notes.saving and min(self.full) >= FULL:
            bot.rest_for_upgrade()
            self.walled, self.cart_at = -1, self.fought
            return True
        if why := self._enough(stars):
            if self.only:
                raise Stop(why)
            bot.log(f"{why} I go back to your village.")
            self.visiting = False
            return True
        if bot.notes.look_again(self.upgrades, min(self.full) >= FULL):
            bot.wait(CHECKS)
            self.walled = -1
            return True
        if self.pressed == PRESSES and not self.cleared:
            bot.trace("There seems to be a window that I do not know in front of the Builder Base.")
            self._show("builder_window.png")
            self.pressed, self.cleared = 0, True
            at = screen.close_button(bot.frame, seen.words)
            if at:
                bot.tap(at)
            else:
                bot.press("back")                       # without a window, the game asks whether to quit, and the bot says no
            bot.wait(1)
            return True
        if self.pressed == PRESSES:
            self.hold("I press Attack! there, but no battle begins.")
            return True
        self.pressed, self.pressed_at = self.pressed + 1, bot.clock()
        self.blank, self.looked = 0, False
        self.before = self._gold()
        bot.pages.turn(seen)
        return False

    def _enough(self, stars) -> str:
        """Why it does not attack there again now, if that is so."""
        cfg, full = self.bot.cfg, min(self.full) >= FULL
        if self.bot.notes.visit is not None:            # it goes when nothing more can begin, and not before
            if self.bot.notes.over(self.upgrades, full):
                if stars and stars[0] < stars[1] and not full and self.fought < DAILY:
                    return ""                       # a battle or two more bring the bonus of the day, the best loot there is
                self.bot.notes.leave(schedule.BUILDER, self.upgrades, self.stored)
                return UNDER_WAY
            return ""
        if self.only and self.bot.notes.in_vain(self.upgrades, full):
            self.bot.notes.leave(schedule.BUILDER, self.upgrades, self.stored)
            return UNDER_WAY
        if cfg.builder_full and full and (self.walls.finished or not cfg.builder_walls or self.bot.notes.vain(self.upgrades, full)):
            return "Both storages of the Builder Base are full."
        goals = cfg.builder_stop_gold, cfg.builder_stop_elixir
        if any(goals) and all(much is not None and much >= goal for much, goal in zip(self.stored, goals)):
            return "The storages of the Builder Base have reached what you have set."
        if cfg.builder_minutes and not self.only and self.bot.clock() - self.since >= cfg.builder_minutes * 60:
            return "The time for the Builder Base is over."
        if not self.only and not cfg.there_now(time.time()):
            return "The time of day for the Builder Base is over."
        if cfg.builder_attacks and self.fought >= cfg.builder_attacks:
            return f"{self.fought} attack{"s" * (self.fought != 1)} in the Builder Base done."
        if cfg.builder_stop_walls and cfg.builder_walls and self.walls.finished:
            return "No wall of the Builder Base is left to upgrade."
        if cfg.builder_bonus and not self.only and (stars is None or stars[0] >= stars[1]):
            return "The star bonus of the Builder Base is reached."
        return ""

    def is_full(self, kind: str) -> bool:
        return self.full[KINDS.index(kind)] >= FULL

    def room(self, kind: str) -> float | None:
        """What this storage can hold, by the best look at its bar."""
        return self.best[KINDS.index(kind)][1]

    def _spend(self) -> bool:
        """Turn the loot into upgrades and walls. True if it did anything there."""
        cfg = self.bot.cfg
        if not (cfg.builder_walls or cfg.builder_lab or cfg.builder_buildings):
            return False
        built, stored = self.walls.built, screen.read_storages(self.bot.reader, self.bot.frame)
        if stored:
            self._store(stored)
        self.upgrades.paid.clear()
        did = bool(self.upgrades.visit(stored and stored[:2], last_look=True))
        paid = self.upgrades.paid | (self.walls.paid if self.walls.built > built else set())
        self.full = [0 if kind in paid else times for kind, times in zip(KINDS, self.full)]     # there is room again
        return self.bot.notes.write(schedule.BUILDER, self.upgrades, self.stored) or did

    def _cart(self) -> None:
        """The elixir for the attacks lies in a cart beside the ship. It costs nothing to collect it."""
        bot = self.bot
        before = screen.read_storages(bot.reader, bot.frame)
        bot.game.zoom_out()
        bot.wait(1)
        words = None
        for image in self._to_cart():
            words = self._open_cart(image)
            if words is not None or not self.here:
                break
        if not self.here:
            bot.log("I pressed the ship and not the elixir cart. I go back to the Builder Base.")
            return
        if words is None:
            self.no_cart, self.misled = self.no_cart + 1, self.pier is not None
            self._show("builder_cart.png")
            return
        self.no_cart = 0
        pressed, left = 0, []
        for _ in range(TRIES):
            bar = [w for w in words if w.y > 0.75]      # above it there are names of other players, which can say anything
            left = [w.text.replace(" ", "") for w in bar if w.x < 0.65 and w.y < 0.88 and "/" in w.text]     # not those of the builders
            if left and left[0].startswith("0/"):
                break
            button = screen.find(bar, "collect", x=(0.65, 0.82), y=(0.78, 0.9))
            if button and not screen.about_money(bar):
                bot.tap(button)
                pressed += 1
            bot.wait(2)
            words = bot.reader.words(bot.game.grab())
        bot.tap(CART_X)
        bot.wait(1.5)
        bot.frame = bot.game.grab()
        after = screen.read_storages(bot.reader, bot.frame)
        if after:
            self._store(after)
        if before and after:
            came = max(0, after[1] - before[1])
            if came:
                self.elixir, self.full[1] = self.elixir + came, 0
                bot.log(f"The elixir cart had {came:,} builder elixir.")
            elif pressed and left and not left[0].startswith("0/"):
                self.full[1] += 1

    def ships(self):
        """Where the ship to the village can be. It lies beside the elixir cart, which the bot has to find first."""
        for image in self._to_cart():
            at = self._see_cart(image)
            if at and at[1] + SHIP[1] > BELOW_GEMS:     # higher up there is the button that sells gems
                yield at[0] + SHIP[0], at[1] + SHIP[1]

    def _to_cart(self):
        """Pictures of the map while it is moved to where the cart is. The map has two parts, and from the far end of the second
        one no drag leads there. With too many drags, the cart leaves the picture."""
        for way in ((TO_CART,), (TO_CART,), (TO_FIRST, TO_FIRST, TO_CART), (TO_CART,)):
            for drag in way:
                self.bot.drag(*drag)
                self.bot.wait(1.2)
            yield self.bot.game.grab()

    def _see_cart(self, image) -> tuple[float, float] | None:
        """By the pier behind it, if that is known: without much elixir in it the cart has no bubble, and pale trees can look
        like one."""
        if self.pier is None:
            self.pier = self.bot.marks.find("cart")
        ways = [self._see_pier, screen.night_cart] if self.pier is not None else [screen.night_cart]
        return next(filter(None, (way(image) for way in (reversed(ways) if self.misled else ways))), None)

    def _open_cart(self, image):
        """What its window says, or None. A press on anything else there only selects it."""
        bot, (left, top, right, bottom) = self.bot, PIER
        high, wide = image.shape[:2]
        if (at := self._see_cart(image)) is None:
            return None
        bot.tap(at)
        bot.wait(1.5)
        bot.frame = bot.game.grab()
        if self._is_home():
            return None
        words = bot.reader.words(bot.frame)
        if not any("elixir cart" in w.key for w in words):
            return None
        x, y = at
        if (not self.kept or self.misled) and y + top >= 0 and x + right <= 1:
            self.bot.marks.keep("cart", image[round((y + top) * high):round((y + bottom) * high),
                                              round((x + left) * wide):round((x + right) * wide)], high)
            self.pier, self.kept, self.misled = self.bot.marks.find("cart"), True, False
        return words

    def _is_home(self) -> bool:
        """A press has hit the ship, which lies beside the cart. From here on, no other one must follow on this map."""
        if screen.which_base(self.bot.frame) == HOME:
            self.here = False
        return not self.here

    def _see_pier(self, image) -> tuple[float, float] | None:
        """Where the cart must be, by the pier behind it. The map can be a little larger or smaller than the last time."""
        best, (high, wide) = (FITS, None), image.shape[:2]
        for size in (0.84, 0.88, 0.92, 0.96, 1, 1.04, 1.08, 1.12, 1.16):
            piece = cv2.resize(self.pier, None, fx=size * high / HIGH, fy=size * high / HIGH, interpolation=cv2.INTER_AREA)
            _, score, _, (x, y) = cv2.minMaxLoc(cv2.matchTemplate(image, piece, cv2.TM_CCOEFF_NORMED))
            if score > best[0]:
                best = score, (x / wide - PIER[0] * size, y / high - PIER[1] * size)
        return best[1] if best[1] and 0.05 < best[1][0] < 0.95 and 0.15 < best[1][1] < 0.78 else None

    def bubbles(self, image) -> dict[str, list[tuple[float, float]]]:
        """Those of the mines and collectors there. Where the cart can be, a press would open its window."""
        right, low, _ = screen.CART_BUBBLE
        found = {kind: [at for at in places if at[0] < right or at[1] > low]
                 for kind, places in screen.bubbles(image, night=True).items() if kind}
        return {kind: places for kind, places in found.items() if places}

    def left(self) -> None:
        """The boat has arrived in the village."""
        self.here = self.visiting = False
        self.visited = self.bot.clock()
        self.fought = 0

    def _gold(self) -> int | None:
        stored = screen.read_storages(self.bot.reader, self.bot.frame)
        if stored:
            self._store(stored)
        return stored and stored[0]

    def _day(self, words=None) -> tuple[int, int] | None:
        """The stars of the day, and how many it takes for the bonus."""
        reader, image = self.bot.reader, self.bot.frame
        return screen.read_stars(reader, image) or screen.stars_of_the_day(reader.words(image) if words is None else words)

    def _store(self, stored) -> None:
        """What is there now. How much a storage can hold is the more exact the fuller it is, so the best look counts."""
        self.stored = *stored[:2],
        for n, (much, part) in enumerate(zip(self.stored, screen.night_bars(self.bot.frame))):
            if part and part >= BRIM:
                self.full[n] = max(self.full[n], FULL)      # its bar says so, nobody has to fight for that
            if part and much and part > self.best[n][0]:
                self.best[n] = part, much / part
        self.filled = tuple(1.0 if times >= FULL else min(1.0, much / room) if room else None
                            for much, (_, room), times in zip(self.stored, self.best, self.full))

    def _gains(self, stars):
        """What has changed since before the attack. Returns the stars of the day as they are after it."""
        self.fresh, had, gold = False, self.known, self.before
        now, alike = self._gold(), 0
        for _ in range(8):                              # the game counts both up, one star a second, while they can be read already
            self.bot.wait(1)
            self.bot.frame = self.bot.game.grab()
            last, now, before, stars = now, self._gold(), stars, self._day() or stars
            late = stars and stars == had and stars[0] < stars[1] and (self.percent or 0) >= STAR      # it has not begun to count
            alike = alike + 1 if now == last and stars == before and not late else 0
            if alike == 2:
                break
        won = stars[0] - had[0] if stars and had and stars[0] > had[0] else 0
        paid = now - gold if now is not None and gold is not None and 0 < now - gold < screen.MOST_LOOT else 0
        self.stars, self.gold = self.stars + won, self.gold + paid
        if now is not None and gold is not None and self.percent and self.percent >= STAR:
            self.full[0] = self.full[0] + 1 if now == gold else 0
        says = [f"{won} star{"s" * (won != 1)} for the bonus"] * bool(won) + [f"{paid:,} builder gold"] * bool(paid)
        if says:
            self.bot.log(f"The Builder Base paid {" and ".join(says)}." + (f" Bonus: {stars[0]}/{stars[1]}." if stars else ""))
        return stars

    def menu(self, seen) -> None:
        """The page with "Find Now!"."""
        self._show("builder_menu.png")
        if not self.here or self.held:                  # the player has opened it, or there is nothing to do any more
            at = screen.night_x(self.bot.frame)
            if at:                                      # one press of the back key closes the page and asks whether to quit
                self.bot.tap(at)
            else:
                self.bot.press("back")
            self.bot.wait(2)
            return
        self.searching = self.bot.clock()
        self.bot.pages.turn(seen)

    def hangs(self, seen) -> bool:
        """Now and then the game never finds an opponent, and the back key does not close that page. Its Cancel does."""
        now = self.bot.clock()
        at = screen.find(seen.words, "cancel", x=(0.4, 0.6), y=(0.7, 0.9))
        there = self.here and any(SEEKS.search(w.key.replace(" ", "")) for w in seen.words)
        if not there or screen.offers_gems(seen.words):
            if self.seeks is not None and now - self.sought > BLINK:        # one look can miss the words
                self.seeks = None
            return False
        if self.seeks is None or now - self.sought > BLINK:
            self.seeks = now
        self.sought = now
        if now - self.seeks < HUNG:
            return False
        at = at or CANCEL
        self.nobody += 1
        pause = BREAK * (self.nobody % 3 == 0)
        self.bot.log("The game finds no opponent in the Builder Base. I cancel that and search again" + " in a minute" * bool(pause) + ".")
        self.bot.tap(at)
        self.seeks = self.searching = None
        self.pressed = 0                                # Attack! did what it should
        self.bot.pages.next = None
        self.bot.wait(3 + pause)
        return True

    # --- battles ---------------------------------------------------------------------------------------------------
    def fights(self) -> bool:
        """A battle on the screen is one that the bot has looked for there."""
        return self.searching is not None or self.battle is not None

    def fight(self) -> None:
        self._show("builder_battle.png")
        self.battle, self.pressed, self.nobody, self.cleared = self.battle or Fight(self), 0, 0, False
        self.battle.go()

    def result(self, seen) -> None:
        """The page after a battle, before Return Home is pressed."""
        if self.battle:
            self._show("builder_results.png")
            percents = [int(w.text[:-1]) for w in seen.words if re.fullmatch(r"\d{1,3}%", w.text)]
            self._count(max((n for n in percents if n <= 200), default=None))

    def _count(self, percent: int | None) -> None:
        battle, self.battle, self.searching = self.battle, None, None
        if not battle.landed:
            return
        self.attacks, self.fought, self.slips, self.fresh = self.attacks + 1, self.fought + 1, 0, True
        self.bot.troubles = 0
        percent = percent if percent is not None else battle.percent
        stars = 6 if percent == 200 else battle.stars       # the last one is there only when the battle is over
        self.bot.log(f"Builder Base: attack {self.attacks} over"
                     + (f", {percent}% destroyed" if percent is not None else "")
                     + (f", {stars} star{"s" * (stars != 1)}" if stars is not None else "") + ", both halves" * (battle.half > 1) + ".")
        self.percent = percent                          # of the last battle
        self.useless = self.useless + 1 if percent == 0 else 0
        self.starless = self.starless + 1 if stars == 0 else 0
        if battle.wrong and self.bot.cfg.builder_pekka:
            self.hold(battle.wrong)
        elif self.useless == USELESS:
            self.hold(f"{USELESS} attacks in a row have destroyed nothing there. Look whether your camps are full.")
        elif self.starless == STARLESS:
            self.hold(f"{STARLESS} attacks in a row have not brought a single star there. Look whether your army is still the right one.")


class Fight:
    """One battle, with both of its halves."""

    def __init__(self, builder):
        self.builder, self.bot = builder, builder.bot
        self.tap, self.wait, self.clock = self.bot.tap, self.bot.wait, self.bot.clock
        self.begun = self.on_screen = self.clock()
        self.half, self.wrong, self.camps = 1, "", CAMPS
        self.percent, self.changed_at = None, self.clock()
        self.stars, self.midst = None, MIDST            # so far, and the middle of the circle in this half
        self.landed = 0                                 # cards that were used, in both halves
        self._new_half()

    def _new_half(self) -> None:
        self.half_since, self.ready = self.clock(), False
        self.cards, self.hero, self.before = [], False, None    # what there is to drop, and the picture before that
        self.missing, self.rounds, self.machine = [], 0, False
        self.down = set()                               # cards whose troop was seen on the map
        self.many = {}                                  # how many small troops each card still has, if its cards say so
        self.alone = set()                              # those of them without a number, which have one large troop
        self.first_at, self.next_ability, self.refused = None, 0.0, False
        self.fast, self.faster = False, 0               # whether it runs at 4x, and presses for that

    def go(self) -> None:
        """Until it is over, or the screen shows something for the loop of the bot."""
        bot = self.bot
        while True:
            seen = self.builder.sees(bot.look())
            now = self.clock()
            if seen.state != BATTLE:
                if seen.state == UNKNOWN and not seen.reason and now - self.on_screen < CLOUDS:
                    self.wait(0.4)
                    continue
                return
            if now - self.begun > LONGEST:
                raise Problem("The battle in the Builder Base did not finish, so I stopped.")
            self.on_screen = now
            percent = self._damage(seen.words)
            if percent is not None:
                self.stars = max(self.stars or 0, screen.night_stars(bot.frame), 3 if self.half > 1 else 0)
            again = percent is not None and self.percent is not None and percent < self.percent - 20
            if self.half == 1 and self.first_at and now - self.first_at > SECOND and (
                    again or any("battle starts" in w.key for w in seen.words)):
                self._next_half()                       # its counter of the damage begins again
                continue
            if percent not in (None, self.percent):
                self.percent, self.changed_at = percent, now
            if not self.ready:
                bot.game.zoom_out()
                self.wait(ZOOM)
                self.ready = True
                continue
            if not self.cards and not self._look_at_cards():
                self.wait(0.4)
                continue
            if self.first_at is None and self.rounds and self.percent:      # the cards cannot be seen, but something falls
                self._first_landed()
                self.missing, self.machine = [], True
            if self.rounds < len(SIDES) and (self.first_at is None or self.missing or self.hero and not self.machine):
                self._drop()
                continue
            if self.first_at is None:
                if self.half == 1:
                    self.builder.hold("my troops do not land there.")
                if not seen.button:
                    raise Problem("My troops do not land in the Builder Base.")
                bot.pages.turn(seen)
                return
            self._speed(seen.words)
            refused = "needtowaitbefore" in screen._together(seen.words)
            if refused and not self.refused:            # once for each message, which stays for some seconds
                self.next_ability = min(self.next_ability, now + TOO_SOON / (4 if self.fast else 1))
            self.refused = refused
            if self.hero and bot.cfg.builder_ability and now > self.next_ability:   # its card is the button for the ability, which loads again and again
                self.next_ability = now + MACHINE[1] / (4 if self.fast else 1)
                self._press(HERO)
            if bot.cfg.builder_idle and self.percent is not None and seen.button and \
                    self.clock() - max(self.changed_at, self.first_at) > bot.cfg.builder_idle:
                bot.log("Nothing is being destroyed any more, ending the battle in the Builder Base.")
                bot.pages.turn(seen)
                return
            self.wait(0.6)

    def _next_half(self) -> None:
        self.half += 1
        self.percent = None
        self.bot.log("The first base is destroyed. The second half begins.")
        self._new_half()

    @staticmethod
    def _damage(words) -> int | None:
        found = [int(w.text[:-1]) for w in words if w.x > 0.8 and 0.6 < w.y < 0.9 and re.fullmatch(r"\d{1,3}%", w.text)]
        return max(found) if found else None

    # --- what there is to drop ---------------------------------------------------------------------------------------
    def _look_at_cards(self) -> bool:
        """Which troops can be dropped in this half. Those that have died in the first one are grey."""
        image = self.bot.frame = self.bot.game.grab()
        places = [FIRST + STEP * i for i in range(CARDS)]
        there = [x for x in places if card_at(image, x)]
        self.cards = [x for x in there if card_at(image, x) == "troop"]
        self.hero = card_at(image, HERO) == "troop"
        said = numbers(screen.read_part(self.bot.reader, image, NUMBERS))
        if len(said) > 1 or max(said.values(), default=0) > 1:           # without a hero, the first of them has its place
            self.hero = self.hero and min(abs(x - HERO) for x in said) > STEP / 2
            # a card without a number is a large troop that is alone in its camp
            self.alone = {x for x in self.cards if min(abs(x - other) for other in said) > STEP / 2}
            self.many = dict(sorted(({x: many for x, many in said.items() if many} | dict.fromkeys(self.alone, 1)).items()))
            there = self.cards = list(self.many)
        if not self.cards:
            if self.clock() - self.half_since < BLIND:
                return False
            self.bot.log("I see no troops for the second half. I try the places where they may be." if self.half == 2 else "I cannot "
                         "see the troop bar of the Builder Base. I drop what may be there. A larger game window can help.")
            self.cards, self.hero = places[:self.camps + MORE * (self.half - 1)], True
        elif self.half == 1:
            self.camps = len(there)
            if self.many or not same_troop(image, self.cards):
                self.wrong = ("your army there is not all Super P.E.K.K.As. Fill every camp with one of them, then press Stop and "
                              "Start farming.")
                self.bot.trace("Builder Base: the cards of the army do not look alike")
        self.before = self._faces()
        at = screen.night_base(image)
        self.midst = (at[0], at[1] - LOW) if at else MIDST
        return True

    def _faces(self) -> dict:
        return {x: cv2.GaussianBlur(cut(self.bot.frame, x, 0.027, 0.86, 0.985), (5, 5), 0) for x in (*self.cards, HERO)}

    def _changed(self) -> dict[float, float]:
        """How much each card differs from its picture before the drop."""
        now = self._faces()
        return {x: float(cv2.absdiff(self.before[x], now[x]).mean()) for x in now}

    # --- dropping the troops -----------------------------------------------------------------------------------------
    def _drop(self) -> None:
        """One troop after another lands in a circle all the way around the base. On the first base the hero comes last, on the
        second one first. What is still missing gets places of its own at the next side then."""
        side = SIDES[self.rounds]
        if self.many:
            self._drop_many(side)
            return
        if self.first_at:
            if self.hero and not self.machine:
                self._drop_hero(side)
            self._line(side, self.missing)
        elif not self.rounds:
            if self.half == 2:
                self._drop_hero(side)
            self._circle() if self.bot.cfg.builder_deploy == "circle" else self._line(side, self.cards)
            if self.half == 1:
                self._drop_hero(side)
        else:
            self._use(self.cards[(self.rounds - 1) % len(self.cards)], ())
            for depth in DEPTHS:                        # the game selects the next card by itself when one has landed
                with self.bot.game.turn:
                    for n in range(7):
                        self.tap(self._spot(side, 0.12 + 0.76 * n / 6, depth))
            self._drop_hero(side)
        self.wait(0.6)
        self.bot.frame = self.bot.game.grab()
        self._what_landed()

    def _drop_many(self, side) -> None:
        """Small troops: each one of them gets a place of its own, all the way around the base with the same distance, right where
        the red area ends. The game does not go to the next card by itself."""
        total = sum(self.many.values())
        self.bot.trace(f"Builder Base: half {self.half}, cards with {list(self.many.values())} troops, hero {"there" if self.hero else "not there"}")
        if self.hero and self.half == 2 and not self.machine:
            self._drop_hero(side)
        chosen = None
        for n in range(total):
            card = next((x for x, many in self.many.items() if many), None)
            if card is None:
                break
            angle = 2 * math.pi * (n + 0.5) / total
            if self.bot.cfg.builder_deploy == "circle":     # below some bases there is no room, only beside that place
                places = self._way_in(math.cos(angle), math.sin(angle))[::-1]
                places += [inside(places[-1][0] + math.copysign(step, math.cos(angle)), places[-1][1]) for step in ASIDE]
            else:
                places = [self._spot(side, 0.1 + 0.8 * (n + 0.5) / total, depth) for depth in DEPTHS[::-1]]
            before = self.many[card]
            if card != chosen:
                self._use(card, ())
                chosen = card
            for at in places:
                self.tap(at)
                for _ in range(2):                      # its number can take a moment
                    self._look_again()
                    self._count_again(card)
                    if self.many[card] < before:
                        break
                if self.many[card] < before:
                    self._first_landed()
                    break
        if self.hero and not self.machine:
            self._drop_hero(side)
        self.wait(0.6)
        self.bot.frame = self.bot.game.grab()
        for card in self.many:
            self._count_again(card)
        self.machine = self.machine or self._hero_down()
        self.missing = [x for x, many in self.many.items() if many]
        self.rounds += 1
        self.bot.trace(f"Builder Base: half {self.half}, {total - sum(self.many.values())} of {total} troops landed")

    def _count_again(self, card: float) -> None:
        """It only goes down, so a number that was read wrongly does little harm."""
        if card in self.alone:
            self.many[card] = 0 if on_map(self.bot.frame, card) else self.many[card]
            return
        if none_left(self.bot.frame, card):
            self.many[card] = 0
            return
        x0, y0, x1, y1 = ONE_NUMBER
        now = how_many(self.bot.reader.line(screen.part(self.bot.frame, (card + x0, y0, card + x1, y1)), sure=0))
        if now is not None:
            self.many[card] = min(self.many[card], max(1, now))

    def _what_landed(self) -> None:
        changed, image = self._changed(), self.bot.frame
        enough = CHOSEN if self.first_at or self.half == 2 else CHANGED
        self.down |= {x for x in self.cards if on_map(image, x)}
        # with the strips, one that is only selected and still waits is not taken for one that has landed
        self.missing = [x for x in self.cards if x not in self.down and (card_at(image, x) != "dead" if self.down else changed[x] < enough)]
        # the change alone does not tell for the hero: its card can also be selected and still wait
        self.machine = self.machine or self._hero_down()
        self.rounds += 1
        if len(self.missing) < len(self.cards) or self.machine:
            self._first_landed()
        self.bot.trace(f"Builder Base: half {self.half}, {len(self.cards) - len(self.missing)} of {len(self.cards)} troops landed, hero "
                       f"{"landed" if self.machine else "missing" if self.hero else "not there"}")

    def _first_landed(self) -> None:
        self.landed += 1
        if self.first_at is None:
            self.first_at = self.changed_at = self.clock()
            self.next_ability = self.first_at + MACHINE[0]

    def _line(self, side, cards) -> None:
        """These troops land beside each other on one side of the base."""
        for n, card in enumerate(cards):
            self._use(card, [self._spot(side, 0.2 + 0.6 * (n + 0.5) / len(cards), depth) for depth in DEPTHS])

    def _circle(self) -> None:
        """One troop after the other. When one has landed, the game selects the next card, which then stands out."""
        waiting = list(self.cards)
        for n in range(len(self.cards)):
            self._look_again()
            waiting = [x for x in waiting if not on_map(self.bot.frame, x)]
            if not waiting:
                return
            card = self._chosen(waiting)
            if card is None:
                card = waiting[0]
                self._use(card, ())
            # right above and below the middle, the map ends too early
            angle = 2 * math.pi * (n + (0.5 if len(self.cards) % 4 == 0 else 0)) / len(self.cards)
            for at in self._way_in(math.cos(angle), math.sin(angle)):
                self.tap(at)
                self._look_again()
                if on_map(self.bot.frame, card) or self._chosen([x for x in waiting if x != card]) is not None:
                    waiting.remove(card)
                    break

    def _way_in(self, right: float, down: float) -> list[tuple[float, float]]:
        """Where a troop is tried that comes from this side. A base far down leaves no room below it, only beside it."""
        (x, y), (wide, high) = self.midst, ROUND
        way = [inside(x + wide * right * depth, y + high * down * depth) for depth in INWARDS]
        if y + high * down * INWARDS[-1] > 0.7:
            way = [way[0], *(inside(way[0][0] + math.copysign(step, right), 0.7) for step in ASIDE), *way[1:]]
        return way

    def _look_again(self) -> None:
        self.wait(0.12)
        self.bot.frame = self.bot.game.grab()

    def _chosen(self, cards) -> float | None:
        """The card that the game has selected."""
        changed = self._changed()
        best = max(cards, key=changed.get, default=None)
        return best if best is not None and changed[best] > CHOSEN and not on_map(self.bot.frame, best) else None

    def _hero_down(self) -> bool:
        """It has landed: its health is above its card. On a low level it has no ability yet, and then the card only turns grey."""
        return self.hero and (on_map(self.bot.frame, HERO) or card_at(self.bot.frame, HERO) == "dead")

    def _drop_hero(self, side) -> None:
        """Only until it is down: every further press can drop one of the others there."""
        if not self.hero:
            return
        self._use(HERO, ())
        for depth in DEPTHS:
            self.tap(self._spot(side, 0.5, depth))
            self._look_again()
            if self._hero_down():
                break

    def _speed(self, words) -> None:
        """Once all troops are down for a while, the game offers to play the rest four times as fast. That costs nothing."""
        says = {w.text.lower().replace(" ", "") for w in words if abs(w.x - FASTER[0]) < 0.022 and abs(w.y - FASTER[1]) < 0.04}
        self.fast = "4x" in says
        if self.bot.cfg.builder_fast and "1x" in says and self.faster < 2 and screen.share(self.bot.frame, FASTER_BOX, (35, 75), saturation=120) > 0.5:
            self.faster += 1
            self.tap(FASTER)
            self.wait(1)

    def _press(self, card: float) -> None:
        self.tap((card + PRESS[0], PRESS[1]))

    def _use(self, card: float, spots) -> None:
        with self.bot.game.turn:
            self._press(card)
            self.wait(0.15)
            for spot in spots:
                self.tap(spot)

    @staticmethod
    def _spot(side, part: float, depth: float) -> tuple[float, float]:
        """So far along this side, and so far away from the middle of the base."""
        return inside(*(m + (a + (b - a) * part - m) * depth for m, a, b in zip(MIDST, *side)))
