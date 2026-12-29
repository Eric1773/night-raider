/* The copy of the app that visitors can try: its window with made-up accounts. Each has a village, a bot, settings and numbers of
   its own, as in the real app: one page for all of them, a table with all settings, and four pages for each account. */
const Copy = (() => {
  const { fmt, SPEED, VERSION } = Demo, { amount } = Nights, DAY = 86_400, CYAN = "c", MOST = 4;
  const make = (tag, props = {}, ...children) => {
    const el = Object.assign(document.createElement(tag), props);
    el.append(...children.filter(c => c !== undefined && c !== null && c !== false));
    return el;
  };
  const named = (el, attributes) => { for (const [name, value] of Object.entries(attributes)) el.setAttribute(name, value); return el; };
  const short = n => n < 1000 ? fmt(n) : n < 999_500 ? `${fmt(n / 1000)} K` : n < 999.5e6 ? `${(n / 1e6).toFixed(1)} M` : `${(n / 1e9).toFixed(2)} B`;
  const lasted = s => `${Math.floor(s / 3600)}:${String(Math.floor(s / 60) % 60).padStart(2, "0")}:${String(Math.floor(s) % 60).padStart(2, "0")}`;
  const some = (n, one, many) => `${fmt(n)} ${n === 1 ? one : many}`;

  /* --- the settings, each with its title and its field, as in the app ----------------------------------------------- */
  const STANDARD = { min_gold: 400_000, min_elixir: 400_000, loot_rule: "either", max_skips: 60, deploy: "loot_side", spells: true, hero_ability_seconds: 12,
    end_when_idle_seconds: 25, end_early: true, collect: true, request_minutes: 0, builder_pekka: true, builder_deploy: "circle", builder_ability: true, builder_fast: true, builder_cart: true, builder_walls: false, builder_walls_keep: 0, builder_minutes: 0, builder_attacks: 0, builder_full: true, order: "heroes lab buildings walls pets", first: "", heroes: false, lab: false, buildings: false, walls: true,
    pets: false, equipment: false, builders_free: 1, last_builder: false, stop_walls: false, rest_full: false, heroes_at_once: 2, upgrades_keep: 0, dark_keep: 0, walls_with: "either", walls_keep: 100_000, max_attacks: 20,
    max_minutes: 60, resume_minutes: 0, keep_trying: true, stop_at_gold: 0, stop_at_elixir: 0, daily: false, daily_at: 1320, daily_stop: false, daily_until: 420, reports: true };
  const number = (title, step, high, more = {}) => ({ kind: "number", title, step, high, low: 0, zero: "", suffix: "", ...more });
  const flag = (title, short) => ({ kind: "switch", title, short }), choice = (title, options, short) => ({ kind: "choice", title, options, short }), clock = title => ({ kind: "time", title });
  const GROUPS = {
    Attack: {
      min_gold: number("Gold, at least", 50_000, 20_000_000, { short: "Gold in a base, at least" }),
      min_elixir: number("Elixir, at least", 50_000, 20_000_000, { short: "Elixir in a base, at least" }),
      loot_rule: choice("Enough when it has", [["either", "Either one"], ["both", "Both"]]),
      max_skips: number("Stop after skipping this many bases in a row", 10, 1000, { low: 1, short: "Stop after so many skipped in a row" }),
      deploy: choice("Drop troops on", [["loot_side", "Loot side"], ["one_side", "Any side"], ["all_sides", "All around"]]),
      spells: flag("Cast spells where the troops fight", "Cast spells"),
      hero_ability_seconds: number("Use hero abilities after", 1, 120, { zero: "Never", suffix: " s", short: "Hero abilities after" }),
      end_early: flag("End a battle when a new one brings more loot", "End when a new one brings more"),
      end_when_idle_seconds: number("End when nothing is destroyed for", 5, 180, { zero: "Never", suffix: " s", short: "End when nothing falls for" }),
      collect: flag("Empty the mines, collectors and drills", "Empty mines and collectors"),
      request_minutes: number("Ask the clan for troops, at most every", 10, 600, { zero: "Never", suffix: " min", short: "Ask the clan for troops every" }),
    },
    "Builder Base": {
      builder_pekka: flag("Only with an army of Super P.E.K.K.As", "Only with Super P.E.K.K.As"),
      builder_deploy: choice("Drop troops on", [["circle", "All around"], ["one_side", "One side"]]),
      builder_ability: flag("Use the hero's ability each time it is ready", "Use the hero's ability"),
      builder_fast: flag("Play on at 4x speed as soon as the game offers it", "Play on at 4x speed"),
      builder_cart: flag("Empty the elixir cart beside the ship", "Empty the elixir cart"),
      builder_walls: flag("Upgrade walls, the cheapest ones first", "Walls"),
      builder_walls_keep: number("Walls leave at least this much gold and elixir", 100_000, 100_000_000, { zero: "Nothing", short: "Walls leave gold and elixir" }),
      builder_minutes: number("Stop after", 15, 10_000, { zero: "No limit", suffix: " min" }),
      builder_attacks: number("Or after so many attacks", 1, 1000, { zero: "No limit", short: "Stop after so many attacks" }),
      builder_full: flag("Stop when both storages are full"),
    },
    Upgrades: {
      heroes: flag("Heroes"), lab: flag("Laboratory"), buildings: flag("Buildings", "Buildings, never the Town Hall"), walls: flag("Walls"), pets: flag("Pets"),
      order: { kind: "order", title: "What comes first" },
      first: { kind: "names", title: "In each of these, start with", short: "Upgrades to start with", zero: "archer, army camp, clan castle" },
      equipment: flag("Hero equipment, with ores"),
      builders_free: number("Builders always free", 1, 6, { zero: "None" }),
      last_builder: flag("When no wall is left, use all builders"),
      heroes_at_once: number("Heroes at a time, at most", 1, 6, { zero: "No limit" }),
      upgrades_keep: number("Gold and elixir", 500_000, 100_000_000, { short: "These leave gold and elixir" }),
      dark_keep: number("Dark elixir", 10_000, 1_000_000, { short: "These leave dark elixir" }),
      walls_with: choice("Pay for walls with", [["gold", "Gold"], ["elixir", "Elixir"], ["either", "Either one"]]),
      walls_keep: number("Walls leave at least this much gold and elixir", 500_000, 100_000_000, { short: "Walls leave gold and elixir" }),
    },
    Time: {
      max_minutes: number("Stop after", 15, 10_000, { zero: "No limit", suffix: " min" }),
      max_attacks: number("Or after so many attacks", 5, 10_000, { zero: "No limit", short: "Stop after so many attacks" }),
      stop_walls: flag("Or when no wall is left to upgrade", "Stop when no wall is left"),
      daily: flag("Start every day"), daily_at: clock("Start at"), daily_stop: flag("Stop every day"), daily_until: clock("Stop at"),
      stop_at_gold: number("Gold", 500_000, 100_000_000, { zero: "Off", short: "Stop when storages have gold" }),
      stop_at_elixir: number("Elixir", 500_000, 100_000_000, { zero: "Off", short: "and elixir" }),
      rest_full: flag("Take a break until something can be bought", "Break while storages are full"),
      resume_minutes: number("Take the game back after", 1, 1440, { zero: "Never", suffix: " min", short: "Back from another device after" }),
      keep_trying: flag("After a problem, wait a little and try again", "Try again after a problem"),
      reports: flag("Report this account in Discord", "Reports in Discord"),
    },
  };
  const SETTINGS = Object.assign({}, ...Object.values(GROUPS));
  const KINDS = { heroes: ["Heroes", "Can't fight meanwhile"], lab: ["Laboratory", "Troops, spells and sieges"], buildings: ["Buildings", "Never the Town Hall"],
    walls: ["Walls", "The cheapest ones first"], pets: ["Pets", "They need dark elixir"] };

  /* Minutes as people type them: 90, 6h, 6 h 30 min, 1.5h or 45m. */
  const minutesOf = text => {
    const m = /^\s*(?:([\d.,]+)\s*h(?:ours?)?)?\s*(?:(\d+)\s*(?:m(?:in(?:utes?)?)?)?)?\s*$/i.exec(text);
    return m && (m[1] || m[2]) ? Math.round((m[1] ? parseFloat(m[1].replace(",", ".")) * 60 : 0) + (m[2] ? +m[2] : 0)) : NaN;
  };
  const shown = (setting, value) => !value && setting.zero ? setting.zero
    : setting.suffix === " min" && value >= 60 ? [`${Math.floor(value / 60)} h`, value % 60 ? `${value % 60} min` : ""].filter(Boolean).join(" ") : fmt(value) + setting.suffix;

  /* A field for one setting of the accounts that `whose()` returns. With several of them it says "mixed" while they differ.
     Every page that shows a setting is told when it changes. */
  const shows = new Map();                             // page -> what brings its fields up to date
  const changed = () => { for (const list of shows.values()) for (const show of list) show(); };
  const field = (page, name, whose, says, small = false) => {
    const setting = SETTINGS[name], values = () => whose().map(a => a.cfg[name]), same = () => { const v = values(); return v.every(x => x === v[0]) ? v[0] : undefined; };
    const set = value => { for (const a of whose()) a.cfg[name] = value; changed(); };
    const add = show => { show(); if (!shows.has(page)) shows.set(page, []); shows.get(page).push(show); };
    if (setting.kind === "switch") {
      const input = named(make("input", { type: "checkbox", className: "n-switch", name }), { role: "switch", "aria-label": says });
      input.addEventListener("change", () => set(input.checked));
      add(() => { const v = same(); input.checked = v === true; input.indeterminate = v === undefined; });
      return input;
    }
    if (setting.kind === "choice" && !small) {
      const row = named(make("div", { className: "n-choice" }), { role: "radiogroup", "aria-label": says }), group = `${name}-${++count}`;
      for (const [value, text] of setting.options) {
        const input = make("input", { type: "radio", name: group, value });
        input.addEventListener("change", () => set(value));
        add(() => { input.checked = same() === value; });
        row.append(make("label", {}, input, make("span", { textContent: text })));
      }
      row.dataset.name = name;
      return row;
    }
    if (setting.kind === "choice") {
      const select = named(make("select", { name }, ...setting.options.map(([value, text]) => make("option", { value, textContent: text }))), { "aria-label": says });
      const mixed = make("option", { value: "", textContent: "mixed", disabled: true, hidden: true });
      select.append(mixed);
      select.addEventListener("change", () => set(select.value));
      add(() => { select.value = same() ?? ""; });
      return select;
    }
    if (setting.kind === "names") {
      const input = named(make("input", { type: "text", autocomplete: "off", spellcheck: false, maxLength: 300, name }), { "aria-label": says });
      input.addEventListener("change", () => set(input.value.split(",").map(one => one.trim()).filter(Boolean).join(", ")));
      add(() => { const v = same(); input.value = v ?? ""; input.placeholder = v === undefined ? "mixed" : `For example: ${setting.zero}`; });
      return input;
    }
    if (setting.kind === "time") {
      const input = named(make("input", { type: "time", name }), { "aria-label": says });
      input.addEventListener("change", () => { const [h, m] = input.value.split(":").map(Number); if (Number.isFinite(h + m)) set(h * 60 + m); });
      add(() => { const v = same(); input.value = v === undefined ? "" : [v / 60, v % 60].map(n => String(Math.floor(n)).padStart(2, "0")).join(":"); });
      return input;
    }
    const input = named(make("input", { type: "text", inputMode: setting.suffix === " min" ? "text" : "numeric", autocomplete: "off", spellcheck: false, name }), { "aria-label": says });
    const within = n => Math.min(setting.high, Math.max(setting.low, n));
    const read = () => { const n = setting.suffix === " min" ? minutesOf(input.value.replace(/,/g, "")) : parseFloat(input.value.replace(/[^\d.]/g, "")); return Number.isFinite(n) ? within(Math.round(n)) : undefined; };
    let typing = false;
    const show = () => { if (typing) return; const v = same(); input.value = v === undefined ? "mixed" : shown(setting, v); };
    input.addEventListener("focus", () => { const v = same(); input.value = v === undefined ? "" : String(v); typing = true; input.select(); });
    input.addEventListener("input", () => { const n = read(); if (n !== undefined) set(n); });
    input.addEventListener("blur", () => { typing = false; show(); });
    input.addEventListener("keydown", e => {
      if (e.key === "Enter") { e.preventDefault(); input.blur(); }
      const by = { ArrowUp: setting.step, ArrowDown: -setting.step }[e.key];
      if (by) { e.preventDefault(); const n = within((read() ?? same() ?? 0) + by); input.value = String(n); set(n); }
    });
    add(show);
    return input;
  };
  let count = 0;

  /* --- an account ----------------------------------------------------------------------------------------------------- */
  const PEOPLE = [["Raven", 142], ["Luna", 96], ["Storm", 118], ["Echo", 74]], accounts = [];
  class Account {
    constructor(own) {
      this.number = accounts.length + 1;
      [this.name, this.level] = PEOPLE[accounts.length];
      this.cfg = { ...STANDARD, ...own };
      this.canvas = named(make("canvas"), { role: "img", "aria-label": `The game of ${this.name} as the bot sees it: a drawn village` });
      this.lines = []; this.battles = []; this.walls = []; this.runs = [];
      this.player = new Demo.Player(this.canvas, this.cfg, { log: (time, text) => this.said(time, text), change: () => refresh(), which: this.number - 1 });
      this.player.game.fit();
    }
    get title() { return `${this.name}, level ${this.level}`; }
    get bot() { return this.player.bot; }
    get farming() { return this.player.running; }
    get does() {
      const waits = ["blocked", "lost"].includes(this.player.game.screen);
      return !this.farming ? "Not farming" : waits ? (this.player.game.screen === "lost" ? "Waits for the connection" : "Open on another device") : this.bot.enough ? "Farming, until this battle is over" : "Farming";
    }
    get results() {
      const r = Object.fromEntries(["gold", "elixir", "dark", "attacks", "walls", "skipped", "seconds"].map(name => [name, (this.earlier?.[name] || 0) + (this.bot?.[name] || 0)]));
      return { ...r, an_hour: r.seconds > 120 ? (r.gold + r.elixir) / r.seconds * 3600 : 0 };
    }
    /* From when to when it has farmed, once it does nothing. */
    get period() { return this.bot && !this.farming ? `${hour(this.since)} to ${hour(this.player.began + this.bot.seconds)}` : ""; }
    /* How many walls are left at their lowest level, and how long they take at the pace of this run. */
    get toGo() {
      if (!this.cfg.walls || !this.bot || !this.bot.attacks) return "";
      const { levels } = this.player.game.home, low = Math.min(...levels), left = levels.filter(level => level === low).length, { an_hour, seconds } = this.results;
      const minutes = Math.max(1, Math.round(left * Demo.WALL_PRICE / an_hour * 60)), price = Demo.WALL_PRICE, text = `${some(left, "wall", "walls")} left at ${price >= 1e6 ? `${price / 1e6} million` : fmt(price)}`;
      return seconds < 600 || !an_hour ? text : `${text}, about ${minutes < 60 ? `${minutes} min` : `${Math.floor(minutes / 60)} h ${minutes % 60} min`}`;
    }
    /* How far the run is, and what is left of it. */
    get ends() {
      if (!this.farming) return null;
      const ways = [], { cfg, bot } = this;
      if (cfg.max_minutes) ways.push([bot.seconds / (cfg.max_minutes * 60), lasted(Math.max(0, cfg.max_minutes * 60 - bot.seconds))]);
      if (cfg.max_attacks) ways.push([bot.attacks / cfg.max_attacks, some(Math.max(0, cfg.max_attacks - bot.attacks), "attack", "attacks")]);
      return ways.sort((a, b) => b[0] - a[0])[0] || null;
    }
    start() {
      if (this.farming) return;
      if (this.bot) { this.runs.push(this.run()); this.earlier = this.results; }        // the numbers go on after a short pause
      this.battles = []; this.walls = [];
      this.player.start();
      this.since ??= this.player.began;
    }
    run() { return { account: this, battles: this.battles, walls: this.walls, start: this.player.began, end: this.player.began + this.bot.seconds, reason: this.farming ? "It is still farming." : this.bot.reason }; }
    said(time, text) {
      const over = /^Battle \d+ over: ([\d,]+) gold, ([\d,]+) elixir(?:, ([\d,]+) dark)?/.exec(text), built = /^Upgraded (a|\d+) walls? for ([\d,]+)/.exec(text), num = n => Number(n.replace(/,/g, ""));
      if (over) this.battles.push([this.player.clock, num(over[1]), num(over[2]), num(over[3] || "0")]);
      if (built) this.walls.push([this.player.clock, built[1] === "a" ? 1 : +built[1], num(built[2])]);
      if (!/^(Skipping|Checked)/.test(text)) this.news = { text, at: this.bot ? this.bot.seconds : 0 };
      const line = { at: this.player.clock, time, text, who: this };
      this.lines.push(line);
      if (this.lines.length > 120) this.lines.shift();
      if (!text.startsWith("Skipping: ")) feed.push(line);
      heard.forEach(hear => hear(line));
    }
  }
  const feed = [], heard = new Set();                  // what happens in all accounts, and who wants to know
  const list = (label, empty, lines, wanted, whole) => {      // a list of what happens, which stays at its end unless somebody reads further up
    const box = named(make("div", { className: "n-log", tabIndex: 0 }), { role: "log", "aria-live": "off", "aria-label": label }), row = ({ time, text, who }) =>
      make("p", {}, make("time", { textContent: time }), whole && make("b", { className: `n-who${who.number}`, textContent: who.name }), make("span", { textContent: text }));
    const add = line => {
      if (!wanted(line)) return;
      box.querySelector(".n-empty")?.remove();
      const low = box.scrollHeight - box.scrollTop - box.clientHeight < 30;
      box.append(row(line));
      while (box.children.length > 120) box.firstChild.remove();
      if (low) box.scrollTop = box.scrollHeight;
    };
    box.append(...lines.slice(-60).map(row));
    if (!lines.length) box.append(make("p", { className: "n-empty", textContent: empty }));
    return { box, add };
  };

  /* --- parts of the pages ---------------------------------------------------------------------------------------------- */
  const heading = text => make("h4", { textContent: text }), tag = text => make("p", { className: "n-tag", textContent: text }), says = text => make("p", { textContent: text });
  const plate = (accent, ...children) => make("div", { className: `n-plate ${accent}` }, ...children);
  const button = (text, act, kind = "", props = {}) => { const el = make("button", { type: "button", className: ["n-way", "n-view"].includes(kind) ? kind : `n-button ${kind}`, textContent: text, ...props }); el.addEventListener("click", act); return el; };
  const figures = (names, className = "") => {
    const cells = {}, box = make("dl", { className: `n-figures ${className}` }, ...names.map(([key, name, colour]) => make("div", {}, make("dt", { textContent: name }), cells[key] = make("dd", { className: colour || "", textContent: "0" }))));
    return { box, tell: values => { for (const [key, value] of Object.entries(values)) if (cells[key] && cells[key].textContent !== value) cells[key].textContent = value; } };
  };
  const meter = () => { const box = named(make("div", { className: "n-meter" }, make("i")), { "aria-hidden": "true" }); return { box, tell: part => { box.firstChild.style.width = `${100 * Math.min(1, part)}%`; } }; };
  const head = (title, text, ...right) => make("header", {}, make("div", {}, make("h3", { textContent: title }), typeof text === "string" ? says(text) : text), ...right);
  const under = (title, control) => make("label", { className: "n-field" }, make("span", { textContent: title }), control);

  /* --- the window --------------------------------------------------------------------------------------------------------- */
  const PAGES = ["Control", "All settings", "History", "Lifetime", "Reports", "Phone", "Web", "App"], TABS = ["Live", "Attack", "Upgrades", "Builder Base", "Time"];
  const $ = id => document.getElementById(id);
  let page = "Control", tab = "Live", told = () => {}, folder = () => {};      // `page`: one of PAGES, or an account
  const ways = make("nav", { ariaLabel: "Pages of the app" }), main = $("n-main");
  $("n-side").append(ways, make("p", { className: "n-hint", textContent: "F8 stops all bots from anywhere" }));

  const lines = new Map();
  const buildWays = () => {                            // the list on the left, with a line for each account
    const way = (to, text) => {
      const el = button(text, () => open(to), "n-way");
      if (to instanceof Account) {
        const does = make("small"), loot = make("em");
        el.replaceChildren(make("i", { className: "n-light" }), make("span", { textContent: to.name }), does, loot);
        el.className += " n-account";
        lines.set(to, { does, loot });
      } else lines.set(to, {});
      lines.get(to).el = el;
      return el;
    };
    lines.clear();
    ways.replaceChildren(way("Control", "Control"), way("All settings", "All settings"), tag("Accounts"), ...accounts.map(a => way(a)), tag("All time"), ...PAGES.slice(2).map(name => way(name, name)));
  };
  const open = (to, which) => {
    page = to;
    tab = TABS.includes(which) ? which : "Live";
    build();
  };
  const build = () => {
    shows.clear(); heard.clear();
    const [name, parts] = page instanceof Account ? ["village", VILLAGE(page)] : [page.toLowerCase().replace(" ", "-"), { Control: CONTROL, "All settings": EVERY, History: HISTORY, Lifetime: LIFETIME, Reports: REPORTS, Phone: PHONE, Web: WEB, App: APP }[page]()];
    main.className = `n-main n-${name}`;
    main.replaceChildren(...parts.children);
    told = parts.tell || (() => {});
    for (const [to, { el }] of lines) if (to === page) el.setAttribute("aria-current", "page"); else el.removeAttribute("aria-current");
    fit();
    refresh();
    for (const box of main.querySelectorAll(".n-log")) box.scrollTop = box.scrollHeight;
  };
  const fit = () => { for (const a of accounts) if (a.canvas.isConnected) { a.player.game.fit(); a.player.game.draw(); } };
  const refresh = () => {
    for (const [a, { el, does, loot }] of lines) if (a instanceof Account) {
      const { gold, elixir } = a.results, text = gold + elixir ? short(gold + elixir) : "";
      if (does.textContent !== a.does) does.textContent = a.does;
      if (loot.textContent !== text) loot.textContent = text;
      el.dataset.light = !a.farming ? "" : a.does === "Farming" ? "live" : "waits";
    }
    const all = `${some(accounts.filter(a => a.farming).length, "account is", "accounts are")} farming`;
    if ($("status").textContent !== all) $("status").textContent = all;
    told();
  };

  /* The loot of each battle of the last hour: a bar in the colour of its account. Every account has a clock of its own here. */
  const pulse = () => {
    const names = accounts.map(a => make("b", { className: `n-who${a.number}`, textContent: a.name })), right = make("span", {}, ...names);
    const canvas = named(make("canvas"), { role: "img" }), c = canvas.getContext("2d"), LEFT = 24, BOTTOM = 20, TOP = 6;
    let bars = [], over = null, was = "";
    const paint = (w, h) => {
      const shades = names.map(b => getComputedStyle(b).color), font = getComputedStyle(right).fontFamily, high = h - TOP - BOTTOM, across = w - LEFT - 4;
      const most = Math.max(1e6, ...bars.map(b => b.gold + b.elixir)), step = [2e5, 5e5, 1e6, 2e6, 5e6].find(n => most <= 5 * n) || 1e7, top = Math.ceil(most / step) * step;
      c.clearRect(0, 0, w, h);
      c.font = `500 11px ${font}`; c.textBaseline = "middle";
      for (let n = 0; n <= top / step; n++) {
        const y = Math.round(TOP + high - high * n * step / top);
        c.fillStyle = `rgba(139, 92, 246, ${n ? .16 : .55})`; c.fillRect(LEFT, y, across, 1);
        c.fillStyle = "#8d82b3"; c.textAlign = "right"; c.fillText(String(n * step / 1e6), LEFT - 7, y);
      }
      c.textAlign = "center";
      for (const [part, text] of [[.25, "45 min ago"], [.5, "30 min ago"], [.75, "15 min ago"]]) {
        c.fillStyle = "rgba(139, 92, 246, .16)"; c.fillRect(Math.round(LEFT + part * across), TOP, 1, high);
        c.fillStyle = "#a89dcb"; c.fillText(text, LEFT + part * across, h - 7);
      }
      for (const bar of bars) {
        const tall = Math.max(3, (bar.gold + bar.elixir) * high / top), x = LEFT + 2 + bar.part * (across - 4), y = TOP + high - tall, strong = bar.last || bar === over, shade = c.createLinearGradient(0, y, 0, y + tall);
        bar.x = x;
        shade.addColorStop(0, shades[bar.of]); shade.addColorStop(1, "transparent");
        c.fillStyle = shade; c.globalAlpha = strong ? 1 : .62; c.fillRect(x - 1.5, y, 3, tall);
        if (strong) { c.globalAlpha = .3; c.fillRect(x - 4.5, y - 2, 9, tall + 2); }
        c.globalAlpha = 1; c.fillStyle = shades[bar.of]; c.fillRect(x - 1.5, y, 3, 2);
      }
      if (!bars.length) { c.fillStyle = "#a89dcb"; c.fillText("No battle in the last hour", LEFT + across / 2, TOP + high / 2); }
    };
    const tell = () => {
      const w = canvas.clientWidth, h = canvas.clientHeight, scale = Math.min(2, devicePixelRatio || 1);
      const made = accounts.flatMap((a, of) => [...a.runs.flatMap(run => run.battles), ...a.battles].map(([at, gold, elixir], k, all) => ({ of, gold, elixir, part: 1 - (a.player.clock - at) / 3600, last: k === all.length - 1 })).filter(b => b.part > 0 && b.part <= 1));
      const now = [w, h, scale, made.length, over && `${over.of} ${over.gold}`, ...accounts.map(a => Math.floor(a.player.clock / 20))].join(" ");
      if (!w || now === was) return;
      was = now;
      over = over && made.find(b => b.of === over.of && b.gold === over.gold && b.elixir === over.elixir) || null;
      bars = made;
      canvas.width = Math.round(w * scale); canvas.height = Math.round(h * scale); c.setTransform(scale, 0, 0, scale, 0, 0);
      paint(w, h);
      canvas.setAttribute("aria-label", `Loot of each battle in the last hour, in millions: ${accounts.map((a, of) => `${a.name} ${some(bars.filter(b => b.of === of).length, "battle", "battles")}`).join(", ")}`);
      right.replaceChildren(...(over ? [names[over.of], ` ${short(over.gold)} gold, ${short(over.elixir)} elixir`] : names));
    };
    canvas.addEventListener("pointermove", e => {
      const x = e.offsetX, near = bars.reduce((best, b) => Math.abs(b.x - x) < Math.abs((best ? best.x : 1e9) - x) ? b : best, null);
      over = near && Math.abs(near.x - x) < 7 ? near : null; tell();
    });
    canvas.addEventListener("pointerleave", () => { over = null; tell(); });
    return { box: plate(`${CYAN} n-pulse`, make("div", {}, tag("Loot of each battle in the last hour"), right), canvas), tell };
  };

  /* All accounts at a glance. */
  const CONTROL = () => {
    const status = says(""), sums = figures([["gold", "Gold", "g"], ["elixir", "Elixir", "e"], ["dark", "Dark elixir", "d"], ["an_hour", "An hour", CYAN], ["attacks", "Attacks"], ["walls", "Walls"], ["since", "Since"]]);
    const soon = button("Stop all after battle", () => { for (const a of accounts) if (a.farming) a.bot.enough = true; refresh(); }), stop = button("Stop all", () => { for (const a of accounts) a.player.stop(); }, "n-large n-stop");
    const start = button("Start all", () => { for (const a of accounts) a.start(); }, "n-large n-go");
    const cards = accounts.map(a => {
      const text = says(""), now = figures([["gold", "Gold", "g"], ["elixir", "Elixir", "e"], ["an_hour", "An hour", CYAN], ["attacks", "Attacks"], ["walls", "Walls"]], "n-small"), toGo = says("\u00a0"), done = meter(), left = make("span", { className: "n-left" });
      const after = named(button("After battle", () => { a.bot.enough = !a.bot.enough; refresh(); }), { "aria-label": `After battle, stop ${a.title}` }), go = button("Start", () => a.farming ? a.player.stop() : a.start(), "n-go");
      const seen = make("span", { className: "n-seen" }), view = button("", () => open(a), "n-view");
      view.replaceChildren(make("span", { className: "unseen", textContent: `Open the page of ${a.name}. ` }), a.canvas, seen);
      const box = plate(CYAN, make("div", { className: "n-top" }, make("i", { className: "n-light" }), make("div", {}, heading(a.name), text), named(button("Settings", () => open(a, "Attack")), { "aria-label": `Settings of ${a.name}` })), view, now.box, toGo, done.box,
        make("div", { className: "n-end" }, left, after, go));
      return { box, tell: () => {
        const r = a.results, ends = a.ends;
        box.dataset.light = !a.farming ? "" : a.does === "Farming" ? "live" : "waits";
        text.textContent = `Level ${a.level} · ${a.does}`;
        seen.textContent = a.player.seen;
        now.tell({ gold: short(r.gold), elixir: short(r.elixir), an_hour: short(r.an_hour), attacks: fmt(r.attacks), walls: fmt(r.walls) });
        toGo.textContent = a.toGo || "\u00a0";
        done.tell(ends ? ends[0] : 0);
        left.textContent = ends ? `${ends[1]} left` : a.farming ? "No limit" : a.period;
        after.hidden = !a.farming; after.setAttribute("aria-pressed", !!(a.farming && a.bot.enough));
        go.textContent = a.farming ? "Stop" : "Start"; go.className = `n-button ${a.farming ? "n-stop" : "n-go"}`; go.setAttribute("aria-label", `${go.textContent} ${a.title}`);
      } };
    });
    const { box, add } = list("What happens in all accounts", "Attacks, loot and upgrades of all accounts are listed here.", [...feed].sort((a, b) => a.at - b.at), line => !line.text.startsWith("Skipping: "), true);
    const chart = pulse();
    heard.add(add);
    return { children: [head("Control", status, soon, stop, start), plate("m", sums.box), make("div", { className: `n-cards n-of${cards.length}` }, ...cards.map(c => c.box)), chart.box, plate("", tag("What happens"), box)], tell: () => {
      const on = accounts.filter(a => a.farming), all = accounts.map(a => a.results), sum = key => all.reduce((n, r) => n + r[key], 0);
      status.textContent = `${some(accounts.length, "account is", "accounts are")} open, ${on.length ? `${on.length} farming` : "none is farming"}`;
      sums.tell({ gold: short(sum("gold")), elixir: short(sum("elixir")), dark: short(sum("dark")), an_hour: short(on.reduce((n, a) => n + a.results.an_hour, 0)), attacks: fmt(sum("attacks")), walls: fmt(sum("walls")), since: accounts.some(a => a.since) ? hour(Math.min(...accounts.flatMap(a => a.since ?? []))) : "\u2013" });
      soon.hidden = stop.hidden = !on.length; start.hidden = on.length === accounts.length; start.textContent = on.length ? "Start the others" : "Start all";
      soon.disabled = on.every(a => a.bot.enough);
      cards.forEach(card => card.tell());
      chart.tell();
    } };
  };

  /* Every setting of every account. The first column changes it for all of them. */
  const EVERY = () => {
    const rows = [], names = make("div", { className: "n-row n-names" }, tag("Setting"), make("b", { className: "n-all", textContent: "All" }), ...accounts.map(a => make("b", { textContent: a.name })));
    for (const [group, settings] of Object.entries(GROUPS)) {
      rows.push(tag(group));
      for (const [name, setting] of Object.entries(settings)) {
        const title = setting.short || setting.title, cell = (whose, who) => make("div", {}, field(page, name, whose, `${title}, ${who}`, true));
        rows.push(make("div", { className: "n-row" }, make("span", { textContent: title }), ...(setting.kind === "order"
          ? [make("div", { className: "n-all" }), ...accounts.map(a => { const first = button("", () => open(a, "Upgrades")); const show = () => { first.textContent = KINDS[a.cfg.order.split(" ")[0]][0]; first.setAttribute("aria-label", `${title}: ${first.textContent}, ${a.title}`); }; show(); shows.get(page).push(show); return make("div", {}, first); })]
          : [named(cell(() => accounts, "all accounts"), { class: "n-all" }), ...accounts.map(a => cell(() => [a], a.title))])));
      }
    }
    const table = named(make("div", { className: "n-table", tabIndex: 0 }, names, ...rows), { role: "region", "aria-label": "All settings of all accounts" });
    table.style.setProperty("--n", accounts.length + 1);
    return { children: [head("All settings", "Each account has its own. Only what you change in the first column changes for all of them. It counts at once, also while the bot is farming."), plate(CYAN, table)] };
  };

  /* The four pages of an account. */
  const VILLAGE = a => {
    const status = says(""), of = (name, title) => { const el = field(page, name, () => [a], title || SETTINGS[name].title); return title ? under(title, el) : el; }, pair = (...parts) => make("div", { className: "n-pair" }, ...parts);
    const turn = (name, text = SETTINGS[name].title) => make("label", { className: "n-turn" }, field(page, name, () => [a], text), make("span", { textContent: text }));
    const picked = (name, title) => make("div", { className: "n-field" }, make("span", { textContent: title }), field(page, name, () => [a], title));
    const after = button("Stop after this battle", () => { a.bot.enough = !a.bot.enough; refresh(); }), check = button("Check screen", () => a.player.check(), "", { title: "Look at the game once without clicking anything" });
    const go = button("Start farming", () => a.farming ? a.player.stop() : a.start(), "n-large n-go");
    const bar = named(make("div", { className: "n-tabs" }, ...TABS.map((name, k) => {
      const el = named(button(name, () => open(a, name), "n-tab"), { role: "tab", "aria-selected": name === tab, "aria-controls": "n-tabpage" });
      el.tabIndex = name === tab ? 0 : -1;
      el.addEventListener("keydown", e => { const by = { ArrowRight: 1, ArrowLeft: TABS.length - 1 }[e.key]; if (by) { open(a, TABS[(k + by) % TABS.length]); main.querySelector("[aria-selected=true]").focus(); } });
      return el;
    })), { role: "tablist", "aria-label": `Pages of ${a.name}` });
    let tell = () => {}, parts = [];
    if (tab === "Live") {
      const now = figures([["gold", "Gold", "g"], ["elixir", "Elixir", "e"], ["dark", "Dark elixir", "d"], ["an_hour", "An hour", CYAN], ["attacks", "Attacks"], ["walls", "Walls"], ["skipped", "Skipped"], ["time", "Running"]]), toGo = says(""), done = meter(), left = make("span", { className: "n-left" }), seen = make("span", { className: "n-seen" });
      const { box, add } = list("Activity", "Skipped bases, attacks and loot are listed here.", a.lines, line => line.who === a, false);
      heard.add(add);
      parts = [plate("m", now.box, make("div", { className: "n-end" }, done.box, left), toGo), make("div", { className: "n-view" }, a.canvas, seen), plate("", tag("Activity"), box)];
      tell = () => {
        const r = a.results, ends = a.ends;
        now.tell({ gold: fmt(r.gold), elixir: fmt(r.elixir), dark: fmt(r.dark), an_hour: short(r.an_hour), attacks: fmt(r.attacks), walls: fmt(r.walls), skipped: fmt(r.skipped), time: lasted(r.seconds) });
        done.tell(ends ? ends[0] : 0); left.textContent = ends ? `${ends[1]} left` : a.farming ? "No limit" : a.period; seen.textContent = a.player.seen;
        toGo.textContent = a.toGo; toGo.hidden = !a.toGo;
      };
    }
    if (tab === "Attack") parts = [make("div", { className: "n-both" },
      make("div", {}, plate("g", heading("Attack a base when it has"), pair(of("min_gold", "Gold, at least"), of("min_elixir", "Elixir, at least")), picked("loot_rule", "Enough is")),
        plate("", heading("End of a battle"), turn("end_early"), of("end_when_idle_seconds", "End it when nothing is destroyed for"))),
      make("div", {}, plate(CYAN, heading("In the battle"), says("The bot uses the army that is loaded in the game."), picked("deploy", "Drop troops on"), turn("spells"), of("hero_ability_seconds", "Use hero abilities after")),
        plate("", heading("Between attacks"), turn("collect"), of("request_minutes", "Ask the clan for troops, at most every"), of("max_skips", "Stop after skipping this many bases in a row"))))];
    if (tab === "Upgrades") {
      const order = make("ol", { className: "n-order" }), sort = () => {
        const names = a.cfg.order.split(" ");
        order.replaceChildren(...names.map((name, k) => {
          const [text, about] = KINDS[name], arrow = by => button(by < 0 ? "↑" : "↓", () => {
            [names[k], names[k + by]] = [names[k + by], names[k]];
            a.cfg.order = names.join(" "); shows.set(page, shows.get(page).filter(show => !show.of)); sort(); changed();
            const row = order.children[k + by], same = row.querySelector(by < 0 ? ".n-up" : ".n-down"); (same.disabled ? row.querySelector(by < 0 ? ".n-down" : ".n-up") : same).focus();
          }, `n-move ${by < 0 ? "n-up" : "n-down"}`, { disabled: !names[k + by], ariaLabel: `${text}: one ${by < 0 ? "up" : "down"}` });
          return make("li", {}, field(page, name, () => [a], text), make("span", { textContent: text }), make("small", { textContent: about }), arrow(-1), arrow(1));
        }));
      };
      sort();
      parts = [make("div", { className: "n-both" }, make("div", {}, plate(CYAN, heading("What the loot goes into"), says("Between two attacks, the bot goes down this list and starts what it can pay for. It never spends gems. In this copy there are only walls to upgrade."), order, of("first", "In each of these, start with"), make("hr"),
        turn("equipment"), says("It needs no builder and no loot, so it has no place in the list."))),
      make("div", {}, plate("", heading("Builders and storages"), pair(of("builders_free", "Builders always free"), of("heroes_at_once", "Heroes at a time, at most")), turn("last_builder"), says("Heroes, laboratory, buildings and pets leave at least"),
        pair(of("upgrades_keep", "Gold and elixir"), of("dark_keep", "Dark elixir"))),
      plate("g", heading("Walls"), picked("walls_with", "Pay for them with"), of("walls_keep", "Leave at least this much gold and elixir"), says("It waits until it can buy four at once, which saves time. 100,000 gold always stay, whatever is set here: the game takes some for each search."))))];
    }
    if (tab === "Builder Base") parts = [make("div", { className: "n-both" },
      make("div", {}, plate(CYAN, heading("In the battle"), says("In the app, the Builder Base has a dashboard with colors of its own, and Start there attacks there. In this copy, the pretend village has no boat, so the accounts stay where they are."),
        picked("builder_deploy", "Drop troops on"), turn("builder_ability"), turn("builder_fast"), turn("builder_pekka")),
        plate("", heading("Between attacks"), turn("builder_cart"))),
      make("div", {}, plate("g", heading("Walls"), turn("builder_walls"), of("builder_walls_keep", "Leave at least this much gold and elixir")),
        plate("", heading("One run"), pair(of("builder_minutes", "Stop after"), of("builder_attacks", "Or after so many attacks")), turn("builder_full"))))];
    if (tab === "Time") parts = [make("div", { className: "n-both" },
      make("div", {}, plate(CYAN, heading("One run"), pair(of("max_minutes", "Stop after"), of("max_attacks", "Or after so many attacks")), says("You can type 6h, or 6h 30m."), turn("stop_walls")),
        plate("", heading("Every day"), make("div", { className: "n-daily" }, turn("daily", "Start at"), of("daily_at"), turn("daily_stop", "Stop at"), of("daily_until")), says("The app and the game must be open then. The app keeps the PC awake."))),
      make("div", {}, plate("", heading("Full storages"), says("Stop when both have reached"), pair(of("stop_at_gold", "Gold"), of("stop_at_elixir", "Elixir")), turn("rest_full")),
        plate("", heading("While you are away"), of("resume_minutes", "If you play on another device, go on here after"), turn("keep_trying"))))];
    const panel = named(make("div", { className: `n-page n-${tab.toLowerCase()}`, id: "n-tabpage" }, ...parts), { role: "tabpanel", "aria-label": tab });
    const top = head(a.name, status, check, after, go);
    top.prepend(make("i", { className: "n-light" }));
    return { children: [top, bar, panel], tell: () => {
      top.dataset.light = !a.farming ? "" : a.does === "Farming" ? "live" : "waits";
      status.textContent = `Level ${a.level} · ${a.does}`;
      check.hidden = a.farming; after.hidden = !a.farming; after.setAttribute("aria-pressed", !!(a.farming && a.bot.enough));
      go.textContent = a.farming ? "Stop" : "Start farming"; go.className = `n-button n-large ${a.farming ? "n-stop" : "n-go"}`;
      tell();
    } };
  };

  /* --- what every run brought --------------------------------------------------------------------------------------------- */
  /* Before the runs of this page there is the real night from further down on it, and one like it for the second account.
     Times count from the midnight before the runs of this page. */
  const past = { period: "hours", whose: 0 }, began = 81_900 - DAY;
  const before = () => [[accounts[0], 1, 0], [accounts[1], 0.42, 600]].filter(([a]) => a).map(([a, share, late]) => ({ account: a, start: began + late, end: began + late + NIGHT.end, reason: "Reached the time limit.",
    battles: NIGHT.battles.filter((_, k) => share === 1 || k % 6).map(b => [began + late + b[0] + b[1], Math.round(b[4] * share), Math.round(b[5] * share)]), walls: NIGHT.walls.map(([t]) => [began + late + t, share === 1 ? 1 : 3, share === 1 ? 3_200_000 : 1_500_000]) }));
  const runs = () => [...before(), ...accounts.flatMap(a => [...a.runs, ...(a.bot ? [a.run()] : [])])].filter(r => !past.whose || r.account.number === past.whose).sort((a, b) => a.start - b.start);
  const zero = NIGHT.zero - 81_900 + DAY, date = t => new Date((zero + t) * 1000).toLocaleDateString("en-US", { month: "short", day: "numeric", timeZone: "UTC" });
  const hour = t => { const s = (t % DAY + DAY) % DAY, h = Math.floor(s / 3600); return `${h % 12 || 12}:${String(Math.floor(s / 60) % 60).padStart(2, "0")} ${h < 12 ? "AM" : "PM"}`; }, hourOf = t => hour(t).replace(":00", "");
  const sums = (list, a = -Infinity, b = Infinity) => {
    const s = { gold: 0, elixir: 0, dark: 0, attacks: 0, walls: 0, paid: 0, seconds: 0 };
    for (const r of list) {
      for (const [t, g, e, d = 0] of r.battles) if (t >= a && t < b) { s.gold += g; s.elixir += e; s.dark += d; s.attacks++; }
      for (const [t, n, paid] of r.walls) if (t >= a && t < b) { s.walls += n; s.paid += paid; }
      s.seconds += Math.max(0, Math.min(r.end, b) - Math.max(r.start, a));
    }
    return { ...s, rate: s.seconds ? (s.gold + s.elixir) / s.seconds * 3600 : 0 };
  };
  const latest = () => Math.max(...accounts.map(a => a.player.clock));
  /* What the bot did for each account, in the same words as in the app (story.py). In this copy there are only walls to buy. */
  const length = seconds => { const m = Math.round(seconds / 60), h = Math.floor(m / 60); return [h && some(h, "hour", "hours"), (m % 60 || !h) && some(m % 60, "minute", "minutes")].filter(Boolean).join(" and "); };
  const story = (a, own, from) => {
    const s = sums(own, from), last = own.at(-1);
    return s.attacks ? [`${some(s.attacks, "attack", "attacks")} in ${length(s.seconds)} brought ${amount(s.gold)} gold${s.dark ? "," : " and"} ${amount(s.elixir)} elixir${s.dark ? ` and ${amount(s.dark)} dark elixir` : ""}.`,
      s.walls ? `It bought ${some(s.walls, "wall", "walls")} for ${amount(s.paid)}.` : "It bought nothing.", a.farming ? "It is farming now." : `It ended on ${date(last.end)}, ${hour(last.end)}: ${last.reason}`].join(" ")
      : a.farming ? "It has just begun." : "It did not farm in this time.";
  };
  const report = () => {
    const from = latest() - DAY;
    return accounts.map(a => [a, [...before(), ...a.runs, ...(a.bot ? [a.run()] : [])].filter(r => r.account === a && r.end >= from)]).filter(([, own]) => own.length)
      .map(([a, own]) => `${a.name}\n${story(a, own, from)}`).join("\n\n") || "Nothing has been farmed in the last 24 hours.";
  };
  const whose = again => {
    const select = named(make("select", { className: "n-whose" }, make("option", { value: 0, textContent: "All accounts" }), ...accounts.map(a => make("option", { value: a.number, textContent: a.name }))), { "aria-label": "Whose numbers" });
    select.value = past.whose;
    select.addEventListener("change", () => { past.whose = +select.value; again(); });
    return select;
  };
  const legend = () => make("span", { className: "n-legend" }, ...["Gold", "Elixir"].map(name => make("span", {}, make("i", { className: name[0].toLowerCase() }), name)));
  const table = (label, titles) => { const rows = make("tbody"), box = named(make("div", { className: "n-runs", tabIndex: 0 }, make("table", {}, make("thead", {}, make("tr", {}, ...titles.map(text => make("th", { scope: "col", textContent: text })))), rows)), { role: "region", "aria-label": label });
    return { box, tell: list => rows.replaceChildren(...list.map(cells => make("tr", {}, ...cells.map(text => make("td", { textContent: text }))))) }; };
  const once = (key, act) => { let last; return () => { const now = key(); if (now !== last) { last = now; act(); } }; };      // only when a number has changed
  const key = () => [past.period, past.whose, ...accounts.map(a => [a.battles.length, a.walls.length, a.farming, a.runs.length]), Math.floor(latest() / 60)].join();

  const HISTORY = () => {
    const pick = named(make("div", { className: "n-choice" }, ...[["hours", "24 hours"], ["week", "7 days"]].map(([value, text]) => {
      const input = make("input", { type: "radio", name: "period", value, checked: value === past.period });
      input.addEventListener("change", () => { past.period = value; refresh(); });
      return make("label", {}, input, make("span", { textContent: text }));
    })), { role: "radiogroup", "aria-label": "Show" });
    const made = figures([["gold", "Gold", "g"], ["elixir", "Elixir", "e"], ["dark", "Dark elixir", "d"], ["attacks", "Attacks"], ["walls", "Walls"], ["time", "Farmed for"], ["an_hour", "An hour", CYAN]]);
    const title = heading(""), bars = named(make("div", { className: "n-bars" }), { role: "img" }), about = says(""), all = table("All runs", ["Account", "Started", "Farmed for", "Attacks", "Gold", "Elixir", "Dark", "Walls", "An hour", "How it ended"]);
    const words = make("div", { className: "n-story" });
    const tell = once(key, () => {
      const list = runs(), hours = past.period === "hours", step = hours ? 3600 : DAY, last = Math.floor(latest() / step) * step, edges = Array.from({ length: hours ? 25 : 8 }, (_, k) => last + step * (k + 2 - (hours ? 25 : 8)));
      const slots = edges.slice(0, -1).map((a, k) => ({ a, b: edges[k + 1], ...sums(list, a, edges[k + 1]) })), all_of = sums(list, edges[0]);
      const most = Math.max(1e6, ...slots.map(s => s.gold + s.elixir)), grid = [1e6, 2e6, 5e6, 1e7, 2e7, 5e7, 1e8, 2e8, 5e8, 1e9].find(n => most / n <= 5) ?? 1e9, top = Math.ceil(most / grid) * grid;
      made.tell({ gold: fmt(all_of.gold), elixir: fmt(all_of.elixir), dark: fmt(all_of.dark), attacks: fmt(all_of.attacks), walls: fmt(all_of.walls), time: lasted(all_of.seconds), an_hour: short(all_of.rate) });
      words.replaceChildren(...accounts.map(a => [a, list.filter(r => r.account === a && r.end >= edges[0])]).filter(([, own]) => own.length).map(([a, own]) => make("p", {}, make("b", { textContent: a.name }), ` ${story(a, own, edges[0])}`)));
      title.textContent = `Loot of each ${hours ? "hour" : "day"}, in millions`;
      const about_it = s => `${hours ? `${hourOf(s.a)} to ${hourOf(s.b)}` : date(s.a)}: ${s.attacks ? `${some(s.attacks, "attack", "attacks")}, ${fmt(s.gold)} gold${s.dark ? "," : " and"} ${fmt(s.elixir)} elixir${s.dark ? ` and ${fmt(s.dark)} dark elixir` : ""}` : "no attack"}`;
      const marks = Array.from({ length: Math.round(top / grid) + 1 }, (_, k) => { const line = make("i", { textContent: fmt(k * grid / 1e6) }); line.style.bottom = `${k * grid / top * 100}%`; return line; });
      bars.replaceChildren(make("div", { className: "n-grid" }, ...marks), ...slots.map((s, k) => {
        const part = (n, name) => { const el = make("b", { className: name }); el.style.height = `${n / top * 100}%`; return n ? el : null; };
        const bar = make("div", { className: "n-bar" }, part(s.elixir, "e"), part(s.gold, "g"), make("small", { textContent: hours ? k % 3 === 2 ? hourOf(s.a) : "" : date(s.a) }));
        bar.addEventListener("pointerenter", () => { about.textContent = about_it(s); });
        return bar;
      }));
      bars.setAttribute("aria-label", slots.filter(s => s.attacks).map(about_it).join(". "));
      if (!about.textContent || !bars.matches(":hover")) about.textContent = about_it(slots.reduce((a, s) => s.gold + s.elixir > a.gold + a.elixir ? s : a));
      all.tell([...list].reverse().filter(r => r.end >= edges[0]).map(r => { const s = sums([r]); return [r.account.name, `${date(r.start)}, ${hour(r.start)}`, lasted(s.seconds), fmt(s.attacks), fmt(s.gold), fmt(s.elixir), s.dark ? fmt(s.dark) : "", fmt(s.walls), short(s.rate), r.reason]; }));
    });
    return { children: [head("History", "What the last hours, days and runs have brought.", whose(refresh), pick), plate("m", made.box), plate("", heading("In words"), words), plate(CYAN, make("div", { className: "n-top" }, title, legend()), bars, about), plate("", heading("Runs"), all.box)], tell };
  };

  const LIFETIME = () => {
    const since = tag(""), ever = make("p", { className: "n-ever" }), share = named(make("div", { className: "n-share" }, make("i"), make("i")), { "aria-hidden": "true" }), kinds = make("p", { className: "n-kinds" }), made = figures([["attacks", "Attacks"], ["walls", "Walls"], ["time", "Farmed for"], ["each", "An attack"], ["an_hour", "An hour", CYAN]]);
    const curve = named(make("div", { className: "n-bars n-curve" }), { role: "img" }), records = make("dl", { className: "n-records" }), all = table("Your accounts", ["Account", "Attacks", "Gold", "Elixir", "Dark", "Walls", "Farmed for", "An hour", "Last open"]);
    const tell = once(key, () => {
      const list = runs(), s = sums(list), loot = s.gold + s.elixir, battles = list.flatMap(r => r.battles).sort((a, b) => a[0] - b[0]);
      if (!battles.length) { ever.textContent = "0"; since.textContent = "Loot"; for (const el of [kinds, curve, records]) el.replaceChildren(); made.tell({ attacks: "0", walls: "0", time: "0:00:00", each: "0", an_hour: "0" }); all.tell([]); return; }
      const from = list[0].start, to = Math.max(...list.map(r => r.end)), most = (pairs, name) => { const by = new Map(); for (const [k, n] of pairs) by.set(k, (by.get(k) || 0) + n); return [...by].reduce((a, b) => b[1] > a[1] ? b : a, [0, 0]); };
      const day = t => Math.floor(t / DAY) * DAY, hours = t => Math.floor(t / 3600) * 3600, when = t => `${date(t)}, ${hour(t)}`;
      since.textContent = `Loot since ${date(from)}`; ever.textContent = fmt(loot);
      share.firstChild.style.width = `${s.gold / loot * 100}%`;
      kinds.replaceChildren(make("span", { className: "g", textContent: `${fmt(s.gold)} gold` }), make("span", { className: "e", textContent: `${fmt(s.elixir)} elixir` }));
      made.tell({ attacks: fmt(s.attacks), walls: fmt(s.walls), time: lasted(s.seconds), each: amount(loot / s.attacks), an_hour: short(s.rate) });
      const attack = battles.reduce((a, b) => b[1] + b[2] > a[1] + a[2] ? b : a), best = most(battles.map(([t, g, e]) => [hours(t), g + e])), today = most(battles.map(([t, g, e]) => [day(t), g + e])), walls = most(list.flatMap(r => r.walls).map(([t, n]) => [day(t), n])), long = list.reduce((a, r) => r.end - r.start > a.end - a.start ? r : a);
      records.replaceChildren(...[["Best attack", when(attack[0]), short(attack[1] + attack[2])], ["Best hour", `${date(best[0])}, ${hourOf(best[0])} to ${hourOf(best[0] + 3600)}`, short(best[1])], ["Best day", date(today[0]), short(today[1])],
        ...(walls[1] ? [["Most walls in a day", date(walls[0]), fmt(walls[1])]] : []), ["Longest run", when(long.start), lasted(long.end - long.start)], ["Dark elixir", "Since version 2.4", short(s.dark)]].map(([name, at, value]) => make("div", {}, make("dt", {}, name, make("small", { textContent: at })), make("dd", { textContent: value }))));
      const grid = [1e8, 2e8, 5e8].find(n => loot / n <= 5) ?? 1e9, top = Math.ceil(loot / grid) * grid, steps = 200, line = [];
      for (let k = 0, n = 0, g = 0, e = 0; k <= steps; k++) { const t = from + (to - from) * k / steps; while (n < battles.length && battles[n][0] <= t) { g += battles[n][1]; e += battles[n++][2]; } line.push([k / steps * 600, 150 - g / top * 150, 150 - (g + e) / top * 150]); }
      const path = k => line.map(p => `${p[0].toFixed(1)},${p[k].toFixed(1)}`).join("L"), back = [...line].reverse().map(p => `${p[0].toFixed(1)},${p[1].toFixed(1)}`).join("L");
      curve.innerHTML = `<svg viewBox="0 0 600 150" preserveAspectRatio="none" aria-hidden="true"><path class="g" d="M${path(1)}L600,150L0,150Z"/><path class="e" d="M${path(2)}L${back}Z"/><path class="g edge" d="M${path(1)}"/><path class="e edge" d="M${path(2)}"/></svg>`;
      curve.prepend(make("div", { className: "n-grid" }, ...Array.from({ length: Math.round(top / grid) + 1 }, (_, k) => { const el = make("i", { textContent: fmt(k * grid / 1e6) }); el.style.bottom = `${k * grid / top * 100}%`; return el; })));
      const every = to - from > 1.5 * DAY ? 43_200 : 21_600;
      for (let t = Math.ceil(from / every) * every; t < to; t += every) { const part = (t - from) / (to - from); if (part > 0.04 && part < 0.96) { const el = make("small", { textContent: t % DAY ? hourOf(t) : date(t) }); el.style.left = `${part * 100}%`; curve.append(el); } }
      curve.setAttribute("aria-label", `The loot grew to ${amount(s.gold)} gold and ${amount(s.elixir)} elixir from ${when(from)} to ${when(to)}.`);
      all.tell(accounts.map(a => [a, list.filter(r => r.account === a)]).filter(([, own]) => own.length).map(([a, own]) => { const o = sums(own); return [a.title, fmt(o.attacks), fmt(o.gold), fmt(o.elixir), o.dark ? fmt(o.dark) : "", fmt(o.walls), lasted(o.seconds), short(o.rate), date(Math.max(...own.map(r => r.end)))]; }));
    });
    return { children: [head("Lifetime", "Everything since your first run.", whose(refresh)), plate("m", make("div", { className: "n-total" }, make("div", {}, since, ever, share, kinds), made.box)),
      make("div", { className: "n-middle" }, plate(CYAN, make("div", { className: "n-top" }, heading("All loot so far, in millions"), legend()), curve), plate("g", heading("Records"), records)), plate("", heading("Accounts"), all.box)], tell };
  };

  /* The reports: what the app writes into a channel, with the numbers of the first account. */
  const REPORTS = () => {
    const report = make("div", { className: "n-report" }), a = accounts[0];
    const tell = () => {
      const bot = a.bot || { gold: 34_250_000, elixir: 35_810_000, dark: 231_400, attacks: 33, skipped: 45, walls: 6, seconds: 0 }, [gold, elixir] = a.bot ? a.player.game.stored : [17_600_000, 18_100_000], news = a.news || { text: "Battle 33 over: 1,240,000 gold, 1,185,000 elixir, 7,150 dark elixir, bonus included.", at: -120 };
      const ago = Math.floor((bot.seconds - news.at) / 60), line = (...parts) => make("p", {}, ...parts), much = n => make("b", { textContent: fmt(n) });
      report.classList.toggle("n-over", !!a.bot && !a.farming);
      report.replaceChildren(make("strong", { textContent: `Level ${a.level}: ${a.bot && !a.farming ? "stopped" : "farming"}` }), line(much(bot.gold), " gold"), line(much(bot.elixir), " elixir"), ...(bot.dark ? [line(much(bot.dark), " dark elixir")] : []),
        line([some(bot.attacks, "attack", "attacks"), some(bot.skipped, "base skipped", "bases skipped"), some(bot.walls, "wall upgraded", "walls upgraded")].join(", ")),
        ...(a.bot && bot.seconds < 600 ? [] : [line(`Loot an hour: ${amount((bot.gold + bot.elixir) / (a.bot ? bot.seconds : 4800) * 3600)}`)]),
        line(`In your storages: ${fmt(gold)} gold, ${fmt(elixir)} elixir`), make("p", { className: "n-news", textContent: `${ago < 1 ? "just now" : ago === 1 ? "a minute ago" : `${ago} minutes ago`}: ${news.text}` }),
        make("small", { textContent: `Night Raider ${VERSION}, started today at ${hour(a.player.began ?? 81_900)}` }));
    };
    return { children: [head("Reports", "The bot tells you on your phone how it is doing."), make("div", { className: "n-both" },
      make("div", {}, plate(CYAN, heading("Reports in Discord"), says("The bot can write into a channel of your own Discord server."), make("ol", { className: "n-steps" }, ...["In Discord, open the settings of a channel: the gear beside its name.", "Choose “Integrations”, then “Webhooks”, then “New Webhook”.", "Press “Copy Webhook URL” and paste it into the app."].map(text => make("li", { textContent: text }))),
        says("Whoever has this address can write into that channel. The app keeps it on your PC and gives it to nobody but Discord. Without an address, nothing is sent."), make("hr"), heading("Which accounts"),
        ...accounts.map(one => make("label", { className: "n-turn" }, field(page, "reports", () => [one], `Reports of ${one.name}`), make("span", { textContent: one.name }))))),
      make("div", {}, plate("", heading("What you get"), says("One message for each account that keeps itself up to date while the bot farms:"), report, says("And a new one, which your phone announces, when the bot has reached a limit, when a problem does not go away, or when the game window is minimized or closed."))))], tell };
  };

  /* What the player writes on their phone (phone.py). It goes through a service there, and only through this page here. */
  const VERBS = { start: "start go farm resume continue", stop: "stop end pause halt", status: "status how numbers loot info", report: "report summary", update: "update install version", help: "help" };
  const HELP = "You can write:\nstatus: how all accounts are doing\nstart: farm in all of them\nstop: stop after the battle that is on\nstop now: stop at once\nreport: what they did in the last 24 hours\nupdate: install the newest version\n\nWith a number or a name, it is only for that account, like “stop 2”.";
  const PRESSED = [["Status", "status"], ["Stop after battle", "stop"], ["Start", "start"]], WORDS = [["status", "How all accounts are doing."], ["start", "Farm in all of them."],
    ["stop", "Stop after the battle that is on."], ["stop now", "Stop at once."], ["stop 2", "Only the second account. Its name works, too."], ["report", "What each account did in the last 24 hours."], ["update", "Install the newest version between two battles."]];
  const chat = [];
  const DOES = {
    start: a => a.farming ? `${a.does}.` : (a.start(), a.said(clockOf(a), "Your phone says: start."), "Starts now."),
    stop: a => !a.farming ? `${a.does}.` : (a.said(clockOf(a), "Your phone says: stop after this battle."), a.bot.enough = true, "Stops after the battle that is on."),
    now: a => !a.farming ? `${a.does}.` : (a.said(clockOf(a), "Your phone says: stop now."), a.player.stop(), "Stops now."),
    status: a => {
      const { attacks, gold, elixir, walls, an_hour } = a.results, ends = a.ends, does = a.farming ? a.does : attacks ? `${a.does}. ${a.period}` : a.does;
      const brought = attacks ? [some(attacks, "attack", "attacks"), `${amount(gold + elixir)} loot`, ...walls ? [some(walls, "wall", "walls")] : [], ...a.farming && an_hour ? [`${amount(an_hour)} an hour`] : []].join(", ") : "";
      return [does + (brought ? `${a.farming ? "," : ":"} ${brought}` : ""), a.toGo, ends && `${ends[1]} left`]
        .filter(Boolean).map(line => `${line}.`).join("\n");
    },
  };
  const clockOf = a => { const s = Math.floor(a.player.clock) % DAY; return [s / 3600, s / 60 % 60, s % 60].map(n => String(Math.floor(n)).padStart(2, "0")).join(":"); };
  const obey = text => {
    const said = text.toLowerCase().match(/[\p{L}\p{N}_]+/gu) || [], verbs = Object.keys(VERBS).filter(verb => said.some(word => VERBS[verb].split(" ").includes(word))), places = said.filter(word => /^\d+$/.test(word)).map(Number);
    if (verbs.length !== 1 || verbs[0] === "help") return HELP;
    if (verbs[0] === "update") return NEWEST;
    if (verbs[0] === "report") return report();
    const all = accounts.map((a, n) => [n + 1, a]), meant = all.filter(([n, a]) => places.includes(n) || said.includes(a.name.toLowerCase())), chosen = meant.length ? meant : places.length ? [] : all;
    const does = DOES[verbs[0] === "stop" && said.includes("now") ? "now" : verbs[0]];
    return chosen.map(([n, a]) => `${n}. ${a.title}\n${does(a)}`).join("\n\n") || `There is no such account. ${accounts.length} ${accounts.length === 1 ? "is" : "are"} open now.`;
  };
  const PHONE = () => {
    const talk = named(make("div", { className: "n-chat", tabIndex: 0 }), { role: "log", "aria-label": "Messages on the phone" });
    const input = named(make("input", { type: "text", autocomplete: "off", maxLength: 200, placeholder: "status" }), { "aria-label": "Write to the app" });
    const show = () => {
      talk.replaceChildren(...chat.slice(-12).map(([text, mine]) => mine ? make("p", { className: "n-mine", textContent: text }) : make("div", { className: "n-answer" }, make("strong", { textContent: "Night Raider" }), make("p", { textContent: text }))));
      if (!chat.length) talk.append(make("p", { className: "n-empty", textContent: "Write “status”, or press one of the buttons." }));
      talk.scrollTop = talk.scrollHeight;
    };
    const write = text => {
      if (!(text = text.trim())) return;
      chat.push([text, true], [obey(text), false]);
      input.value = ""; show(); refresh();
    };
    const form = make("form", { className: "n-say" }, input, make("button", { type: "submit", className: "n-button", textContent: "Send" }));
    form.addEventListener("submit", e => { e.preventDefault(); write(input.value); });
    show();
    return { children: [head("Phone", "Start and stop your accounts from anywhere."), make("div", { className: "n-both" },
      make("div", {}, plate(CYAN, heading("Control from your phone"), make("ol", { className: "n-steps" }, ...["Turn it on in the app, and scan the code that it shows with your phone. It opens a page of ntfy.sh, a free service that passes on short messages.", "Press “Subscribe” there. With the free app ntfy, your phone also announces what the bots tell you.", "Write “status”. Below the answer are buttons to start and to stop."].map(text => make("li", { textContent: text })))),
        plate("", heading("What you can write"), make("dl", { className: "n-words" }, ...WORDS.flatMap(([word, means]) => [make("dt", { textContent: word }), make("dd", { textContent: means })])),
          says("The app also writes by itself when a bot has stopped or needs you.")),
        plate("", heading("Who else can see it"), says("Whoever has your link can read the messages and write all of the above, but nothing else: no settings and no upgrades. After “New link”, the old one does nothing any more."))),
      make("div", {}, plate("m", heading("Try it here"), says("On this page nothing is sent anywhere: the made-up accounts do what you write."), talk, make("div", { className: "n-press" }, ...PRESSED.map(([text, word]) => button(text, () => write(word)))), form)))] };
  };

  /* The browser of other devices (online.py, anywhere.py): this copy has nothing to open there. */
  const WEB = () => ({ children: [head("Web", "Your accounts in the browser of any other device."), make("div", { className: "n-both" },
    make("div", {}, plate(CYAN, heading("Night Raider in the browser"), make("ol", { className: "n-steps" }, ...["Turn it on in the app, and scan the code that it shows with your other device, or send yourself the link.",
      "That browser remembers it. Close the page and come back whenever you like.", "The link changes when the PC starts again. Then take the new one from here."].map(text => make("li", { textContent: text }))), says("In this copy nothing is turned on: there is no PC behind it."))),
    make("div", {}, plate("m", heading("What you can do there"), make("dl", { className: "n-words" }, ...[["See", "The game as it looks now, the numbers, the storages and the log."], ["Start", "Farm in the home village or in the Builder Base."], ["Stop", "At once, or after the battle that is on."],
      ["Set", "Every setting of each account."], ["Update", "Install the newest version between two battles."]].flatMap(([word, means]) => [make("dt", { textContent: word }), make("dd", { textContent: means })]))),
      plate("", heading("Who else can see it"), says("Whoever has the link can do all of the above. Do not post it anywhere. Without the key in the link, the page shows nothing. After “New key”, the old link does nothing any more."))))] });

  /* New versions (about.py, update.py): this page has always the newest one. */
  const NEWEST = `${VERSION} is the newest version.`;
  let versions = `This is version ${VERSION}. A new one comes straight from the public source code of the app.`, byItself = false;
  const APP = () => {
    const said = make("p", { className: "n-now", textContent: versions }), turn = named(make("input", { type: "checkbox", className: "n-switch", checked: byItself }), { role: "switch", "aria-label": "Install new versions by itself" });
    said.setAttribute("role", "status");
    turn.addEventListener("change", () => { byItself = turn.checked; });
    return { children: [head("App", `Night Raider ${VERSION}, free and open source.`), make("div", { className: "n-both" },
    make("div", {}, plate("", heading("Good to know"), ...["Supercell can permanently ban accounts that use bots, and this one does not hide. Use an account you can afford to lose.",
      "The game must be in English. Its windows can have any shape and be behind others. While one is minimized, the bot in it waits.",
      "It farms in up to four windows at once, one for each account. While you play in one of them, the bots in the others wait.",
      "The log folder has a table of all your attacks (attacks.csv), and a picture of the screen if the bot stops where it should not."].map(says), make("div", {}, button("Open log folder", () => folder())))),
    make("div", {}, plate(CYAN, heading("New versions"), said, says("It is installed between two battles. Then all accounts go on farming for the rest of their time."),
      make("div", {}, button("Look for a new version", () => { said.textContent = versions = NEWEST; })), make("label", { className: "n-turn" }, turn, make("span", { textContent: "Install new versions by itself" }))),
      plate("", heading("Accounts that the app knows"), says("Each one keeps its settings, also while it is not open. Forget those that you do not need."), ...accounts.map(a => make("p", { className: "n-known" }, make("b", { textContent: a.name }), ` level ${a.level}, open now`)))))] };
  };

  /* --- the clock that all of them share ---------------------------------------------------------------------------------- */
  const step = dt => {
    let ended = false;
    for (const a of accounts) { const on = a.farming; a.player.step(dt); ended ||= on && !a.farming; }
    together();
    if (ended) refresh();
  };
  const together = () => {                             // one of them has jumped ahead, so the others follow
    const now = latest();
    for (const { player } of accounts) if (now - player.clock > 1) { if (player.running) player.skip(p => p.clock >= now); if (now - player.clock > 1) player.clock = now; }
  };
  const ahead = minutes => { for (const { player } of accounts) if (player.running) player.ahead(minutes); together(); fit(); refresh(); };
  const draw = () => { for (const a of accounts) if (a.canvas.isConnected) a.player.game.draw(); };

  const add = own => { const now = accounts.length ? latest() : null, a = new Account(own); if (now) a.player.clock = now; accounts.push(a); buildWays(); return a; };
  add({ min_gold: 700_000, min_elixir: 700_000, deploy: "all_sides", heroes: true, lab: true, max_attacks: 0, max_minutes: 480, resume_minutes: 1 });
  add({ walls_keep: 200_000, max_attacks: 0, max_minutes: 360, daily: true, daily_stop: true });
  /* Both have farmed for a while before the page was opened. */
  accounts.forEach((a, of) => {
    const end = a.player.clock - 65 - 20 * of, part = (k, by) => ((k + 1) * by + of * 389) % 997 / 997, battles = [];
    for (let at = end - 3_300, k = 0; at < end; at += 72 + 60 * part(k++, 577)) battles.push([Math.round(at), Math.round((of ? 480 : 820) * 1e3 + part(k, 353) * (of ? 8e5 : 12e5)), Math.round((of ? 390 : 700) * 1e3 + part(k, 769) * (of ? 8e5 : 12e5)), Math.round(4e3 + part(k, 211) * 7e3)]);
    a.runs.push({ account: a, battles, walls: battles.filter((_, k) => k % 6 === 4).map(([at]) => [at + 9, 4 - of, (4 - of) * 500_000]), start: battles[0][0] - 40, end, reason: "You pressed Stop." });
  });
  const put = change => {                              // from other parts of the page: the settings of all accounts
    for (const a of accounts) Object.assign(a.cfg, change);
    changed();
    open("All settings");
    const cells = Object.keys(change).map(name => main.querySelector(`.n-all [name=${name}]`)).filter(Boolean);
    for (const cell of cells) cell.parentElement.classList.add("n-set");
    setTimeout(() => { for (const cell of cells) cell.parentElement.classList.remove("n-set"); }, 3500);
    return cells[0];
  };
  return { make, accounts, PAGES, STANDARD, MOST, put, open, add, step, ahead, draw, fit, refresh, build, page: () => page, tab: () => tab, current: () => page instanceof Account ? page : accounts[0], onFolder: act => { folder = act; } };
})();
