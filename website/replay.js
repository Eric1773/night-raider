/* The night once more in half a minute. The picture is worked out from the time alone, so it can be wound forward and back:
   the hour gives the sky, every battle its coins (they land when it was over), every wall its place and its colour. */
const Replay = (() => {
  const { View, wall, building, pine, bush, dragon } = World;
  const SIDE = 13, COIN = 250e3, FLIGHT = 0.95;        // tiles of the village, loot of one coin, seconds a coin is in the air
  const between = (a, b, p) => a + (b - a) * p, smooth = p => { p = Math.min(1, Math.max(0, p)); return p * p * (3 - 2 * p); };
  const chance = seed => () => (seed = seed * 16807 % 2147483647) / 2147483647;

  /* The sky of a day: from this hour on the upper colour, the middle one, the one at the horizon, daylight and stars. */
  const NIGHT_SKY = ["#130b2b", "#231548", "#3c2476", 0, 1], DAY_SKY = ["#8f7be6", "#b6a4f4", "#e2d8ff", 1, 0];
  const SKY = [[0, ...NIGHT_SKY], [5.7, ...NIGHT_SKY], [7, "#2a1a5c", "#5f3d94", "#b86aa6", 0.2, 0.3], [7.9, "#5a44ae", "#c97fb4", "#ffbd94", 0.55, 0], [8.8, "#7c66da", "#dcaee0", "#ffe2c0", 0.9, 0], [10, ...DAY_SKY],
    [15.6, ...DAY_SKY], [16.9, "#6f5bcc", "#dc92ae", "#ffc489", 0.7, 0], [17.9, "#33216e", "#8c4a96", "#e27c86", 0.3, 0.2], [19.2, ...NIGHT_SKY], [24, ...NIGHT_SKY]];
  const sky = hour => {
    const k = SKY.findIndex(([h]) => h > hour), a = SKY[k - 1], b = SKY[k], p = (hour - a[0]) / (b[0] - a[0]);
    const part = (hex, n) => parseInt(hex.slice(n, n + 2), 16), mix = n => `rgb(${[1, 3, 5].map(m => Math.round(between(part(a[n], m), part(b[n], m), p))).join(",")})`;
    return { up: mix(1), middle: mix(2), low: mix(3), day: between(a[4], b[4], p), stars: between(a[5], b[5], p) };
  };

  /* The wall around the village, in the order in which it is upgraded: from the left corner along the front, then behind. */
  const LAST = SIDE - 1, along = piece => Array.from({ length: LAST }, (_, k) => piece(k));
  const RING = [...along(k => [k, LAST]), ...along(k => [LAST, LAST - k]), ...along(k => [LAST - k, 0]), ...along(k => [0, k])];
  const STORE = { g: [8.4, 1.6], e: [1.6, 8.4] };
  const HOUSES = [["hall", 4.4, 4.4], ["mine", 1.7, 1.7], ["drop", 5.2, 1.5], ["mine", 1.5, 5.2], ["drop", 9.2, 6.2], ["hut", 6.2, 9.3], ["mine", 9.1, 9.1]];

  class Film {
    constructor(canvas, size) { this.canvas = canvas; this.size = size; this.woods = []; this.coin = COIN; }       // `size`: for a canvas that is not on the page

    load(night) {
      const { battles, walls } = night;
      this.night = night;
      this.done = battles.map(([t, took, , , g, e]) => [t + took, g, e]).sort((a, b) => a[0] - b[0]);
      this.walls = [...walls].sort((a, b) => a[0] - b[0]);
      this.from = Math.min(...battles.map(b => b[0]));
      this.to = Math.max(night.end, this.done.at(-1)[0], this.walls.at(-1)?.[0] ?? 0);
      this.lasts = Math.min(36, Math.max(9, 7 + battles.length * 0.21));       // seconds that it plays
      this.speed = Math.max(1, (this.to - this.from) / this.lasts);           // seconds of the night in one of them
      this.busy = [];                                  // when it farmed, without the breaks
      for (const [t, took] of battles) { const last = this.busy.at(-1); if (last && t - last[1] < 300) last[1] = t + took; else this.busy.push([t, t + took]); }
    }

    /* What there was at a time of the night. */
    sum(t) {
      const been = this.done.filter(d => d[0] <= t + 0.5);
      return { gold: been.reduce((s, d) => s + d[1], 0), elixir: been.reduce((s, d) => s + d[2], 0), attacks: been.length, walls: this.walls.filter(w => w[0] <= t).length };
    }

    fit() {
      const { canvas } = this, ratio = this.size ? 1 : Math.min(devicePixelRatio || 1, 2), [w, h] = this.size || [canvas.clientWidth, canvas.clientHeight].map(n => Math.round(n * ratio));
      if (!w || !h) return false;
      if (canvas.width === w && canvas.height === h && this.woods.length) return true;
      Object.assign(canvas, { width: w, height: h });
      const s = this.s = Math.min(h * 0.57 / (SIDE * World.TILT), w / 18.5);   // one tile
      this.top = h - s * (SIDE * World.TILT + 0.6);    // the corner of the village at the back
      this.horizon = this.top - s * 0.7;
      this.view = [s, w / 2, this.top];
      this.woods = [["#110b22", "#2f1b80", "#3f2696"], ["#3a2a7c", "#4a33ab", "#5f47c4"]].map(colours => this.wood(w, h, colours));
      const r = chance(5);
      this.stars = Array.from({ length: Math.round(w / ratio / 14) }, () => [r() * w, r() * this.horizon * 0.9, (0.6 + r() * 0.9) * ratio]);
      return true;
    }

    /* The ground and the trees: behind the village and at its sides, never in front of its wall. */
    wood(w, h, [ground, leaf, low]) {
      const layer = Object.assign(document.createElement("canvas"), { width: w, height: h }), c = layer.getContext("2d"), v = new View(c, ...this.view), s = this.s, r = chance(23), wide = Math.ceil(w / s) + 5;
      c.fillStyle = ground;
      c.fillRect(0, this.horizon, w, h);
      for (let b = -1.9, row = 0; b < SIDE * 2 + 7; b += row++ < 2 ? 1.5 : 4.1) for (let a = -wide; a < wide; a += row < 2 ? 1.7 : 4.4) {
        const x = a + r() * (row < 2 ? 1.5 : 3.6), y = b + r() * (row < 2 ? 0.8 : 3.4), big = r(), kind = r();
        if (y > -0.4 && Math.abs(x) < SIDE + 3.4 - Math.max(0, 5 - y) * 1.7) continue;
        kind < 0.86 ? pine(v, (y + x) / 2, (y - x) / 2, row < 2 ? 0.55 + big * 0.4 : 0.8 + big * 0.7, leaf) : bush(v, (y + x) / 2, (y - x) / 2, row < 2 ? 0.5 : 0.9, low);
      }
      return layer;
    }

    /* The picture at a time of the night; `calm` leaves out what only moves. */
    draw(t, calm = false) {
      if (!this.night || !this.fit()) return;
      const { canvas, s, horizon, speed, from } = this, c = canvas.getContext("2d"), w = canvas.width, h = canvas.height, v = new View(c, ...this.view);
      const hour = (((this.night.zero + t) % 86400) + 86400) % 86400 / 3600, air = sky(hour), now = (t - from) / speed;

      // the sky, brighter behind the village
      c.fillStyle = air.up; c.fillRect(0, 0, w, h);
      for (const [colour, wide, high] of [[air.middle, 0.62, 0.8], [air.low, 0.4, 0.45]]) { c.fillStyle = colour; c.beginPath(); c.ellipse(w / 2, horizon + s, w * wide, horizon * high + s, 0, 0, 7); c.fill(); }
      c.fillStyle = "#fff"; c.globalAlpha = 0.75 * air.stars;
      if (air.stars > 0.02) for (const [x, y, r] of this.stars) { c.beginPath(); c.arc(x, y, r, 0, 7); c.fill(); }
      c.globalAlpha = 1;
      const disc = (x, y, r, fill) => { c.fillStyle = fill; c.beginPath(); c.arc(x, y, r, 0, 7); c.fill(); };
      const course = (rise, long) => { const p = ((hour - rise + 24) % 24) / long; return p < 1 ? [w * between(0.05, 0.95, p), horizon - Math.sin(Math.PI * p) * (horizon - s * 1.9) + s * 0.3] : null; };
      const moon = course(17.4, 15.2), sun = course(7.7, 9.6), r = Math.min(s * 1.25, horizon * 0.24);
      if (moon) { disc(...moon, r * 1.42, "rgba(165,123,255,.2)"); disc(...moon, r, "#e6dbff"); for (const [a, b, q] of [[-0.35, -0.2, 0.24], [0.28, -0.42, 0.13], [0.3, 0.34, 0.18]]) disc(moon[0] + a * r, moon[1] + b * r, q * r, "#c3b2ee"); }
      if (sun) { disc(...sun, r * 1.6, "rgba(255,236,170,.5)"); disc(...sun, r * 1.15, "#ffc83d"); }

      c.drawImage(this.woods[0], 0, 0);
      if (air.day > 0.01) { c.globalAlpha = air.day; c.drawImage(this.woods[1], 0, 0); c.globalAlpha = 1; }

      // the village: every wall that was upgraded so far has its new colour
      const got = this.walls.filter(x => x[0] <= t).length, grass = air.day > 0.5 ? ["#8ac956", "#80be4e"] : ["#5fa850", "#579d4a"], things = [], sum = this.sum(t);
      for (let i = 0; i < SIDE; i++) for (let j = 0; j < SIDE; j++) v.ground(i, j, 1.02, 1.02, grass[(i + j) % 2]);
      RING.forEach(([i, j], place) => {
        const count = Math.floor((got - 1 - place) / RING.length) + 1, latest = place + (count - 1) * RING.length, age = count > 0 && !calm ? (t - this.walls[latest][0]) / speed : 9;
        things.push([i + j + 1, () => wall(v, i, j, count > 0 ? 1 + (count - 1) % 3 : 0, 0.85 + (age < 0.5 ? Math.sin(age / 0.5 * Math.PI) * 0.7 : 0))]);
      });
      const store = kind => {                          // fuller with every battle, emptier after a wall
        const paid = this.walls.filter(x => x[1] === kind && x[0] <= t).at(-1), since = this.done.filter(d => d[0] <= t && d[0] > (paid?.[0] ?? -1e9)).reduce((a, d) => a + d[kind === "g" ? 1 : 2], 0);
        return Math.min(1, 0.4 + since / 9e6);
      };
      const lit = air.day < 0.5;
      for (const [kind, name] of [["g", "gold"], ["e", "elixir"]]) things.push([STORE[kind][0] + STORE[kind][1] + 3, () => building(v, name, ...STORE[kind], { full: sum.attacks ? store(kind) : 0.4 })]);
      for (const [kind, i, j] of HOUSES) things.push([i + j + World.size(kind), () => building(v, kind, i, j, { lit })]);
      things.sort((a, b) => a[0] - b[0]).forEach(x => x[1]());
      if (calm) return;

      // the army flies out and back while the bot farms, and waits beside the village when it does not
      const near = this.busy.reduce((most, [a, b]) => Math.max(most, Math.min(t - a, b - t) / speed), -9), out = smooth(near / 0.5 + 0.3), turn = now * 1.7, reach = w * 0.36;
      const flock = [w / 2 + out * reach * Math.sin(turn) - (1 - out) * Math.min(s * 8.6, w * 0.3), horizon + s * between(3.2, 1.9, out)], facing = out > 0.3 && Math.cos(turn) < 0 ? -1 : 1;
      [[0, 0, 0], [-1.7, 0.7, 0.4], [-3, -0.5, 0.8]].forEach(([dx, dy, lag]) => dragon(new View(c, s * 0.72, flock[0] + dx * s * facing, flock[1] + dy * s), 0, 0, now * 1.3 + lag, facing));

      // the loot of every battle
      for (let n = 0; n < this.done.length; n++) {
        const [over, g, e] = this.done[n];
        if (over < t || over - t > speed * 2.4) continue;
        const rnd = chance(n * 97 + 13), side = n % 2 ? 1 : -1;
        rnd();
        for (const [kind, amount, colour] of [["g", g, "#ffd052"], ["e", e, "#ff8cec"]]) {
          const count = Math.min(20, Math.round(amount / this.coin)), [i, j] = STORE[kind], [x1, y1] = v.at(i + 1.5, j + 1.5, kind === "g" ? 1.5 : 2.3);
          for (let k = 0; k < count; k++) {
            const x0 = w / 2 + side * Math.min(w * 0.47, s * (SIDE / 2 + 2 + rnd() * 9)), y0 = horizon + s * (1.5 + rnd() * 3.5), up = s * (3 + rnd() * 2.4), p = 1 - ((over - t) / speed - k * 0.06) / FLIGHT;
            if (p <= 0 || p >= 1) continue;
            const x = between(x0, x1, p), y = between(y0, y1, p) - 4 * p * (1 - p) * up;
            disc(x, y, s * 0.27, "#120d20"); disc(x, y, s * 0.205, colour);
          }
        }
      }
    }
  }
  return { Film, COIN, RING };
})();
