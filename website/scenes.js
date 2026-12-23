/* The small pictures on the page: islands with a piece of a village on them. Each one is drawn for its canvas and a time. */
const Scenes = (() => {
  const { View, shade, wall, building, rubble, pine, bush, rock, dragon, balloon, warden, spell, bar } = World;
  const GOLD = "#ffd052", PINK = "#ff9cf0", INK = "#120d20";

  const slab = (v, i, j, w, d, h = 1.3, grass = ["#66ab50", "#5da049"]) => {
    v.poly([v.at(i, j + d), v.at(i + w, j + d), v.at(i + w, j + d, -h), v.at(i, j + d, -h)], "#7a5347");
    v.poly([v.at(i + w, j), v.at(i + w, j + d), v.at(i + w, j + d, -h), v.at(i + w, j, -h)], "#553739");
    v.poly([v.at(i, j + d), v.at(i + w, j + d), v.at(i + w, j + d, -0.3), v.at(i, j + d, -0.3)], shade(grass[0], -0.3));
    v.poly([v.at(i + w, j), v.at(i + w, j + d), v.at(i + w, j + d, -0.3), v.at(i + w, j, -0.3)], shade(grass[0], -0.46));
    for (let a = 0; a < w; a++) for (let b = 0; b < d; b++) v.ground(i + a, j + b, Math.min(1.02, w - a), Math.min(1.02, d - b), (a + b) % 2 ? grass[0] : grass[1]);
  };
  const stand = things => things.sort((a, b) => a[0] - b[0]).forEach(t => t[1]());
  const words = (c, text, x, y, px, colour = "#fff", align = "center") => {
    c.font = `${px}px "Lilita One", system-ui, sans-serif`; c.textAlign = align; c.textBaseline = "middle"; c.lineJoin = "round";
    c.strokeStyle = INK; c.lineWidth = px * 0.24; c.strokeText(text, x, y); c.fillStyle = colour; c.fillText(text, x, y);
  };
  const plate = (c, x, y, w, h, fill, r) => { c.beginPath(); c.roundRect(x, y, w, h, r); c.fillStyle = fill; c.fill(); };
  const coin = (c, x, y, r, colour) => { c.beginPath(); c.arc(x, y, r * 1.25, 0, 7); c.fillStyle = INK; c.fill(); c.beginPath(); c.arc(x, y, r, 0, 7); c.fillStyle = colour; c.fill(); };
  const sign = (c, x, y, u, gold, elixir, off) => {   // what the game shows about the loot of a base
    plate(c, x - 62 * u, y - 25 * u, 124 * u, 50 * u, off ? "rgba(11,9,17,.62)" : "rgba(11,9,17,.88)", 9 * u);
    [[gold, GOLD], [elixir, PINK]].forEach(([n, colour], k) => {
      coin(c, x - 47 * u, y + (k * 21 - 10.5) * u, 5.4 * u, colour);
      words(c, n, x - 35 * u, y + (k * 21 - 10) * u, 15.5 * u, off ? "#c9d2cc" : "#fff", "left");
    });
  };
  const rings = (c, x, y, u, t) => { for (const lag of [0, 0.35]) { const p = ((t * 0.9 + lag) % 1); c.beginPath(); c.arc(x, y, (4 + 16 * p) * u, 0, 7); c.lineWidth = 2.6 * u; c.strokeStyle = `rgba(255,255,255,${0.95 * (1 - p)})`; c.stroke(); } };
  const button = (c, x, y, w, u, text, fill) => { plate(c, x - w / 2 * u, y - 14 * u, w * u, 32 * u, "rgba(11,9,17,.6)", 8 * u); plate(c, x - w / 2 * u, y - 16 * u, w * u, 31 * u, fill, 8 * u); words(c, text, x, y, 16 * u); };
  const flash = (v, from, i, j, z, t) => {            // lightning, new ten times a second
    const c = v.ctx, to = v.at(i, j, z), n = 6, seed = Math.floor(t * 10);
    const line = Array.from({ length: n + 1 }, (_, k) => { const off = k && k < n ? v.scale * 0.32 : 0, r = Math.sin(seed * 12.9 + k * 78.2) * 43758.5, q = Math.sin(seed * 39.3 + k * 11.1) * 24634.6;
      return [from[0] + (to[0] - from[0]) * k / n + (r - Math.floor(r) - 0.5) * 2 * off, from[1] + (to[1] - from[1]) * k / n + (q - Math.floor(q) - 0.5) * 2 * off]; });
    c.lineJoin = c.lineCap = "round";
    for (const [w, col] of [[0.24, "rgba(120,190,255,.6)"], [0.08, "#f3fbff"]]) { c.lineWidth = v.scale * w; c.strokeStyle = col; c.beginPath(); line.forEach(([x, y], k) => k ? c.lineTo(x, y) : c.moveTo(x, y)); c.stroke(); }
  };
  const drift = (v, i, j, z, t, colours, n = 7, r = 0.17) => {   // coins that fly up
    const c = v.ctx;
    for (let k = 0; k < n; k++) {
      const p = (t * 0.55 + k / n) % 1, [x, y] = v.at(i, j, z + p * 3.4);
      c.globalAlpha = Math.min(1, p * 6) * Math.min(1, (1 - p) * 2.5);
      coin(c, x + Math.sin(k * 2.3 + p * 3) * v.scale * 0.8, y, v.scale * r, colours[k % colours.length]);
    }
    c.globalAlpha = 1;
  };
  const view = (c, w, h, tiles, x = 0.5, y = 0.5, off = 0) => { const s = Math.min(w / tiles, h / tiles / 0.74); return new View(c, s, w * x, h * y - off * s); };

  const DRAW = {
    find(c, w, h, t) {
      const u = w / 520, a = new View(c, 18.5 * u, w * 0.235, h * 0.2), b = new View(c, 25.5 * u, w * 0.685, h * 0.29);
      slab(a, 0, 0, 11, 11, 1.1, ["#52804f", "#4c7749"]);
      stand([[8, () => building(a, "gold", 1, 4, { full: 0.05 })], [9, () => building(a, "elixir", 5.6, 1, { full: 0.1 })], [15, () => building(a, "hall", 5, 5.4)], [12, () => building(a, "hut", 1, 8.4)]]);
      sign(c, w * 0.235, h * 0.105, u, "182,400", "96,310", true);
      button(c, w * 0.235, h * 0.71, 74, u, "Next", "#87643c");
      slab(b, 0, 0, 12, 12);
      stand([[8, () => building(b, "gold", 1.4, 3.4)], [8.2, () => building(b, "elixir", 6.4, 0.8)], [14.6, () => building(b, "hall", 4.2, 5.4)], [14, () => building(b, "gold", 8.6, 4.4)], [14.4, () => building(b, "elixir", 0.8, 8.4)], [20, () => building(b, "tower", 8.6, 8.4)]]);
      sign(c, w * 0.685, h * 0.15, u * 1.2, "1,422,873", "1,490,371");
      button(c, w * 0.685, h * 0.94, 100, u, "Attack", "#d9641e");
      rings(c, w * 0.75, h * 0.945, u, t);
    },
    drop(c, w, h, t) {
      const v = view(c, w, h, 21, 0.47, 0.5, 6.3), N = 15;
      slab(v, 0, 0, N, N);
      const line = [];
      for (let k = 2; k < 13; k++) line.push([2, k], [12, k], [k, 2], [k, 12]);
      const things = line.filter(([i, j], k, all) => all.findIndex(o => o[0] === i && o[1] === j) === k).map(([i, j]) => [i + j + 1, () => wall(v, i, j, 0)]);
      things.push([13, () => building(v, "hall", 3.4, 6)], [10, () => building(v, "cannon", 5.2, 3)], [15.6, () => building(v, "elixir", 9, 3.4)], [20.6, () => building(v, "elixir", 9, 8.4)], [17, () => building(v, "tower", 4.2, 9.3)]);
      stand(things);
      const u = w / 520;
      c.save(); c.setLineDash([9 * u, 9 * u]); c.lineWidth = 4 * u; c.strokeStyle = "#ffe27a"; c.lineCap = "round"; c.lineDashOffset = -t * 14 * u;
      const [ax, ay] = v.at(16.6, 0.5), [bx, by] = v.at(16.6, 14.5); c.beginPath(); c.moveTo(ax, ay); c.lineTo(bx, by); c.stroke();
      c.restore();
      const flock = [["dragon", 17.4, 1.2], ["balloon", 18.8, 3.4], ["dragon", 17.4, 5], ["warden", 19, 6.9], ["dragon", 17.4, 8.4], ["balloon", 18.8, 10.4], ["dragon", 17.4, 12]];
      const draw = { dragon, balloon, warden };
      flock.forEach(([kind, i, j], k) => draw[kind](v, i, j, t + k * 0.21, -1));
      const [x, y] = v.at(17.4, 12); rings(c, x, y, u, t);
    },
    spells(c, w, h, t) {
      const v = view(c, w, h, 18, 0.5, 0.5, 4.7);
      slab(v, 0, 0, 14, 14);
      const things = [];
      for (let k = 0; k < 14; k++) if (k !== 5) things.push([k + 5.4, () => wall(v, k, 5, 1)]);
      things.push([5.4, () => building(v, "crystal", 1.2, 1)], [9, () => building(v, "elixir", 5.8, 0.8, { full: 0.55 })], [13, () => building(v, "tower", 10.2, 1.2)], [21, () => building(v, "gold", 10.4, 8.8, { full: 0.4 })], [13.6, () => building(v, "mortar", 0.8, 10)]);
      stand(things);
      spell(v, 3.6, 8.4, 4.2, 1); spell(v, 9.8, 7, 3.6, 1, "heal");
      const tops = [[2, 7.4, 0.55], [5.6, 10.4, 0.7], [7.6, 6.6, 0.35]].map(([i, j, part], k) => [dragon(v, i, j, t + k * 0.3, 1), part]);
      const b = balloon(v, 11.4, 6.6, t), mouth = k => [tops[k][0][0] + v.scale * 1.3, tops[k][0][1] - v.scale * 0.6];
      if (Math.floor(t * 2.5) % 2 === 0) flash(v, mouth(2), 11.7, 2.7, 2.6, t); else flash(v, mouth(0), 2.7, 2.5, 2.2, t);
      tops.forEach(([[x, y], part]) => bar(v, x, y - v.scale * 1.75, part, "#7be04a")); bar(v, b[0], b[1] - v.scale * 1.1, 0.6, "#7be04a");
      const [x, y] = v.at(11.7, 2.7, 4.3); bar(v, x, y, 0.45, "#ff7a45");
    },
    leave(c, w, h, t) {
      const v = view(c, w, h, 19, 0.44, 0.5, 5), u = w / 520;
      slab(v, 0, 0, 13, 13);
      stand([[5, () => rubble(v, 1.4, 1.6, 3)], [9, () => rubble(v, 6, 1.4, 3)], [12, () => rubble(v, 3.6, 5.4, 4)], [9.5, () => rubble(v, 0.8, 6.4, 3)], [15, () => building(v, "cannon", 9.4, 3.6)], [21, () => building(v, "hut", 10, 9.6)], [14, () => rubble(v, 2.6, 10, 2)], [19, () => rubble(v, 7.6, 8, 3)]]);
      dragon(v, 13.6, 2.2, t, 1); dragon(v, 15.8, 4.6, t + 0.3, 1); balloon(v, 12.2, -0.6, t);
      const x = w * 0.62, y = h * 0.6, W = 186 * u, H = 118 * u, bars = [0.62, 0.95, 0.86, 0.9, 0.7, 0.52, 0.3, 0.17, 0.12];
      plate(c, x, y, W, H, "rgba(11,9,17,.92)", 11 * u);
      words(c, "Loot per second", x + 14 * u, y + 17 * u, 13.5 * u, "#fff", "left");
      bars.forEach((n, k) => plate(c, x + (15 + k * 17.4) * u, y + H - (12 + 66 * n) * u, 12 * u, 66 * n * u, n < 0.42 ? "#8d86a8" : GOLD, 3 * u));
      c.save(); c.setLineDash([6 * u, 5 * u]); c.lineWidth = 2.4 * u; c.strokeStyle = "#fff"; c.beginPath(); c.moveTo(x + 12 * u, y + H - 40 * u); c.lineTo(x + W - 12 * u, y + H - 40 * u); c.stroke(); c.restore();
    },
    home(c, w, h, t) {
      const v = view(c, w, h, 19, 0.5, 0.5, 5.2), u = w / 520;
      slab(v, 0, 0, 14, 14);
      const things = [[3, () => pine(v, 0.9, 2.6, 1.05)], [3.2, () => pine(v, 2.6, 0.9, 1.14)], [2.6, () => bush(v, 1.6, 1.3, 0.9)], [12.6, () => building(v, "hall", 4.2, 4.2)], [8, () => building(v, "mine", 1.4, 5)], [9, () => building(v, "drop", 6, 1)], [13, () => building(v, "mine", 10.6, 1.6)], [12, () => building(v, "drop", 1.2, 9.2)], [18.5, () => building(v, "gold", 8.6, 7)]];
      const done = Math.floor((t * 1.6) % 14);
      for (let k = 0; k < 14; k++) things.push([k + 12.9, () => wall(v, k, 12, k < done ? 2 : 0)]);
      stand(things);
      drift(v, 2.4, 6, 1, t, [GOLD]); drift(v, 11.6, 2.6, 1, t + 0.4, [GOLD]); drift(v, 7, 2, 1, t + 0.2, [PINK]); drift(v, 2.2, 10.2, 1, t + 0.7, [PINK]);
      const [x, y] = v.at(done + 0.5, 12.5, 0.6); rings(c, x, y, u, t * 1.6);
    },
    /* What the app takes care of. */
    guard(c, w, h, t) {
      const v = view(c, w, h, 12.5, 0.5, 0.5, 2.9), u = w / 360;
      slab(v, 0, 0, 9, 9, 1);
      stand([[6, () => building(v, "hall", 0.6, 0.8)], [11, () => building(v, "elixir", 5.4, 1.6)], [13, () => building(v, "gold", 3.4, 5.4)]]);
      dragon(v, 1.2, 7.2, t, 1);
      sign(c, w * 0.76, h * 0.84, u * 1.1, "965,643", "1,022,510");
    },
    village(c, w, h, t) {
      const v = view(c, w, h, 12.5, 0.5, 0.5, 2.9);
      slab(v, 0, 0, 9, 9, 1);
      const things = [[6, () => building(v, "mine", 1.4, 1.6)], [9, () => building(v, "drop", 5.4, 1.2)], [11.4, () => building(v, "hut", 5.6, 4.6)]];
      for (let k = 0; k < 9; k++) things.push([k + 8.4, () => wall(v, k, 7.4, k < 5 ? 3 : 0)]);
      stand(things);
      drift(v, 2.4, 2.6, 1, t, [GOLD], 6, 0.2); drift(v, 6.4, 2.2, 1, t + 0.3, [PINK], 6, 0.2);
    },
    through(c, w, h, t) {                             // a phone that takes over, the monitor that waits
      const u = w / 360, k = Math.min(h / 10.2, w / 10), v = new View(c, k, w / 2, h / 2 - k * 1.95);
      slab(v, 0, 0, 9, 9, 1, ["#5f4452", "#583e4c"]);
      v.box(0.6, 1.2, 2.4, 6.4, 0, 2.2, "#a06b4f");
      v.box(1.3, 3.8, 0.5, 1.2, 2.2, 0.5, "#242036");
      v.poly([v.at(1.7, 7.1, 2.5), v.at(1.7, 1.7, 2.5), v.at(1.7, 1.7, 6.1), v.at(1.7, 7.1, 6.1)], "#141120");
      v.poly([v.at(1.72, 6.9, 2.7), v.at(1.72, 1.9, 2.7), v.at(1.72, 1.9, 5.9), v.at(1.72, 6.9, 5.9)], "#2f1d66");
      const [x, y] = v.at(1.72, 4.4, 4.3), left = 60 - Math.floor(t * 6) % 60;
      c.save(); c.transform(1, -World.TILT, 0, 1, x, y); words(c, `0:${String(left).padStart(2, "0")}`, 0, 0, 30 * u, "#ffe27a"); c.restore();
      v.box(5, 3.6, 1.9, 3.2, 0, 0.22, "#2a263c"); v.poly([v.at(5.15, 3.8, 0.24), v.at(6.75, 3.8, 0.24), v.at(6.75, 6.6, 0.24), v.at(5.15, 6.6, 0.24)], "#66ab50");
      const small = new View(c, v.scale * 0.42, ...v.at(5.6, 4.7, 0.24)); building(small, "hall", -1, -1);
    },
    help(c, w, h, t) {
      const v = new View(c, Math.min(w / 13.4, h / 11.2), w / 2, h * 0.315), s = v.scale, r = Math.min(w, h) * 0.08, sun = [w * 0.13, h * 0.3], moon = [w * 0.87, h * 0.3];
      c.beginPath(); c.setLineDash([s * 0.1, s * 0.42]); c.lineCap = "round"; c.lineWidth = s * 0.1; c.strokeStyle = "rgba(201,191,228,.6)"; c.ellipse(w / 2, h * 0.42, w * 0.36, h * 0.34, 0, Math.PI * 1.14, Math.PI * 1.86); c.stroke(); c.setLineDash([]);
      c.fillStyle = c.strokeStyle = "#ffc83d"; c.lineWidth = r * 0.2; c.beginPath(); c.arc(...sun, r, 0, 7); c.fill();
      for (let k = 0; k < 8; k++) { const a = k * Math.PI / 4 + t * 0.15; c.beginPath(); c.moveTo(sun[0] + Math.cos(a) * r * 1.35, sun[1] + Math.sin(a) * r * 1.35); c.lineTo(sun[0] + Math.cos(a) * r * 1.7, sun[1] + Math.sin(a) * r * 1.7); c.stroke(); }
      const R = r * 1.15; c.fillStyle = "#f3edff"; c.beginPath(); c.arc(...moon, R, 0, 7); c.fill();
      c.save(); c.globalCompositeOperation = "destination-out"; c.beginPath(); c.arc(moon[0] - R * 0.46, moon[1] - R * 0.3, R * 0.94, 0, 7); c.fill(); c.restore();
      slab(v, 0, 0, 10, 10, 1.1);
      const post = () => {
        v.shadow(1.3, 8.2, 0.3, 0.3, 2.4); v.box(1.3, 8.2, 0.3, 0.3, 0, 1.7, "#7d4e2a");
        const [x, y] = v.at(1.45, 8.35, 2.7), b = s * 0.82; plate(c, x - b, y - b, b * 2, b * 2, "#ffc83d", b * 0.3);
        c.fillStyle = "#2b1a57"; c.font = `${b * 1.65}px "Lilita One", sans-serif`; c.textAlign = "center"; c.textBaseline = "middle"; c.fillText("?", x, y + b * 0.06);
      };
      const house = () => {
        v.shadow(2.6, 2.4, 4.8, 4.8, 3.4); v.box(2.6, 2.4, 4.8, 4.8, 0, 0.35, "#a7a493"); v.box(2.8, 2.6, 4.4, 4.4, 0.35, 3, "#c08a58");
        v.pane("left", 2.8, 7, 0.4, 1.35, 3.6, 1.55, "#ffd97a"); v.pane("left", 2.8, 7, 0.2, 1.05, 4, 0.32, "#7d4e2a"); v.pane("right", 7.2, 7, 1.3, 0.35, 1.7, 2.3, "#5b3a24");
        v.roof(2.2, 2, 5.6, 5.6, 3.35, 2.7, "#7440f0");
      };
      stand([[1.8, () => pine(v, 0.8, 1, 1.2)], [3, () => pine(v, 2.4, 0.6, 1)], [8.6, () => bush(v, 8.6, 0.9, 1.1)], [10, house], [11.5, post], [17, () => rock(v, 8.8, 8.4, 0.9)]]);
    },
    hands(c, w, h) {
      const u = w / 360, v = view(c, w, h, 12.5, 0.5, 0.5, 2.9);
      slab(v, 0, 0, 9, 9, 1);
      v.box(1.6, 1.8, 5.8, 5.4, 0, 1, "#3b3650", 0.2); v.box(2.2, 2.4, 4.6, 4.2, 1, 0.9, "#f3edff", 0.45);
      const [x, y] = v.at(4.5, 4.5, 1.95);
      c.save(); c.transform(1, World.TILT, -1, World.TILT, x, y); c.scale(0.72, 0.72); c.font = `${46 * u}px "Lilita One", sans-serif`; c.fillStyle = "#b5304a"; c.textAlign = "center"; c.textBaseline = "middle"; c.fillText("F8", 0, 0); c.restore();
    },
  };

  /* The end of the page: morning behind the wood, the village still there. */
  const strip = (c, w, h) => {
    const s = Math.max(15, Math.min(26, w / 46)), horizon = h * 0.42, v = new View(c, s, w / 2, horizon + s * 1.1 - 20.5 * s * World.TILT / 2), things = [];
    const x0 = w * 0.76, y0 = horizon - s * 0.3, r0 = Math.min(s * 4.3, (y0 - 4) / 1.34);
    c.fillStyle = "rgba(165,123,255,.2)"; c.beginPath(); c.arc(x0, y0, r0 * 1.32, 0, 7); c.fill();
    c.fillStyle = "#ffc83d"; c.beginPath(); c.arc(x0, y0, r0, 0, 7); c.fill();
    c.fillStyle = "#0b0911"; c.fillRect(0, horizon, w, h);
    let seed = 11; const r = () => (seed = seed * 16807 % 2147483647) / 2147483647;
    const across = Math.ceil(w / s) + 6;
    for (const b of [20.5, 23.5, 27, 31, 35.5]) for (let a = -across; a < across; a += 1.9) {
      const x = a + r() * 1.4, y = b + r() * 2, big = r(), kind = r(), i = (y + x) / 2, j = (y - x) / 2;
      if (Math.abs(x) < 16 && y > 22.6) continue;
      things.push([y, () => kind < 0.87 ? pine(v, i, j, 1.35 + big * 0.95, "#2b1878") : bush(v, i, j, 1.2, "#38218c")]);
    }
    const at = (x, y) => [(y + x) / 2, (y - x) / 2];
    [["hall", -2, 25, 4], ["gold", 5, 26.6, 3], ["elixir", -8.4, 27, 3], ["hut", 11, 27.4, 2], ["hut", -13, 28, 2], ["mine", 1.6, 30, 2], ["drop", -4.6, 30.8, 2]].forEach(([kind, x, y, n]) => {
      const [i, j] = at(x, y); things.push([y + n, () => building(v, kind, i, j, { lit: true })]);
    });
    stand(things);
  };
  return { DRAW, strip };
})();
