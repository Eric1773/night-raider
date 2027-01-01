"""The pretend game with a Builder Base: a boat in the village, and battles with two halves."""
import cv2
import numpy as np
from PIL import Image, ImageDraw

from cocfarm import screen
from cocfarm.screen import Word
from tests.fake_game import BUTTONS, H, W, FakeGame, font_of, near

BOAT_AT = (0.267, 1.0)                  # the sign in the village, before the map is moved
PEKKA, OTHER = (70, 60, 130), (190, 120, 40)
STARS_FOR = (50, 80, 100)               # percent


def draw_icon(image, state):
    """The sword or the axes on the button at the bottom left."""
    x0, y0, x1, y1 = (round(v * size) for v, size in zip(screen.BATTLE_ICON, (W, H, W, H)))
    points = np.array(screen.ICONS[state].split(), np.uint8).reshape(8, 12)
    image[y0:y1, x0:x1] = cv2.resize(points, (x1 - x0, y1 - y0), interpolation=cv2.INTER_NEAREST)[..., None]


def draw_sign(im, x, y):
    """The sign above the boat: a red and white sail on a light ground, with a light blue tip below."""
    d = ImageDraw.Draw(im)
    d.rectangle((x - 14, y - 12, x + 14, y + 8), (215, 222, 200), (10, 10, 10))
    d.rectangle((x - 7, y - 10, x + 6, y + 1), (190, 40, 45))
    d.rectangle((x - 3, y - 10, x, y + 1), (240, 235, 235))
    d.rectangle((x - 10, y + 2, x + 10, y + 7), (120, 75, 40))
    d.rectangle((x - 13, y + 8, x + 13, y + 13), (95, 195, 240))
    d.polygon([(x - 6, y + 13), (x + 6, y + 13), (x, y + 18)], (95, 195, 240))


class BuilderGame(FakeGame):
    fades = False                               # the card of the hero turns grey once it has landed, as on its first levels
    faint = False                               # the page of the search: its words are there now and then, or "cancel" never is

    """`army`: a number for each camp. `small`: these are small troops, and the cards say how many are left, but
    for a camp with a single large troop. Other cards have no counters, as in the real game. `mixed`: the last camp has another troop. `more`: camps that come in the second
    half. `survive`: how many of the first ones are left then, the others are grey. `machine`: whether there is a hero.
    `strength`: percent per second that one troop destroys. `closed`: sides that take no troops ("left", "right", "top", "low").
    `day`: stars for the bonus so far, and how many it takes. `hides`: the counter is gone once it is reached.
    `dark`: the cards cannot be seen. `plain`: its battles have no button at the bottom left that the bot knows.
    `drift`: how far the village is moved to the right at the start. `nowhere`: there is no boat.
    `button`: what the button on the page before the search says. `wants`: "gems" for the attack. `returns`: "Return Home" leads to the village once, not to the Builder Base.
    `notice`: a window in front of it that is there at first: "bell", which asks to turn on notifications, "red x" or "odd", which only
    the back key closes. `greets`: a message on arrival. `reloads_there`: after the connection was lost, the game begins in the Builder Base again.
    `middle`: of the red area around the bases. `icons`: the button of the attack has its picture. `starts_there`: the player left the game in the Builder Base.
    `hangs_there`: so many of the first searches find nobody until they are cancelled.
    `blocks`: seconds that the page before the search shows a countdown, after a battle that was cut off. A press beside it closes it.
    `asks`: how it asks about several walls, see `night` in fake_game. `stuck_walls`: to pay for one does nothing. `gold_only`: see there.
    `night_walls`: [price, how many] per level, of the walls there. `night_builders`: how many are free there.
    `night_menu`, `night_lab`, `picks`: the Build menu there with all its pages, see fake_menu, and `picks` in fake_game.
    `far`: the map shows its second part, from which no drag leads to the cart. `few`: with less elixir than that, its bubble has axes."""

    def __init__(self, bases, army=(1,) * 6, mixed=False, more=2, survive=3, machine=True, small=False, strength=0.6, closed=(), day=(0, 8),
                 hides=False, dark=False, plain=False, drift=0.0, nowhere=False, wants="", returns=False, starts_there=False, gap=5,
                 button="Find Now!", greets="", notice="", reloads_there=False, icons=False, middle=(0.5, 0.42),
                 night_walls=(), blocks=0, hangs_there=0, asks="question", stuck_walls=False, gold_only=(), night_builders=1, night_menu=None, night_lab=0, picks=False, far=False, few=300_000, **others):
        super().__init__(bases, boat=(0.787, 0.36), **others)
        self.state = "builder base" if starts_there else "home"
        self.camps, self.mixed, self.more, self.survive = list(army), mixed, more, survive
        self.machine, self.strength, self.small = machine, strength, small
        self.loads = 14.5                               # seconds until the ability of the hero can be used again
        self.closed, self.day, self.hides, self.dark, self.plain = closed, list(day), hides, dark, plain
        self.at, self.nowhere, self.wants, self.returns, self.gap = [drift, 0.0], nowhere, wants, returns, gap
        self.greets, self.reloads_there, self.greeting, self.icons = greets, reloads_there, False, icons
        self.notice, self.told_yes = notice, False
        self.may_ask = False                                # the back key may be pressed once without a window
        self.middle = middle                                # of the bases
        self.cart, self.cart_open, self.moved, self.cart_y = 975_000, False, False, 0   # elixir beside the ship: some for each attack
        self.night_elixir, self.most, self.most_gold = 150_000, 6_000_000, 6_000_000
        self.far, self.few = far, few
        self.cart_tries, self.wrong = [], 0                 # presses beside the cart before each time it was found
        self.blocks, self.free_at, self.hanging, self.gave_up = blocks, 0, hangs_there, 0
        self.quits = False                                  # it asks whether to quit
        self.night_gold, self.night = 200_000, None         # the battle that is on
        # its Build list and its walls are as in the village
        self.hall = FakeGame(bases, walls=night_walls, builders=night_builders, night=asks, stuck=stuck_walls, gold_only=gold_only,
                             menu=night_menu, lab=night_lab, picks=picks) if night_walls or night_menu else None
        self.battles, self.trips, self.asked_gems, self.button, self.menus = [], 0, False, button, 0

    @property
    def in_hall(self):
        """Its Build list is open, or a wall is selected, or the game asks about one."""
        hall = self.hall
        return self.state == "builder base" and hall and bool(hall.listed or hall.chosen or hall.window or hall.asked or hall.missing or hall.asking
                                                                   or hall.raised or hall.placing)

    def with_hall(self, act):
        """Its storages are those of the Builder Base."""
        hall = self.hall
        hall.now, hall.have["gold"], hall.have["elixir"] = self.now, self.night_gold, self.night_elixir
        act(hall)
        self.night_gold, self.night_elixir = hall.have["gold"], hall.have["elixir"]
        self.spent_gems |= hall.spent_gems

    # --- time -----------------------------------------------------------------------------------------------------
    def sleep(self, seconds):
        super().sleep(seconds)
        if self.hall:
            self.hall.work(seconds)
        fight = self.night
        if self.state != "night battle" or fight is None or self.now < self.clouds:
            return
        fight["percent"] = min(100.0, fight["percent"] + seconds * self.strength * fight["landed"] * fight["speed"])
        if fight["percent"] >= 100 and fight["half"] == 1:
            fight["total"], fight["half"], fight["percent"], self.clouds = 100, 2, 0.0, self.now + self.gap
            alive = min(self.survive, len(self.camps))
            fight["cards"] = [1] * alive + [0] * (len(self.camps) - alive) + [1] * self.more
            fight["dead"] = set(range(alive, len(self.camps)))
            fight["marks"], fight["speed"] = set(), 1
            fight["hero"], fight["landed"], fight["since"], self.selected = "ready", 0, self.now, None
        elif fight["percent"] >= 100 or self.now - fight["since"] > 210:
            self.over()

    def over(self):
        fight = self.night
        percent = int(fight["percent"])
        stars = sum(percent >= n for n in STARS_FOR) + (3 if fight["half"] == 2 else 0)
        fight["total"], fight["stars"] = percent + (100 if fight["half"] == 2 else 0), stars
        self.battles.append(fight)
        self.night_gold = min(self.most_gold, self.night_gold + 30_000 * stars)
        self.cart, self.moved = min(1_600_000, self.cart + 100_000), False
        fight["new"] = min(self.day[1] - self.day[0], stars)
        self.day[0] += fight["new"]
        self.state = "night results"

    # --- input ----------------------------------------------------------------------------------------------------
    def card_places(self):
        """(what, its middle) of all cards."""
        first = 0.242 if self.machine or not self.small else 0.1765     # then the cards begin where the hero would be
        return [(i, first + 0.0659 * i) for i in range(len(self.night["cards"]))] + [("hero", 0.168)] * self.machine

    def tap(self, x, y):
        s = self.state
        if self.now >= self.clouds and s == "home" and not self.nowhere and not self.listed:
            if abs(x - BOAT_AT[0] - self.at[0]) < 0.02 and abs(y - BOAT_AT[1] - self.at[1]) < 0.035:
                self.my_turn()
                assert y < 0.9, "pressed a button in front of the boat"
                self.taps.append((s, x, y))
                self.state, self.clouds, self.trips = "builder base", self.now + 5, self.trips + 1
                self.greeting = bool(self.greets)
                return
        if self.in_hall or s == "builder base" and self.hall and x > 0.9 and y > 0.84 and self.now >= self.clouds:
            self.my_turn()
            self.with_hall(lambda hall: hall.tap_village(x, y))
            return
        if s == "builder base" and self.cart_open:
            self.my_turn()
            if abs(x - 0.736) < 0.05 and abs(y - 0.843) < 0.03:
                come = min(self.cart, self.most - self.night_elixir)
                self.night_elixir, self.cart = self.night_elixir + come, self.cart - come
            self.cart_open = abs(x - 0.838) > 0.02 or abs(y - 0.1) > 0.03
            return
        if s == "builder base" and self.moved and abs(x - 0.734) < 0.03 and abs(y - self.cart_y) < 0.03:
            self.my_turn()
            self.cart_open, self.cart_tries = True, self.cart_tries + [self.wrong]
            self.wrong = 0
            return
        if s == "builder base" and self.moved and 0.7 < x < 0.77 and y < 0.6:
            self.wrong += 1
        if s == "builder base" and self.quits:
            self.my_turn()
            assert not near(x, y, "confirm"), "quit the game"
            self.quits = abs(x - 0.41) > 0.05 or abs(y - 0.62) > 0.04
            return
        if s == "builder base" and self.now >= self.clouds and self.notice:
            self.my_turn()
            self.told_yes |= self.notice == "bell" and abs(x - 0.583) < 0.05 and abs(y - 0.672) < 0.04
            at = {"bell": (0.408, 0.672), "red x": (0.701, 0.269)}.get(self.notice, (9, 9))
            if abs(x - at[0]) < 0.03 and abs(y - at[1]) < 0.03:
                self.notice = ""
            return
        if s == "builder base" and self.now >= self.clouds and self.greeting:
            self.my_turn()
            self.greeting = not near(x, y, "confirm")
            return
        if s == "builder base" and self.now >= self.clouds and near(x, y, "home"):
            self.my_turn()
            self.taps.append((s, x, y))
            self.state, self.menus = "night menu", self.menus + 1
            self.free_at = self.free_at or self.now + self.blocks
            return
        if not s.startswith("night"):
            before = self.state
            super().tap(x, y)
            if before == "offline" and self.state == "home" and self.reloads_there:
                self.state, self.clouds = "builder base", self.now + 4
            if before == "builder base" and self.state == "home":
                self.at = [self.at[0], 0.0]
            return
        self.my_turn()
        self.taps.append((s, x, y))
        if self.now < self.clouds:
            assert not near(x, y, "cancel"), "cancelled the search"
            return
        if s == "night search":
            if abs(x - 0.5) < 0.06 and abs(y - 0.808) < 0.04:
                self.state, self.gave_up = "builder base", self.gave_up + 1
        elif s == "night menu" and self.hanging and abs(x - 0.7) < 0.08 and abs(y - 0.7) < 0.05:
            self.state, self.hanging = "night search", self.hanging - 1
        elif s == "night menu":
            if abs(x - 0.85) < 0.015 and abs(y - 0.18) < 0.03:
                self.state = "builder base"
            elif self.now < self.free_at:
                self.state = self.state if 0.15 < x < 0.85 and 0.15 < y < 0.8 else "builder base"
            elif abs(x - 0.7) < 0.08 and abs(y - 0.7) < 0.05:
                if self.wants:
                    self.asked_gems = True
                    return
                self.state, self.clouds, self.selected = "night battle", self.now + 8, None
                self.night = {"cards": list(self.camps), "half": 1, "percent": 0.0, "total": 0, "landed": 0, "hero": "ready",
                              "since": self.now + 8, "spots": [], "overcharged": 0, "machine": 0, "loaded": 0, "refused": [], "stars": 0, "dead": set(), "order": [],
                              "speed": 1, "last": 0, "pressed": [],
                              "marks": set()}
        elif s == "night battle":
            self.tap_night(x, y)
        elif s == "night confirm" and near(x, y, "confirm"):
            self.over()
        elif s == "night results" and near(x, y, "results"):
            self.state, self.clouds, self.home_at = "home" if self.returns else "builder base", self.now + 2, self.now
            self.returns = False

    def offers_speed(self):
        """The button is there once all troops have landed and some time is over."""
        fight = self.night
        return fight["landed"] and not any(fight["cards"]) and self.now - fight["last"] > 50

    def tap_night(self, x, y):
        fight = self.night
        if y > 0.85:
            card = next((c for c, end in self.card_places() if abs(end - x) < 0.032), None)
            if card is None:
                return
            middle = dict(self.card_places())[card]
            assert fight["landed"] or fight["hero"] == "down" or y < 0.9 or x < middle, "pressed the arrows that change the army"
            if card == "hero":
                if fight["hero"] == "down":
                    if self.now < fight["loaded"]:
                        fight["refused"].append(self.now)
                        return
                    fight["machine"] += 1
                    fight["loaded"] = self.now + self.loads / fight["speed"]
                    fight["marks"].discard("hero")
                else:
                    self.selected = card
            elif fight["cards"][card]:
                self.selected = card
            elif card not in fight["dead"]:
                fight["overcharged"] += 1
            return
        if abs(x - 0.967) < 0.026 and abs(y - 0.643) < 0.05:
            if self.offers_speed():
                fight["speed"] = 5 - fight["speed"]
                fight["pressed"].append((fight["half"], fight["speed"]))
            return
        if near(x, y, "battle") and not self.plain:
            self.state = "night confirm"
            return
        side = ("top" if y < 0.42 else "low") + (" left" if x < 0.5 else " right")
        inside = abs(x - self.middle[0]) / 0.33 + abs(y - self.middle[1]) / 0.4 < 1
        if self.selected is None or inside or any(part in side for part in self.closed):
            return
        if self.selected == "hero":
            fight["hero"] = "down"
            fight["dead" if self.fades else "marks"].add("hero")
            fight["order"].append("hero")
        elif fight["cards"][self.selected]:
            fight["cards"][self.selected] -= 1
            fight["landed"] += 1
            fight["marks"].add(self.selected)
            fight["last"] = self.now
            fight["order"].append(self.selected)
            fight["since"] = self.now if fight["landed"] == 1 else fight["since"]
            fight["spots"].append((fight["half"], x, y))
        if not self.small and (self.selected == "hero" or not fight["cards"][self.selected]):
            left = [n for n, many in enumerate(fight["cards"]) if many]
            self.selected = left[0] if left else None       # the game selects the next one by itself, but never the hero

    def drag(self, start, end, quick=False):
        if self.in_hall and (self.hall.listed or self.hall.window or self.hall.asked or self.hall.missing or self.hall.asking):     # else it moves the map
            self.my_turn()
            self.with_hall(lambda hall: hall.drag(start, end))
            return
        if self.state == "home" and not self.listed:
            self.my_turn()
            assert abs(start[0] - 0.5) / 0.4 + abs(start[1] - 0.44) / 0.5 > 1, "the drag begins on the village and can move a building"
            self.at = [min(0.05, max(-0.05, self.at[0] + end[0] - start[0])), min(0.0, max(-0.3, self.at[1] + end[1] - start[1]))]
            return
        if self.state == "builder base" and start[0] > end[0] + 0.3 and start[1] > end[1] + 0.4:
            self.my_turn()
            self.far = self.moved = self.upper = False
            return
        if self.state == "offline":
            return
        if self.state == "builder base" and start[0] > 0.8 and end[1] - start[1] > 0.4:
            self.my_turn()
            if self.far:
                return
            self.cart_y = self.cart_y + 0.12 if self.moved else (0.33, 0.49, 0.29)[len(self.battles) % 3]
            self.moved = True
            self.upper, self.boat = True, (0.734 + 0.131, self.cart_y - 0.1)        # the ship to the village is beside it
            return
        super().drag(start, end, quick)

    def key(self, k):
        if self.in_hall and self.hall.placing and k == "back":
            self.my_turn()
            self.hall.placing = False
            return
        if self.state.startswith("night"):
            self.my_turn()
            if k == "back" and self.asked_gems:
                self.asked_gems = False
            elif k == "back" and self.state == "night menu":
                self.state, self.quits = "builder base", True
            return
        if k == "back" and self.state == "builder base" and self.notice:
            self.my_turn()
            self.notice = ""
            return
        if k == "back" and self.state == "builder base" and self.may_ask:
            self.my_turn()
            self.quits, self.may_ask = True, False
            return
        assert not (k == "back" and self.state == "builder base"), "asked the game to quit"
        super().key(k)

    # --- pictures -------------------------------------------------------------------------------------------------
    def grab(self):
        if self.state == "home" and self.now >= self.clouds:
            super().grab()
            if not (self.nowhere or self.listed or self.asking or self.window or self.missing):
                im = Image.fromarray(cv2.cvtColor(self.picture, cv2.COLOR_BGR2RGB))
                x, y = (BOAT_AT[0] + self.at[0]) * W, (BOAT_AT[1] + self.at[1]) * H
                if y < H - 20:
                    draw_sign(im, round(x), round(y))
                self.picture = cv2.cvtColor(np.asarray(im), cv2.COLOR_RGB2BGR)
            if self.icons:
                draw_icon(self.picture, "home")
            return self.picture
        if self.state.startswith("night") or self.state == "builder base":
            self.seen()                                     # the connection can be lost now
        if not self.state.startswith("night") and self.state != "builder base":
            return super().grab()
        if self.in_hall and self.now >= self.clouds:
            self.with_hall(lambda hall: hall.grab())
            self.picture, self.words = self.hall.picture, self.hall.words
            draw_icon(self.picture, "builder base")
            return self.picture
        clouds = self.now < self.clouds
        base = {"builder base": (40, 60, 120), "night menu": (60, 60, 60)}.get(self.state, (50, 80, 90))
        im = Image.new("RGB", (W, H), (200, 200, 205) if clouds else base)
        d, self.words = ImageDraw.Draw(im), []

        def text(words, x, y, size=24):
            font = font_of(size)
            d.text((x, y), words, (255, 255, 255), font, "mm", stroke_width=2, stroke_fill=(0, 0, 0), align="center")
            x0, y0, x1, y1 = d.textbbox((x, y), words, font, "mm")
            lines = words.split("\n")
            self.words += [Word(line, (x0 + x1) / 2 / W, (y0 + (y1 - y0) * (i + 0.5) / len(lines)) / H, (x1 - x0) / W)
                           for i, line in enumerate(lines)]

        if clouds:
            if self.state == "night battle" and self.night["half"] == 1:
                text("Return\nHome", 70, 650, 18)
        elif self.state == "builder base":
            text("Attack!", 95, 635)
            if self.hall:
                text(f"{self.hall.builders}/3", 1186, 581, 22)
                text(self.hall.laboratory(), 1236, 581, 22)
                text("Build", 1211, 690)
            if not (self.hides and self.day[0] >= self.day[1]):         # it counts up, one star each second
                still = 0 if not self.battles else max(0, min(self.battles[-1]["new"], 3 - int(self.now - self.clouds)))
                text(f"{self.day[0] - still}/{self.day[1]}", 80, 583, 20)
            text(f"{self.night_gold:,}".replace(",", " "), 0.91 * W, 0.0443 * H, 22)
            text(f"{self.night_elixir:,}".replace(",", " "), 0.91 * W, 0.1006 * H, 22)
            for y, much, colour in ((0.0623, self.night_gold / self.most_gold, (236, 190, 14)),
                                    (0.1198, self.night_elixir / self.most, (200, 40, 220))):       # how full the storages are
                d.rectangle((min(0.967, 0.978 - 0.159 * much) * W, y * H - 3, 0.967 * W, y * H + 3), colour)
            if self.moved:                                  # the pier behind the cart
                x, y = 0.734 * W, self.cart_y * H
                for n in range(8):
                    d.rectangle((x + 10 + 13 * n, y - 118 + 5 * n, x + 18 + 13 * n, y - 40 + (n * 7) % 11), (120 + 12 * n, 85, 40))
                if self.cart:                               # its bubble. The real elixir there is more blue than in the village
                    y -= 0.042 * H
                    d.rounded_rectangle((x - 14, y - 14, x + 14, y + 14), 5, (196, 192, 168), (0, 0, 0), 2)
                    d.ellipse((x - 9, y - 9, x + 8, y + 8), (96, 96, 96) if self.cart < self.few else (122, 40, 214), (0, 0, 0))
            if self.cart_open:
                text("Elixir Cart", 0.502 * W, 0.105 * H)
                text(f"{self.cart}/1600000", 0.457 * W, 0.843 * H, 20)
                text("Collect", 0.736 * W, 0.843 * H)
                text("0/3", 0.927 * W, 0.807 * H, 20)       # the builders that are free
            if self.quits:
                text("Do you want to quit the game?", 640, 300)
                text("Cancel", 0.41 * W, 0.62 * H)
                text("Okay", 0.59 * W, 0.62 * H)
            if self.notice:
                d.rectangle((0.27 * W, 0.22 * H, 0.73 * W, 0.74 * H), (225, 220, 210))
                text("Notifications" if self.notice == "bell" else "Something new", 0.505 * W, 0.268 * H)
                if self.notice != "odd":
                    d.rectangle((0.701 * W - 15, 0.269 * H - 15, 0.701 * W + 15, 0.269 * H + 15), (220, 25, 30))
                    d.rectangle((0.701 * W - 11, 0.269 * H - 11, 0.701 * W + 11, 0.269 * H + 1), (215, 130, 130))
                    text("X", 0.701 * W, 0.269 * H, 21)
                if self.notice == "bell":
                    text("All Builders are busy! Turn on notifications to know when one is\nfree for your next upgrade!", 0.5 * W, 0.53 * H, 16)
                    text("Not Now", 0.408 * W, 0.674 * H, 22)
                    text("Yes", 0.583 * W, 0.672 * H, 22)
            if self.greeting:
                text(self.greets, 640, 300)
                text(*BUTTONS["confirm"])
        elif self.state == "night search":
            if not self.faint or int(self.now) % 4:                 # then it cannot be read in each look
                text("Searching for opponents...", 0.5 * W, 0.45 * H)
            if self.faint != "cancel":
                text("Cancel", 0.5 * W, 0.808 * H)
        elif self.state == "night menu":
            if self.now < self.free_at:
                left, faint = int(self.free_at - self.now), int(self.now) % 3 == 0      # then it cannot be read well
                text("Attack availablein:" if faint else "Attack available in:", 0.744 * W, 0.64 * H, 20)
                text(f"{"lM" if faint else "1M"} {left % 60}s", 0.744 * W, 0.68 * H, 20)
                text("Battle", 0.056 * W, 0.959 * H)
            else:
                text(self.button, 0.7 * W, 0.7 * H)
            d.rectangle((0.838 * W, 0.153 * H, 0.862 * W, 0.207 * H), (220, 25, 30))
            if self.asked_gems:
                text("You need more Gold!", 0.5 * W, 0.335 * H)
                text("Buy the missing 100 Gold?", 0.5 * W, 0.45 * H, 20)
        elif self.state == "night results":
            text(f"{self.night["total"]}%", 640, 200, 40)
            text("Return\nHome", 640, 617)
        else:
            fight = self.night
            for n in range(25):                             # the roofs of the base
                x, y = (self.middle[0] + 0.05 * (n % 5 - 2)) * W, (self.middle[1] + 0.05 + 0.07 * (n // 5 - 2)) * H
                d.rectangle((x - 5, y - 4, x + 5, y + 4), (235, 170, 40))
            if fight["refused"] and self.now - fight["refused"][-1] < 3:
                text("You need to wait before using the hero ability again!", 640, 150, 22)
            if not (fight["landed"] or fight["hero"] == "down"):
                text("Battle starts in:\n30s", 640, 24, 18)     # and nothing else before the first troop
            elif not self.plain:
                text("Surrender", 95, 565)
            if fight["landed"] or fight["hero"] == "down":
                text("Overall Damage", 0.926 * W, 545, 18)
                text(f"{int(fight["percent"])}%", 0.966 * W, 569, 20)
                won = sum(fight["percent"] >= n for n in STARS_FOR)
                for n, x in enumerate((0.873, 0.896, 0.9185)):
                    ink = (195, 240, 248) if n < won and fight["half"] == 2 else (239, 164, 50) if n < won or fight["half"] == 2 else (30, 28, 30)
                    d.ellipse((x * W - 11, 0.79 * H - 9, x * W + 11, 0.79 * H + 9), ink)
            for card, middle in () if self.dark else self.card_places():
                full = card == "hero" and fight["hero"] == "ready" or card != "hero" and fight["cards"][card]
                used = not full and card not in fight["dead"]
                x, up = middle * W, 14 * (card == self.selected or used)
                colour = (40, 120, 160) if card == "hero" else OTHER if self.mixed and card == len(self.camps) - 1 else PEKKA
                if card in fight["dead"]:
                    colour = (105, 105, 105)
                d.rectangle((x - 37, 615 - up, x + 37, 709 - up), colour, (255, 255, 255) if card == self.selected else (20, 20, 20),
                            9 if card == self.selected else 2)
                if used:                                    # as a button for its ability, it looks different
                    colour = tuple(min(255, c + 90) for c in colour)
                    d.rectangle((x - 37, 615 - up, x + 37, 709 - up), colour, (20, 20, 20), 2)
                if self.small and card != "hero" and self.camps[card:card + 1] != [1]:      # how many are left, and its top gets grey with none
                    many = fight["cards"][card]
                    d.rectangle((x - 33, 611, x + 33, 632), (60, 150, 60) if many else (110, 110, 110))
                    text(f"{many}x", x + 0.0145 * W, 0.862 * H, 20)
                for n in range(4):                          # its picture
                    grey = card in fight["dead"]
                    d.rectangle((x - 24 + 13 * n, 632 - up, x - 18 + 13 * n, 694 - up), (225, 225, 225) if grey else
                                tuple(min(255, c * 2 + 60) for c in colour) if self.mixed and colour == OTHER else (240, 215, 170))
                if card == self.selected and card != "hero":        # it rises a little, and the strip shows
                    d.rectangle((x - 15, 588, x + 15, 591), (200, 40, 220))
                if card in fight["marks"]:                  # the strip of its ability
                    d.rectangle((x - 30, 584, x + 30, 592), (200, 40, 220))
            if self.offers_speed():
                d.rectangle((0.942 * W, 0.594 * H, 0.993 * W, 0.692 * H), (120, 215, 60), (60, 110, 30), 3)
                text(f"{fight["speed"]}x", 0.967 * W, 0.639 * H, 22)
            if self.state == "night confirm":
                text("Do you really want to end the battle?", 640, 300)
                text("Okay", 750, 440)
        self.picture = cv2.cvtColor(np.asarray(im), cv2.COLOR_RGB2BGR)
        if self.icons and self.state in ("builder base", "night menu") and not clouds:
            draw_icon(self.picture, "builder base")
        return self.picture
