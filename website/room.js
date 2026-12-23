/* The first picture: a room at night. The player sleeps, the monitor shows the village of the demo further down. */
const Room = (() => {
  const { View, shade } = World, SIZE = 10, WALL = 8.6;
  const SCREEN = { i: 1.32, from: 1.7, to: 7.9, low: 3.25, high: 6.95 };

  const flat = (v, points, fill) => v.poly(points.map(p => v.at(...p)), fill);
  const onLeft = (v, j, z, w, h, fill, i = 0.02) => flat(v, [[i, j + w, z], [i, j, z], [i, j, z + h], [i, j + w, z + h]], fill);     // the wall with the desk
  const onRight = (v, i, z, w, h, fill, j = 0.02) => flat(v, [[i, j, z], [i + w, j, z], [i + w, j, z + h], [i, j, z + h]], fill);   // the wall with the window

  const furniture = v => {
    const c = v.ctx, s = v.scale;
    // the slab it all stands on
    flat(v, [[0, SIZE, 0], [SIZE, SIZE, 0], [SIZE, SIZE, -0.7], [0, SIZE, -0.7]], "#2b1d3a");
    flat(v, [[SIZE, 0, 0], [SIZE, SIZE, 0], [SIZE, SIZE, -0.7], [SIZE, 0, -0.7]], "#1e1430");
    for (let k = 0; k < SIZE; k++) v.ground(0, k, SIZE, 1.02, k % 2 ? "#5f4452" : "#583e4c");
    c.strokeStyle = "rgba(38,22,34,.35)"; c.lineWidth = s * 0.03;
    for (let k = 0; k < SIZE; k++) for (const at of [2.7 + (k * 3.1) % 5, 7.4 - (k * 1.7) % 3]) {
      const [x, y] = v.at(at, k), [x2, y2] = v.at(at, k + 1); c.beginPath(); c.moveTo(x, y); c.lineTo(x2, y2); c.stroke();
    }
    // two walls and their upper edges
    flat(v, [[0, 0, 0], [0, SIZE, 0], [0, SIZE, WALL], [0, 0, WALL]], "#4a3096");
    flat(v, [[0, 0, 0], [SIZE, 0, 0], [SIZE, 0, WALL], [0, 0, WALL]], "#38246f");
    flat(v, [[0, 0, WALL], [0, SIZE, WALL], [-0.35, SIZE, WALL], [-0.35, -0.35, WALL], [SIZE, -0.35, WALL], [SIZE, 0, WALL]], "#7b5ad6");
    flat(v, [[0, SIZE, -0.7], [0, SIZE, WALL], [-0.35, SIZE, WALL], [-0.35, SIZE, -0.7]], "#2c1c5c");
    flat(v, [[SIZE, 0, -0.7], [SIZE, 0, WALL], [SIZE, -0.35, WALL], [SIZE, -0.35, -0.7]], "#20143f");
    onLeft(v, 0, 0, SIZE, 0.38, "#5d41b4"); onRight(v, 0, 0, SIZE, 0.38, "#452d8a");
    // the window: night, a few stars, treetops
    onRight(v, 4.55, 3.55, 4.5, 4.1, "#cfc4ee"); onRight(v, 4.8, 3.8, 4, 3.6, "#17103a", 0.03);
    for (const [a, b] of [[5.3, 6.9], [6.2, 6.2], [8.3, 7.1], [7.9, 5.9], [5.6, 5.7], [6.4, 7.05]]) { const [x, y] = v.at(a, 0.03, b); c.fillStyle = "#f3edff"; c.beginPath(); c.arc(x, y, s * 0.045, 0, 7); c.fill(); }
    flat(v, [[4.8, 0.03, 3.8], [8.8, 0.03, 3.8], [8.8, 0.03, 4.7], [8.35, 0.03, 5.35], [7.9, 0.03, 4.75], [7.4, 0.03, 5.65], [6.85, 0.03, 4.7], [6.2, 0.03, 5.2], [5.7, 0.03, 4.6], [5.2, 0.03, 5.45], [4.8, 0.03, 4.8]], "#0b0820");
    onRight(v, 6.7, 3.8, 0.18, 3.6, "#cfc4ee", 0.04); onRight(v, 4.8, 5.5, 4, 0.16, "#cfc4ee", 0.04);
    v.box(4.4, 0, 4.8, 0.5, 3.35, 0.2, "#a99ad2");
    // a poster with the app's icon
    onRight(v, 0.85, 4.3, 2.8, 2.8, "#0b0911");
    const [p, q, r] = [v.at(0.95, 0.03, 7), v.at(3.55, 0.03, 7), v.at(0.95, 0.03, 4.4)];
    c.save(); c.transform((q[0] - p[0]) / 512, (q[1] - p[1]) / 512, (r[0] - p[0]) / 512, (r[1] - p[1]) / 512, ...p); World.icon(c); c.restore();
    // a rug, and the light of the moon on the floor
    v.ellipse(5.9, 6.3, 0, 2.75, "#2f1d66"); v.ellipse(5.9, 6.3, 0, 2.35, "#5a39b8"); v.ellipse(5.9, 6.3, 0, 1.5, "#2f1d66");
    flat(v, [[4.4, 3.8, 0], [8.9, 3.8, 0], [10, 7, 0], [5.9, 7, 0]], "rgba(205,190,255,.12)");
    // the bed under the window
    v.shadow(3.9, 0.3, 5.8, 3.2, 0.8);
    v.box(3.9, 0.3, 5.8, 3.2, 0, 0.55, "#7b5346");
    v.box(4, 0.4, 5.6, 3, 0.55, 0.75, "#ddd6ee");
    v.box(9.45, 0.3, 0.3, 3.2, 0.5, 2.2, "#8d6150");
  };

  /* The body under the blanket: strips along i, lit from the upper left. */
  const cover = (v, breath) => {
    const from = 4.25, to = 7.35, steps = 14, bands = 9, colour = "#8e5bff";
    const at = (k, m) => {
      const p = k / steps, i = from + (to - from) * p, a = Math.PI * m / bands;
      const wide = 0.62 + 0.62 * Math.sin(Math.min(1, p * 1.25) * Math.PI / 2) - 0.12 * p, high = 0.62 + 0.42 * p + 0.16 * Math.max(0, 0.35 - Math.abs(p - 0.12)) * 3 + breath * p;
      return [i, 1.9 - Math.cos(a) * wide, 1.44 + Math.sin(a) * high];
    };
    for (let m = 0; m < bands; m++) for (let k = 0; k < steps; k++) {
      const light = 0.34 * Math.sin(Math.PI * (m + 0.5) / bands) - 0.3 * (m / bands) + (k % 5 === 3 ? -0.05 : 0);
      const [p, q, r, t] = [at(k, m), at(k + 1.04, m), at(k + 1.04, m + 1.06), at(k, m + 1.06)];
      flat(v, [p, q, r, t], shade(colour, light));
    }
  };

  const sleeper = (v, breath) => {
    const c = v.ctx, s = v.scale;
    v.box(7.75, 0.7, 1.55, 2.4, 1.3, 0.5, "#f3edff", 0.2);
    v.box(3.95, 0.35, 3.75, 3.1, 1.28, 0.2, "#6a39d9");
    cover(v, breath);
    flat(v, [[7.2, 0.35, 1.5], [7.72, 0.35, 1.5], [7.72, 3.45, 1.5], [7.2, 3.45, 1.5]], "#ece4ff");
    flat(v, [[7.2, 3.45, 1.28], [7.72, 3.45, 1.28], [7.72, 3.45, 1.5], [7.2, 3.45, 1.5]], "#c6b6ee");
    const [hx, hy] = v.at(8.2, 1.9, 2.25);            // the head on the pillow
    c.fillStyle = "#4a2b22"; c.beginPath(); c.ellipse(hx + s * 0.13, hy - s * 0.12, s * 0.52, s * 0.47, 0.3, 0, 7); c.fill();
    c.fillStyle = "#e9b48c"; c.beginPath(); c.ellipse(hx - s * 0.08, hy + s * 0.02, s * 0.43, s * 0.4, 0, 0, 7); c.fill();
    c.fillStyle = "#4a2b22"; c.beginPath(); c.ellipse(hx + s * 0.1, hy - s * 0.27, s * 0.42, s * 0.2, 0.25, 0, 7); c.fill();
    c.fillStyle = "rgba(214,110,90,.35)"; c.beginPath(); c.arc(hx - s * 0.3, hy + s * 0.13, s * 0.08, 0, 7); c.arc(hx + s * 0.12, hy + s * 0.15, s * 0.08, 0, 7); c.fill();
    c.strokeStyle = "#5b3324"; c.lineWidth = s * 0.05; c.lineCap = "round";
    for (const dx of [-0.26, 0.06]) { c.beginPath(); c.arc(hx + s * dx, hy - s * 0.01, s * 0.09, 0.25, 2.9); c.stroke(); }
    c.beginPath(); c.arc(hx - s * 0.1, hy + s * 0.22, s * (0.05 + breath * 0.3), 0, 7); c.stroke();
  };

  const nightstand = (v, time) => {
    v.box(2.5, 0.25, 1.15, 1.5, 0, 1.55, "#7b5346");
    v.pane("left", 2.5, 1.76, 0.15, 0.35, 0.85, 0.9, "#5f3f38");
    v.box(2.65, 0.55, 0.9, 0.75, 1.55, 0.72, "#171326");
    const p = v.at(2.7, 1.31, 2.2), q = v.at(3.5, 1.31, 2.2), r = v.at(2.7, 1.31, 1.62), c = v.ctx;
    c.save();
    c.transform((q[0] - p[0]) / 100, (q[1] - p[1]) / 100, (r[0] - p[0]) / 60, (r[1] - p[1]) / 60, p[0], p[1]);
    c.fillStyle = "#ffd052"; c.font = '46px "Lilita One", sans-serif'; c.textAlign = "center"; c.textBaseline = "middle";
    c.fillText(time, 50, 32);
    c.restore();
  };

  const desk = v => {
    v.shadow(0.15, 1.1, 2.9, 7.6, 1);
    for (const [i, j] of [[0.2, 1.2], [2.65, 1.2], [0.2, 8.35], [2.65, 8.35]]) v.box(i, j, 0.3, 0.3, 0, 2.5, "#5c3a35");
    v.box(0.1, 1, 3, 7.8, 2.5, 0.26, "#a06b4f");
    v.box(1.95, 3.5, 0.8, 2.7, 2.76, 0.1, "#2a263c");
    for (let k = 0; k < 9; k++) v.box(2.03, 3.58 + k * 0.28, 0.62, 0.2, 2.86, 0.03, "#544e6e");
    v.box(2.1, 2.65, 0.5, 0.34, 2.76, 0.12, "#544e6e");
    v.tube(1.9, 7.75, 0.27, 2.76, 0.5, "#d9641e", "#3a2119");
    v.box(0.95, 4.35, 0.5, 0.9, 2.76, 0.6, "#242036");
  };

  const monitor = (v, picture, light) => {
    const { i, from, to, low, high } = SCREEN, c = v.ctx, e = 0.16;
    flat(v, [[i - 0.25, from - e, high + e], [i - 0.25, to + e, high + e], [i, to + e, high + e], [i, from - e, high + e]], "#3b3650");
    flat(v, [[i, to + e, low - e], [i - 0.25, to + e, low - e], [i - 0.25, to + e, high + e], [i, to + e, high + e]], "#2a263c");
    onLeft(v, from - e, low - e, to - from + 2 * e, high - low + 2 * e, "#141120", i);
    const p = v.at(i, to, high), q = v.at(i, from, high), r = v.at(i, to, low);
    c.save();
    c.beginPath(); c.moveTo(...p); c.lineTo(...q); c.lineTo(...v.at(i, from, low)); c.lineTo(...r); c.closePath();
    c.fillStyle = "#4b8b3f"; c.fill(); c.clip();
    if (picture?.width) {
      const w = picture.width, h = picture.height;
      c.transform((q[0] - p[0]) / w, (q[1] - p[1]) / w, (r[0] - p[0]) / h, (r[1] - p[1]) / h, p[0], p[1]);
      c.drawImage(picture, 0, 0);
    }
    c.restore();
    // what it throws on the desk, the floor and the wall
    c.save();
    c.globalCompositeOperation = "lighter";
    const [x, y] = v.at(i + 1.6, (from + to) / 2, 2.4), R = v.scale * 5.4, g = c.createRadialGradient(x, y, 0, x, y, R);
    g.addColorStop(0, `rgba(150,235,120,${0.24 * light})`); g.addColorStop(0.5, `rgba(120,215,110,${0.08 * light})`); g.addColorStop(1, "rgba(120,215,110,0)");
    c.fillStyle = g; c.fillRect(x - R, y - R, 2 * R, 2 * R);
    c.restore();
  };

  const tower = (v, time) => {
    v.shadow(0.4, 8.95, 2, 0.85, 1.4);
    v.box(0.4, 8.95, 2, 0.85, 0, 2.3, "#262138");
    v.pane("left", 0.4, 9.81, 0.2, 0.25, 1.6, 1.8, "#151222");
    const c = v.ctx;
    [[0.72, 1.52, "#a57bff"], [1.42, 1.52, "#f2b632"], [0.72, 0.68, "#f2b632"], [1.42, 0.68, "#a57bff"]].forEach(([a, z, colour], k) => {
      const [x, y] = v.at(0.4 + a, 9.82, z), r = v.scale * 0.22;
      c.strokeStyle = colour; c.lineWidth = v.scale * 0.07; c.beginPath(); c.ellipse(x, y, r * 0.72, r, 0.35, 0, 7); c.stroke();
      const a2 = time * 5 + k; c.beginPath(); c.moveTo(x, y); c.lineTo(x + Math.cos(a2) * r * 0.55, y + Math.sin(a2) * r * 0.75); c.stroke();
    });
  };

  const CAT = [5.4, 5.45, 1.62];
  const chair = (v, awake, time) => {                 // with a cat that has found its place; `awake` goes from 0 to 1
    const c = v.ctx, s = v.scale;
    v.ellipse(5.3, 5.3, 0, 0.95, "rgba(12,10,30,.3)");
    for (const a of [0.3, 1.6, 2.9, 4.1, 5.4]) { const [x, y] = v.at(5.3, 5.3, 0.25), [x2, y2] = v.at(5.3 + Math.cos(a), 5.3 + Math.sin(a), 0.08); c.strokeStyle = "#231e36"; c.lineWidth = s * 0.13; c.lineCap = "round"; c.beginPath(); c.moveTo(x, y); c.lineTo(x2, y2); c.stroke(); }
    v.tube(5.3, 5.3, 0.14, 0.2, 1, "#3b3650");
    v.box(4.45, 4.45, 1.7, 1.7, 1.15, 0.3, "#40316b", 0.06);
    v.box(4.6, 4.3, 1.4, 0.3, 1.5, 2.1, "#382a60", 0.03);
    const [x, y] = v.at(...CAT), dot = (px, py, r, fill) => { c.fillStyle = fill; c.beginPath(); c.arc(px, py, r * s, 0, 7); c.fill(); };
    c.strokeStyle = "#c97f33"; c.lineWidth = s * 0.15; c.lineCap = "round";
    if (awake > 0.05) {                                // the tail stands up and swings
      const swing = Math.sin(time * 5) * 0.12 * awake;
      c.beginPath(); c.moveTo(x + s * 0.5, y - s * 0.05);
      c.quadraticCurveTo(x + s * 0.95, y - s * 0.1, x + s * (0.82 + swing), y - s * (0.15 + 0.62 * awake)); c.stroke();
    }
    c.fillStyle = "#e39a4b"; c.beginPath(); c.ellipse(x, y - s * (0.1 + 0.05 * awake), s * (0.62 - 0.06 * awake), s * (0.36 + 0.06 * awake), 0, 0, 7); c.fill();
    if (awake <= 0.05) { c.beginPath(); c.arc(x + s * 0.06, y - s * 0.02, s * 0.46, 0.2, 2.2); c.stroke(); }
    const hx = x - s * 0.36, hy = y - s * (0.12 + 0.36 * awake);
    v.poly([[hx - s * 0.22, hy - s * 0.12], [hx - s * 0.17, hy - s * 0.4], [hx + s * 0.01, hy - s * 0.22]], "#e39a4b");
    v.poly([[hx + s * 0.02, hy - s * 0.22], [hx + s * 0.18, hy - s * 0.4], [hx + s * 0.23, hy - s * 0.12]], "#e39a4b");
    dot(hx, hy, 0.25, "#eeb069");
    c.strokeStyle = "#7a4518"; c.lineWidth = s * 0.035;
    for (const dx of [-0.1, 0.09]) {
      if (awake > 0.6) { dot(hx + s * dx, hy - s * 0.02, 0.05, "#3a2410"); dot(hx + s * (dx + 0.015), hy - s * 0.04, 0.017, "#fff"); }
      else { c.beginPath(); c.arc(hx + s * dx, hy, s * 0.05, 0.2, 2.9); c.stroke(); }
    }
    if (awake > 0.6) {
      v.poly([[hx - s * 0.035, hy + s * 0.055], [hx + s * 0.025, hy + s * 0.055], [hx - s * 0.005, hy + s * 0.09]], "#b8605a");
      c.globalAlpha = awake; c.fillStyle = "#f3edff"; c.font = `${s * 0.52}px "Lilita One", sans-serif`; c.textAlign = "center"; c.textBaseline = "middle";
      c.fillText("meow", hx - s * 0.15, hy - s * 0.72); c.globalAlpha = 1;
    }
  };

  class Scene {
    constructor(canvas) { this.canvas = canvas; this.ctx = canvas.getContext("2d"); this.still = document.createElement("canvas"); this.fit(); }
    fit() {
      const ratio = Math.min(devicePixelRatio || 1, 2), w = Math.round(this.canvas.clientWidth * ratio), h = Math.round(this.canvas.clientHeight * ratio);
      if (!w || !h || (w === this.w && h === this.h)) return;
      this.w = w; this.h = h;
      for (const c of [this.canvas, this.still]) { c.width = w; c.height = h; }
      const wide = w / h > 1.02, s = Math.min(w / (wide ? 13 : 10.6), h / 13.4);
      this.view = new View(this.ctx, s, wide ? w - s * 5.75 : w / 2, h * 0.5 - s * 0.7);
      const v = new View(this.still.getContext("2d"), s, this.view.x, this.view.y);
      this.trees(v);
      furniture(v);
      tower(v, 0); desk(v); nightstand(v, "");
    }
    trees(v) {                                        // the moon and the wood behind the house, both below the upper edge of the picture
      const c = v.ctx, s = v.scale, bleed = this.canvas.getBoundingClientRect().left < 2, wide = this.w / this.h > 1.02;
      const r = s * (wide ? 1.6 : 1.12), glow = r * 1.38, roof = v.at(0, SIZE, WALL)[0], y = glow + s * (wide ? 0.55 : 0.2), x = wide ? Math.max(glow + 2, roof - s * 0.35) : Math.max(glow + s * 0.15, roof + s * 0.35);
      c.fillStyle = "rgba(165,123,255,.17)"; c.beginPath(); c.arc(x, y, glow, 0, 7); c.fill();
      c.fillStyle = "#e6dbff"; c.beginPath(); c.arc(x, y, r, 0, 7); c.fill();
      c.fillStyle = "rgba(150,125,215,.42)"; for (const [a, b, q] of [[-0.35, -0.2, 0.24], [0.3, 0.32, 0.17], [0.28, -0.42, 0.12]]) { c.beginPath(); c.arc(x + a * r, y + b * r, q * r, 0, 7); c.fill(); }
      [[-3.4, 2.2, 1.75], [-3, 5.5, 1.5], [-2.4, 8.6, 2], [1.8, -3.2, 2.2], [5.2, -2.8, 2.1], [8.6, -2.4, 2.3], [-2.2, -2.4, 2.3], [11.2, -1.2, 1.7], [-1.2, 11.4, 1.7]].forEach(([i, j, big], k) => {
        const [tx, ty] = v.at(i, j), size = Math.min(big * 0.95, (ty / s - 0.25 - (k * 5 % 4) * 0.22) / 2.5);
        if (size > 0.6 && (bleed || tx > size * s)) World.pine(v, i, j, size, "#37209a");
      });
    }
    /* What is under a point of the picture: the cat, the monitor, or nothing to press. */
    under(px, py) {
      const v = this.view, ratio = this.w / this.canvas.clientWidth, x = px * ratio, y = py * ratio, [cx, cy] = v.at(...CAT), { i, from, to, low, high } = SCREEN;
      if (Math.hypot(x - cx + v.scale * 0.1, y - cy + v.scale * 0.2) < v.scale * 0.85) return "cat";
      const at = [v.at(i, to, high), v.at(i, from, high), v.at(i, from, low), v.at(i, to, low)];
      return at.every(([ax, ay], k) => { const [bx, by] = at[(k + 1) % 4]; return (bx - ax) * (y - ay) - (by - ay) * (x - ax) >= 0; }) ? "monitor" : "";
    }
    wake() { this.woken = performance.now(); }
    get awake() { const t = (performance.now() - (this.woken ?? -1e9)) / 1000; return Math.max(0, Math.min(1, t * 5, (4.2 - t) * 4)); }
    draw(time, picture, clock) {
      this.fit();
      if (!this.w) return;
      const c = this.ctx, v = this.view, s = v.scale;
      c.clearRect(0, 0, this.w, this.h);
      c.drawImage(this.still, 0, 0);
      tower(v, time);
      nightstand(v, clock);
      sleeper(v, 0.05 * Math.sin(time * 1.6));
      monitor(v, picture, 0.92 + 0.08 * Math.sin(time * 7) * Math.sin(time * 3.1));
      chair(v, this.awake, time);
      c.textAlign = "center"; c.textBaseline = "middle";
      for (let k = 0; k < 3; k++) {
        const p = (time * 0.22 + k / 3) % 1, [x, y] = v.at(8.4, 1.9, 2.9 + p * 3.2);
        c.globalAlpha = Math.min(1, p * 5) * Math.min(1, (1 - p) * 2.4);
        c.font = `${s * (0.42 + p * 0.55)}px "Lilita One", sans-serif`; c.fillStyle = "#f3edff";
        c.fillText("z", x + Math.sin(p * 6 + k) * s * 0.25 + s * 0.2, y);
      }
      c.globalAlpha = 1;
    }
  }
  return { Scene };
})();
