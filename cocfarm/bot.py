"""The farming loop. It looks at the screen, decides which one it is, and does the one thing that screen needs."""
import time
from dataclasses import replace

from . import schedule, screen
from .accounts import Accounts
from .battle import Armies, Battle
from .builder import Builder
from .buildlist import KINDS, BuildList
from .clan import Clan
from .comeback import CHECKS, UNDER_WAY, Notes
from .config import Config
from .dates import time_of
from .marks import Marks
from .pages import Pages
from .screen import ARMY, AWAY, BATTLE, BLOCKED, BUILDER_BASE, BUILDER_MENU, DIALOG, HOME, LOST, MENU, RESULTS, SCOUT, \
    UNKNOWN
from .stop import NotItsTurn, Problem, Stop, Unseen
from .upgrades import Upgrades
from .walls import Walls

STOPPED = "Stopped by you."
ENOUGH = "Stopped after the battle, as you wished."
UNKNOWN_LIMIT = 90          # seconds on a screen it does not recognise before it stops
LEAVING = 30                # the second time: seconds on such a screen before it uses the back key of Android
COUNTDOWN_LIMIT = 480       # seconds it waits until the game allows the next attack
STUCK_LIMIT = 12            # presses of one button without the screen changing before it stops
HANGING = 5                 # presses that do nothing before it uses the back key of Android
VILLAGE_LOOKS = 8           # looks at the village, back from a battle, until its numbers can be read
UNREADABLE_LIMIT = 5        # bases in a row whose loot cannot be read before it attacks without knowing it
LANDING_LIMIT = 3           # tries to drop troops on one base before it stops
FRUITLESS = 5               # times in a row that it is back in the village without having seen a base before it stops
LOW_GOLD = 5_000            # with less, there are only a few searches left, so it attacks the next base whatever it has
BREAK = 60                  # minutes at most until it looks at the village again while it has nothing to gain
GOLD_WAITS = (3, 5, 10)     # minutes it waits for the mines when even that is not there: the first time, the second ...
RETRY_MINUTES, SOON = 3, 5  # after a problem it waits this long, then starts again with what is on the screen. After so many
RETRY_LATER, LATER = 15, 40     # without a battle in between it calls the player and waits longer, and after so many it stops
PASSING_LIMIT = 40          # looks at a message that should go away by itself before it stops
BOAT_LIMIT = 3                              # tries to leave the Builder Base before it stops
WORDLESS = (0.5, 0.5), (0.5, 0.75)       # where it presses on a page without words
PUZZLED = 6                 # seconds on a screen that it does not know until it tries to leave it, and looks less often
BETWEEN = 15                # seconds from one battle to the next, about
LONGEST = 220               # seconds from the choice of a base to the end of the battle: 30 to look at it and 180 to fight
OF_A_RUN = "max_attacks", "max_minutes", "resume_minutes", "keep_trying"        # these go on when another account is opened
PATIENCE = 30               # seconds without a game window before it calls the player
LOST_WAITS = (15, 60, 300)  # seconds it waits before it loads the game again, each time the connection is lost
BEGINNING = 30              # seconds after the start in which it does not wait for that: the game had nobody who played
MINES = 3600                # seconds until it empties the mines again. That takes as long as a part of a battle that brings more


class Bot:
    """`trace` gets details that are only for the log file. `keep_picture(name, image)` saves a screen it did not
    understand. `keep_record(row)` gets what there is to know about every attack. `call(message)` reaches the player
    wherever they are."""

    def __init__(self, game, reader, cfg, log=print, should_stop=lambda: False, clock=time.monotonic,
                 sleep=time.sleep, trace=lambda message: None, keep_picture=lambda name, image: None,
                 keep_record=lambda row: None, call=lambda message: None, accounts=None, time_is_up=lambda: False, spent=(0, 0),
                 marks=None, visit=None):
        self.game, self.reader, self.cfg, self.log = game, reader, cfg, log
        self.accounts, self.marks = accounts or Accounts(), marks or Marks()
        self.account = None             # whose village it is
        self.stranger = False           # it cannot tell, or this account was opened while it farms and has no settings yet
        self.trace, self.keep_picture, self.keep_record, self.call = trace, keep_picture, keep_record, call
        self.should_stop, self.clock, self._sleep = should_stop, clock, sleep
        self.time_is_up = time_is_up    # the time of day has come at which the player wants it to stop
        self.spent = spent              # attacks and seconds that count for its limits, from before the app was updated
        self.attacks = self.gold = self.elixir = self.dark = 0
        self.fought = self.earned = 0.0         # seconds in battles so far, and what they brought. An event can triple
        self.times, self.bonus = 1.0, 0.0       # the loot: this and the last bonus count as on the screen of the battle
        self.skips = self.unreadable = self.not_landed = 0
        self.lost = 0                   # times in a row that the game lost its connection
        self.passing = 0                # looks in a row at a message that goes away by itself
        self.boats = 0                  # tries in a row to leave the Builder Base
        self.hung = 0                   # times that only the back key made the village react again
        self.ways = -1                  # which way it tried last to get away from a page that it does not know
        self.troubles = 0               # problems since the last battle
        self.normal = False             # this search was started by the bot, so it is not a ranked battle
        self.found, self.fruitless = False, 0   # it has shown a base, and how many in a row have not
        self.short, self.dry = False, 0         # there is hardly any gold, and how often in a row too little for a search
        self.started = 0.0
        self.problem = False
        self.enough = False             # the player wants it to stop after the next battle
        self.resting = ""               # why it does nothing for a while
        self.rested, self.break_began = 0.0, None   # seconds of breaks with full storages, and since when it takes one
        self.last_loot = self.league = None     # of the last base
        self.skipped = 0                # all bases skipped this run
        self.state = UNKNOWN            # the last screen it recognised, and its picture: shown by the app
        self.frame = self.shape = None
        self.list = BuildList(self)
        self.walls, self.upgrades, self.looks = Walls(self), Upgrades(self), VILLAGE_LOOKS
        self.clan, self.builder = Clan(self), Builder(self)
        self.notes = Notes(self, visit)
        self.uncollected, self.collected = True, [0, 0]     # gold and elixir from the mines and collectors
        self.collected_at = float("-inf")
        self.armies, self.battle = Armies(), None       # the battle that it has begun, until it is over
        self.stored = None              # gold and elixir in the storages, as last read
        self.pages = Pages(self)

    def army(self, bar: dict[float, int]) -> dict[float, int]:
        """What is on the troop bar before the first troop is dropped, together with what was there in the last battles."""
        return self.armies.whole(self.account and self.account.number, bar)

    @property
    def walls_built(self) -> int:
        return self.walls.built

    @property
    def upgrades_started(self) -> int:
        return self.upgrades.started

    @property
    def idle(self) -> float:
        """The seconds of this run that were breaks with full storages: they say nothing about its pace."""
        return self.rested + (0 if self.break_began is None else self.clock() - self.break_began)

    @property
    def fighting(self) -> bool:
        """The battle that it has begun can still be on."""
        return self.battle is not None and self.clock() - self.battle.begun < LONGEST

    # --- basics -------------------------------------------------------------------------------------------------
    def check(self) -> None:
        if self.should_stop():
            raise Stop(STOPPED)
        if self.resting and self.enough and not self.fighting:
            raise Stop(ENOUGH)

    def wait(self, seconds: float) -> None:
        end = self.clock() + seconds
        while (left := end - self.clock()) > 0:
            self.check()
            self._sleep(min(left, 0.1))
        self.check()

    def rest(self, minutes: float, why: str) -> None:
        """Do nothing for a while. When its time is up meanwhile, it stops, and leaves the game as it is."""
        self.resting, end = why, self.clock() + minutes * 60
        try:
            while (left := end - self.clock()) > 0.1:
                self.wait(min(left, 60))
                self._check_time()
        finally:
            self.resting = ""

    def look(self) -> screen.Seen:
        self.check()
        try:
            self.frame = self.game.grab()
        except Unseen as unseen:
            self._wait_for_game(unseen)
            return self.look()
        if self.frame.shape != self.shape:
            self.shape = self.frame.shape
            self.trace("The picture of the game is {1} x {0}".format(*self.shape))
        seen = screen.classify(self.reader.words(self.frame))
        if seen.state == UNKNOWN and not seen.reason and self.frame.shape[0] < screen.LARGE and not self.pages.loading:
            seen = screen.classify(self.reader.words(screen.enlarged(self.frame)))      # in a small window, words get lost
        self.pages.learn(seen)
        return self.saw(seen)

    def saw(self, seen) -> screen.Seen:
        if seen.state != self.state:
            self.trace(f"Screen: {seen.state}")
            self.state = seen.state
        return seen

    def tap(self, point) -> None:
        self.check()
        if not self.battle:                     # hundreds of them are for the troops
            self.trace(f"Press {point[0]:.3f}, {point[1]:.3f} ({self.state})")
        self.game.tap(*point)

    def taps(self, points) -> None:
        """One after the other, before another window of the game has its turn."""
        with self.game.turn:
            for point in points:
                self.tap(point)

    def press(self, key) -> None:
        self.check()
        self.trace(f"Key {key} ({self.state})")
        self.game.key(key)

    def drag(self, start, end, quick: bool = False) -> None:
        self.check()
        self.game.drag(start, end, quick)

    # --- the loop -----------------------------------------------------------------------------------------------
    def run(self) -> str:
        """Farm until a limit, F8 or a screen that needs the player. Returns the reason."""
        self.started = self.clock()
        try:
            while True:
                try:
                    self._loop()
                except Problem as problem:
                    self._try_again(problem)
                except Unseen as unseen:        # in the middle of something that is out of date by now
                    self._wait_for_game(unseen)
        except Stop as stop:
            reason, self.problem = str(stop), isinstance(stop, Problem)
        self.log(f"{reason} Attacks: {self.attacks}. Loot taken: about {self.gold:,} gold, {self.elixir:,} elixir"
                 + f", {self.dark:,} dark elixir" * bool(self.dark) + "."
                 + " From your mines and collectors: {:,} gold, {:,} elixir.".format(*self.collected) * any(self.collected)
                 + f" Walls upgraded: {self.walls_built}." * bool(self.walls_built)
                 + f" Other upgrades: {self.upgrades_started}." * bool(self.upgrades_started)
                 + f" Attacks in the Builder Base: {self.builder.attacks}." * bool(self.builder.attacks))
        return reason

    def _try_again(self, problem: Problem) -> None:
        """Nobody may be there to press Start again: wait a little, then go on with what is on the screen."""
        self.builder.trouble(problem)
        self.troubles += 1
        most = SOON + LATER if self.notes.visit is None else SOON       # by itself it had better play the other base meanwhile
        if problem.lasting or not self.cfg.keep_trying or self.troubles > most:
            raise problem
        minutes = RETRY_MINUTES if self.troubles <= SOON else RETRY_LATER
        message = f"{problem} I try again in {minutes} minutes."
        self.log(message)
        if self.troubles == SOON + 1:
            self.call(message)
        self.keep_picture("last_problem.png", self.frame)
        self.skips = self.unreadable = self.not_landed = self.lost = self.boats = self.fruitless = 0
        self.looks, self.uncollected = VILLAGE_LOOKS, True
        if self.state in (HOME, MENU, RESULTS, DIALOG, BLOCKED):
            self.normal = False                 # from here a new search begins; one the player opens is not the bot's own
        self.rest(minutes, "Tries again soon")

    def _wait_for_game(self, unseen: Unseen) -> None:
        """Only the player can open the window again. Until then there is nothing to see and nothing to press. When it is only
        not its turn, the player is at the PC, so there is no need to call them."""
        message, since, turn = f"{unseen} {unseen.advice}", self.clock(), isinstance(unseen, NotItsTurn)
        self.log(message)
        self.state, called = self.state if turn else AWAY, turn
        self.resting = "Waits for its turn" if turn else "Waits for the game window"
        while not self.game.back():
            self._check_time()
            self.wait(1)
            if not called and self.clock() - since > PATIENCE:
                called = True
                self.call(message)
        self.resting = ""
        self.log("It is the turn of this window again." if turn else "I can see the game again.")
        self.wait(2)

    def _loop(self) -> None:
        known_at = self.clock()
        last_state, repeats = None, 0
        reacts = False                          # a press has changed the screen, so this way of sending input works
        self.pages.next = None
        while True:
            seen = self.builder.sees(self.pages.arrived() or self.look())
            now = self.clock()
            if self.builder.here and screen.offers_gems(seen.words):
                self.press("back")
                self.wait(1)
                self.builder.hold("the game wants gems for something there.")
                last_state, known_at = None, self.clock()
                continue
            if self.normal and screen.offers_gems(seen.words) and (seen.state not in (BLOCKED, LOST) or
                                                                   seen.reason == screen.MONEY):
                self._no_gold(seen)
                last_state, known_at = None, self.clock()
                continue
            if seen.state == UNKNOWN and self.builder.hangs(seen):
                last_state, known_at = None, self.clock()
                continue
            if seen.state == UNKNOWN:           # clouds, loading, animations
                if seen.reason == screen.COUNTDOWN and now - known_at < COUNTDOWN_LIMIT:
                    self.wait(2)
                    continue
                if now - known_at > UNKNOWN_LIMIT:
                    raise Problem("I do not recognise this screen, so I stopped.")
                if now - known_at > PUZZLED and self.builder.searching is None and self._leave(seen, last_state, now - known_at):
                    self.wait(1)
                elif now - known_at > PUZZLED and not screen.about_money(seen.words) and self.builder.searching is None:
                    if at := screen.close_button(self.frame, seen.words):
                        self.tap(at)            # a window or list the player left open
                    elif last_state not in (ARMY, SCOUT) and (at := screen.way_home(seen.words)):
                        self.tap(at)            # the page of the clan war, for example. In a search, this would end it
                        self.wait(2)
                    elif last_state in (RESULTS, DIALOG) and now - known_at < 25:
                        self.tap((0.5, 0.5))    # after a battle: a chest or reward that opens with a tap
                    elif self.troubles and now - known_at > LEAVING:
                        self.press("back")      # still there after minutes, so nothing is loading: this key leaves most
                        self.wait(5)            # pages, and it buys nothing
                if self.pages.next is None:
                    self.wait(0.3 if now - known_at < PUZZLED else 1)
                continue
            self.ways = -1
            if seen.state == last_state != SCOUT and self.pages.reacting:
                self.wait(0.3)                  # the last press may still take effect
                continue
            if not self.pages.steady(seen):
                continue
            if seen.state not in (RESULTS, DIALOG) and not (seen.state == BATTLE and self.fighting):
                self.battle = None              # it is over
            if seen.state == last_state and seen.state != SCOUT:
                repeats += 1
            else:
                repeats, reacts = 0, reacts or last_state is not None
            last_state = seen.state
            if repeats > STUCK_LIMIT:
                raise Problem(f"The game does not react to clicks on this screen ({seen.state}), so I stopped.")
            opening = reacts and seen.state == DIALOG       # a chest can take many taps
            if repeats and repeats % (8 if reacts else 2) == 0 and not opening:
                self.game.switch_input()        # presses do nothing: send them another way
            if seen.reason in (screen.DAILY, screen.NEWS) and (not seen.button or repeats == HANGING):
                if repeats % 2 and (at := screen.close_button(self.frame, seen.words)):
                    self.tap(at)
                else:
                    self.press("back")          # there is nothing more to do with this window
                self.wait(1)
                continue
            if repeats and repeats % 3 == 2:
                self.game.wake()                # it can take the back key, and still no presses: seen in two windows at once
            hanging = 2 if seen.state == HOME and self.hung >= 2 else HANGING       # it does not have to find that out after each battle
            if seen.state in (HOME, MENU, ARMY, DIALOG) and repeats == hanging - 1 and (at := screen.any_x(self.frame)):
                self.trace("Something is in the way. I press its X.")
                self.tap(at)
                self.wait(1)
                continue
            if seen.state in (RESULTS, HOME, MENU, ARMY) and repeats == hanging or \
                    seen.state == DIALOG and repeats == (2 * HANGING if seen.button == (0.5, 0.5) else HANGING + 1):    # a chest takes more
                self.hung += seen.state == HOME
                self.press("back")              # after a long wait on the results, only this key leaves them. It also closes
                self.wait(5)                    # a window in front of the village that the bot does not know, and buys nothing
                continue
            if seen.state == BLOCKED:
                self._give_way(seen)
                last_state, self.normal, known_at = None, False, self.clock()
                continue
            self.passing = 0
            if seen.state == BUILDER_BASE and self.builder.stays():
                self.normal, known_at = False, self.clock()
                if self.builder.base(seen):
                    last_state = None
                continue
            if seen.state == BUILDER_BASE:
                self._take_the_boat()
                last_state, self.normal, known_at = None, False, self.clock()
                continue
            self.boats = 0
            if seen.state == LOST:
                self.builder.lost()
                if self.lost == len(LOST_WAITS):
                    raise Problem("The game keeps losing its connection, so I stopped.")
                self._check_time()
                seconds = LOST_WAITS[self.lost] if self.lost or now - self.started > BEGINNING else 0
                self.lost, self.normal = self.lost + 1, False
                self.log(f"The game lost its connection. I load it again{f" in {seconds} seconds" * bool(seconds)}.")
                self.wait(seconds)
            if seen.state == SCOUT and not self.normal and (self.builder.visiting or self.cfg.builder == "only"):
                if now - known_at < 20:                     # the end of a battle there was once taken for a base of the village
                    self.wait(1)
                    continue
                raise Problem("I do not know this page of the Builder Base.")
            if seen.state == SCOUT and not self.normal:
                raise Stop("Go back to your village and start there, so that I do not use up a ranked attack.")
            if seen.state == ARMY and not self.normal:
                self.press("back")              # opened by the player, maybe for a ranked attack: back to the village
                self.wait(2)
                known_at = self.clock()
                continue
            if seen.state == HOME:
                if self.normal:
                    self.fruitless = 0 if self.found else self.fruitless + 1
                self.normal = self.found = False
                if self.fruitless == FRUITLESS:
                    self.fruitless = 0
                    raise Problem("I press Attack, but the game does not show me a base, so I stopped.")
                if self.looks and self._look_after(seen):
                    last_state, known_at = None, self.clock()
                    self.wait(0.3)
                    continue
                if self.builder.due() and not self.ends_now():
                    self.builder.travel()
                    last_state, known_at, reacts = None, self.clock(), reacts or self.builder.here
                    continue
                if reason := self.over():
                    raise Stop(reason)
                if self.notes.saving and self.upgrades.all_full:
                    self.rest_for_upgrade()
                    self.looks, self.uncollected, last_state, known_at = VILLAGE_LOOKS, True, None, self.clock()
                    continue
                if self.notes.look_again(self.upgrades, self.upgrades.all_full):
                    self.wait(CHECKS)
                    self.looks, last_state, known_at = VILLAGE_LOOKS, None, self.clock()
                    continue
                if self.cfg.rest_full and self.upgrades.nothing_to_gain:
                    self._take_a_break()
                    last_state, known_at = None, self.clock()
                    continue
            if seen.state == SCOUT:
                self._scout(seen)
            elif self.battle and seen.state != DIALOG:
                self._fight()                   # the player has interrupted it
            elif seen.state == BATTLE and self.builder.fights():
                self.builder.fight()
                last_state = None
            elif seen.state == BUILDER_MENU:
                self.builder.menu(seen)
            elif seen.state == BATTLE:          # the player's own battle, or one from before a stop
                Battle(self, None).fight()
            elif seen.state == ARMY and self.clan.ask():
                last_state = None
            else:                               # home, menu, army, results, dialog, lost: one button moves it on
                if seen.state == RESULTS:
                    self.builder.result(seen)
                self.pages.turn(seen)
                self.normal = self.normal or seen.state == MENU
            known_at = self.clock()

    def _leave(self, seen, last_state, seconds) -> bool:
        """Get away from a page or a message that nobody knows: by its X, by a word like "Later", with the back key of Android, or
        with a press on what the helper says. One way after the other, each a few seconds after the last one. An X and the back key
        buy nothing, so they also close an offer."""
        if last_state in (ARMY, SCOUT):
            return False                                # clouds: the game looks for a base
        way = int((seconds - PUZZLED) / 4)
        if way == self.ways:
            return False
        self.ways = way
        if sum(len(w.key) for w in screen.said(seen.words)) < 4:    # a present without words that opens with some presses, like the bank
            if last_state != BATTLE and not self.fighting:          # of a season. The game also begins with a page without words
                self.trace("There is nothing to read on this page. I press in the middle of it.")
                self.tap(WORDLESS[way % len(WORDLESS)])
                return True
            return False
        x, word = screen.any_x(self.frame), screen.dismissal(seen.words)
        press = (x, word, None if seconds < LEAVING / 2 else "back")[way % 3]
        if not press:
            return False
        self.trace(f"I do not know this page: {" | ".join(w.text for w in screen.said(seen.words))[:300]}")
        if press == "back":
            self.press("back")
        else:
            self.tap(press)
        return True

    def _close_offer(self) -> bool:
        """An offer or a question about gems is in the way. Its X or the back key closes it, and buys nothing."""
        for press in (screen.any_x(self.frame), "back", "back"):
            if press == "back":
                self.press("back")
            elif press:
                self.tap(press)
            else:
                continue
            self.wait(2)
            if self.look().reason != screen.MONEY:
                self.log("The game showed an offer. I closed it and bought nothing.")
                return True
        return False

    def _give_way(self, seen) -> None:
        """A message for the player. Some are over after a while: that they play on another device, that the game wants
        them to take a break, or maintenance. One about gems is never pressed, but when nobody plays for a few minutes,
        the game wants to be loaded again, and then it is gone."""
        if seen.reason == screen.MONEY and self._close_offer():
            return
        minutes = self.cfg.resume_minutes if seen.reason == screen.OTHER_DEVICE else screen.PASSING.get(seen.reason)
        if not minutes or self.passing == PASSING_LIMIT:
            raise Problem(f"The game shows a message I leave to you ({seen.reason}).",
                          lasting=seen.reason not in (screen.MONEY, screen.NO_CONNECTION))
        if seen.reason == screen.OTHER_DEVICE:
            self.builder.lost()                         # its battle is over, and it may begin in the village again
            self.log(f"The game is open on another device. I load it here again in {minutes:g} minute{"s" * (minutes != 1)}.")
        else:
            if not self.passing:
                self.log("The game shows a login. I press nothing there and go on when you are done." if
                         seen.reason == screen.LOGIN else
                         f"The game cannot be played for a while ({seen.reason}). I go on when that is over.")
            self.passing += 1
        self.rest(minutes, {screen.OTHER_DEVICE: "Open on another device", screen.LOGIN: "Waits for you to log in"}.get(
            seen.reason, "Waits for the game"))
        now = self.look()
        if now.reason == seen.reason and now.button:
            self.tap(now.button)
        self.wait(5)

    def _no_gold(self, seen) -> None:
        """The game takes some gold for each base it shows, there is less than that, and it offers some for gems. That is
        closed. In a search, the base that is still there has to do. In the village, the mines have some, or after a while."""
        self.press("back")
        self.wait(1)
        self.short = True
        if seen.state == SCOUT:
            self.log("There is no gold left to look at another base, so I attack this one.")
            return
        self.looks, self.uncollected, self.dry = VILLAGE_LOOKS, True, self.dry + 1
        message = "There is not enough gold for a search, since the game takes some for each base."
        if self.dry == 1 and self.cfg.collect:
            self.log(f"{message} I empty your mines and attack the next base, whatever it has.")
            return
        waits = self.dry - 1 - bool(self.cfg.collect)
        minutes = GOLD_WAITS[min(waits, len(GOLD_WAITS) - 1)]
        message += f" I look again in {minutes} minutes."
        self.log(message)
        if waits == 1:
            self.call(message)
        self.rest(minutes, "Waits for gold")

    def _take_a_break(self) -> None:
        """What a battle brings now is lost. Look at the village again when the next upgrade is done, after an hour at the latest."""
        name, left = self.upgrades.next_done() or ("", BREAK * 60)
        minutes = min(left / 60 + 1, BREAK)
        back = time_of(time.time() + minutes * 60)
        self.log("Your storages are full, and nothing can be bought now. I take a break "
                 + (f"until {name} is done, at {back}." if minutes < BREAK else f"and look at your village again at {back}."))
        self.break_began = self.clock()
        try:
            self.rest(minutes, f"Waits until {back}, storages full")
        finally:
            self.rested, self.break_began = self.idle, None
        self.looks, self.uncollected, self.lost = VILLAGE_LOOKS, True, 0

    def rest_for_upgrade(self) -> None:
        """Both storages are full, and the upgrade is not done yet for which it has filled them."""
        until = self.notes.visit + 60
        back = time_of(until)
        self.log(f"Both storages are full, ready for the next upgrade. I wait until {back}, when a builder is free again.")
        self.break_began = self.clock()
        try:
            self.rest(max(0, until - time.time()) / 60, f"Waits until {back}, storages full")
        finally:
            self.rested, self.break_began = self.idle, None
        self.lost = 0

    def _take_the_boat(self) -> None:
        """The player left the game in the Builder Base. Zoomed out, the boat to the village is just above the picture."""
        if self.boats == BOAT_LIMIT:
            raise Problem("I do not get out of the Builder Base. Take the boat to your village, and I go on there.")
        if not self.boats and not self.builder.here:
            self.log("This is the Builder Base. I take the boat to your village.")
        self.boats += 1
        self.game.zoom_out()
        self.wait(1)
        was_there = self.builder.here
        self.builder.here = True
        for at in self.builder.ships():
            before = self._grab()
            self.tap(at)
            self.wait(3)
            state, shown = self.look().state, screen.which_base(self.frame)
            if state not in (HOME, BUILDER_BASE) or shown == HOME or shown is None and not screen.same(self.frame, before):
                self.builder.here = False
                self.wait(5)
                break
        if not self.builder.here and was_there:
            self.builder.left()
            self.looks, self.uncollected = VILLAGE_LOOKS, True
        self.builder.here = self.builder.here and was_there

    # --- the village -------------------------------------------------------------------------------------------
    def _look_after(self, seen) -> bool:
        """What there is to do in the village between two attacks. True if it has to look at the screen again."""
        self.looks -= 1
        stored = self._read_storages()
        if stored is None and self.looks:
            return self._not_yet()
        if stored:
            if stored[0] < LOW_GOLD and not self.short:
                self.log(f"There are only {stored[0]:,} gold left, and each search costs some, so I attack the next base "
                         "whatever it has.")
            self.short = stored[0] < LOW_GOLD
        self._meet()
        if self.cfg.builder == "only":                      # then the village is only on the way
            self.looks = 0
            return False
        if self.uncollected:
            self.uncollected, self.collected_at = False, self.clock()
            if self.cfg.collect and self._collect(stored):
                return True
        done = self.upgrades.visit(stored, last_look=not self.looks)        # with the walls at their place among them
        if done is None:
            return self._not_yet()
        self.looks = 0
        return self.notes.write(schedule.HOME, self.upgrades, self.stored) or done

    def _not_yet(self) -> bool:
        """After a battle, the numbers of the village show up later than its buttons. So it looks again, a little later each time."""
        self.wait(0.3 * (VILLAGE_LOOKS - self.looks))
        return True

    def believe(self) -> None:
        """Whose Builder Base this is: the level and the name stand there as in the village. If they cannot be read, it is the
        account that was open in this window the last time. The way to the village takes long."""
        if self.account is None:
            self._meet()
        if self.account is None and (account := self.accounts.believe()):
            self.account, self.stranger = account, False
            self.trace(f"Account {account.number}, level {account.level}")

    def _meet(self) -> None:
        """Look whose village this is. Each account has settings of its own. One that has none yet gets those of this run,
        if it was open at the start. If not, it gets the standard ones, and the player may not know that the bot is there, so
        it spends nothing."""
        player = screen.player(self.reader, self.frame)
        if self.account and (player is None or not self.account.is_another(player)):
            return
        player = screen.read_player(self.reader, self._grab, self.wait)
        if player is None:
            self.stranger = self.stranger or self.account is None and len(self.accounts.all) > 1
            return
        if self.account and not self.account.is_another(player):
            return
        before, account, was = self.account, self.accounts.meet(player), self.cfg
        if account is before:
            return                              # only its level was misread
        cfg = self.accounts.settings(account)
        self.stranger = cfg is None and before is not None
        self.cfg = replace(Config(), **{name: getattr(was, name) for name in OF_A_RUN}) if self.stranger else cfg or was
        self.account = account                  # from here on, the app takes the settings of this run for those of this account
        self.trace(f"Account {account.number}, level {account.level}")
        self.walls.forget()
        self.walls.recall(account.last_wall)
        self.upgrades.forget()
        self.notes.forget()
        self.clan.forget()
        self.builder.forget()
        if self.stranger:
            self.log("An account that is new to me is open. I farm there with the standard settings, but I do not spend its "
                     "gold and elixir. Press Stop and Start farming if I may.")
        elif cfg is None:
            self.accounts.keep(self.account, self.cfg)
        elif cfg != was:
            self.log(f"The account with level {self.account.level} is open. I use its own settings.")

    def _grab(self):
        self.frame = self.game.grab()
        return self.frame

    def _read_storages(self) -> tuple[int, int] | None:
        """Gold and elixir in the storages. They count up after a battle, and a coin that flies by can hide a digit or look
        like one, so two pictures in a row have to agree. After eight, the last one counts."""
        last = screen.read_storages(self.reader, self.frame)
        for _ in range(7):
            if last is None:
                return None
            self.stored = last
            self.wait(0.3)
            self.frame = self.game.grab()
            now = screen.read_storages(self.reader, self.frame)
            if now == last:
                break
            last = now
        return last

    def _collect(self, stored) -> bool:
        """Empty the mines, collectors and drills: tap one bubble of each kind, until there are none or a tap makes no
        difference. True if there was anything."""
        left = dict.fromkeys(screen.IN_BUBBLE, 99)          # how many bubbles of each kind there were
        shown = self.builder.bubbles if self.builder.here else screen.bubbles
        while todo := {kind: places for kind, places in shown(self.frame).items() if len(places) < left[kind]}:
            for kind, places in todo.items():
                left[kind], at = len(places), min(places, key=lambda at: abs(at[0] - 0.5) + abs(at[1] - 0.5))
                self.trace(f"Collecting {kind} at ({at[0]:.3f}, {at[1]:.3f}), one of {len(places)}")
                self.tap(at)
                self.wait(0.3)
            self.wait(1.5)                                  # the numbers count up for a second
            self.frame = self.game.grab()
        if min(left.values()) == 99:
            return False
        now = screen.read_storages(self.reader, self.frame)
        got = [max(0, b - a) for a, b in zip(stored, now)] if stored and now else [0, 0]
        if max(got) > screen.MOST_LOOT:                     # mines do not hold that much: a number was read wrong
            got = [0, 0]
        self.collected = [a + b for a, b in zip(self.collected, got)]
        self.log("Emptied your mines and collectors" + f": {got[0]:,} gold, {got[1]:,} elixir" * any(got) + ".")
        return True

    def start_over(self) -> None:
        """From now on, its limits count as if it had just begun."""
        self.spent = -self.attacks, self.started - self.clock()

    def _check_time(self) -> None:
        if reason := self._late():
            raise Stop(reason)

    def _late(self) -> str:
        """Why the run has to end by the clock, if it does."""
        if self.time_is_up():
            return "It is time to stop, as you have set."
        limit = 0 if self.notes.visit is not None or self.cfg.planned(time.time()) else self.cfg.longest * 60
        return "Reached the time limit." * bool(limit and self.clock() - self.started + self.spent[1] >= limit)

    def ends_now(self) -> str:
        """Why the run has to end after the battle that is over, whatever is left to do."""
        return ENOUGH if self.enough else self._late()

    def over(self) -> str:
        """Why no battle comes after this look at the village, if that is so."""
        c, have = self.cfg, self.stored
        if self.enough:
            return ENOUGH
        if c.max_attacks and self.attacks + self.spent[0] >= c.max_attacks:
            return "Reached the attack limit."
        if self.notes.visit is not None:                # it goes when nothing more can begin, and not before
            if self.notes.over(self.upgrades, self.upgrades.all_full) or self.notes.early(self.upgrades.all_full):
                self.notes.leave(schedule.HOME, self.upgrades, have)
                return UNDER_WAY
            return self._late()
        if self.notes.in_vain(self.upgrades, self.upgrades.all_full):
            self.notes.leave(schedule.HOME, self.upgrades, have)
            return UNDER_WAY
        if c.stop_walls and c.walls and self.walls.finished:
            return "No wall is left to upgrade."
        if c.stop_at_gold and c.stop_at_elixir and have and have[0] >= c.stop_at_gold and have[1] >= c.stop_at_elixir:
            return "Storages reached your target."
        return self._late()

    # --- choosing a base ---------------------------------------------------------------------------------------
    def good(self, loot) -> bool:
        checks = (loot[0] >= self.cfg.min_gold, loot[1] >= self.cfg.min_elixir)
        full = [self.upgrades.full(kind) for kind in KINDS[:2]]
        if any(full) and not all(full):             # what is there of the other kind would be lost
            return checks[full.index(False)]
        return all(checks) if self.cfg.loot_rule == "both" else any(checks)

    def _scout(self, seen) -> None:
        self.found = True
        loot, looks = screen.loot(seen.words), 0
        while loot is None and looks < 3:
            self.wait(0.5)
            seen, looks = self.look(), looks + 1        # the numbers may still have been fading in
            if seen.state != SCOUT:
                return
            loot = screen.loot(seen.words)
        if loot is not None and loot == self.last_loot and not self.short:
            self.wait(1)                        # still the base that was just skipped, or Next did not register
            again = self.look()
            if again.state != SCOUT:
                return
            seen, loot = again, screen.loot(again.words)
        if loot is None:
            self.unreadable += 1
            if self.unreadable >= UNREADABLE_LIMIT or self.short:
                self.log("I cannot read the loot, so I attack without knowing it. A larger game window can help.")
                if self.unreadable == UNREADABLE_LIMIT:
                    self.keep_picture("loot_problem.png", self.frame)
                self.skips, self.last_loot, self.league = 0, None, None
                self._attack((0, 0))
                return
            self.log("Could not read the loot, skipping this base.")
        else:
            self.unreadable = 0
            if self.good(loot) or self.short:
                self.league = screen.league(seen.words)
                self.log(f"Attacking: {loot[0]:,} gold, {loot[1]:,} elixir"
                         + (f", league {self.league}." if self.league else "."))
                self.skips, self.last_loot = 0, None
                self._attack(loot)
                return
            self.log(f"Skipping: {loot[0]:,} gold, {loot[1]:,} elixir.")
        self.skips += 1
        self.skipped += 1
        if self.skips > self.cfg.max_skips:
            raise Stop(f"Skipped {self.cfg.max_skips} bases in a row. Lower your loot minimums.")
        self.last_loot = loot
        self.pages.turn(seen)

    # --- fighting ----------------------------------------------------------------------------------------------
    def _attack(self, loot) -> None:
        self.game.zoom_out()
        self.battle = Battle(self, loot)
        self._fight()

    def _fight(self) -> None:
        """The battle that the bot has begun, or what is left of it when the player has interrupted it."""
        battle = self.battle
        if not battle.on:
            if self.state != RESULTS:
                battle.deploy()
                if self.look().state == SCOUT:      # still waiting for the first troop
                    self.battle, self.not_landed = None, self.not_landed + 1
                    if self.not_landed == LANDING_LIMIT:
                        raise Problem("My troops do not land on this base, so I stopped.")
                    self.game.switch_input()
                    return
            self.not_landed = self.lost = 0
            self.looks, self.uncollected = VILLAGE_LOOKS, self.clock() - self.collected_at > MINES
            self.attacks += 1
            battle.on = True
        battle.fight()
        self.battle = None

    def pace(self) -> float:
        """Loot per second of this run so far, or 0 while there are too few battles to tell."""
        return self.earned / self.fought if self.attacks > 3 else 0

    def finished(self, battle, won, sure: bool) -> None:
        """A battle is over, and brought this much. See screen.Won."""
        self.troubles = self.dry = 0
        self.short = False
        self.gold, self.elixir, self.dark = self.gold + won.gold, self.elixir + won.elixir, self.dark + won.dark
        seconds, looted = min(self.clock() - battle.begun, LONGEST), won.gold + won.elixir - won.bonus
        if sure and battle.taken > 100_000:
            self.times = max(1.0, looted / battle.taken)
        self.bonus = won.bonus / self.times or self.bonus
        self.earned += (battle.taken if any(battle.loot) else looted / self.times) + won.bonus / self.times
        self.fought += seconds + BETWEEN
        self.log(f"Battle {self.attacks} over: {won.gold:,} gold, {won.elixir:,} elixir" + f", {won.dark:,} dark elixir" * bool(won.dark)
                 + (", bonus included." if sure else ", at least."))
        self.keep_record({"league": self.league or "", "gold offered": battle.loot[0], "elixir offered": battle.loot[1],
                          "gold won": won.gold, "elixir won": won.elixir, "destroyed %": battle.destroyed,
                          "seconds": round(seconds), "side": battle.where, "ended early": battle.ended,
                          "level": self.account.level if self.account else "", "dark elixir won": won.dark})
