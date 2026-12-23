/* Reads what the app writes about its nights (log.txt or attacks.csv), and draws one of them. Nothing leaves the browser.
   A night: { zero, end, battles: [[seconds since zero, how long, gold offered, elixir offered, gold won, elixir won, 1 if a number was corrected, dark elixir won]],
   walls: [[seconds since zero, "g" or "e", price]], skipped, seen: [[gold, elixir, 1 if attacked]] (every base it looked at),
   stops: [[time, what the app said when it stopped]], events: [[seconds since zero, kind, words]] (what happened between the attacks), pace: [seconds from one attack to the next base, seconds for a skipped base] }. Times are those of the PC's clock, counted as if it stood in UTC. */
const Nights = (() => {
  const GAP = 3 * 3600, MOST = 5e6;                    // a longer pause begins a new night; and what no base has, unless an event triples the loot
  const num = text => Number(String(text).replace(/[,\s]/g, "")) || 0, commas = new Intl.NumberFormat("en-US"), fmt = n => commas.format(Math.round(n));
  /* An event can triple the loot, and the bonus comes on top. What is above that was read with digits too many. */
  const real = (won, offered) => { while (won > (offered ? 3 * offered + 1.5e6 : 3 * MOST)) won = Math.floor(won / 10); return won; };
  const battle = (t, took, gold, elixir, ...won) => { const [g, e] = [real(won[0], gold), real(won[1], elixir)]; return [t, took, gold, elixir, g, e, +(g !== won[0] || e !== won[1]), won[2] || 0]; };
  const moment = (y, mo, d, h, mi, s = 0) => Date.UTC(y, mo - 1, d, h, mi, s) / 1000;

  /* --- reading ------------------------------------------------------------------------------------------------------ */
  const EVENTS = [[/^The game is open on another device/, "The game was opened on another device"], [/^The game lost its connection/, "The connection was lost"],
    [/^The game cannot be played for a while/, "The game wanted a break, or there was maintenance"], [/ I try again in \d+ minutes/, "Something went wrong, and the app tried again"]];
  const log = text => {
    const found = { battles: [], walls: [], seen: [], stops: [], events: [], version: "" }, farms = {};
    for (const line of text.split(/\r?\n/)) {
      const m = /^(\d{4})-(\d\d)-(\d\d) (\d\d):(\d\d):(\d\d)\s+(?:\[(\d+)\] )?(.*)$/.exec(line);      // [2]: a second window of the game
      if (!m) continue;
      const t = moment(...m.slice(1, 7).map(Number)), farm = m[7] || "1", says = pattern => pattern.exec(m[8]);
      let k, { at, offer } = farms[farm] || { at: null, offer: [0, 0] };
      if (k = says(/^Attacking: ([\d,]+) gold, ([\d,]+) elixir/)) { at = t; offer = [num(k[1]), num(k[2])]; found.seen.push([t, ...offer, 1, farm]); }
      else if (k = says(/^Started, version ([\d.]+?)\.?$/)) {
        if (found.version && found.version !== k[1]) found.events.push([t, "version", `Version ${k[1].replace(/\.0$/, "")} of the app`]);
        found.version = k[1];
      }
      else if (says(/^I cannot read the loot, so I attack/)) { at = t; offer = [0, 0]; }
      else if (k = says(/^Battle \d+ over: ([\d,]+) gold, ([\d,]+) elixir(?:, ([\d,]+) dark)?/)) {
        const took = at !== null && t - at < 900 ? t - at : 0;
        found.battles.push(battle(t - took, took, ...(took ? offer : [0, 0]), num(k[1]), num(k[2]), num(k[3] || 0)));
        at = null;
      } else if (k = says(/^Upgraded (?:a|(\d+)) walls? for ([\d,]+) (gold|elixir)/)) found.walls.push(...Array(+k[1] || 1).fill([t, k[3][0], num(k[2]) / (+k[1] || 1)]));
      else if (k = says(/^Skipping: ([\d,]+) gold, ([\d,]+) elixir/)) found.seen.push([t, num(k[1]), num(k[2]), 0, farm]);
      else if (k = says(/^(.+?) Attacks: \d+\. Loot taken:/) || says(/^(The game window was closed\.|The game window is minimized\..*|Windows re(?:fused|turned) .*|Unexpected problem: .*)$/)) {
        found.stops.push([t, k[1]]);
        if (!/^Stopped by you/.test(k[1])) found.events.push([t, "stop", `It stopped: ${k[1]}`]);
      } else if (k = EVENTS.find(([pattern]) => pattern.test(m[8]))) found.events.push([t, "pause", k[1]]);
      farms[farm] = { at, offer };
    }
    return found;
  };
  const cells = (line, by) => [...line.matchAll(new RegExp(`(?:^|${by})(?:"((?:[^"]|"")*)"|([^${by}]*))`, "g"))].map(m => (m[1] ?? m[2] ?? "").replaceAll('""', '"').trim());
  const table = text => {
    const lines = text.trim().split(/\r?\n/), by = (lines[0].match(/;/g) || []).length > (lines[0].match(/,/g) || []).length ? ";" : ",", head = cells(lines[0].toLowerCase(), by);
    const at = name => head.indexOf(name), battles = [];
    for (const line of lines.slice(1)) {
      const row = cells(line, by), m = /^(\d{4})-(\d\d)-(\d\d)[ T](\d\d):(\d\d)/.exec(row[at("time")] || "");
      if (!m) continue;
      const took = num(row[at("seconds")]);
      battles.push(battle(moment(...m.slice(1, 6).map(Number)) - took, took, ...["gold offered", "elixir offered", "gold won", "elixir won", "dark elixir won"].map(n => num(row[at(n)]))));
    }
    return { battles, walls: [], seen: battles.filter(b => b[2] + b[3]).map(b => [b[0], b[2], b[3], 1]), stops: [], events: [], version: "" };
  };
  const mean = (list, other) => list.length ? list.reduce((a, b) => a + b, 0) / list.length : other;
  /* Seconds from an attack to the next base, and from a skipped base to the next one: in the same window of the game. */
  const pace = seen => {
    const waits = [...new Set(seen.map(b => b[4]))].flatMap(farm => seen.filter(b => b[4] === farm).map((b, k, own) => k ? [own[k - 1][3], b[0] - own[k - 1][0]] : [2, 0]));
    return [[1, 300, 115], [0, 60, 6]].map(([taken, most, other]) => mean(waits.filter(([kind, s]) => kind === taken && s < most).map(w => w[1]), other));
  };
  /* All nights in a file, the newest first. */
  const read = text => {
    text = text.replace(/^\uFEFF/, "");
    const { battles, walls, seen, stops, events, version } = /^"?time"?[,;]/i.test(text) ? table(text) : log(text), nights = [];
    battles.sort((a, b) => a[0] - b[0]);
    for (const b of battles) {
      const last = nights.at(-1), end = b[0] + b[1];
      if (last && b[0] - last.end < GAP) { last.battles.push(b); last.end = Math.max(last.end, end); } else nights.push({ zero: b[0], end, battles: [b], walls: [], seen: [], stops: [], events: [] });
    }
    const home = t => nights.findLast(n => t >= n.zero - 1800 && t < n.end + GAP);
    for (const w of walls) home(w[0])?.walls.push(w);
    for (const b of seen) home(b[0])?.seen.push(b);
    for (const s of stops) home(s[0])?.stops.push(s);
    for (const e of events) home(e[0])?.events.push(e);
    for (const n of nights) {
      const wrong = b => b[1] > MOST || b[2] > MOST;       // now and then the app reads a number with a digit too many
      if (n.seen.length > 10 && n.seen.filter(wrong).length < 3) {
        n.seen = n.seen.filter(b => !wrong(b));
        for (const b of n.battles) if (b[2] > MOST || b[3] > MOST) b[2] = b[3] = 0;
      }
      n.skipped = n.seen.filter(b => !b[3]).length;
      n.pace = pace(n.seen);
      n.events = n.events.map(([t, ...rest]) => [t - n.zero, ...rest]);
      n.seen = n.seen.map(b => b.slice(1, 4));
      n.battles = n.battles.map(([t, ...rest]) => [t - n.zero, ...rest]); n.walls = n.walls.map(([t, ...rest]) => [t - n.zero, ...rest]); n.end -= n.zero; }
    if (nights.length) nights.at(-1).version = version;       // of the app, as last seen in the log
    return nights.reverse();
  };

  /* --- numbers and words -------------------------------------------------------------------------------------------- */
  const amount = (n, digits = 1) => n >= 1e9 ? `${+(n / 1e9).toFixed(2)} billion` : n >= 1e6 ? `${+(n / 1e6).toFixed(digits)} million` : fmt(n);
  const clock = t => { const m = Math.floor(t / 60) % 1440, h = Math.floor(m / 60); return `${h % 12 || 12}:${String(m % 60).padStart(2, "0")} ${h < 12 ? "AM" : "PM"}`; };
  const hour = t => { const m = Math.floor(t / 60) % 1440, h = Math.floor(m / 60); return m % 60 ? `${h % 12 || 12}:${String(m % 60).padStart(2, "0")}` : h === 0 ? "midnight" : h === 12 ? "noon" : `${h % 12} ${h < 12 ? "AM" : "PM"}`; };
  const span = s => { const m = Math.max(1, Math.round(s / 60)), h = Math.round(s / 1800) / 2; return m < 90 ? `${m} minute${m === 1 ? "" : "s"}` : `${h} hours`; };
  const facts = night => {
    const { battles, walls } = night, sum = k => battles.reduce((s, b) => s + b[k], 0), gold = sum(4), elixir = sum(5), dark = battles.reduce((s, b) => s + (b[7] || 0), 0), timed = battles.filter(b => b[1]);
    const length = Math.max(60, ...battles.map(b => b[0] + b[1] - battles[0][0])), spent = walls.reduce((s, w) => s + w[2], 0), same = walls.every(w => w[2] === walls[0][2]);
    return { gold, elixir, dark, attacks: battles.length, length, walls: walls.length, spent, price: same && walls.length ? walls[0][2] : 0, each: (gold + elixir) / battles.length,
      best: Math.max(...battles.map(b => b[4] + b[5])), rate: (gold + elixir) / length * 3600, took: timed.length ? timed.reduce((s, b) => s + b[1], 0) / timed.length : 0, skipped: night.skipped };
  };
  const day = t => new Date(t * 1000).toLocaleDateString("en-US", { month: "short", day: "numeric", timeZone: "UTC" });
  const name = night => `${day(night.zero)}, ${clock(night.zero + night.battles[0][0])} to ${clock(night.zero + night.end)}, ${night.battles.length} attack${night.battles.length === 1 ? "" : "s"}`;

  /* --- the picture -------------------------------------------------------------------------------------------------- */
  const svg = (tag, props, parent) => { const el = document.createElementNS("http://www.w3.org/2000/svg", tag); for (const [k, v] of Object.entries(props)) el.setAttribute(k, v); parent?.append(el); return el; };
  const first = (list, good) => list.find(good) ?? list.at(-1);
  const LINE = "rgba(243,237,255,.13)", AXIS = "rgba(243,237,255,.45)";

  /* Where everything stands in a picture of W x H: one bar for each attack while they have room, otherwise one for each stretch of time. */
  const plan = (night, W, H, narrow = false, left = 30, events = []) => {
    const { zero, battles, walls } = night, top = events.length ? 40 : 22, room = W - left - 4;
    let from = Math.floor((zero + battles[0][0]) / 300) * 300, to = Math.max(from + 600, Math.ceil((zero + Math.max(night.end, ...walls.map(w => w[0]))) / 300) * 300);
    const each = room / battles.length >= 5, step = 60 * first([5, 10, 15, 20, 30, 60, 120, 240], m => room * m * 60 / (to - from) >= (narrow ? 14 : 18));
    if (!each) { from = Math.floor(from / step) * step; to = Math.ceil(to / step) * step; }
    const X = t => left + room * (t - from) / (to - from), marks = [];
    if (each) battles.forEach(([t, took, , , g, e], n) => marks.push({ x: X(zero + t + took / 2), g, e, n, walls: 0 }));
    else for (let t = from; t < to; t += step) {
      const part = battles.filter(b => { const end = zero + b[0] + b[1]; return end >= t && end < t + step; });
      marks.push({ x: X(t + step / 2), t, g: part.reduce((s, b) => s + b[4], 0), e: part.reduce((s, b) => s + b[5], 0), count: part.length, walls: walls.filter(w => zero + w[0] >= t && zero + w[0] < t + step).length });
    }
    const wide = each ? Math.max(2, Math.min(12, X(from + 84) - X(from) - (narrow ? 0.6 : 2))) : Math.min(24, room * step / (to - from) - 2);

    /* walls stand below the bars, a few on top of each other; when there are many, a brick stands for several */
    const bricks = [], across = each ? 1 : Math.max(1, Math.floor((wide + 2) / 8)), piles = new Map();
    if (each) for (const [t] of walls) { const x = Math.round((X(zero + t) - left) / 8) * 8 + left; piles.set(x, (piles.get(x) || 0) + 1); }
    else for (const m of marks) if (m.walls) piles.set(m.x, m.walls);
    const per = Math.max(1, Math.ceil(Math.max(0, ...piles.values()) / across / 6)), rows = Math.max(0, ...[...piles.values()].map(n => Math.ceil(Math.ceil(n / per) / across)));
    const peak = Math.max(1, ...marks.map(m => m.g + m.e)) * 1.03, floor = H - 36 - 5.5 * rows, Y = n => top + (floor - top) * (1 - n / peak);
    for (const [x, count] of piles) for (let n = 0; n < Math.ceil(count / per); n++) bricks.push([x - across * 4 + 0.5 + 8 * (n % across), floor + 8 + 5.5 * Math.floor(n / across)]);

    const lines = [], texts = [], grid = first([1e4, 2e4, 5e4, 1e5, 2e5, 5e5, 1e6, 2e6, 5e6, 1e7, 2e7, 5e7, 1e8, 2e8], n => peak / n <= 5);
    for (let n = grid; n < peak; n += grid) { lines.push([left, Y(n), W, Y(n), LINE]); texts.push([0, Y(n) + 4, String(+(n / 1e6).toFixed(2)), "start"]); }
    lines.push([left, floor, W, floor, AXIS]);
    const tick = 60 * first([5, 10, 15, 30, 60, 120, 180, 360, 720, 1440], m => room * m * 60 / (to - from) >= (narrow ? 74 : 96));
    for (let t = Math.ceil(from / tick) * tick; t <= to; t += tick) { lines.push([X(t), floor, X(t), floor + 5, AXIS]); texts.push([Math.min(W - 24, Math.max(left + 8, X(t))), H - 8, hour(t), "middle"]); }
    for (const m of marks) {
      const x = m.x - wide / 2, a = floor - Y(m.g), b = floor - Y(m.e), r = Math.min(3, wide / 2), across = `h${wide - 2 * r}q${r} 0 ${r} ${r}`;
      m.bars = [];
      if (a > 0.5) m.bars.push([b > 1 ? `M${x} ${floor}v${-a}h${wide}v${a}z` : `M${x} ${floor}v${Math.min(0, r - a)}q0 ${-r} ${r} ${-r}${across}v${Math.max(0, a - r)}z`, "#c58a1a"]);
      if (b > r + 1.5) m.bars.push([`M${x} ${floor - a - 1.5}v${r + 1.5 - b}q0 ${-r} ${r} ${-r}${across}v${b - r - 1.5}z`, "#d964d0"]);
    }
    const best = marks.reduce((a, m) => m.g + m.e > a.g + a.e ? m : a);       // one bar gets its number
    if (each && marks.length > 3) texts.push([best.x, Y(best.g + best.e) - 7, String(+((best.g + best.e) / 1e6).toFixed(1)), "middle", true]);
    const what = each ? "attack" : step < 3600 ? `${step / 60} minutes` : step === 3600 ? "hour" : `${step / 3600} hours`;
    const signs = [];                                  // events that would stand on top of each other share one sign
    for (const [t, kind, words] of events) {
      const x = Math.min(W - 10, Math.max(left + 8, X(zero + t))), last = signs.at(-1);
      if (last && x - last.x < 15) { last.list.push([t, words]); if (kind === "version") last.kind = kind; } else signs.push({ x, kind, list: [[t, words]] });
    }
    return { marks, bricks, lines, texts, signs, floor, each, step, X, title: `Loot ${each ? "of each" : "per"} ${what}, in millions`, brick: per === 1 ? "Wall upgraded" : `${per} walls upgraded` };
  };

  const draw = (box, night, { say, title, brick, sign }) => {
    const W = box.clientWidth, narrow = W < 620, H = narrow ? 290 : 350, { zero, battles } = night;
    if (!W) return;
    const p = plan(night, W, H, narrow, 30, night.events), { marks, signs, each, step } = p;
    title.textContent = p.title;
    brick.textContent = p.brick;
    const root = svg("svg", { viewBox: `0 0 ${W} ${H}`, height: H, role: "img", tabindex: 0, "aria-label": `Bars for the gold and elixir of ${battles.length} attacks between ${clock(zero + battles[0][0])} and ${clock(zero + night.end)}. All numbers are in the table below. The arrow keys go from bar to bar.` });
    for (const [x1, y1, x2, y2, stroke] of p.lines) svg("line", { x1, y1, x2, y2, stroke }, root);
    for (const s of signs) svg("path", { d: `M${s.x} 21V${p.floor}`, stroke: "rgba(243,237,255,.3)", "stroke-dasharray": "2 5" }, root);
    for (const m of marks) { m.el = svg("g", {}, root); for (const [d, fill] of m.bars) svg("path", { d, fill }, m.el); }
    const later = [];                                  // what shows up only when its time has come: [x, element]
    for (const [x, y, text, anchor, strong] of p.texts) { const el = svg("text", { x, y, "text-anchor": anchor, ...(strong ? { class: "best" } : {}) }, root); el.textContent = text; if (strong) later.push([x, el]); }
    for (const [x, y] of p.bricks) later.push([x, svg("rect", { x, y, width: 7, height: 4, rx: 1, fill: "#f3edff" }, root)]);

    for (const s of signs) s.el = svg("path", { d: s.kind === "version" ? `M${s.x} 6l6 6-6 6-6-6z` : `M${s.x - 5} 7h3.500v10h-3.500zM${s.x + 1.5} 7h3.500v10h-3.500z`, fill: "#f3edff" }, root);
    sign.hidden = !signs.length;
    const now = svg("path", { stroke: "#ffc83d", "stroke-width": 1.5, visibility: "hidden" }, root);

    let picked = -1;
    const there = new Map();
    const show = k => {
      picked = k;
      there.clear();
      marks.forEach((m, n) => m.el.setAttribute("opacity", k < 0 || n === k ? 1 : 0.38));
      const m = marks[k];
      if (!m) say("Point at a bar or tap it to see its numbers.");
      else if (each) {
        const [t, took, og, oe, g, e] = battles[m.n];
        say(`${clock(zero + t)}${took ? `, ${took} seconds` : ""}: ${fmt(g)} gold and ${fmt(e)} elixir.${og + oe ? ` The base had ${fmt(og)} and ${fmt(oe)}.` : ""}`);
      } else say(`${clock(m.t)} to ${clock(m.t + step)}: ${m.count ? `${m.count} attack${m.count === 1 ? "" : "s"}, ${fmt(m.g)} gold and ${fmt(m.e)} elixir` : "no attack"}${m.walls ? `, ${m.walls} wall${m.walls === 1 ? "" : "s"}` : ""}.`);
    };
    const near = e => { const x = (e.clientX - root.getBoundingClientRect().left) * W / root.clientWidth; return marks.reduce((a, m, k) => Math.abs(m.x - x) < Math.abs(marks[a].x - x) ? k : a, 0); };
    const point = e => {                               // on the signs above the bars it tells what happened there
      const home = root.getBoundingClientRect(), x = (e.clientX - home.left) * W / root.clientWidth, s = e.clientY - home.top < 34 && signs.length ? signs.reduce((a, b) => Math.abs(b.x - x) < Math.abs(a.x - x) ? b : a) : null;
      if (!s || Math.abs(s.x - x) > 22) return show(near(e));
      show(-1);
      say(s.list.map(([t, words]) => `${clock(zero + t)}: ${words}.`).join(" "));
    };
    root.addEventListener("pointermove", point);
    root.addEventListener("pointerdown", point);
    root.addEventListener("pointerleave", e => { if (e.pointerType === "mouse") show(-1); });
    root.addEventListener("keydown", e => { const by = { ArrowRight: 1, ArrowLeft: -1 }[e.key]; if (by) { e.preventDefault(); show(Math.min(marks.length - 1, Math.max(0, picked + by))); } });
    box.replaceChildren(root);
    show(-1);
    const see = (el, on) => { if (there.get(el) !== on) { there.set(el, on); el.setAttribute("opacity", on ? 1 : 0.12); } };
    return t => {                                      // shows the night until t, or all of it
      const x = t === undefined ? Infinity : p.X(zero + t), half = each ? 0 : (p.X(step) - p.X(0)) / 2;
      for (const m of marks) see(m.el, m.x - half <= x);
      for (const [at, el] of later) see(el, at <= x + 4);
      for (const s of signs) see(s.el, s.x <= x + 4);
      now.setAttribute("visibility", t === undefined ? "hidden" : "visible");
      if (t !== undefined) now.setAttribute("d", `M${x.toFixed(1)} 21V${p.floor}`);
    };
  };
  /* All nights of a log side by side, the newest on the right. `pick` gets the place of a night in the list. */
  const compare = (box, nights, picked, { pick, say }) => {
    const list = nights.slice(0, 60).reverse(), W = box.clientWidth, H = 200, left = 36, top = 12, floor = H - 30, step = (W - left) / list.length, wide = Math.min(44, step - Math.min(10, Math.max(2, step * 0.25)));
    if (!W) return;
    const sums = list.map(n => { const f = facts(n); return { f, n, k: nights.indexOf(n) }; }), peak = Math.max(1, ...sums.map(({ f }) => f.gold + f.elixir)) * 1.04, Y = n => floor - (floor - top) * n / peak;
    const root = svg("svg", { viewBox: `0 0 ${W} ${H}`, height: H, role: "img", "aria-label": `Gold and elixir of ${list.length} nights. The field above has the same nights to choose from.` });
    const grid = first([1e5, 2e5, 5e5, 1e6, 2e6, 5e6, 1e7, 2e7, 5e7, 1e8, 2e8, 5e8, 1e9, 2e9], n => peak / n <= 4), every = Math.max(1, Math.ceil(68 / step - 0.5));      // the last date ends at the edge, so it needs a little more room
    const text = (x, y, words, anchor) => { svg("text", { x, y, "text-anchor": anchor }, root).textContent = words; };
    for (let n = grid; n < peak; n += grid) { svg("line", { x1: left, y1: Y(n), x2: W, y2: Y(n), stroke: LINE }, root); text(0, Y(n) + 4, String(+(n / 1e6).toFixed(2)), "start"); }
    svg("line", { x1: left, y1: floor, x2: W, y2: floor, stroke: AXIS }, root);
    const tell = s => say(s ? `${name(s.n)}: ${amount(s.f.gold)} gold and ${amount(s.f.elixir)} elixir` : "");
    sums.forEach((s, i) => {
      const x = left + step * (i + 0.5) - wide / 2, a = Math.max(0, floor - Y(s.f.gold)), b = floor - Y(s.f.elixir), g = svg("g", { class: "one", opacity: s.k === picked ? 1 : 0.5 }, root);
      svg("rect", { x: left + step * i, y: 0, width: step, height: H, fill: "transparent" }, g);
      svg("rect", { x, y: floor - a, width: wide, height: a, fill: "#c58a1a" }, g);
      svg("rect", { x, y: floor - a - b, width: wide, height: Math.max(0, b - 2), rx: Math.min(3, wide / 3), fill: "#d964d0" }, g);
      if ((list.length - 1 - i) % every === 0) text(Math.max(left + 20, Math.min(W - 20, x + wide / 2)), H - 9, day(s.n.zero), "middle");
      g.addEventListener("click", () => pick(s.k));
      g.addEventListener("pointerenter", () => tell(s));
      g.addEventListener("pointerleave", () => tell(sums.find(s => s.k === picked)));
    });
    box.replaceChildren(root);
    tell(sums.find(s => s.k === picked));
  };
  return { read, compare, plan, draw, facts, amount, clock, span, name, day, svg };
})();
