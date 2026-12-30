"""Lets the bot play the pretend game."""
import random

from cocfarm.bot import Bot
from cocfarm.config import Config
from tests.fake_game import QuickReader

POOR, RICH = (100_000, 90_000), (900_000, 650_000)


def play(game, reader=None, keep_picture=lambda name, image: None, keep_record=lambda row: None, accounts=None,
         time_is_up=lambda: False, call=lambda message: None, spent=(0, 0), trace=lambda message: None, marks=None, visit=None, **settings):
    random.seed(1)
    log = []
    bot = Bot(game, reader or QuickReader(game), Config(**settings), log.append, clock=game.clock, sleep=game.sleep,
              trace=trace, keep_picture=keep_picture, keep_record=keep_record, accounts=accounts, time_is_up=time_is_up, call=call,
              spent=spent, marks=marks, visit=visit)
    reason = bot.run()
    print("\n".join(log))
    assert not game.ranked, "pressed the ranked button"
    assert not game.cancelled, "cancelled its own search"
    assert not game.spent_gems, "spent gems"
    return bot, reason
