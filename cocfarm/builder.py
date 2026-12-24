"""Farms in the Builder Base: takes the boat there, attacks with the army that is loaded, and comes back.

An attack there has two halves. When the first base is destroyed, a second one follows, against which the troops that are left
fight on, together with a few more. Nothing is stolen from anybody: the game pays for each star. This part of the bot starts no
upgrade there and never presses anything that costs gems.

The army is meant to be all Super P.E.K.K.As (the game also calls them Power P.E.K.K.A). They are so large that each camp holds
one, so every card on the troop bar says x1, and all of them look alike. The bot cannot fill the camps itself: with another army it
finishes the battle that has begun, starts no other one, and says why."""
import random
import re

import cv2

from . import screen
from .battle import CARD, SIDES, ZOOM, along, left_at
from .screen import BATTLE, BUILDER_BASE, BUILDER_MENU, HOME, MENU, UNKNOWN
from .stop import Problem, Stop

TRIES = 3                               # to find the boat, or problems there, before it stays in the village for this run
CROSSING = 15                           # seconds that the way there may take
HIDDEN = 0.87                           # the lower edge of the village has buttons in front of it
# Looks further down, then left, then right. Each drag begins beside the village: one that begins on a building that is still
# selected, such as the wall that was upgraded last, would move that building.
DRAGS = ((0.13, 0.66), (0.13, 0.31)), ((0.13, 0.3), (0.48, 0.3)), ((0.88, 0.32), (0.38, 0.32))
USELESS = 2                             # attacks in a row without any damage, before it stays away
PRESSES = 4                             # of Attack! without a battle that follows, before it stays in the village
PUZZLED = 4                             # seconds after that press, until it keeps a picture of a page that it does not know
FIND = "find now", "find a match", "find match", "find", "search", "battle now"         # what the button there may say
VILLAGE_MENU = "ranked", "multiplayer", "single player", "practice"     # only the page of the village has these
MINES = 3600                            # seconds until it empties the mines there again
BLANK = 3                               # looks without the counter of the stars: it is gone once the bonus is there

MIDDLE, CARD_Y = 0.023, 0.93            # of a card on the troop bar: so far left of the end of its counter, and its height
FACE = 0.052, 0.89, 0.965               # the picture on a card: its width, top and bottom
ALIKE = 26                              # the most by which the pictures of two cards of the same troop differ
SIZES = (1.0, 1.12, 0.88)               # how far from the middle the troops land, compared to the village
MIDST = (0.5, 0.42)
STAGE_GAP = 2                           # seconds of something else on the screen before the second half
CLOUDS = 45                             # and at most, before it counts as another screen
BLIND = 12                              # seconds without any counter before it drops the troops where cards usually are
AGAIN = 8                               # seconds until it tries once more when nothing has landed on any side
OVERCHARGE = (18, 40)                   # seconds after they landed: a P.E.K.K.A has one, the second press is for a lost one
MACHINE = 25                            # seconds between two abilities of the hero: they get stronger while they load
IDLE = 40                               # seconds without any damage until it ends the battle
LONGEST = 540                           # seconds that a battle can take with both halves


def same_troop(image, places) -> bool:
    """All cards at these places of the troop bar show the same picture."""
    high, wide = image.shape[:2]
    width, top, bottom = FACE
    faces = []
    for x in places:
        left = x - MIDDLE - width / 2
        face = image[int(top * high):int(bottom * high), max(0, int(left * wide)):int((left + width) * wide)]
        faces.append(cv2.GaussianBlur(cv2.resize(face, (24, 24), interpolation=cv2.INTER_AREA), (5, 5), 0))
    return all(cv2.absdiff(faces[0], face).mean() < ALIKE for face in faces[1:])


def landing(side, size: float, n: int) -> list[tuple[float, float]]:
    """n places close together in the middle of this side, so that the troops walk as one group."""
    (x0, y0), (x1, y1) = (tuple(m + (v - m) * size for v, m in zip(at, MIDST)) for at in side)
    middle = ((x0 * 0.7 + x1 * 0.3, y0 * 0.7 + y1 * 0.3), (x0 * 0.3 + x1 * 0.7, y0 * 0.3 + y1 * 0.7))
    return [(min(0.97, max(0.03, x)), min(0.74, max(0.05, y))) for x, y in along(middle, max(2, n))][:n]


class Builder:
    def __init__(self, bot):
        self.bot = bot
        self.attacks = self.stars = self.gold = 0       # of this run
        self.shown = set()                              # pictures that were kept
        self.here = False                               # the game shows the Builder Base, or a page or a battle that belongs to it
        self.forget()

    def forget(self) -> None:
        """This is another village than before, or the first one."""
        self.visited, self.visiting = None, False       # when it came back the last time, and whether it is there now
        self.held = ""                                  # why it does not go there any more in this run
        self.slips = self.useless = 0                   # attacks in a row that have destroyed nothing
        self._arrive()

    def _arrive(self) -> None:
        self.here, self.battle, self.searching = False, None, None
        self.pressed, self.pressed_at = 0, 0.0          # times that it has pressed Attack! without a battle, and the last time
        self.fought = self.blank = 0                    # attacks of this visit
        self.fresh = False                              # a battle is over, and nobody has looked yet at what it has brought
        self.collected_at, self.looked = float("-inf"), False
        self.before = None                              # gold before the attack
        self.known = None                               # stars of the day, as last read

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
        return self.only or self.visiting or self.visited is None \
            or self.bot.clock() - self.visited >= cfg.builder_hours * 3600

    def travel(self) -> None:
        """From the village to the Builder Base. The boat lies at the shore on the left."""
        bot = self.bot
        bot.log("I take the boat to the Builder Base.")
        again = self.visiting                           # the game can lead back to the village in the middle of a visit
        done = self.fought if again else 0
        self._arrive()
        self.fought = done
        for _ in range(TRIES):
            at = self._find_boat()
            if at is None:
                continue
            before = bot.frame
            bot.tap(at)
            end = bot.clock() + CROSSING
            bot.wait(3)
            while (seen := bot.look()).state in (HOME, UNKNOWN) and bot.clock() < end:
                if seen.state == HOME and not screen.same(bot.frame, before):
                    break                               # the counter of the stars is only there until the bonus is reached
                bot.wait(1)
            if seen.state != HOME or not screen.same(bot.frame, before):
                self.visiting = True
                self.here = seen.state in (HOME, BUILDER_BASE)
                return
        self.here = again or bot.look().state == BUILDER_BASE
        if self.here:                                   # the game was loaded again, there and not in the village
            self.visiting = True
            return
        self._show("builder_boat.png")
        self.hold("I do not find the boat that goes there.")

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
        if self.here and state == HOME:
            state = BUILDER_BASE
        elif state == UNKNOWN and self.searching is not None and (screen.bar_counts(seen.words) or self.battle and any(
                "overall damage" in w.key for w in seen.words)):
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
        if self.bot.cfg.builder == "never" or self.held or self.bot.stranger:
            return False
        return self.visiting or self.only and self.bot.account is not None

    def base(self, seen) -> bool:
        """One look at it: count what the last battle has brought, then attack, or leave. True if the bot has to look again."""
        bot, cfg = self.bot, self.bot.cfg
        self.here = self.visiting = True
        self.searching = None
        stars = screen.stars_of_the_day(seen.words) or screen.read_stars(bot.reader, bot.frame)
        if self.battle:
            self._count(None)
        if stars is None and not self.looked:           # that can also be the village, which has the same buttons
            self.looked = True
            if self._find_boat(DRAGS[:1]):
                self.here = False
                return True
        if self.fresh:
            self._gains(stars)
        self.known = stars or self.known
        if reason := bot.ends_now():
            raise Stop(reason)
        if bot.clock() - self.collected_at > MINES:
            self.collected_at = bot.clock()
            if cfg.collect and bot._collect(None):
                return True
        if stars is None and not self.only and cfg.builder_bonus and self.blank < BLANK:
            self.blank += 1
            bot.wait(1)
            return True
        if why := self._enough(stars):
            if self.only:
                raise Stop(why)
            bot.log(f"{why} I go back to your village.")
            self.visiting = False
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
        cfg = self.bot.cfg
        if cfg.builder_attacks and self.fought >= cfg.builder_attacks:
            return f"{self.fought} attack{"s" * (self.fought != 1)} in the Builder Base done."
        if cfg.builder_bonus and not self.only and (stars is None or stars[0] >= stars[1]):
            return "The star bonus of the Builder Base is reached."
        return ""

    def left(self) -> None:
        """The boat has arrived in the village."""
        self.here = self.visiting = False
        self.visited = self.bot.clock()
        self.fought = 0

    def _gold(self) -> int | None:
        stored = screen.read_storages(self.bot.reader, self.bot.frame)
        return stored and stored[0]

    def _gains(self, stars) -> None:
        """What has changed since before the attack."""
        self.fresh, had, gold = False, self.known, self.before
        won = stars[0] - had[0] if stars and had and stars[0] > had[0] else 0
        now = self._gold()
        paid = now - gold if now is not None and gold is not None and 0 < now - gold < screen.MOST_LOOT else 0
        self.stars, self.gold = self.stars + won, self.gold + paid
        says = [f"{won} star{"s" * (won != 1)} for the bonus"] * bool(won) + [f"{paid:,} builder gold"] * bool(paid)
        if says:
            self.bot.log(f"The Builder Base paid {" and ".join(says)}." + (f" Bonus: {stars[0]}/{stars[1]}." if stars else ""))

    def menu(self, seen) -> None:
        """The page with "Find Now!"."""
        self._show("builder_menu.png")
        if not self.here or self.held:                  # the player has opened it, or there is nothing to do any more
            self.bot.press("back")
            self.bot.wait(2)
            return
        self.searching = self.bot.clock()
        self.bot.pages.turn(seen)

    # --- battles ---------------------------------------------------------------------------------------------------
    def fights(self) -> bool:
        """A battle on the screen is one that the bot has looked for there."""
        return self.searching is not None or self.battle is not None

    def fight(self) -> None:
        self._show("builder_battle.png")
        self.battle, self.pressed = self.battle or Fight(self), 0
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
        self.bot.log(f"Builder Base: attack {self.attacks} over"
                     + (f", {percent}% destroyed" if percent is not None else "") + ", both halves" * (battle.half > 1) + ".")
        self.useless = self.useless + 1 if percent == 0 else 0
        if battle.wrong and self.bot.cfg.builder_pekka:
            self.hold(battle.wrong)
        elif self.useless == USELESS:
            self.hold(f"{USELESS} attacks in a row have destroyed nothing there. Look whether your camps are full.")


class Fight:
    """One battle, with both of its halves."""

    def __init__(self, builder):
        self.builder, self.bot = builder, builder.bot
        self.tap, self.wait, self.clock = self.bot.tap, self.bot.wait, self.bot.clock
        self.begun = self.on_screen = self.clock()
        self.half, self.wrong = 1, ""
        self.percent, self.changed_at = None, self.clock()
        self.landed = 0                                 # cards that were used, in both halves
        self.read = self.told = False                   # whether counters were ever read, and whether the player knows of it
        self._new_half()

    def _new_half(self) -> None:
        self.places = [(side, size) for size in SIZES for side in random.sample(SIDES, len(SIDES))]
        self.failed, self.next_try = 0, 0.0
        self.cards, self.down = [], {}                  # where the counters are, and when each of these cards was used
        self.first_at, self.pressed_at, self.overcharged = None, 0.0, 0
        self.half_since, self.ready = self.clock(), False

    def go(self) -> None:
        """Until it is over, or the screen shows something for the loop of the bot."""
        bot, gap_from = self.bot, None                  # since when something else is on the screen
        while True:
            seen = self.builder.sees(bot.look())
            now = self.clock()
            if seen.state != BATTLE:
                if seen.state == UNKNOWN and not seen.reason and now - self.on_screen < CLOUDS:
                    gap_from = now if gap_from is None else gap_from
                    self.wait(0.5)
                    continue
                return
            if now - self.begun > LONGEST:
                raise Problem("The battle in the Builder Base did not finish, so I stopped.")
            gap = gap_from is not None and now - gap_from >= STAGE_GAP
            self.on_screen, gap_from = now, None
            if not self.ready:
                bot.game.zoom_out()
                self.wait(ZOOM)
                self.ready = True
                continue
            percent, bar = self._damage(seen.words), self._bar()
            again = percent is not None and self.percent is not None and percent < self.percent - 20
            if self.half == 1 and self.down and (gap and (bar or not self.cards) or self._returned(bar) or again):
                self._next_half()                       # its counter of the damage begins again
                continue
            if percent not in (None, self.percent):
                self.percent, self.changed_at = percent, now
            if self.failed >= 3 * len(self.places):
                self.builder.hold("my troops do not land there.")
                if not seen.button:
                    raise Problem("My troops do not land in the Builder Base.")
                bot.pages.turn(seen)
                return
            if bar and now >= self.next_try:
                self._drop(bar)
                continue
            if not bar and not self.down and now - self.half_since > BLIND:
                self._drop_blind()
                continue
            self._abilities()
            if self.down and self.percent is not None and not bar and seen.button and \
                    self.clock() - max(self.changed_at, self.first_at) > max(IDLE, bot.cfg.end_when_idle_seconds):
                bot.log("Nothing is being destroyed any more, ending the battle in the Builder Base.")
                bot.pages.turn(seen)
                return
            self.wait(0.7)

    def _next_half(self) -> None:
        self.half += 1
        self.percent = None
        self.bot.log("The first base is destroyed. The second half begins.")
        self._new_half()

    def _returned(self, bar) -> bool:
        """Cards that were used are there again, without clouds in between that the bot has seen."""
        return sum(any(abs(x - at) < 0.02 for at in self.down) for x in bar) > len(self.down) / 2 \
            and self.clock() - min(self.down.values()) > 20

    @staticmethod
    def _damage(words) -> int | None:
        found = [int(w.text[:-1]) for w in words if w.x > 0.8 and 0.6 < w.y < 0.9 and re.fullmatch(r"\d{1,3}%", w.text)]
        return max(found) if found else None

    def _bar(self) -> dict[float, int]:
        """The cards that are not used yet: where their counters end, and what they say."""
        bot = self.bot
        left = screen.counters(bot.reader, bot.frame, self.cards)
        if not self.cards:
            for at, n in screen.bar_counts(screen.read_battle(bot.reader, bot.frame)).items():
                if not left_at(left, at):
                    left[at] = n
        self.read = self.read or bool(left)
        self.cards += [at for at in left if all(abs(at - known) > 0.02 for known in self.cards)]
        return dict(sorted(left.items()))

    # --- dropping the troops ---------------------------------------------------------------------------------------
    def _drop(self, bar: dict[float, int]) -> None:
        """Each card gets its place on the side that comes first now. Another one comes first when nothing has landed."""
        if self.half == 1 and not self.down and not self.failed:
            self._look_at_army(bar)
        side, size = self.places[0]
        spots = landing(side, size, len(bar))
        if self.failed or self.down:                    # something else can be in the way at the same place
            random.shuffle(spots)
        for (x, n), spot in zip(bar.items(), spots):
            self._use(x - MIDDLE, spot, min(n, 30))
        self.wait(0.3)
        self.bot.frame = self.bot.game.grab()
        left, now = self._bar(), self.clock()
        gone = [x for x, n in bar.items() if left_at(left, x) < n]
        if not gone:
            self.places.append(self.places.pop(0))
            self.failed += 1
            self.next_try = now + (AGAIN if self.failed % len(self.places) == 0 else 0)
            return
        self.landed += len(gone)
        for x in gone:
            if not left_at(left, x):
                self.down[x] = now
        self.next_try = now + 1
        if self.first_at is None:
            self.first_at = self.changed_at = self.pressed_at = now
            for card in self._machine():                # it walks behind the others
                self._use(card, spots[len(spots) // 2], 1)
            self.bot.trace(f"Builder Base: {list(bar.values())} on the troop bar, half {self.half}, {len(gone)} landed")

    def _use(self, card: float, spot, times: int) -> None:
        with self.bot.game.turn:
            self.tap((card, CARD_Y))
            self.wait(0.15)
            for _ in range(times):
                self.tap(spot)
        self.wait(0.1)

    def _machine(self) -> list[float]:
        """The hero has no counter: it is right before the first card that has one, or right after the last."""
        if not self.cards:
            return []
        return [at for at in (min(self.cards) - MIDDLE - CARD, max(self.cards) - MIDDLE + CARD) if 0.1 < at < 0.95]

    def _drop_blind(self) -> None:
        """No counter can be read: press where cards usually are."""
        if not self.told:
            self.told = True
            self.bot.log("I see no troops for the second half. I drop what may be there." if self.read else "I cannot read the "
                         "troop bar of the Builder Base. I drop what is there. A larger game window can help.")
        side, size = self.places[0]
        cards = [0.2 + CARD * i for i in range(10)]
        for card, spot in zip(cards, landing(side, size, len(cards))):
            self._use(card, spot, 1)
        self.places.append(self.places.pop(0))
        self.failed, self.half_since = self.failed + 1, self.clock()
        self.landed += self.failed == 1
        if self.percent or self.failed == len(SIDES):   # else once more after a while: a side can take no troops
            self.down = dict.fromkeys((card + MIDDLE for card in cards), self.clock())
            self.first_at = self.changed_at = self.pressed_at = self.clock()

    def _look_at_army(self, bar: dict[float, int]) -> None:
        """Whether it is the army that the player wants: one Super P.E.K.K.A in each camp."""
        if any(n != 1 for n in bar.values()) or not same_troop(self.bot.frame, bar):
            self.wrong = ("your army there is not all Super P.E.K.K.As. Fill every camp with one of them, then press Stop and "
                          "Start farming.")
            self.bot.trace(f"Builder Base: the army looks different, {list(bar.values())}")

    # --- while it goes on -------------------------------------------------------------------------------------------
    def _abilities(self) -> None:
        """A card that was used is the button for the ability of its troop."""
        if self.first_at is None:
            return
        now = self.clock()
        if self.overcharged < len(OVERCHARGE) and now - self.first_at > OVERCHARGE[self.overcharged]:
            self.overcharged += 1
            self.bot.taps([(x - MIDDLE, CARD_Y) for x in sorted(self.down)])
        if now - self.pressed_at > MACHINE:
            self.pressed_at = now
            self.bot.taps([(card, CARD_Y) for card in self._machine()])
