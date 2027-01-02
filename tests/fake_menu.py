"""The Build menu of the pretend game: its four pages of cards, and the window that asks before an upgrade."""
from dataclasses import dataclass, field

VILLAGE, ARMY, EQUIPMENT, PETS = "Buildings & Heroes", "Army Upgrades", "Hero Equipment", "Hero Pets"
TABS = {VILLAGE: 0.7645, ARMY: 0.8325, EQUIPMENT: 0.8995, PETS: 0.9665}
NIGHT_TABS = {VILLAGE: 0.799, ARMY: 0.934}               # measured in the Builder Base
WORKERS = {VILLAGE: "builders", ARMY: "lab", PETS: "pets"}
RED, WHITE = (255, 100, 95), (255, 255, 255)


def lasts(seconds: float) -> str:
    """As the game says it, with the two largest units."""
    for large, small, one in (("d", "h", 3600), ("h", "m", 60), ("m", "s", 1)):
        whole = 24 if large == "d" else 60
        if seconds >= whole * one or large == "m":
            return f"{int(seconds // (whole * one))}{large} {int(seconds % (whole * one) // one)}{small}"


@dataclass
class Item:
    """One card. `new`: a building that has to be placed first. `asks`: what the window calls it, if that is not the name on
    the card. `locked`: it has no price yet. `takes`: seconds until it is done, if that is to happen."""
    name: str
    costs: dict = field(default_factory=dict)
    level: int = 5
    busy: bool = False
    worn: bool = False
    new: bool = False
    locked: bool = False
    asks: str = ""
    takes: float = 0


class Menu:
    """`menu`: {page: [Item, ...]}, from top to bottom. A page that is not in it has a tab that does nothing.
    `lab`, `pets`: how many upgrades these two can start. `dark_elixir`, `ores`: what there is of them.
    `reduced`: prices are lower for now, and the window also shows the old one.
    `researcher`: the goblin of an event is counted in the laboratory too, or it is there and "hidden": it wants gems."""
    researcher = False
    helper = False                  # the goblin of an event is one of the builders, and wants gems
    stays = True

    def set_up(self, menu, lab, pets, dark_elixir, ores, reduced):
        self.menu, self.lab, self.pets, self.reduced = menu, lab, pets, reduced
        self.other = {"dark elixir": dark_elixir, **dict(zip(("shiny ore", "glowy ore", "starry ore"), ores))}
        self.page, self.asking, self.placing, self.started = VILLAGE, None, False, []
        self.under_way = None                                   # its window stays open and tells that it is being upgraded
        self.opened = []                                    # the pages that were looked at

    def work(self, seconds):
        for page, items in (self.menu or {}).items():
            for item in items:
                if item.busy and item.takes:
                    item.takes = max(0, item.takes - seconds)
                    if not item.takes:
                        item.busy = False
                        setattr(self, WORKERS[page], getattr(self, WORKERS[page]) + 1)

    def has(self, costs):
        return all((self.have if kind in self.have else self.other)[kind] >= amount for kind, amount in costs.items())

    def cards(self):
        """(item, y) of the open page. What is being upgraded comes first."""
        items = sorted((item for item in self.menu.get(self.page, []) if any(n for _, n in self.walls)
                        or not item.name.startswith("Wall x")), key=lambda item: not item.busy)
        return [(item, 0.12 + 0.08 * i - self.scroll) for i, item in enumerate(items)]

    def tap_card(self, x, y):
        if y > 0.89:
            tabs = NIGHT_TABS if isinstance(self.night, str) and self.night else TABS
            page = min(tabs, key=lambda name: abs(tabs[name] - x))
            if page in self.menu:
                self.page, self.scroll = page, 0
                self.opened.append(page)
            return
        for item, at in self.cards():
            if abs(y - at) < 0.035 and 0.07 < y < 0.87 and not item.busy and not item.locked:
                if item.name.startswith("Wall x"):
                    self.chosen = next(iter(item.costs.values()))
                elif item.new:
                    self.placing, self.listed = True, False
                elif self.picks and self.page == VILLAGE:
                    self.raised, self.asks_there = item, False
                else:
                    self.asking = item

    def tap_window(self, x, y):
        """The window that asks before an upgrade. A tap outside closes it."""
        item, wide = self.asking, self.page == EQUIPMENT
        if self.star_laboratory:
            return self.tap_star(x, y)
        if self.under_way:
            if not (0.12 < x < 0.88 and 0.04 < y < 0.95) or x > 0.86 and y < 0.11:
                self.asking = self.under_way = None
            assert not self.asking or y < 0.8 or x < 0.45, "pressed a button of an upgrade that has begun: that takes gems"
        elif abs(x - (0.782 if wide else 0.702)) < (0.12 if wide else 0.075) and 0.8 < y < 0.93:
            if not self.has(item.costs):
                kind = next(k for k in item.costs if not self.has({k: item.costs[k]}))
                self.missing, self.asking, self.offers = (item.costs[kind], kind), None, self.offers + 1
                return
            if self.stuck:
                return
            if self.page == ARMY and not self.lab and self.researcher:
                self.missing, self.asking = "goblin", None
                return
            worker = WORKERS.get(self.page)
            if worker == "builders" and not self.builders and self.helper:
                self.missing, self.asking, self.goblins = "goblin", None, getattr(self, "goblins", 0) + 1
                return
            if worker:
                assert getattr(self, worker) > 0, f"nobody is free for {item.name}: the game would ask for gems"
                setattr(self, worker, getattr(self, worker) - 1)
                item.busy = True
                self.asking = self.under_way = item if self.page == ARMY else None
            for kind, amount in item.costs.items():
                (self.have if kind in self.have else self.other)[kind] -= amount
            self.started.append((item.name, dict(item.costs)))
            if not worker:                                  # equipment is done at once
                item.level, item.costs = item.level + 1, {kind: amount * 2 for kind, amount in item.costs.items()}
                self.under_way = item
        elif 0.45 < x < 0.63 and 0.8 < y < 0.93:
            raise AssertionError("pressed the button for a hammer")
        elif not (0.12 < x < 0.88 and 0.04 < y < 0.95) or x > 0.86 and y < 0.11:
            self.asking = None

    @property
    def star_laboratory(self):
        """The window that is open is that of the Star Laboratory."""
        return self.picks and self.asking and self.page == ARMY

    def tap_star(self, x, y):
        """As seen on Dec 31, 2026. Once the upgrade has begun, it `stays` open."""
        item, ((kind, amount),) = self.asking, self.asking.costs.items()
        if abs(x - 0.824) < 0.02 and abs(y - 0.068) < 0.03 or not 0.15 < x < 0.85:
            self.asking = self.under_way = None
        elif self.under_way:
            raise AssertionError("pressed something that can take gems or a book")
        elif 0.67 < x < 0.83 and 0.81 < y < 0.93:
            assert self.lab > 0, f"the laboratory is busy, and {item.name} would take gems"
            if self.stuck:
                return
            self.lab, item.busy = self.lab - 1, True
            self.have[kind] -= amount
            self.started.append((item.name, dict(item.costs)))
            self.asking = self.under_way = item if self.stays else None

    def draw_star(self, d, text, price, red_x, font, w, h):
        item, ((kind, amount),) = self.asking, self.asking.costs.items()
        d.rectangle((0.16 * w, 0.02 * h, 0.84 * w, 0.96 * h), (225, 220, 210))
        text(f"Upgrade to level {item.level + 1}?" if not self.under_way else "Upgrade Units", 0.496 * w, 0.071 * h)
        red_x(0.824 * w, 0.068 * h, 40)
        if self.under_way:
            text("Upgrading:", 0.375 * w, 0.164 * h, 18)
            text(f"{item.name} (Level {item.level + 1})", 0.436 * w, 0.207 * h, 18)
            text("Total time:", 0.377 * w, 0.264 * h, 18)
            text("9H 59M", 0.389 * w, 0.311 * h, 18)
            text("Finish Upgrade:", 0.763 * w, 0.161 * h, 18)
            d.rectangle((0.7 * w, 0.2 * h, 0.81 * w, 0.28 * h), (130, 210, 60))
            text("113", 0.745 * w, 0.238 * h, 24)
            d.ellipse((0.77 * w, 0.22 * h, 0.79 * w, 0.26 * h), COLOURS["gems"], (0, 0, 0))
            text("340 000", 0.45 * w, 0.665 * h, 18)
            return
        text("Upgrade benefits:", 0.586 * w, 0.151 * h, 20)
        text("Damage per second: 80+10", 0.639 * w, 0.537 * h, 18)
        text("Upgrade time", 0.608 * w, 0.757 * h, 18)
        text("10H", 0.679 * w, 0.757 * h, 18)
        d.rectangle((0.67 * w, 0.81 * h, 0.83 * w, 0.93 * h), (130, 210, 60))
        text(f"{amount:,}".replace(",", " "), 0.73 * w, 0.866 * h, 28)
        d.ellipse((0.788 * w, 0.843 * h, 0.812 * w, 0.89 * h), COLOURS[kind], (0, 0, 0))

    def tap_picked(self, x, y):
        """The building that a card has selected, and the window that its button opens."""
        item, ((kind, amount),) = self.raised, self.raised.costs.items()
        if not self.asks_there:
            if abs(x - 0.55) < 0.035 and abs(y - 0.8) < 0.06:
                self.asks_there = True
            elif y < 0.7:
                self.raised = None
        elif abs(x - 0.782) < 0.02 and abs(y - 0.137) < 0.03:
            self.asks_there = False
        elif abs(x - 0.503) < 0.07 and abs(y - 0.815) < 0.04 and not self.stuck:
            assert self.builders > 0, f"nobody is free for {item.name}: the game would ask for gems"
            self.builders, item.busy, self.asks_there = self.builders - 1, True, False
            self.have[kind] -= amount
            self.started.append((item.name, dict(item.costs)))

    def draw_picked(self, d, text, price, red_x, font, w, h):
        item, ((kind, amount),) = self.raised, self.raised.costs.items()
        name = item.asks or item.name.split(" x ")[0]
        text(f"{name} (Level {item.level})", 0.5 * w, 514)
        if not self.asks_there:
            for at, label in ((0.46, "Info"), (0.55, "Upgrade")):
                d.rectangle(((at - 0.036) * w, 0.74 * h, (at + 0.036) * w, 0.865 * h), (120, 112, 96), (30, 30, 30))
                text(label, at * w, 604, 18)
            price(amount, kind, 0.55 * w - 8, 547, 14)
            return
        d.rectangle((0.2 * w, 0.09 * h, 0.8 * w, 0.9 * h), (225, 220, 210))
        text(f"Upgrade to level {item.level + 1}?", 0.478 * w, 0.137 * h)
        red_x(0.782 * w, 0.137 * h, 40)
        text(name, 0.322 * w, 0.222 * h, 20)
        text("Hitpoints: 1 600+300", 0.579 * w, 0.237 * h, 18)
        d.rectangle((0.42 * w, 0.77 * h, 0.585 * w, 0.86 * h), (130, 210, 60))
        text(f"{amount:,}".replace(",", " "), 0.487 * w, 0.813 * h, 28)
        d.ellipse((0.547 * w, 0.79 * h, 0.571 * w, 0.837 * h), COLOURS[kind], (0, 0, 0))

    def crew(self):
        """The counter of the builders. The goblin is counted while none of the five others is free."""
        return f"{self.builders}/6" if not self.helper else f"{self.builders}/5" if self.builders else "1/6"

    def laboratory(self):
        """What its counter says."""
        return {False: f"{self.lab}/1", True: f"{self.lab + 1}/2", "hidden": "1/1"}[self.researcher]

    def draw_menu(self, d, text, price, red_x, font, w, h):
        """The page that is open."""
        def at_left(words, x, y, size, colour=WHITE):
            text(words, x + d.textlength(words, font(size)) / 2, y, size, colour)

        def at_right(words, x, y, size, colour=WHITE):
            text(words, x - d.textlength(words, font(size)) / 2, y, size, colour)

        ores = self.page == EQUIPMENT
        for item, at in self.cards():
            if not 0.04 < at < 0.9:
                continue
            y = at * h
            d.rectangle((0.735 * w, y - 0.03 * h, 0.997 * w, y + 0.046 * h), (150, 115, 90), (60, 45, 35))
            if item.busy:
                d.rectangle((0.735 * w, y - 0.03 * h, 0.9 * w, y + 0.046 * h), (80, 180, 50))
                at_left(item.name, 0.742 * w, y, 18)
                at_right(lasts(item.takes) if item.takes else "1d 3h", 0.965 * w, y, 16)
                continue
            text(str(item.level), 0.75 * w, y + 0.02 * h, 12)
            at_left(item.name, (0.804 if ores else 0.777) * w, y, 18)
            if item.locked:
                at_left("Upgrade Pet House to Level 8", 0.777 * w, y + 0.026 * h, 11)
                continue
            if item.worn:
                at_left("Equipped", 0.804 * w, y + 0.026 * h, 12)
            if not ores:
                at_right("2d 14h", 0.979 * w, y, 15)
            first = {1: 0.026, 2: 0.0, 3: -0.007}[len(item.costs)]
            for i, (kind, amount) in enumerate(item.costs.items()):
                price(amount, kind, 0, y + (first + i * (0.021 if len(item.costs) > 2 else 0.026)) * h, 14, coin=0.982 * w,
                      colour=WHITE if self.has({kind: amount}) else RED)
        d.rectangle((0.73 * w, 0, w, 0.06 * h), (110, 95, 85))
        text(self.page, 0.87 * w, 23, 22)
        d.rectangle((0.73 * w, 0.895 * h, w, h), (90, 75, 65))
        for page, x in (NIGHT_TABS if isinstance(self.night, str) and self.night else TABS).items():
            if page in WORKERS:
                text(self.laboratory() if page == ARMY else self.crew() if page == VILLAGE else f"{getattr(self, WORKERS[page])}/1", x * w, 0.959 * h, 18)

    def draw_window(self, d, text, price, red_x, font, w, h):
        item = self.asking
        if self.star_laboratory:
            return self.draw_star(d, text, price, red_x, font, w, h)
        d.rectangle((0.09 * w, 0.03 * h, 0.91 * w, 0.95 * h), (225, 220, 210))
        name = item.asks or item.name.split(" x ")[0]
        text(f"Upgrade {name} to Level {item.level + 1}?" if not self.under_way else f"Upgrading {name} to Level {item.level + 1}"
             if item.busy else f"{name} Level {item.level}", 0.5 * w, 0.068 * h, 30)
        red_x(0.884 * w, 0.0775 * h, 55)
        if self.page == EQUIPMENT:
            d.rectangle((0.47 * w, 0.8 * h, 0.645 * w, 0.93 * h), (120, 120, 120))
            text("Equip", 0.558 * w, 0.867 * h, 24)
            d.rectangle((0.66 * w, 0.8 * h, 0.905 * w, 0.93 * h), (130, 210, 60))
            text("Upgrade" if self.under_way else "Confirm", 0.782 * w, 0.833 * h, 22)
            for i, (kind, amount) in enumerate(item.costs.items()):
                price(amount, kind, (0.771 + 0.085 * (i - (len(item.costs) - 1) / 2)) * w, 0.884 * h, 22, coin_size=0.026 * w)
            return
        d.rectangle((0.47 * w, 0.8 * h, 0.615 * w, 0.93 * h), (120, 120, 120))
        if self.under_way:                                      # the green button takes gems
            text("Finish Now", 0.543 * w, 0.833 * h, 20)
            text("Book of", 0.524 * w, 0.869 * h, 20)
            d.rectangle((0.625 * w, 0.8 * h, 0.78 * w, 0.93 * h), (130, 210, 60))
            text("Finish Now", 0.702 * w, 0.833 * h, 22)
            price(321, "gems", 0.70 * w, 0.887 * h, 26)
            text("Time Left:", 0.847 * w, 0.845 * h, 20)
            text("1d 11h 59m", 0.846 * w, 0.891 * h, 22)
            return
        text("Confirm", 0.543 * w, 0.833 * h, 20)
        text("Hammer", 0.524 * w, 0.869 * h, 20)
        d.rectangle((0.625 * w, 0.8 * h, 0.78 * w, 0.93 * h), (130, 210, 60))
        text("Confirm", 0.702 * w, 0.833 * h, 22)
        (kind, amount), = item.costs.items()
        if self.reduced:
            text(f"{amount:,}".replace(",", " "), 0.686 * w, 0.870 * h, 24, (255, 226, 40))
            text(f"{amount * 5 // 4:,}".replace(",", " "), 0.686 * w, 0.899 * h, 22, (190, 190, 190))
            d.line((0.65 * w, 0.899 * h, 0.72 * w, 0.899 * h), (224, 9, 10), 2)
        else:
            text(f"{amount:,}".replace(",", " "), 0.685 * w, 0.887 * h, 26)
        d.ellipse((0.748 * w, 0.863 * h, 0.774 * w, 0.91 * h), COLOURS[kind], (0, 0, 0))


COLOURS = {"gold": (255, 212, 40), "elixir": (214, 60, 222), "gems": (120, 220, 60), "dark elixir": (45, 38, 55),
           "shiny ore": (70, 190, 245), "glowy ore": (205, 75, 230), "starry ore": (250, 150, 40)}
