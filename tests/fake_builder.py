"""The pretend game with a Builder Base: a boat in the village, and battles with two halves."""
import cv2
import numpy as np
from PIL import Image, ImageDraw

from cocfarm.screen import Word
from tests.fake_game import BUTTONS, H, W, FakeGame, font_of, near

BOAT_AT = (0.267, 1.0)                  # the sign in the village, before the map is moved
PEKKA, OTHER = (70, 60, 130), (190, 120, 40)
STARS_FOR = (50, 80, 100)               # percent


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
    """`army`: what the counters of the camps say. `mixed`: the last camp has another troop. `more`: camps that come in the second
    half. `survive`: how many of the first ones are left then. `machine`: the hero is "left" or "right" of the camps, or there is none.
    `strength`: percent per second that one troop destroys. `closed`: sides that take no troops ("left", "right", "top", "low").
    `day`: stars for the bonus so far, and how many it takes. `hides`: the counter is gone once it is reached.
    `counters`: the troop bar can be read. `plain`: its battles have no button at the bottom left that the bot knows.
    `drift`: how far the village is moved to the right at the start. `nowhere`: there is no boat.
    `button`: what the button on the page before the search says. `wants`: "gems" for the attack. `returns`: "Return Home" leads to the village once, not to the Builder Base.
    `greets`: a message on arrival. `reloads_there`: after the connection was lost, the game begins in the Builder Base again.
    `starts_there`: the player left the game in the Builder Base."""

    def __init__(self, bases, army=(1,) * 6, mixed=False, more=2, survive=3, machine="left", strength=0.6, closed=(), day=(0, 8),
                 hides=False, counters=True, plain=False, drift=0.0, nowhere=False, wants="", returns=False, starts_there=False, gap=5,
                 button="Find Now!", greets="", reloads_there=False,
                 **others):
        super().__init__(bases, boat=(0.787, 0.36), **others)
        self.state = "builder base" if starts_there else "home"
        self.camps, self.mixed, self.more, self.survive = list(army), mixed, more, survive
        self.machine, self.strength = machine, strength
        self.closed, self.day, self.hides, self.counters, self.plain = closed, list(day), hides, counters, plain
        self.at, self.nowhere, self.wants, self.returns, self.gap = [drift, 0.0], nowhere, wants, returns, gap
        self.greets, self.reloads_there, self.greeting = greets, reloads_there, False
        self.night_gold, self.night = 200_000, None         # the battle that is on
        self.battles, self.trips, self.asked_gems, self.button, self.menus = [], 0, False, button, 0

    # --- time -----------------------------------------------------------------------------------------------------
    def sleep(self, seconds):
        super().sleep(seconds)
        fight = self.night
        if self.state != "night battle" or fight is None or self.now < self.clouds:
            return
        fight["percent"] = min(100.0, fight["percent"] + seconds * self.strength * fight["landed"])
        if fight["percent"] >= 100 and fight["half"] == 1:
            fight["total"], fight["half"], fight["percent"], self.clouds = 100, 2, 0.0, self.now + self.gap
            fight["cards"] = [1] * min(self.survive, len(self.camps)) + [1] * self.more
            fight["hero"], fight["landed"], fight["since"], self.selected = "ready", 0, self.now, None
        elif fight["percent"] >= 100 or self.now - fight["since"] > 210:
            self.over()

    def over(self):
        fight = self.night
        percent = int(fight["percent"])
        stars = sum(percent >= n for n in STARS_FOR) + (3 if fight["half"] == 2 else 0)
        fight["total"], fight["stars"] = percent + (100 if fight["half"] == 2 else 0), stars
        self.battles.append(fight)
        self.night_gold += 30_000 * stars
        self.day[0] = min(self.day[1], self.day[0] + stars)
        self.state = "night results"

    # --- input ----------------------------------------------------------------------------------------------------
    def card_places(self):
        """(what, end of its counter) of all cards."""
        first = 0.27
        cards = [(i, first + 0.064 * i) for i in range(len(self.night["cards"]))]
        if self.machine == "left":
            cards.append(("hero", first - 0.064))
        elif self.machine == "right":
            cards.append(("hero", first + 0.064 * len(self.night["cards"])))
        return cards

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
        if s == "builder base" and self.now >= self.clouds and self.greeting:
            self.my_turn()
            self.greeting = not near(x, y, "confirm")
            return
        if s == "builder base" and self.now >= self.clouds and near(x, y, "home"):
            self.my_turn()
            self.taps.append((s, x, y))
            self.state, self.menus = "night menu", self.menus + 1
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
        if s == "night menu":
            if abs(x - 0.884) < 0.015 and abs(y - 0.077) < 0.03:
                self.state = "builder base"
            elif abs(x - 0.7) < 0.08 and abs(y - 0.7) < 0.05:
                if self.wants:
                    self.asked_gems = True
                    return
                self.state, self.clouds, self.selected = "night battle", self.now + 8, None
                self.night = {"cards": list(self.camps), "half": 1, "percent": 0.0, "total": 0, "landed": 0, "hero": "ready",
                              "since": self.now + 8, "spots": [], "overcharged": 0, "machine": 0, "stars": 0}
        elif s == "night battle":
            self.tap_night(x, y)
        elif s == "night confirm" and near(x, y, "confirm"):
            self.over()
        elif s == "night results" and near(x, y, "results"):
            self.state, self.clouds, self.home_at = "home" if self.returns else "builder base", self.now + 2, self.now
            self.returns = False

    def tap_night(self, x, y):
        fight = self.night
        if y > 0.85:
            card = next((c for c, end in self.card_places() if abs(end - 0.023 - x) < 0.032), None)
            if card is None:
                return
            if card == "hero":
                if fight["hero"] == "down":
                    fight["machine"] += 1
                else:
                    self.selected = card
            elif fight["cards"][card]:
                self.selected = card
            else:
                fight["overcharged"] += 1
            return
        if near(x, y, "battle") and not self.plain:
            self.state = "night confirm"
            return
        side = ("top" if y < 0.42 else "low") + (" left" if x < 0.5 else " right")
        inside = abs(x - 0.5) / 0.33 + abs(y - 0.42) / 0.4 < 1
        if self.selected is None or inside or any(part in side for part in self.closed):
            return
        if self.selected == "hero":
            fight["hero"] = "down"
        elif fight["cards"][self.selected]:
            fight["cards"][self.selected] -= 1
            fight["landed"] += 1
            fight["since"] = self.now if fight["landed"] == 1 else fight["since"]
            fight["spots"].append((fight["half"], x, y))
        self.selected = None if self.selected == "hero" or not fight["cards"][self.selected] else self.selected

    def drag(self, start, end, quick=False):
        if self.state == "home" and not self.listed:
            self.my_turn()
            assert abs(start[0] - 0.5) / 0.4 + abs(start[1] - 0.44) / 0.5 > 1, "the drag begins on the village and can move a building"
            self.at = [min(0.05, max(-0.05, self.at[0] + end[0] - start[0])), min(0.0, max(-0.3, self.at[1] + end[1] - start[1]))]
            return
        super().drag(start, end, quick)

    def key(self, k):
        if self.state.startswith("night"):
            self.my_turn()
            if k == "back" and self.asked_gems:
                self.asked_gems = False
            elif k == "back" and self.state == "night menu":
                self.state = "builder base"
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
            return self.picture
        if self.state.startswith("night") or self.state == "builder base":
            self.seen()                                     # the connection can be lost now
        if not self.state.startswith("night") and self.state != "builder base":
            return super().grab()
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
            if not (self.hides and self.day[0] >= self.day[1]):
                text(f"{self.day[0]}/{self.day[1]}", 80, 583, 20)
            text(f"{self.night_gold:,}".replace(",", " "), 0.91 * W, 0.0443 * H, 22)
            text("150 000", 0.91 * W, 0.1006 * H, 22)
            if self.greeting:
                text(self.greets, 640, 300)
                text(*BUTTONS["confirm"])
        elif self.state == "night menu":
            text(self.button, 0.7 * W, 0.7 * H)
            d.rectangle((0.872 * W, 0.05 * H, 0.896 * W, 0.105 * H), (220, 25, 30))
            if self.asked_gems:
                text("You need more Gold!", 0.5 * W, 0.335 * H)
                text("Buy the missing 100 Gold?", 0.5 * W, 0.45 * H, 20)
        elif self.state == "night results":
            text(f"{self.night["total"]}%", 640, 200, 40)
            text("Return\nHome", 640, 617)
        else:
            fight = self.night
            if not self.plain:
                text("Surrender", 95, 565)
            if fight["landed"] or not self.plain:
                text("Overall Damage", 0.926 * W, 545, 18)
                text(f"{int(fight["percent"])}%", 0.966 * W, 569, 20)
            for card, end in self.card_places():
                full = card == "hero" and fight["hero"] == "ready" or card != "hero" and fight["cards"][card]
                right = end * W
                colour = (40, 120, 160) if card == "hero" else OTHER if self.mixed and card == len(fight["cards"]) - 1 else PEKKA
                up = 6 * (card == self.selected)
                d.rectangle((right - 66, 615 - up, right + 8, 709 - up), colour if full else tuple(c // 3 for c in colour),
                            (255, 255, 255) if up else (20, 20, 20), 2)
                if card != "hero" and fight["cards"][card] and self.counters:
                    words = f"x{fight["cards"][card]}"
                    text(words, right - d.textlength(words, font_of(20)) / 2, 627 - up, 20)
            if self.state == "night confirm":
                text("Do you really want to end the battle?", 640, 300)
                text("Okay", 750, 440)
        self.picture = cv2.cvtColor(np.asarray(im), cv2.COLOR_RGB2BGR)
        return self.picture
