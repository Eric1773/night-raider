"""Asks the clan for troops for the Clan Castle, with the button on the page with the army, before a battle.

That button has a picture and no text. It is green while something is missing in the castle, and grey when it is full. The green
button on its left costs gems, so nothing else is ever pressed there."""
import re

import cv2
import numpy as np

from . import screen

BUTTON = (0.889, 0.775)
EDGE = (0.853, 0.755, 0.866, 0.795)     # a part of it without the picture: left, top, right, bottom
AROUND = (0.845, 0.68, 0.935, 0.82)     # while the clan cannot be asked again yet, a time can be there
TIME = re.compile(r"\d+ ?[hms]\b", re.IGNORECASE)
SECONDS = 4                             # that the window with "Send" may take
TRIES = 3                               # that went wrong, then it asks no more in this run


def can_ask(image) -> bool:
    """Whether the button is green."""
    high, wide = image.shape[:2]
    left, top, right, bottom = EDGE
    part = image[round(top * high):round(bottom * high), round(left * wide):round(right * wide)]
    hue, much, light = np.median(cv2.cvtColor(part, cv2.COLOR_BGR2HSV).reshape(-1, 3), axis=0)
    return bool(35 <= hue <= 55 and much > 100 and light > 120)     # paler while the page fades in


class Clan:
    def __init__(self, bot):
        self.bot, self.asked = bot, 0
        self.forget()

    def forget(self) -> None:
        """This is another village than before, or the first one."""
        self.last, self.slips = None, 0         # when it pressed the button

    def ask(self) -> bool:
        """Called on the page with the army. True if it pressed something, so the bot has to look again."""
        bot, minutes = self.bot, self.bot.cfg.request_minutes
        if not minutes or self.slips >= TRIES or bot.stranger or self.last is not None and bot.clock() - self.last < minutes * 60:
            return False
        if not can_ask(bot.frame) or any(TIME.search(w.text) for w in screen.read_part(bot.reader, bot.frame, AROUND)):
            return False
        self.last = bot.clock()
        bot.tap(BUTTON)
        end, words = bot.clock() + SECONDS, []
        while bot.clock() < end:
            bot.wait(0.4)
            words = self._read()
            if screen.about_money(words):
                self.slips = TRIES
                return self._leave("the game wants gems for it. I ask no more in this run.")
            if send := screen.find(words, "send", "send request"):
                bot.tap(send)
                bot.wait(1)
                if screen.find(self._read(), "send", "send request"):
                    return self._leave("Send did nothing.")
                return self._done()
        if screen.classify(words).state == screen.ARMY and not can_ask(bot.frame):
            return self._done()                 # without a question
        return self._leave("I did not find Send.")

    def _read(self) -> list:
        self.bot.frame = self.bot.game.grab()
        return self.bot.reader.words(self.bot.frame)

    def _done(self) -> bool:
        self.asked, self.slips = self.asked + 1, 0
        self.bot.log("Asked your clan for troops.")
        return True

    def _leave(self, why: str) -> bool:
        self.slips += 1
        self.bot.log(f"Clan: I could not ask for troops: {why}")
        self.bot.keep_picture("clan_problem.png", self.bot.frame)
        self.bot.press("back")
        self.bot.wait(1)
        return True
