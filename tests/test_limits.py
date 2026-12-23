import time

import pytest

from cocfarm import limits
from cocfarm.history import Run

START = time.mktime((2026, 12, 23, 20, 0, 0, 0, 0, -1))


def night(bases, takes, accounts=()):
    """A run in which the bot has seen these bases and attacked those that `takes` says. An attack holds it up for 100
    seconds and brings 400,000 and half of the loot, any other base takes 6 seconds."""
    run, now = Run(START, START, accounts=list(accounts)), START
    for gold, elixir in bases:
        run.seen.append((now, gold, elixir, takes(gold, elixir)))
        if takes(gold, elixir):
            run.fights.append((now + 80, gold + elixir, 400_000 + (gold + elixir) // 2))
        now += 100 if takes(gold, elixir) else 6
    run.end = now
    return run


POOR, RICH = (300_000, 100_000), (1_600_000, 400_000)


def test_finds_the_limit_that_brings_most():
    learned = limits.learn([night([POOR, POOR, POOR, RICH] * 30, lambda gold, elixir: True)], None)
    assert len(learned.bases) == 120 and learned.attack == pytest.approx(100) and learned.skip == 6
    everything, only_rich = learned.an_hour(0, 0, "either"), learned.an_hour(1_000_000, 1_000_000, "either")
    assert everything < only_rich and learned.an_hour(9_000_000, 9_000_000, "either") == 0
    limit, most = learned.best("either")
    assert limit == 350_000 and most == only_rich                       # the lowest one that leaves the poor ones out
    assert learned.best("both")[0] == 150_000


def test_says_nothing_after_a_few_bases_or_battles():
    assert limits.learn([], None) is None
    assert limits.learn([night([POOR, RICH] * 15, lambda gold, elixir: True)], None) is None
    assert limits.learn([night([POOR] * 95 + [RICH] * 5, lambda gold, elixir: gold > 1_000_000)], None) is None


def test_each_account_has_bases_of_its_own(monkeypatch):
    bases = [POOR] * 60 + [RICH] * 60
    mixed = night(bases, lambda gold, elixir: True, [(START, 1, 42), (START + 60 * 100, 2, 187)])
    small, large = limits.learn([mixed], 1), limits.learn([mixed], 2)
    assert (set(small.bases), set(large.bases)) == ({POOR}, {RICH}) and limits.learn([mixed], None) is None
    monkeypatch.setattr(limits, "LATELY", 50)
    older = night([POOR] * 60, lambda gold, elixir: True, [(START, 2, 165)])
    assert limits.learn([older, mixed], 2).bases == [RICH] * 50         # only the last ones count
