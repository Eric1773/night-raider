import time

import pytest

from cocfarm import history, story
from cocfarm.history import Bought, History, bought, by_account, growth, night, records, total

LOG = """\
2026-12-22 01:10:00  Attacking: 805,310 gold, 690,220 elixir.
2026-12-22 01:12:00  Battle 1 over: 8,805,310 gold, 700,000 elixir, bonus included.
2026-12-22 01:12:09  Upgraded a wall for 3,200,000 gold.
2026-12-22 01:12:30  I cannot read the loot numbers. Make the game window larger. Attacks: 1. Loot taken: about 8,805,310 gold, 700,000 elixir.
2026-12-22 01:20:00  Checked: Your village.
2026-12-22 02:00:00  Started, version 1.6.0.
2026-12-22 02:00:05  Screen: scout
2026-12-22 02:00:06  Skipping: 100,000 gold, 90,000 elixir.
2026-12-22 02:00:12  Could not read the loot, skipping this base.
2026-12-22 02:00:20  Battle 1 over: 400,000 gold, 300,000 elixir, at least.
2026-12-22 02:30:00  Screen: home
2026-12-22 03:00:00  Started, version 1.8.0.
2026-12-22 03:00:09  Emptied your mines and collectors: 9,835 gold, 1,165 elixir.
2026-12-22 03:10:00  Attacking: 1,000,000 gold, 1,000,000 elixir.
2026-12-22 03:12:00  Battle 1 over: 900,000 gold, 800,000 elixir, bonus included.
2026-12-22 03:12:20  Upgraded 14 walls for 3,500,000 elixir.
2026-12-22 03:12:30  Walls: not enough loot for the next one yet. It costs 250,000.
2026-12-22 03:12:35  Looking for upgrades: heroes.
2026-12-22 03:12:40  Started the upgrade of Archer Queen for 112,000 dark elixir.
2026-12-22 03:12:50  Upgraded the equipment Fire Heart for 840 shiny ore and 100 glowy ore.
2026-12-22 03:12:55  Heroes: the next one costs 80,000 dark elixir. There is not enough yet.
2026-12-22 04:00:00  Stopped by you. Attacks: 1. Loot taken: about 900,000 gold, 800,000 elixir. Walls upgraded: 14.
"""


def moment(text: str) -> float:
    return time.mktime(time.strptime("2026-12-22 " + text, "%Y-%m-%d %H:%M:%S"))


@pytest.fixture
def log(tmp_path):
    path = tmp_path / "log.txt"
    path.write_bytes(LOG.replace("\n", "\r\n").encode())
    return path


def test_the_runs_in_a_log(log):
    made = History(log)
    assert made.read() and not made.read()
    old, cut_off, last = made.runs
    # a version without a line for the start, and a number that was read with a digit too many
    assert old.battles == [(moment("01:12:00"), 880_531, 700_000)] and old.reason.startswith("I cannot read the loot")
    assert (old.start, old.end) == (moment("01:10:00"), moment("01:12:30"))
    assert old.walls == [(moment("01:12:09"), 1, 3_200_000)]
    # the PC was shut down: no last words
    assert cut_off.reason == "" and cut_off.end == moment("02:30:00") and cut_off.seen == [(moment("02:00:06"), 100_000, 90_000, False)]
    assert cut_off.battles == [(moment("02:00:20"), 400_000, 300_000)]
    assert last.reason == "Stopped by you." and last.walls == [(moment("03:12:20"), 14, 3_500_000)]
    assert last.mines == [(moment("03:00:09"), 9_835, 1_165)]
    assert last.upgrades == [(moment("03:12:40"), "Archer Queen", "112,000 dark elixir", "heroes"),
                             (moment("03:12:50"), "Fire Heart", "840 shiny ore and 100 glowy ore", "equipment")] and not old.upgrades
    assert last.seen == [(moment("03:10:00"), 1_000_000, 1_000_000, True)] and cut_off.fights == []
    assert last.fights == [(moment("03:12:00"), 2_000_000, 1_700_000)]


def test_it_goes_on_where_it_stopped_reading(log, monkeypatch):
    whole = History(log)
    whole.read()
    monkeypatch.setattr(history, "PIECE", 37)
    slowly = History(log)

    def rest(made):
        while made.read():
            pass

    rest(slowly)
    assert slowly.runs == whole.runs
    with open(log, "ab") as file:
        file.write(b"2026-12-22 05:00:00  Started, ver")
    rest(whole)
    assert len(whole.runs) == 3
    with open(log, "ab") as file:
        file.write("sion 1.8.0.\n2026-12-22 05:01:00  Screen: h\u00f6me\nno time\n".encode())
    rest(whole)
    assert len(whole.runs) == 4 and whole.runs[-1].end == moment("05:01:00")
    log.write_text(LOG.splitlines()[0] + "\n")          # the player has emptied it
    rest(whole)
    assert len(whole.runs) == 1


def test_sums(log, tmp_path):
    made = History(log)
    made.read()
    everything = total(made.runs)
    assert (everything.gold, everything.elixir, everything.attacks) == (2_180_531, 1_800_000, 3)
    assert (everything.walls, everything.skipped, everything.mined) == (15, 1, 11_000)
    assert bought(made.runs) == {"walls": Bought(15, 6_700_000, 0, {"": 15}), "heroes": Bought(1, 0, 112_000, {"Archer Queen": 1}),
                                 "equipment": Bought(1, 0, 0, {"Fire Heart": 1})}
    assert everything.loot == 3_980_531 and round(everything.an_attack) == 1_326_844
    assert everything.seconds == 150 + 1800 + 3600
    part = total(made.runs, moment("02:15:00"), moment("03:12:00"))     # from the first moment on, up to the last
    assert (part.attacks, part.walls, part.seconds) == (0, 0, 15 * 60 + 12 * 60) and part.an_hour == 0
    assert total(made.runs, moment("03:12:00"), moment("04:12:00")).gold == 900_000
    assert total(made.runs[2:]).an_hour == 1_700_000 and total([]).an_hour == 0
    nothing = History(tmp_path / "none.txt")
    assert not nothing.read() and nothing.runs == []


SWITCHED = """\
2026-12-23 23:50:00  Started, version 1.9.1.
2026-12-23 23:50:09  Account 1, level 42
2026-12-23 23:58:00  Battle 1 over: 100,000 gold, 200,000 elixir, bonus included.
2026-12-24 00:05:00  Battle 2 over: 300,000 gold, 300,000 elixir, bonus included.
2026-12-24 00:06:00  Account 2, level 187
2026-12-24 00:07:00  Skipping: 100,000 gold, 90,000 elixir.
2026-12-24 00:16:00  Battle 3 over: 1,000,000 gold, 2,000,000 elixir, bonus included.
2026-12-24 00:17:00  Upgraded a wall for 4,000,000 gold.
2026-12-24 00:20:00  Account 1, level 43
2026-12-24 00:30:00  Reached the time limit. Attacks: 3. Loot taken: about 1,400,000 gold, 2,500,000 elixir. Walls upgraded: 1.
"""


def test_the_sums_of_each_account(log):
    with open(log, "ab") as file:
        file.write(SWITCHED.encode())
    made = History(log)
    made.read()
    sums = by_account(made.runs)
    assert list(sums) == [1, 2, None]                   # the last one used is the first
    assert (sums[1].loot, sums[1].attacks, sums[1].skipped, sums[1].seconds) == (900_000, 2, 0, 26 * 60)
    assert (sums[2].loot, sums[2].walls, sums[2].skipped, sums[2].seconds) == (3_000_000, 1, 1, 14 * 60)
    assert sums[None] == total(made.runs[:3]) and total(made.runs) == sums[None] + sums[1] + sums[2]


RESTED = """\
2026-12-24 01:00:00  [2] Started, version 2.6.0.
2026-12-24 01:00:05  [2] Account 3, level 99
2026-12-24 01:10:00  [2] Battle 1 over: 600,000 gold, 400,000 elixir, bonus included.
2026-12-24 01:12:00  [2] Your storages are full, and nothing can be bought now. I take a break and look at your village again at 2:12 AM.
2026-12-24 02:12:00  [2] The game lost its connection.
2026-12-24 02:13:00  [2] Your storages are full, and nothing can be bought now. I take a break until Cannon is done, at 2:43 AM.
2026-12-24 02:44:00  [2] Started the upgrade of Archer Tower for 1,600,000 gold.
2026-12-24 02:54:00  [2] Battle 2 over: 700,000 gold, 300,000 elixir, bonus included.
2026-12-24 02:55:00  [2] Your storages are full, and nothing can be bought now. I take a break and look at your village again at 3:55 AM.
2026-12-24 03:30:00  [2] You stopped it. Attacks: 2. Loot taken: about 1,300,000 gold, 700,000 elixir. Other upgrades: 1.
2026-12-24 04:00:00  [2] Started, version 2.6.0.
2026-12-24 04:00:05  [2] Account 4, level 98
2026-12-24 04:10:00  [2] You stopped it. Attacks: 0.
"""


def test_a_break_is_no_time_of_farming(log):
    log.write_text(RESTED, "utf-8")
    made = History(log)
    made.read()
    assert [(run.end - run.start) / 60 for run in made.runs] == [12, 11, 10] and not made.now
    assert [run.reason for run in made.runs] == ["Your storages are full, and nothing can be bought now."] * 2 + ["You stopped it."]
    sums = by_account(made.runs)
    assert list(sums) == [4, 3] and (sums[3].attacks, sums[3].loot, sums[3].seconds) == (2, 2_000_000, 23 * 60)


def test_the_runs_of_one_night(log):
    with open(log, "ab") as file:
        file.write((SWITCHED + RESTED).encode())
    made = History(log)
    made.read()
    one, both = night(made.runs, 1), night(made.runs, 3)
    at = lambda text: time.mktime(time.strptime(f"2026-12-{text}", "%Y-%m-%d %H:%M"))
    assert [(run.start, run.end) for run in one] == [(at("23 23:50"), at("24 00:06")), (at("24 00:20"), at("24 00:30"))]
    assert total(one).attacks == 2 and total(both).attacks == 2 and len(both) == 2 and total(both).upgrades == 1
    assert night(made.runs, 9) == [] and night(made.runs, 1, at("24 01:29")) == one and night(made.runs, 1, at("24 01:31")) == []


def test_records_and_growth(log):
    with open(log, "ab") as file:
        file.write(SWITCHED.encode())
    made = History(log)
    made.read()
    best, at = records(made.runs), lambda text: time.mktime(time.strptime(text, "%Y-%m-%d %H:%M"))
    assert best.attack == (at("2026-12-24 00:16"), 3_000_000) and best.hour == (at("2026-12-24 00:00"), 3_600_000)
    assert best.day == (at("2026-12-22 00:00"), 3_980_531) and best.walls == (at("2026-12-22 00:00"), 15)
    assert best.run == (moment("03:00:00"), 3600)
    grown = growth(made.runs)
    assert len(grown) == 6 and grown[0][1:] == (880_531, 700_000)
    assert grown[-1] == (at("2026-12-24 00:16"), total(made.runs).gold, total(made.runs).elixir)
    assert records([]).run == (0, 0) and growth([]) == [] and by_account([]) == {}


def test_two_windows_of_the_game_at_once(tmp_path):
    path = tmp_path / "log.txt"
    path.write_text("""\
2026-12-22 05:00:00  Started, version 1.12.0.
2026-12-22 05:00:10  Account 1, level 174
2026-12-22 05:10:00  [2] Started, version 1.12.0.
2026-12-22 05:10:09  [2] Account 2, level 71
2026-12-22 05:20:00  Attacking: 1,000,000 gold, 1,000,000 elixir.
2026-12-22 05:20:10  [2] Attacking: 200,000 gold, 200,000 elixir.
2026-12-22 05:22:00  [2] Battle 1 over: 150,000 gold, 160,000 elixir, 4,321 dark elixir, bonus included.
2026-12-22 05:22:09  [2] Upgraded 3 walls for 300,000 gold.
2026-12-22 05:23:00  Battle 1 over: 900,000 gold, 800,000 elixir, bonus included.
2026-12-22 05:30:00  Stopped by you. Attacks: 1. Loot taken: about 900,000 gold, 800,000 elixir.
2026-12-22 05:35:00  Checked: Your village.
2026-12-22 05:40:00  [2] Skipping: 100,000 gold, 90,000 elixir.
""", encoding="utf-8")
    made = History(path)
    assert made.read()
    first, second = made.runs
    assert (first.farm, first.battles, first.reason) == (1, [(moment("05:23:00"), 900_000, 800_000)], "Stopped by you.")
    assert (second.farm, second.battles, second.reason) == (2, [(moment("05:22:00"), 150_000, 160_000)], "")
    assert (first.end, second.end) == (moment("05:30:00"), moment("05:40:00")) and not first.walls
    assert first.fights == [(moment("05:23:00"), 2_000_000, 1_700_000)] and second.walls == [(moment("05:22:09"), 3, 300_000)]
    both = total(made.runs)
    assert (both.attacks, both.gold, both.walls, both.seconds) == (2, 1_050_000, 3, 2400)        # the time counts once
    assert second.dark == [(moment("05:22:00"), 4321)] and not first.dark and (both.dark, both.loot) == (4321, 2_010_000)
    assert total(made.runs, moment("05:25:00"), moment("05:35:00")).seconds == 600
    assert growth(made.runs) == [(moment("05:22:00"), 150_000, 160_000), (moment("05:23:00"), 1_050_000, 960_000)]
    assert {number: one.seconds for number, one in by_account(made.runs).items()} == {1: 1800, 2: 1800}


FULL = """\
2026-12-22 05:00:00  Started, version 2.8.0.
2026-12-22 05:00:04  Account 1, level 187
2026-12-22 05:02:00  Battle 1 over: 1,000,000 gold, 500,000 elixir, bonus included.
2026-12-22 05:02:05  Storages: gold and elixir are full. What the next battles bring of it is lost, until something is bought.
2026-12-22 05:04:00  Battle 2 over: 1,000,000 gold, 500,000 elixir, bonus included.
2026-12-22 05:04:04  Upgraded 2 walls for 6,000,000 gold.
2026-12-22 05:06:00  Battle 3 over: 1,000,000 gold, 500,000 elixir, 9,000 dark elixir, bonus included.
2026-12-22 05:06:04  Looking for upgrades: laboratory.
2026-12-22 05:06:08  Started the upgrade of Haste Spell for 9,000,000 elixir and 20,000 dark elixir.
2026-12-22 05:08:00  Battle 4 over: 1,000,000 gold, 500,000 elixir, bonus included.
2026-12-22 05:08:01  Storages: gold is full. What the next battles bring of it is lost, until something is bought.
2026-12-22 05:08:03  The game is open on another device. I load it here again in 1 minute.
2026-12-22 05:10:00  Battle 5 over: 1,000,000 gold, 500,000 elixir, bonus included.
2026-12-22 05:10:01  Storages: there is room again.
2026-12-22 05:12:00  Battle 6 over: 1,000,000 gold, 500,000 elixir, bonus included.
2026-12-22 05:12:01  Storages: gold is full. What the next battles bring of it is lost, until something is bought.
2026-12-22 06:00:00  Stopped by you. Attacks: 6. Loot taken: about 6,000,000 gold, 3,000,000 elixir.
2026-12-22 06:10:00  Started, version 2.8.0.
2026-12-22 06:10:04  Account 1, level 187
2026-12-22 06:12:00  Battle 1 over: 1,000,000 gold, 500,000 elixir, bonus included.
"""


def test_what_did_not_fit_into_the_storages(tmp_path):
    (tmp_path / "log.txt").write_text(FULL, encoding="utf-8")
    made = History(tmp_path / "log.txt")
    made.read()
    first, second = made.runs
    assert first.lost == [(moment("05:04:00"), 1_500_000), (moment("05:06:00"), 500_000), (moment("05:10:00"), 1_000_000)]
    assert total(made.runs).lost == 3_000_000 and second.lost == []           # a new run has to find it out again
    assert bought(made.runs)["laboratory"] == Bought(1, 9_000_000, 20_000, {"Haste Spell": 1})


def test_tells_what_a_bot_did(tmp_path):
    (tmp_path / "log.txt").write_text(FULL, encoding="utf-8")
    made = History(tmp_path / "log.txt")
    made.read()
    assert story.tell(made.runs, moment("05:00:00"), moment("06:05:00")) == [
        "6 attacks in 1 hour brought 6.0 million gold, 3.0 million elixir and 9,000 dark elixir.",
        "It bought 2 walls for 6.0 million and Haste Spell.", "3.0 million of the loot did not fit into the full storages.",
        "Another device took over the game once.", "It ended on Dec 22, 6:00 AM: Stopped by you."]
    assert story.tell(made.runs, moment("06:05:00"), farming=True) == [
        "1 attack in 2 minutes brought 1.0 million gold and 500,000 elixir.", "It bought nothing.", "It is farming now."]
    assert story.tell(made.runs, moment("07:00:00")) == ["It did not farm in this time."]
    assert story.tell(made.runs, moment("06:11:00"), moment("06:11:30"), True) == ["It has just begun."]


def test_names_only_some_of_many_upgrades():
    run = history.Run(0, 9_000, upgrades=[(n, name, "5 gold", "buildings") for n, name in enumerate(
        ["Cannon", "Cannon", "Mortar", "Air Bomb", "Archer Tower", "Air Sweeper", "Hidden Tesla", "Bomb Tower", "Eagle Artillery"])])
    assert story.goods([run], 0, 99) == \
        "It bought Cannon (2 times), Mortar, Air Bomb, Archer Tower, Air Sweeper and 3 other upgrades."
    assert [story.length(seconds) for seconds in (0, 59, 3_600, 7_260, 40_000)] == [
        "0 minutes", "1 minute", "1 hour", "2 hours and 1 minute", "11 hours and 7 minutes"]


def test_counts_the_builder_base_for_itself(tmp_path):
    (tmp_path / "log.txt").write_text("""2026-12-20 05:00:00  Started, version 2.10.0
2026-12-20 05:00:01  Account 1, level 90
2026-12-20 05:00:05  I take the boat to the Builder Base.
2026-12-20 05:04:00  Builder Base: attack 1 over, 164% destroyed, both halves.
2026-12-20 05:04:05  The Builder Base paid 4 stars for the bonus and 120,000 builder gold. Bonus: 4/8.
2026-12-20 05:08:00  Builder Base: attack 2 over, 80% destroyed.
2026-12-20 05:08:05  The Builder Base paid 60,000 builder gold.
2026-12-20 05:08:30  The elixir cart had 200,000 builder elixir.
2026-12-20 05:10:00  Attacking: 900,000 gold, 650,000 elixir.
2026-12-20 05:11:00  Battle 1 over: 800,000 gold, 600,000 elixir, bonus included.
2026-12-20 05:12:00  Stopped by you. Attacks: 1. Loot taken: about 800,000 gold, 600,000 elixir. Attacks in the Builder Base: 2.
""", encoding="utf-8")
    made = History(tmp_path / "log.txt")
    made.read()
    assert total(made.runs).attacks == 1 and total(made.runs).gold == 800_000
    there = "In the Builder Base, 2 attacks brought 4 stars, 180,000 builder gold and 200,000 builder elixir."
    says = story.tell(made.runs)
    assert there in says and says[-1].endswith("Stopped by you.")
    assert story.tell(made.runs, 0, made.runs[0].start + 540) == [there]


def test_the_attacks_in_the_builder_base(tmp_path):
    log = tmp_path / "log.txt"
    log.write_text("""2026-12-20 05:00:00  Started, version 2.12.0.
2026-12-20 05:04:00  Builder Base: attack 1 over, 164% destroyed, 5 stars, both halves.
2026-12-20 05:04:05  The Builder Base paid 120,000 builder gold.
2026-12-20 05:08:00  Builder Base: attack 2 over, 80% destroyed, 1 star.
2026-12-20 05:09:00  Builder Base: upgraded 3 walls for 1,200,000 builder gold.
2026-12-20 05:12:00  Builder Base: attack 3 over.
2026-12-20 05:12:30  Builder Base: upgraded a wall for 400,000 builder elixir.
""")
    made = history.History(log)
    made.read()
    assert [one[1:] for one in made.runs[0].raids] == [(164, 5, 120_000), (80, 1, 0), (None, None, 0)]
    assert [one[1:] for one in made.runs[0].night_walls] == [(3, 1_200_000), (1, 400_000)] and not made.runs[0].walls
    assert story.tell(made.runs)[-1] == "It upgraded 4 walls there for 1.6 million."
