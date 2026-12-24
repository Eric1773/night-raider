/* The app, to try out: a made-up village, a small game, and a bot that plays it with the rules and the words of the real
   app. Six seconds of the game pass in one second here. */
const Demo = (() => {
  const { View } = World, N = 28, SPEED = 6, WALL_PRICE = 500_000, VERSION = "2.10.0";
  const HP = { hall: 6, gold: 4.5, elixir: 4.5, mine: 2, drop: 2, cannon: 3.2, tower: 2.8, crystal: 3.2, mortar: 3, hut: 1.2, camp: 2 };
  const HITS = { cannon: 0.75, tower: 0.7, crystal: 0.95, mortar: 0.45 };
  const TROOPS = {
    dragon: { hp: 7, hits: 0.95, pace: 3.3, range: 3.4, draw: World.dragon },
    balloon: { hp: 3.5, hits: 1.5, pace: 2.7, range: 0.7, draw: World.balloon },
    warden: { hp: 8, hits: 0.7, pace: 3, range: 4, draw: World.warden },
  };
  const LABELS = { home: "Your village", menu: "Battle menu", army: "Army screen", scout: "Looking at a base", battle: "In battle",
    results: "Battle results", lost: "Connection lost", blocked: "A message for you", loading: "Loading, or a screen I do not know" };
  const LOST_WAITS = [15, 60, 300];                    // seconds before it loads the game again, each time the connection is lost
  const rand = (a, b) => a + Math.random() * (b - a);
  const pick = list => list[Math.floor(Math.random() * list.length)];
  const commas = new Intl.NumberFormat("en-US"), fmt = n => commas.format(Math.round(n));
  const INK = "#120d20", GOLD = "#ffd052", PINK = "#ff9cf0";
  const edge = (side, k) => [[-1.4, k], [k, -1.4], [N + 1.4, k], [k, N + 1.4]][side];        // just outside the base

  class Stop extends Error {}

  /* --- the game --------------------------------------------------------------------------------------------------- */
  class Game {
    constructor(canvas, which = 0) {                   // `which`: each account has another village
      this.canvas = canvas;
      this.ctx = canvas.getContext("2d");
      this.stage = document.createElement("canvas");
      this.back = document.createElement("canvas");
      this.front = document.createElement("canvas");
      this.now = 0;
      this.reading = false;                            // show what the bot reads in the picture
      this.places = {};                                // of the buttons
      this.stored = [1_260_000, 1_480_000];
      this.home = this.village(World.LAYOUTS[which % World.LAYOUTS.length], [0, 0]);
      this.home.levels = this.home.walls.map(() => 0);
      this.clear();
      this.show("home", this.home);
      this.fit();
    }
    clear() { Object.assign(this, { troops: [], spells: [], sparks: [], texts: [], taps: [], bolts: [], shots: [], fog: 0, haze: 0, loot: null, cards: null, sides: [] }); }

    village(layout, loot) {
      const share = { gold: [], elixir: [], mine: [], drop: [] };
      const items = layout.items.map(([kind, i, j]) => {
        const n = World.size(kind), it = { kind, i, j, n, x: i + n / 2, y: j + n / 2, hp: HP[kind], max: HP[kind], loot: [0, 0] };
        share[kind]?.push(it);
        return it;
      });
      const deal = (list, which, amount) => list.forEach(it => { it.loot[which] = amount / list.length; });
      deal(share.gold, 0, loot[0] * 0.8); deal(share.mine, 0, loot[0] * 0.2);
      deal(share.elixir, 1, loot[1] * 0.8); deal(share.drop, 1, loot[1] * 0.2);
      return { items, walls: layout.walls, levels: null, tone: Math.floor(rand(0, 3)) };
    }
    meet() {                                          // the next base that the game shows
      const rich = Math.random() < 0.68, one = () => Math.round((rich ? rand(420, 1900) : rand(60, 390))) * 1000 + Math.floor(rand(0, 999));
      this.loot = [one(), rich && Math.random() < 0.2 ? Math.floor(rand(9e4, 3.6e5)) : one()];
      this.offered = [...this.loot];
      this.show("scout", this.village(World.turned(pick(World.LAYOUTS), Math.random() < 0.5, Math.random() < 0.5), this.loot));
      this.cards = { dragon: 10, balloon: 4, warden: 1, spell: 6 };
    }
    show(screen, base = this.base) {
      if (base !== this.base) this.dirty = true;
      this.screen = screen;
      this.base = base;
    }
    get percent() {
      const all = this.base.items.length;
      return Math.round(100 * this.base.items.filter(it => it.hp <= 0).length / all);
    }
    get taken() { return this.offered[0] + this.offered[1] - this.loot[0] - this.loot[1]; }
    get alive() { return this.troops.filter(t => t.hp > 0); }

    drop(kind, i, j) {
      this.cards[kind]--;
      const t = TROOPS[kind];
      this.troops.push({ ...t, kind, i, j, max: t.hp, face: 1, beat: rand(0, 1), at: this.now });
      this.tapAt(i, j);
    }
    cast(i, j, kind) {
      this.cards.spell--;
      this.spells.push({ i, j, kind, from: this.now, until: this.now + 3.4 });
      this.tapAt(i, j);
    }
    tapAt(i, j) { const [x, y] = this.view.at(i, j); this.taps.push({ x: x / this.w, y: y / this.h, at: this.now }); }
    tap(name) { const [x, y] = SPOTS[name]; this.taps.push({ x, y, at: this.now }); }

    /* One small step of the battle. */
    fight(dt) {
      const standing = this.base.items.filter(it => it.hp > 0);
      for (const t of this.alive) {
        if (!t.goal || t.goal.hp <= 0) {
          if (!standing.length) continue;
          const wanted = t.kind === "balloon" ? standing.filter(it => HITS[it.kind]) : [];
          const from = wanted.length ? wanted : standing;
          const crowd = it => this.troops.filter(o => o !== t && o.hp > 0 && o.goal === it).length;
          t.goal = from.reduce((best, it) => {
            const cost = Math.hypot(it.x - t.i, it.y - t.j) + crowd(it) * 1.1;
            return !best || cost < best[0] ? [cost, it] : best;
          }, null)[1];
        }
        const within = kind => this.spells.some(s => s.kind === kind && this.now < s.until && Math.hypot(s.i - t.i, s.j - t.j) < 5);
        const angry = within("rage"), dx = t.goal.x - t.i, dy = t.goal.y - t.j, d = Math.hypot(dx, dy);
        if (within("heal")) t.hp = Math.min(t.max, t.hp + dt * 1.6);
        if (Math.abs(dx - dy) > 0.3) t.face = dx - dy > 0 ? 1 : -1;
        for (const o of this.troops) if (o !== t && o.hp > 0) {        // room between the troops
          const ox = t.i - o.i, oy = t.j - o.j, od = Math.hypot(ox, oy) || 0.1;
          if (od < 2.6) { t.i += ox / od * dt * (2.7 - od); t.j += oy / od * dt * (2.7 - od); }
        }
        if (d > t.range) {
          const go = Math.min(d - t.range, t.pace * (angry ? 1.5 : 1) * dt);
          t.i += dx / d * go; t.j += dy / d * go;
        } else {
          this.hit(t.goal, t.hits * (angry ? 1.8 : 1) * dt);
          t.beat += dt * (angry ? 2.6 : 1.7);
          if (t.beat >= 1) { t.beat %= 1; this.strike(t); }
        }
      }
      for (const it of standing) if (HITS[it.kind] && it.hp > 0) {
        const near = this.alive.filter(t => Math.hypot(t.i - it.x, t.j - it.y) < 10);
        if (!near.length) continue;
        const t = near.reduce((a, b) => Math.hypot(a.i - it.x, a.j - it.y) < Math.hypot(b.i - it.x, b.j - it.y) ? a : b);
        t.hp -= HITS[it.kind] * dt;
        it.beat = (it.beat ?? rand(0, 1)) + dt * 1.8;
        if (it.beat >= 1) { it.beat %= 1; this.shots.push({ it, t, at: this.now }); }
        if (t.hp <= 0) this.puff(t.i, t.j, 1.6, "rgba(235,240,232,.8)", 7);
      }
      this.troops = this.alive;
    }
    hit(it, amount) {
      if (it.hp <= 0) return;
      const before = it.hp / it.max;
      it.hp -= amount;
      const part = before - Math.max(0, it.hp) / it.max;
      [0, 1].forEach(k => {
        const got = Math.min(this.loot[k], it.loot[k] * part);
        this.loot[k] -= got;
        it.won = (it.won || 0) + got;
        if (got && Math.random() < 0.25) this.puff(it.x, it.y, 1.2, k ? PINK : GOLD, 1, true);
      });
      if (it.kind === "gold" || it.kind === "elixir") this.dirty = true;
      if (it.hp <= 0) {
        this.dirty = true;
        this.changed = this.now;
        this.puff(it.x, it.y, 0.6, "rgba(214,204,180,.85)", 9);
        if (it.won > 9000) this.texts.push({ i: it.x, j: it.y, text: `+${fmt(it.won)}`, colour: it.loot[1] ? PINK : GOLD, at: this.now });
        [0, 1].forEach(k => { if (it.loot[k]) this.loot[k] = Math.max(0, this.loot[k]); });
      }
    }
    strike(t) {
      const g = t.goal;
      if (t.kind === "dragon") {                      // lightning that jumps on to a neighbour
        const next = this.base.items.filter(o => o !== g && o.hp > 0 && Math.hypot(o.x - g.x, o.y - g.y) < 6)[0];
        this.bolts.push({ from: t, way: [g, next].filter(Boolean), at: this.now });
        if (next) this.hit(next, 0.12);
      } else if (t.kind === "balloon") this.puff(g.x, g.y, 0.8, "rgba(255,170,70,.9)", 4);
      else this.bolts.push({ from: t, way: [g], at: this.now, soft: true });
    }
    puff(i, j, z, colour, count, up = false) {
      for (let k = 0; k < count; k++) this.sparks.push({ i, j, z, colour, up, at: this.now, a: rand(0, 6.3), s: rand(0.6, 1.5), life: rand(0.45, 0.85) });
    }

    /* --- drawing --- */
    fit() {
      const ratio = Math.min(devicePixelRatio || 1, 2);
      let w = Math.round(this.canvas.clientWidth * ratio), h = Math.round(this.canvas.clientHeight * ratio);
      if ((!w || !h) && !this.w) [w, h] = [640, 360];    // it is not on the page yet
      if (!w || !h || (w === this.w && h === this.h)) return;
      this.w = w; this.h = h;
      for (const c of [this.canvas, this.stage, this.back, this.front]) { c.width = w; c.height = h; }
      const s = Math.min(h / 21, w / 26);
      this.u = Math.max(h / 360, w / 760);            // for texts and buttons
      this.view = new View(this.ctx, s, w / 2, h * 0.52 - N * s * World.TILT / 2);
      this.scenery();
      this.dirty = true;
    }
    on(canvas) { return new View(canvas.getContext("2d"), this.view.scale, this.view.x, this.view.y); }
    scenery() {
      const back = this.on(this.back), front = this.on(this.front);
      back.ctx.fillStyle = "#4b8b3f"; back.ctx.fillRect(0, 0, this.w, this.h);
      front.ctx.clearRect(0, 0, this.w, this.h);
      let seed = 7;
      const r = () => (seed = seed * 16807 % 2147483647) / 2147483647;
      const spots = [];
      for (let a = -24; a < 52; a += 3) for (let b = -24; b < 52; b += 3) spots.push([a + r() * 2.6, b + r() * 2.6, r(), r()]);
      spots.sort((p, q) => p[0] + p[1] - q[0] - q[1]);
      for (const [i, j] of spots.filter((_, k) => k % 7 === 0)) back.ellipse(i, j, 0, 2.4, "rgba(255,255,255,.05)");
      const inside = (i, j, m) => i > -m && j > -m && i < N + m && j < N + m;
      const plant = (v, [i, j, kind, big]) => {
        if (kind < 0.7) World.pine(v, i, j, 1.2 + big * 0.75, pick2(["#2f7a4d", "#256a48", "#3b8750"], big));
        else if (kind < 0.92) World.bush(v, i, j, 0.8 + big * 0.5, "#4f9a47");
        else World.rock(v, i, j, 0.7 + big * 0.5);
      };
      const pick2 = (list, x) => list[Math.floor(x * 2.99)];
      spots.filter(([i, j]) => !inside(i, j, 2.6) && Math.min(i, j) < -1).forEach(p => plant(back, p));
      World.field(back, N, ["#88c454", "#7fba4c"], "#6ba945");
      spots.filter(([i, j]) => !inside(i, j, 5.4) && Math.min(i, j) >= -1).forEach(p => plant(front, p));
    }
    paint() {                                         // everything that stands still
      const v = this.on(this.stage), { items, walls, levels, tone } = this.base;
      v.ctx.drawImage(this.back, 0, 0);
      const things = walls.map(([i, j], k) => [i + j + 1, () => World.wall(v, i, j, levels ? levels[k] : tone)]);
      for (const it of items) things.push([it.i + it.j + it.n, () => it.hp > 0
        ? World.building(v, it.kind, it.i, it.j, { full: this.base === this.home ? 0.75 : 0.25 + 0.75 * it.hp / it.max, lit: true })
        : World.rubble(v, it.i, it.j, it.n)]);
      things.sort((a, b) => a[0] - b[0]).forEach(t => t[1]());
      v.ctx.drawImage(this.front, 0, 0);
      this.dirty = false;
      this.painted = this.now;
    }
    text(words, x, y, size, colour = "#fff", align = "center") {
      const c = this.ctx, px = size * this.u;
      c.font = `${px}px "Lilita One", system-ui, sans-serif`;
      c.textAlign = align; c.textBaseline = "middle"; c.lineJoin = "round";
      c.strokeStyle = INK; c.lineWidth = px * 0.24; c.strokeText(words, x, y);
      c.fillStyle = colour; c.fillText(words, x, y);
      const wide = c.measureText(words).width;
      this.words?.push([align === "left" ? x : align === "right" ? x - wide : x - wide / 2, y - px * 0.56, wide, px * 1.06]);
      return wide;
    }
    plate(x, y, w, h, fill, r = 8) { const c = this.ctx; c.beginPath(); c.roundRect(x, y, w, h, r * this.u); c.fillStyle = fill; c.fill(); }
    button(name, words, fill, wide = 104) {
      const [x, y] = SPOTS[name], u = this.u, X = x * this.w, Y = y * this.h;
      this.places[name] = [X - wide / 2 * u, Y - 19 * u, wide * u, 36 * u];
      this.plate(X - wide / 2 * u, Y - 17 * u, wide * u, 36 * u, "rgba(14,10,26,.55)");
      this.plate(X - wide / 2 * u, Y - 19 * u, wide * u, 34 * u, fill);
      this.text(words, X, Y - 1 * u, 17);
    }
    coin(x, y, colour) { const c = this.ctx, u = this.u; c.beginPath(); c.arc(x, y, 7 * u, 0, 7); c.fillStyle = INK; c.fill();
      c.beginPath(); c.arc(x, y, 5.6 * u, 0, 7); c.fillStyle = colour; c.fill(); }

    draw() {
      if (!this.w) { this.fit(); if (!this.w) return; }
      const c = this.ctx, v = this.view, { w, h, u, now } = this;
      if (this.dirty && (this.painted === undefined || Math.abs(now - this.painted) > 0.07 || this.screen !== "battle")) this.paint();
      c.drawImage(this.stage, 0, 0);
      for (const s of this.spells) {
        const age = now - s.from, left = s.until - now;
        if (left > 0) World.spell(v, s.i, s.j, 5 * Math.min(1, age * 5), Math.min(1, left * 2), s.kind);
      }
      if (this.screen === "battle") {
        for (const s of this.shots) {
          const p = (now - s.at) / 0.22, [x, y] = v.at(s.it.x, s.it.y, 2.4), [tx, ty] = v.at(s.t.i, s.t.j, 2.6);
          if (p < 1) { c.fillStyle = "#22262e"; c.beginPath(); c.arc(x + (tx - x) * p, y + (ty - y) * p, 2.4 * u, 0, 7); c.fill(); }
        }
        for (const t of [...this.troops].sort((a, b) => a.i + a.j - b.i - b.j)) t.top = t.draw(v, t.i, t.j, now + t.max, t.face);
        c.lineJoin = "round"; c.lineCap = "round";
        for (const b of this.bolts) {
          const age = now - b.at;
          if (age > 0.16 || !b.from.top) continue;
          const way = [b.from.top, ...b.way.map(it => v.at(it.x, it.y, 1.2))];
          const line = [way[0]];
          for (let k = 1; k < way.length; k++) for (let m = 1; m <= 5; m++) {
            const [ax, ay] = way[k - 1], [bx, by] = way[k], off = m < 5 ? v.scale * 0.42 : 0;
            line.push([ax + (bx - ax) * m / 5 + rand(-off, off), ay + (by - ay) * m / 5 + rand(-off, off)]);
          }
          for (const [width, colour] of b.soft ? [[3, "rgba(255,226,122,.75)"]] : [[5, "rgba(120,190,255,.55)"], [1.8, "#f3fbff"]]) {
            c.lineWidth = width * u; c.strokeStyle = colour; c.beginPath();
            line.forEach(([x, y], k) => k ? c.lineTo(x, y) : c.moveTo(x, y)); c.stroke();
          }
        }
        for (const t of this.troops) if (t.top && t.hp < t.max * 0.97) World.bar(v, t.top[0], t.top[1] - v.scale * 1.1, t.hp / t.max, "#7be04a");
        for (const it of this.base.items) if (it.hp > 0 && it.hp < it.max) {
          const [x, y] = v.at(it.x, it.y, 2.4 + it.n * 0.3);
          World.bar(v, x, y, it.hp / it.max, "#ff7a45");
        }
      }
      for (const p of this.sparks) {
        const age = (now - p.at) / p.life, [x, y] = v.at(p.i, p.j, p.z);
        if (age > 1) continue;
        c.globalAlpha = 1 - age;
        c.fillStyle = p.colour;
        const out = v.scale * p.s * age * 1.6;
        c.beginPath();
        c.arc(x + Math.cos(p.a) * out, y + Math.sin(p.a) * out * 0.6 - (p.up ? v.scale * 2.6 * age * p.s : v.scale * age * 0.8), (p.up ? 3.4 : v.scale * 0.34 * (0.6 + age)) * (p.up ? u : 1), 0, 7);
        c.fill();
      }
      c.globalAlpha = 1;
      for (const t of this.texts) {
        const age = (now - t.at) / 1.3, [x, y] = v.at(t.i, t.j, 2.6 + age * 2.4);
        if (age < 1) { c.globalAlpha = Math.min(1, 2 - 2 * age); this.text(t.text, x, y, 15, t.colour); }
      }
      c.globalAlpha = 1;
      this.words = this.reading ? [] : null;
      this.hud();
      if (this.words) this.marks(this.words);
      if (this.haze > 0) this.clouds(this.haze);
      for (const t of this.taps) {
        const age = (now - t.at) / 0.5;
        if (age > 1) continue;
        for (const lag of [0, 0.3]) if (age > lag) {
          c.beginPath(); c.arc(t.x * w, t.y * h, (4 + 15 * (age - lag)) * u, 0, 7);
          c.lineWidth = 2.4 * u; c.strokeStyle = `rgba(255,255,255,${0.95 * (1 - age)})`; c.stroke();
        }
      }
      if (this.sparks.length > 60) this.sparks = this.sparks.filter(p => now - p.at < p.life);
      this.taps = this.taps.filter(t => now - t.at < 0.5);
      this.bolts = this.bolts.filter(b => now - b.at < 0.2);
      this.shots = this.shots.filter(b => now - b.at < 0.3);
      this.texts = this.texts.filter(t => now - t.at < 1.3);
      this.spells = this.spells.filter(s => now < s.until);
    }
    /* What the bot finds in this picture: all words, the button it presses next, and in a battle where it goes on. */
    marks(words) {
      this.words = null;
      const { ctx: c, u, view: v, screen, now } = this, battle = screen === "battle";
      const stroke = (colour, wide = 1.7) => { for (const [w, s] of [[wide + 2.6, "rgba(14,10,26,.62)"], [wide, colour]]) { c.lineWidth = w * u; c.strokeStyle = s; c.stroke(); } };
      const frame = ([x, y, w, h], colour, gap = 3, wide) => { c.beginPath(); c.roundRect(x - gap * u, y - gap * u, w + 2 * gap * u, h + 2 * gap * u, 5 * u); stroke(colour, wide); };
      c.lineCap = "butt";
      for (const place of words) frame(place, "#fff", 3, 1.4);
      if (screen === "scout" || battle) for (const it of this.base.items) if (it.kind === "elixir" && it.hp > 0) {
        c.beginPath(); c.arc(...v.at(it.x, it.y, 1.7), 1.9 * v.scale, 0, 7); stroke("#ff8bec", 2.2);
      }
      if (battle) for (const t of this.troops) if (t.top && t.hp < t.max * 0.97) frame([t.top[0] - v.scale * 0.75, t.top[1] - v.scale * 1.1, v.scale * 1.5, Math.max(4, v.scale * 0.26)], "#9dff6a", 2.5, 1.4);
      if (battle && now < this.sides.until) for (const side of this.sides) {
        c.beginPath(); c.moveTo(...v.at(...edge(side, 3), 0)); c.lineTo(...v.at(...edge(side, N - 3), 0));
        c.setLineDash([9 * u, 6 * u]); stroke(GOLD, 3); c.setLineDash([]);
      }
      const verdict = screen === "scout" && this.judge?.(this.loot), next = { home: "attack", menu: "find", army: "find", results: "return", lost: "reload", scout: verdict && !verdict[2] ? "next" : "" }[screen];
      if (next) frame(this.places[next], GOLD, 3, 3);
      if (verdict) for (const k of [0, 1]) {
        const [x, y, w, h] = words[k + 1], text = verdict[k] ? "enough" : "too little", at = x + w + 12 * u;
        c.font = `${12.5 * u}px "Lilita One", system-ui, sans-serif`;
        this.plate(at - 6 * u, y - 1.5 * u, c.measureText(text).width + 12 * u, h + 3 * u, "rgba(14,10,26,.78)", 6);
        this.text(text, at, y + h / 2, 12.5, verdict[k] ? "#9dff6a" : "#ffb38a", "left");
      }
    }
    hud() {
      const { w, h, u, ctx: c } = this, m = 12 * u;
      const amount = (label, [gold, elixir], y) => {
        if (label) this.text(label, m, y, 13, "#fff", "left");
        [[gold, GOLD], [elixir, PINK]].forEach(([n, colour], k) => {
          const at = y + (k * 21 + (label ? 20 : 0)) * u;
          this.coin(m + 7 * u, at, colour);
          this.text(fmt(n), m + 20 * u, at, 16, "#fff", "left");
        });
      };
      if (this.screen === "home") {
        [[this.stored[0], GOLD], [this.stored[1], PINK]].forEach(([n, colour], k) => {
          const y = (20 + 25 * k) * u, part = Math.min(1, n / 6_000_000);
          this.plate(w - 162 * u, y - 10 * u, 150 * u, 20 * u, "rgba(14,10,26,.72)");
          this.plate(w - 160 * u + 146 * u * (1 - part), y - 8 * u, 146 * u * part, 16 * u, colour === GOLD ? "#c98d13" : "#b13aa2", 6);
          this.text(fmt(n), w - 32 * u, y, 14, "#fff", "right");
          this.coin(w - 19 * u, y, colour);
        });
        this.button("attack", "Attack!", "#d9641e", 92);
      }
      if (this.screen === "scout" || this.screen === "battle") amount("Loot to take", this.loot, 18 * u);
      if (this.screen === "scout") this.button("next", "Next", "#d9641e", 92);
      if (this.screen === "battle") {
        const percent = this.percent, stars = (percent >= 50) + (this.base.items[0].hp <= 0) + (percent === 100);
        for (let k = 0; k < 3; k++) this.star(w - (62 - 22 * k) * u, 20 * u, 9 * u, k < stars ? "#ffe27a" : "rgba(14,10,26,.6)");
        this.text(`${percent}%`, w - m, 45 * u, 19, "#fff", "right");
        this.button("end", "End battle", "#b8402f", 104);
      }
      if (this.screen === "scout" || this.screen === "battle") this.bar();
      if (this.screen === "menu") this.panel("Find an opponent", "find", "Find a match");
      if (this.screen === "army") this.panel("Your army", "find", "Attack!", true);
      if (this.screen === "results") {
        const r = this.result;
        this.shade();
        this.text(r.stars ? "Victory" : "Defeat", w / 2, h * 0.24, 34, r.stars ? "#ffe27a" : "#e8ece6");
        for (let k = 0; k < 3; k++) this.star(w / 2 + (k - 1) * 40 * u, h * 0.39, (k === 1 ? 19 : 16) * u, k < r.stars ? "#ffe27a" : "rgba(14,10,26,.7)");
        [[r.won[0], GOLD], [r.won[1], PINK], [r.dark, "#4b3a78"]].forEach(([n, colour], k) => {
          this.coin(w / 2 - 52 * u, h * (0.52 + 0.08 * k), colour);
          this.text(`+${fmt(n)}`, w / 2 - 38 * u, h * (0.52 + 0.08 * k), 20, "#fff", "left");
        });
        this.button("return", "Return home", "#4f9a2f", 130);
      }
      if (this.screen === "blocked") {
        this.shade(0.72);
        this.text("The game was opened", w / 2, h * 0.34, 22);
        this.text("on another device", w / 2, h * 0.42, 22);
        this.button("reload", "Reload", "#4f9a2f", 110);
      }
      if (this.screen === "lost") {
        this.shade(0.72);
        this.text("Connection lost", w / 2, h * 0.38, 24);
        this.button("reload", "Try again", "#4f9a2f", 120);
      }
      if (this.screen === "loading") { c.fillStyle = "#160f29"; c.fillRect(0, 0, w, h); this.text("Loading", w / 2, h / 2, 24); }
    }
    shade(by = 0.55) { this.ctx.fillStyle = `rgba(11,9,17,${by})`; this.ctx.fillRect(0, 0, this.w, this.h); }
    panel(title, spot, words, army = false) {
      const { w, h, u } = this;
      this.shade();
      this.plate(w / 2 - 130 * u, h * 0.24, 260 * u, h * 0.52, "#e9e2f7", 12);
      this.plate(w / 2 - 130 * u, h * 0.24, 260 * u, 34 * u, "#5a34c4", 12);
      this.text(title, w / 2, h * 0.24 + 17 * u, 17);
      if (army) this.bar(h * 0.5);
      else {
        const v = new View(this.ctx, 13 * u, w / 2, h * 0.46);
        World.building(v, "elixir", 0, 0); World.dragon(v, -1.5, 3.4, this.now, 1);
      }
      this.button(spot, words, "#d9641e", 128);
    }
    star(x, y, r, fill) {
      const c = this.ctx;
      c.beginPath();
      for (let k = 0; k < 10; k++) { const a = Math.PI * (k / 5 - 0.5), q = k % 2 ? r * 0.46 : r; c.lineTo(x + Math.cos(a) * q, y + Math.sin(a) * q); }
      c.closePath(); c.lineJoin = "round"; c.lineWidth = r * 0.3; c.strokeStyle = INK; c.stroke(); c.fillStyle = fill; c.fill();
    }
    bar(y = this.h - 27 * this.u) {                   // the army, at the lower edge
      const { u, w, ctx: c } = this, kinds = Object.entries(this.cards || { dragon: 10, balloon: 4, warden: 1, spell: 6 }), W = 46 * u;
      kinds.forEach(([kind, n], k) => {
        const x = w / 2 + (k - 2) * (W + 5 * u);
        this.plate(x, y - 21 * u, W, 42 * u, INK, 7);
        this.plate(x + 1.5 * u, y - 19.5 * u, W - 3 * u, 39 * u, n ? { dragon: "#39638f", balloon: "#8d4a40", warden: "#5b4a8a", spell: "#8b3f86" }[kind] : "#55506a", 6);
        c.save(); c.globalAlpha = n ? 1 : 0.4;
        c.beginPath(); c.rect(x, y - 19 * u, W, 38 * u); c.clip();
        if (kind === "spell") {
          c.fillStyle = "#ffb3f3"; c.beginPath(); c.arc(x + W / 2, y + 5 * u, 9.5 * u, 0, 7); c.fill();
          c.fillStyle = "#ff62e0"; c.beginPath(); c.arc(x + W / 2, y + 5 * u, 8 * u, 0, Math.PI); c.fill();
          c.fillStyle = "#f3e3b1"; c.fillRect(x + W / 2 - 3.4 * u, y - 11 * u, 6.8 * u, 8 * u);
        } else {
          const [size, down] = { dragon: [11.5, 25], balloon: [12.5, 30], warden: [14, 26] }[kind];
          TROOPS[kind].draw(new View(c, size * u, x + W * 0.47, y + down * u), 0, 0, 0.12, 1);
        }
        c.restore();
        this.text(`×${n}`, x + W - 4 * u, y - 13 * u, 12, "#fff", "right");
      });
    }
    clouds(amount) {
      const c = this.ctx, { w, h } = this, e = amount * amount * (3 - 2 * amount);
      const puffs = [[0.02, 0.2, 0.4], [0.05, 0.75, 0.46], [0.25, 0.02, 0.36], [0.3, 0.96, 0.42], [0.5, 0.45, 0.5], [0.55, 0.02, 0.34], [0.72, 0.92, 0.42], [0.8, 0.1, 0.4], [0.97, 0.5, 0.46], [0.2, 0.45, 0.42], [0.78, 0.48, 0.42]];
      for (const [fill, dx, grow] of [["#c9bfe4", 0.02, 1.06], ["#efeaff", 0, 1]]) {
        c.fillStyle = fill;
        for (const [x, y, r] of puffs) {
          const side = x < 0.5 ? -1 : 1;
          c.beginPath(); c.arc((x + side * (1 - e) * 0.7 + dx) * w, y * h, r * h * grow * (0.4 + 0.75 * e), 0, 7); c.fill();
        }
      }
    }
  }
  /* Where the buttons are, as parts of the picture. */
  const SPOTS = { attack: [0.09, 0.9], next: [0.9, 0.86], end: [0.1, 0.72], find: [0.5, 0.67], return: [0.5, 0.82], reload: [0.5, 0.6] };

  /* --- the bot ---------------------------------------------------------------------------------------------------- */
  class Bot {
    constructor(game, cfg, log) {
      Object.assign(this, { game, cfg, log, gold: 0, elixir: 0, dark: 0, attacks: 0, skipped: 0, walls: 0, waited: 0, told: "", skips: 0, earned: 0, fought: 0, seconds: 0, lost: 0, reason: "", collected: [0, 0] });
      this.work = this.run();
      this.pause = 0;
      game.judge = loot => [loot[0] >= cfg.min_gold, loot[1] >= cfg.min_elixir, this.good(loot)];
    }
    /* dt in seconds of watching. True while it goes on. */
    step(dt) {
      this.seconds += dt * SPEED;
      this.pause -= dt;
      try {
        if (this.event && !["blocked", "lost", "loading"].includes(this.game.screen)) { this.work = this[this.event](); this.event = null; this.pause = 0; }
        while (this.pause <= 0) {
          const next = this.work.next();
          if (next.done) return false;
          this.pause += next.value;
        }
      } catch (stop) { return this.over(stop); }
      return true;
    }
    stop() { try { this.work.throw(new Stop("Stopped by you.")); } catch (stop) { this.over(stop); } }
    over(stop) {
      if (!(stop instanceof Stop)) throw stop;
      this.reason = stop.message;
      this.log(`${stop.message} Attacks: ${this.attacks}. Loot taken: about ${fmt(this.gold)} gold, ${fmt(this.elixir)} elixir${this.dark ? `, ${fmt(this.dark)} dark elixir` : ""}.`
        + (this.collected[0] ? ` From your mines and collectors: ${fmt(this.collected[0])} gold, ${fmt(this.collected[1])} elixir.` : "")
        + (this.walls ? ` Walls upgraded: ${this.walls}.` : ""));
      return false;
    }
    *run() {
      this.log(`Started, version ${VERSION}.`);
      const g = this.game;
      if (g.screen === "battle" || g.screen === "scout") yield* this.home();
      while (true) {
        yield* this.village();
        const over = this.over();
        if (over) throw new Stop(over);
        g.tap("attack"); yield 0.3;
        g.show("menu"); yield 0.5; g.tap("find"); yield 0.25;
        g.show("army"); yield 0.6; g.tap("find"); yield 0.25;
        yield* this.search();
        yield* this.battle();
        yield* this.home();
      }
    }
    *clouds(change) {
      const g = this.game;
      for (let k = 1; k <= 8; k++) { g.haze = k / 8; yield 0.045; }
      change();
      yield 0.15;
      for (let k = 7; k >= 0; k--) { g.haze = k / 8; yield 0.045; }
    }
    *home() { const g = this.game; yield* this.clouds(() => { g.clear(); g.haze = 1; g.show("home", g.home); }); }

    *village() {
      const g = this.game, c = this.cfg;
      g.show("home", g.home);
      yield 0.7;
      if (c.collect && this.attacks % 40 === 0) {            // once an hour
        const mines = g.home.items.filter(it => it.kind === "mine" || it.kind === "drop"), got = [0, 0];
        for (const it of mines) {
          const k = it.kind === "mine" ? 0 : 1, some = Math.round(rand(14_000, 38_000));
          g.tapAt(it.x, it.y); g.puff(it.x, it.y, 1, k ? PINK : GOLD, 4, true);
          got[k] += some; g.stored[k] += some;
          yield 0.1;
        }
        this.collected = this.collected.map((n, k) => n + got[k]);
        this.log(`Emptied your mines and collectors: ${fmt(got[0])} gold, ${fmt(got[1])} elixir.`);
        yield 0.4;
      }
      const { walls, levels } = g.home, low = () => { const least = Math.min(...levels); return levels.flatMap((level, n) => level === least ? [n] : []); };
      const pays = k => Math.floor((g.stored[k] - Math.max(c.walls_keep, k ? 0 : 100_000)) / WALL_PRICE);         // gold for the searches always stays
      const least = this.waited >= 6 || this.over() ? 1 : Math.min(4, low().length);        // it takes as long to look for one as for several
      while (c.walls) {
        const kinds = { gold: [0], elixir: [1], either: g.stored[0] >= g.stored[1] ? [0, 1] : [1, 0] }[c.walls_with], k = kinds.find(k => pays(k) >= least);
        if (k === undefined) {
          const some = kinds.some(k => pays(k) > 0), why = some ? `I wait until there is enough loot for ${least} at once, because that saves time.` : `not enough loot for the next one yet. It costs ${fmt(WALL_PRICE)}.`;
          this.waited += some;
          if (this.told !== why) this.log(`Walls: ${this.told = why}`);
          break;
        }
        this.waited = 0;
        const some = low().slice(0, pays(k)), cost = some.length * WALL_PRICE;
        for (const n of some) { g.tapAt(walls[n][0] + 0.5, walls[n][1] + 0.5); yield n === some[0] ? 0.35 : 0.12; }
        for (const n of some) { levels[n]++; g.puff(walls[n][0] + 0.5, walls[n][1] + 0.5, 1, "#fff0a8", 12); }
        g.stored[k] -= cost; g.dirty = true; this.walls += some.length; this.told = "";
        g.texts.push({ i: walls[some[0]][0], j: walls[some[0]][1], text: `−${fmt(cost)}`, colour: k ? PINK : GOLD, at: g.now });
        this.log(`Upgraded ${some.length === 1 ? "a wall" : `${some.length} walls`} for ${fmt(cost)} ${k ? "elixir" : "gold"}.`);
        yield 0.7;
      }
    }
    over() {
      const c = this.cfg, [gold, elixir] = this.game.stored;
      return this.enough ? "Stopped after the battle, as you wished."
        : c.max_attacks && this.attacks >= c.max_attacks ? "Reached the attack limit."
          : c.max_minutes && this.seconds >= c.max_minutes * 60 ? "Reached the time limit."
            : c.stop_at_gold && c.stop_at_elixir && gold >= c.stop_at_gold && elixir >= c.stop_at_elixir ? "Storages reached your target." : "";
    }
    good([gold, elixir]) {
      const c = this.cfg, a = gold >= c.min_gold, b = elixir >= c.min_elixir;
      return c.loot_rule === "both" ? a && b : a || b;
    }
    *search() {
      const g = this.game;
      while (true) {
        yield* this.clouds(() => g.meet());
        yield g.reading ? 1.6 : 0.8;                   // the frames take a moment to read
        const loot = `${fmt(g.loot[0])} gold, ${fmt(g.loot[1])} elixir.`;
        if (this.good(g.loot)) { this.log(`Attacking: ${loot}`); this.skips = 0; yield 0.3; return; }
        this.log(`Skipping: ${loot}`);
        this.skips++; this.skipped++;
        if (this.skips > this.cfg.max_skips) throw new Stop(`Skipped ${this.cfg.max_skips} bases in a row. Lower your loot minimums.`);
        g.tap("next");
        yield 0.3;
      }
    }
    /* The four edges of the base: how far their middle is from the elixir storages. */
    side() {
      const stores = this.game.base.items.filter(it => it.kind === "elixir");
      const far = [it => it.x, it => it.y, it => N - it.x, it => N - it.y].map(f => stores.reduce((sum, it) => sum + 1 / (4 + f(it)), 0));
      const best = Math.max(...far);
      return this.cfg.deploy === "loot_side" ? pick([0, 1, 2, 3].filter(k => far[k] > best * 0.95)) : Math.floor(rand(0, 4));
    }
    *battle() {
      const g = this.game, c = this.cfg, side = this.side(), army = [...Array(10).fill("dragon"), ...Array(4).fill("balloon"), "warden"];
      g.sides = Object.assign(c.deploy === "all_sides" ? [0, 1, 2, 3] : [side], { until: g.now + 3 });
      for (const [k, kind] of army.entries()) {
        const along = c.deploy === "all_sides" ? 6 + 16 * Math.floor(k / 4) / 3 : 5 + 18 * (k * 7 % 15) / 14;
        g.drop(kind, ...edge(g.sides[k % g.sides.length], along));
        g.show("battle");
        yield 0.1;
      }
      this.lost = 0;
      const landed = g.now;
      let waves = c.spells ? 3 : 0, ended = false;
      g.changed = landed;
      const course = [];
      while (g.alive.length && g.percent < 100) {
        yield 0.15;
        const now = g.now - landed;
        course.push([now, g.taken]);
        if (waves && now > 1.6 + (3 - waves) * 2.3) {
          const hurt = g.alive.filter(t => t.hp < t.max * 0.97);
          if (hurt.length) {
            const a = pick(hurt), b = hurt.reduce((x, y) => Math.hypot(y.i - a.i, y.j - a.j) > Math.hypot(x.i - a.i, x.j - a.j) ? y : x);
            g.cast(a.goal ? (a.i + a.goal.x) / 2 : a.i, a.goal ? (a.j + a.goal.y) / 2 : a.j, "rage"); yield 0.18;
            g.cast(b.i, b.j, "heal");
            waves--;
          }
        }
        const pace = this.attacks > 1 ? this.earned / this.fought : 11_000, before = course.findLast(([at]) => now - at >= 2.4);
        const slow = c.end_early && !waves && now > 5.6 && before && g.percent >= 50 && (g.taken - before[1]) / ((now - before[0]) * SPEED) < pace;
        const idle = c.end_when_idle_seconds && (g.now - g.changed) * SPEED > c.end_when_idle_seconds;
        if (slow || idle) {
          this.log(slow ? "Only a little loot still comes in, ending the battle." : "Nothing is being destroyed any more, ending the battle.");
          g.tap("end"); yield 0.5;
          ended = true;
          break;
        }
      }
      yield ended ? 0.1 : 0.5;
      const percent = g.percent, bonus = percent >= 50 ? 300_000 * (0.3 + percent / 100) : 0;
      const won = [0, 1].map(k => Math.round(g.offered[k] - g.loot[k] + bonus));
      const dark = Math.round((3_000 + g.offered[1] % 7_000) * percent / 100) + (bonus ? 1_640 : 0);
      g.result = { won, dark, stars: (percent >= 50) + (g.base.items[0].hp <= 0) + (percent === 100) };
      g.show("results");
      this.attacks++;
      this.gold += won[0]; this.elixir += won[1]; this.dark += dark;
      this.earned += won[0] + won[1]; this.fought += (g.now - landed) * SPEED + 35;
      yield 1.1;
      this.log(`Battle ${this.attacks} over: ${fmt(won[0])} gold, ${fmt(won[1])} elixir, ${fmt(dark)} dark elixir, bonus included.`);
      won.forEach((n, k) => { g.stored[k] = Math.min(24_000_000, g.stored[k] + n); });
      g.tap("return");
      yield 0.35;
    }
    *otherDevice() {
      const g = this.game, minutes = this.cfg.resume_minutes;
      g.clear(); g.show("blocked", g.home);
      yield 1;
      if (!minutes) throw new Stop("The game shows a message I leave to you (another device).");
      this.log(`The game is open on another device. I load it here again in ${minutes} minute${minutes === 1 ? "" : "s"}.`);
      yield* this.reload(minutes * 60);
    }
    *cutOff() {
      const g = this.game, wait = LOST_WAITS[this.lost++];
      g.clear(); g.show("lost", g.home);
      yield 0.8;
      if (wait) { this.log(`The game lost its connection. I load it again in ${wait} seconds.`); yield* this.reload(wait); return; }
      const problem = "The game keeps losing its connection, so I stopped.";
      if (!this.cfg.keep_trying) throw new Stop(problem);
      this.log(`${problem} I try again in 3 minutes.`);
      this.lost = 0;
      yield* this.reload(180);
    }
    *reload(seconds) {                                 // no visitor watches a long wait: the clock jumps over most of it
      const g = this.game, most = 12;
      yield Math.min(seconds / SPEED, most);
      this.jump = Math.max(0, seconds - most * SPEED);
      this.seconds += this.jump;
      g.tap("reload"); yield 0.4;
      g.show("loading"); yield 1.2;
      this.work = this.run2();
      yield 0;
    }
    *run2() { const run = this.run(), log = this.log; this.log = () => {}; const first = run.next(); this.log = log; yield first.value; yield* run; }
  }

  /* --- both together ---------------------------------------------------------------------------------------------- */
  class Player {
    constructor(canvas, cfg, { log = () => {}, change = () => {}, which = 0 } = {}) {
      Object.assign(this, { game: new Game(canvas, which), cfg, log, change, bot: null, running: false, clock: 22 * 3600 + 45 * 60 + 2 });
      this.game.draw();
    }
    get time() { const t = Math.floor(this.clock) % 86400; return [t / 3600, t / 60 % 60, t % 60].map(n => String(Math.floor(n)).padStart(2, "0")).join(":"); }
    get seen() { return LABELS[this.game.screen]; }
    start() {
      if (this.running) return;
      if (this.game.screen !== "home") { this.game.clear(); this.game.show("home", this.game.home); }
      this.bot = new Bot(this.game, this.cfg, text => this.log(this.time, text));
      this.running = true;
      this.began = this.clock;
      this.change();
    }
    stop() { if (!this.running) return; this.running = false; this.bot.stop(); this.change(); }
    phone() { if (this.running) this.bot.event = "otherDevice"; }
    cut() { if (this.running) this.bot.event = "cutOff"; }
    ahead(minutes) { const end = this.bot.seconds + minutes * 60; this.skip(p => p.bot.seconds >= end, minutes * 60 / SPEED + 1); this.game.dirty = true; this.change(); }
    check() {
      const loot = this.game.loot && (this.game.screen === "scout" || this.game.screen === "battle") ? ` Loot: ${fmt(this.game.loot[0])} gold, ${fmt(this.game.loot[1])} elixir.` : "";
      this.log(this.time, `Checked: ${this.seen}.${loot}`);
    }
    step(dt) {
      this.game.now += dt;
      this.clock += dt * SPEED;
      if (!this.running) return;
      if (this.game.screen === "battle") this.game.fight(dt);
      if (!this.bot.step(dt)) this.running = false;
      this.clock += this.bot.jump || 0;
      this.bot.jump = 0;
    }
    /* Without drawing: to begin in the middle of things. False when that takes longer than `patience`, in milliseconds. */
    skip(until, most = 400, patience = Infinity) {
      const began = performance.now();
      for (let t = 0; t < most && this.running && !until(this); t += 0.05) { this.step(0.05); if (performance.now() - began > patience) return false; }
      return true;
    }
  }
  return { Player, Game, fmt, LABELS, LOST_WAITS, SPEED, VERSION, WALL_PRICE };
})();
