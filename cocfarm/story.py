"""What a bot did for an account, in words."""
from .dates import minute_of
from .history import amount, bought, by_account, only, total
from .reports import count

NAMES = 6                       # so many upgrades are named, the rest is only counted


def listed(words: list[str]) -> str:
    """a, b and c"""
    *first, last = words
    return f"{', '.join(first)} and {last}" if first else last


def length(seconds: float) -> str:
    hours, minutes = divmod(round(seconds / 60), 60)
    return listed([count(hours, "hour", "hours")] * bool(hours) + [count(minutes, "minute", "minutes")] * bool(minutes or not hours))


def goods(runs, start: float, end: float) -> str:
    """What the loot went into."""
    all_of_it = bought(runs, start, end)
    walls, equipment = (all_of_it.pop(kind, None) for kind in ("walls", "equipment"))
    names = {}
    for one in all_of_it.values():
        for what, many in one.names.items():
            names[what] = names.get(what, 0) + many
    others = [what + f" ({many} times)" * (many > 1) for what, many in names.items()]
    if len(others) > NAMES:
        others[NAMES - 1:] = [count(len(others) - NAMES + 1, "other upgrade", "other upgrades")]
    got = [f"{count(walls.many, 'wall', 'walls')} for {amount(walls.loot)}"] if walls else []
    got += others
    if equipment:
        got.append(count(equipment.many, "equipment upgrade", "equipment upgrades"))
    return f"It bought {listed(got)}." if got else "It bought nothing."


def tell(runs, start: float = 0, end: float = float("inf"), farming: bool = False) -> list[str]:
    """`runs`: those of one account, the first one first. The most important sentences come first."""
    made, runs = total(runs, start, end), [run for run in runs if run.end >= start and run.start < end]
    nights = [sum(those) for those in zip(*(row[1:] for run in runs for row in run.nights if start <= row[0] < end))]
    there = []
    if nights and nights[0]:
        paid = [count(nights[1], "star", "stars")] * bool(nights[1]) + [f"{amount(nights[2])} builder gold"]
        paid += [f"{amount(nights[3])} builder elixir"] * bool(nights[3])
        there = [f"In the Builder Base, {count(nights[0], 'attack', 'attacks')} brought {listed(paid)}."]
    if built := [row for run in runs for row in run.night_walls if start <= row[0] < end]:
        there.append(f"It upgraded {count(sum(row[1] for row in built), 'wall', 'walls')} there for {amount(sum(row[2] for row in built))}.")
    if begun := [what for run in runs for at, what, _ in run.night_upgrades if start <= at < end]:
        there.append(f"It started {count(len(begun), 'upgrade', 'upgrades')} there: {listed(begun[:NAMES] + ['more'] * (len(begun) > NAMES))}.")
    if not made.attacks:
        return there or ["It has just begun." if farming else "It did not farm in this time."]
    loot = [f"{amount(made.gold)} gold", f"{amount(made.elixir)} elixir", *[f"{amount(made.dark)} dark elixir"] * bool(made.dark)]
    says = [f"{count(made.attacks, 'attack', 'attacks')} in {length(made.seconds)} brought {listed(loot)}.", goods(runs, start, end), *there]
    if made.lost:
        says.append(f"{amount(made.lost)} of the loot did not fit into the full storages.")
    if away := sum(start <= at < end for run in runs for at, in run.away):
        says.append(f"Another device took over the game {"once" if away == 1 else f"{away} times"}.")
    says.append("It is farming now." if farming else
                f"It ended on {minute_of(runs[-1].end)}: {runs[-1].reason or "The app or the PC was shut down."}")
    return says


def of_each(runs, names: dict, start: float, farming, most: int | None = None):
    """(number, name, what its bot did) of every account that was open since then, with `most` sentences. `farming`: the numbers
    of those for which one is at work."""
    levels = {number: level for run in runs for _, number, level in run.accounts}
    for number in sorted(by_account(runs, start), key=lambda one: one or 0):
        name = names.get(number, f"Level {levels[number]}") if number else "Before version 1.9.1"
        yield number, name, " ".join(tell(only(runs, number), start, farming=number in farming)[:most])
