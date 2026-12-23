"""How much loot a base must have: what an hour would have brought with other limits, worked out from the bases that the bot
has seen lately. An attack brings a part of what the base has, and the bonus."""
from dataclasses import dataclass

STEP = 50_000               # from one limit to the next
LATELY = 500                # so many of the last bases count
FEW_BASES, FEW_FIGHTS = 40, 10      # with less than that, it says nothing
BONUS, MOST_BONUS = 0.3, 500_000    # how much of the loot is the bonus, as on a real night, and the most it can be
ATTACK, SKIP = (115, 300), (6, 60)  # seconds until the next base, and from when on something else has held it up
NEARLY = 0.985              # a lower limit that brings nearly as much is better: it finds a base sooner


def mean(values, other: float = 0) -> float:
    return sum(values) / len(values) if values else other


@dataclass
class Limits:
    bases: list             # (gold, elixir) of those that count
    bonus: float
    share: float            # what an attack brings of the loot in the base
    attack: float           # seconds
    skip: float

    def an_hour(self, gold: int, elixir: int, rule: str) -> float:
        """Loot an hour if a base must have so much, of "either" kind or of "both"."""
        enough = all if rule == "both" else any
        taken = [g + e for g, e in self.bases if enough((g >= gold, e >= elixir))]
        seconds = len(taken) * self.attack + (len(self.bases) - len(taken)) * self.skip
        return (len(taken) * self.bonus + self.share * sum(taken)) / seconds * 3600 if taken else 0

    def best(self, rule: str) -> tuple[int, float]:
        """(limit for gold and for elixir, loot an hour with it). Not one that nearly no base would pass."""
        enough, tries = max if rule == "either" else min, []
        richest = sorted((enough(base) for base in self.bases), reverse=True)
        for limit in range(0, richest[max(5, len(richest) // 25)] + 1, STEP):
            tries.append((limit, self.an_hour(limit, limit, rule)))
        most = max(rate for _, rate in tries)
        return next(one for one in tries if one[1] >= most * NEARLY)


def learn(runs, number: int | None) -> Limits | None:
    """From the last bases of the account with this number. None if there are too few to tell."""
    seen, fights, waits = [], [], {True: [], False: []}
    for run in reversed(runs):
        for whose, start, end in reversed(run.parts()):
            if whose != number or len(seen) == LATELY:
                continue
            own = [base for base in run.seen if start <= base[0] < end][len(seen) - LATELY:]
            seen += own
            fights += [fight for fight in run.fights if own and own[0][0] <= fight[0] < end]
            for (at, *_, attacked), (after, *_) in zip(own, own[1:]):
                waits[attacked].append(after - at)
    if len(seen) < FEW_BASES or len(fights) < FEW_FIGHTS:
        return None
    won, had = mean([won for *_, won in fights]), mean([had for _, had, _ in fights])
    bonus = min(won * BONUS, MOST_BONUS)
    attack, skip = (mean([w for w in waits[kind] if w < most], usual) for kind, (usual, most) in ((True, ATTACK), (False, SKIP)))
    return Limits([(gold, elixir) for _, gold, elixir, _ in seen], bonus, min(0.95, max(0.05, (won - bonus) / had)), attack, skip)
