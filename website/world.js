/* A small isometric world on a canvas: ground, walls, buildings, trees and troops. Everything here is drawn by code and
   made up. Positions are tiles (i to the lower right, j to the lower left), heights are in tiles too.
   The light comes from the upper left. */
/* Safari before version 16 and Firefox before 112 cannot draw rounded rectangles by themselves. */
CanvasRenderingContext2D.prototype.roundRect ??= function (x, y, w, h, r) {
  this.moveTo(x + r, y);
  for (const [a, b, c, d] of [[x + w, y, x + w, y + h], [x + w, y + h, x, y + h], [x, y + h, x, y], [x, y, x + w, y]]) this.arcTo(a, b, c, d, r);
  this.closePath();
};

const World = (() => {
  const TILT = 0.7;                                   // height of a tile on the screen, for a width of 1

  const rgb = hex => [1, 3, 5].map(k => parseInt(hex.slice(k, k + 2), 16));
  const shade = (hex, by) => {                        // by < 0: darker, by > 0: lighter
    const to = by < 0 ? [18, 16, 44] : [255, 250, 226], part = Math.abs(by);
    return `rgb(${rgb(hex).map((v, k) => Math.round(v + (to[k] - v) * part)).join(",")})`;
  };

  class View {
    constructor(ctx, scale, x, y) { Object.assign(this, { ctx, scale, x, y }); }
    at(i, j, z = 0) {
      const s = this.scale;
      return [this.x + (i - j) * s / 2, this.y + (i + j) * s * TILT / 2 - z * s * 0.62];
    }
    poly(points, fill) {
      const c = this.ctx;
      c.beginPath();
      points.forEach(([x, y], n) => n ? c.lineTo(x, y) : c.moveTo(x, y));
      c.closePath();
      c.fillStyle = fill;
      c.fill();
    }
    ellipse(i, j, z, r, fill, stroke) {
      const c = this.ctx, [x, y] = this.at(i, j, z), rx = r * this.scale * 0.707;
      c.beginPath();
      c.ellipse(x, y, rx, rx * TILT, 0, 0, 7);
      if (fill) { c.fillStyle = fill; c.fill(); }
      if (stroke) { c.strokeStyle = stroke; c.stroke(); }
    }
    ground(i, j, w, d, fill) { this.poly([this.at(i, j), this.at(i + w, j), this.at(i + w, j + d), this.at(i, j + d)], fill); }
    shadow(i, j, w, d, h) {                           // on the ground, away from the light
      const k = h * 0.55;
      this.poly([this.at(i + w, j), this.at(i + w + k, j + k * 0.2), this.at(i + w + k, j + d + k * 0.2),
        this.at(i + k, j + d + k * 0.2), this.at(i, j + d)], "rgba(12,26,30,.26)");
    }
    /* A block; `slope` moves its upper edges inwards. */
    box(i, j, w, d, z, h, colour, slope = 0) {
      const t = z + h, s = slope;
      const A = this.at(i + s, j + s, t), B = this.at(i + w - s, j + s, t), C = this.at(i + w - s, j + d - s, t),
        D = this.at(i + s, j + d - s, t), b = this.at(i + w, j, z), c = this.at(i + w, j + d, z), e = this.at(i, j + d, z);
      this.poly([D, C, c, e], shade(colour, -0.1));
      this.poly([C, B, b, c], shade(colour, -0.38));
      this.poly([A, B, C, D], shade(colour, 0.16));
    }
    roof(i, j, w, d, z, h, colour) {
      const top = this.at(i + w / 2, j + d / 2, z + h), a = this.at(i, j + d, z), b = this.at(i + w, j + d, z),
        c = this.at(i + w, j, z);
      this.poly([a, b, top], shade(colour, 0.08));
      this.poly([b, c, top], shade(colour, -0.32));
    }
    tube(i, j, r, z, h, colour, top = colour) {
      const c = this.ctx, [x, y] = this.at(i, j, z), [, up] = this.at(i, j, z + h), rx = r * this.scale * 0.707;
      const g = c.createLinearGradient(x - rx, 0, x + rx, 0);
      g.addColorStop(0, shade(colour, 0.1)); g.addColorStop(0.35, colour); g.addColorStop(1, shade(colour, -0.45));
      c.beginPath();
      c.ellipse(x, y, rx, rx * TILT, 0, 0, Math.PI);
      c.lineTo(x - rx, up);
      c.ellipse(x, up, rx, rx * TILT, 0, Math.PI, 0, true);
      c.closePath();
      c.fillStyle = g;
      c.fill();
      this.ellipse(i, j, z + h, r, shade(top, 0.16));
    }
    dome(i, j, r, z, h, colour) {
      const c = this.ctx, [x, y] = this.at(i, j, z), rx = r * this.scale * 0.707, ry = h * this.scale * 0.62;
      const g = c.createRadialGradient(x - rx * 0.4, y - ry * 0.7, 1, x, y - ry * 0.2, rx * 1.3);
      g.addColorStop(0, shade(colour, 0.5)); g.addColorStop(0.4, colour); g.addColorStop(1, shade(colour, -0.42));
      c.beginPath();
      c.ellipse(x, y, rx, ry, 0, Math.PI, 0);
      c.ellipse(x, y, rx, rx * TILT, 0, 0, Math.PI);
      c.closePath();
      c.fillStyle = g;
      c.fill();
    }
    /* A flat picture on the left (j) or right (i) side of a block: a door, a window. */
    pane(side, i, j, along, z, w, h, fill) {
      const p = (a, up) => side === "left" ? this.at(i + a, j, up) : this.at(i, j - a, up);
      this.poly([p(along, z), p(along + w, z), p(along + w, z + h), p(along, z + h)], fill);
    }
  }

  /* --- what stands on the ground --------------------------------------------------------------------------------- */
  const STONE = "#c9c2ae", WOOD = "#b27a45", DARK = "#4a4f5c", GOLD = "#f7b92f", ELIXIR = "#e152cf";
  const pad = (v, i, j, n) => { v.ground(i + 0.08, j + 0.08, n - 0.16, n - 0.16, "rgba(94,84,52,.32)"); };

  const BUILDINGS = {
    hall: [4, (v, i, j, o) => {
      v.shadow(i + 0.4, j + 0.4, 3.2, 3.2, 3);
      v.box(i + 0.3, j + 0.3, 3.4, 3.4, 0, 0.7, STONE);
      v.box(i + 0.55, j + 0.55, 2.9, 2.9, 0.7, 1.3, "#d9b787");
      v.pane("left", i + 0.55, j + 3.45, 1.1, 0.7, 0.7, 0.95, "#5b3a24");
      for (const a of [0.35, 2.1]) v.pane("left", i + 0.55, j + 3.45, a, 1.1, 0.42, 0.5, o.lit ? "#ffd97a" : "#7b5a3c");
      for (const a of [0.5, 1.9]) v.pane("right", i + 3.45, j + 3.45, a, 1.1, 0.42, 0.5, o.lit ? "#ffc04d" : "#4d3827");
      v.roof(i + 0.3, j + 0.3, 3.4, 3.4, 2, 2, "#d65a38");
      const [x, y] = v.at(i + 2, j + 2, 4), s = v.scale;
      v.ctx.fillStyle = "#5b3a24";
      v.ctx.fillRect(x - s * 0.03, y - s * 0.75, s * 0.06, s * 0.8);
      v.poly([[x, y - s * 0.75], [x + s * 0.55, y - s * 0.6], [x, y - s * 0.42]], ELIXIR);
    }],
    gold: [3, (v, i, j, o) => {
      const full = o.full ?? 1;
      v.shadow(i + 0.3, j + 0.3, 2.4, 2.4, 1.3);
      v.box(i + 0.3, j + 0.3, 2.4, 2.4, 0, 0.85, WOOD);
      v.poly([v.at(i + 0.5, j + 0.5, 0.86), v.at(i + 2.5, j + 0.5, 0.86), v.at(i + 2.5, j + 2.5, 0.86), v.at(i + 0.5, j + 2.5, 0.86)], "#5a3819");
      if (full > 0.02) v.dome(i + 1.5, j + 1.5, 1.05, 0.86, 0.2 + 0.95 * full, GOLD);
      for (const [a, b] of [[1, 1.7], [1.6, 1.2], [1.9, 1.9], [1.3, 2.1]]) if (full > 0.4)
        v.ellipse(i + a, j + b, 1.15 + 0.4 * full - Math.hypot(a - 1.5, b - 1.5) * 0.7, 0.16, "#fff0a8");
      for (const [a, b] of [[0.3, 2.42], [2.42, 2.42], [2.42, 0.3]]) v.box(i + a, j + b, 0.28, 0.28, 0, 1.15, "#8a5a2c");
    }],
    elixir: [3, (v, i, j, o) => {
      const full = o.full ?? 1;
      v.shadow(i + 0.4, j + 0.4, 2.2, 2.2, 2.2);
      v.tube(i + 1.5, j + 1.5, 1.35, 0, 0.35, STONE);
      if (full > 0.02) v.tube(i + 1.5, j + 1.5, 1.05, 0.35, 1.5 * full, ELIXIR, "#f59be9");
      const c = v.ctx, [x, y] = v.at(i + 1.5, j + 1.5, 0.35), rx = 1.05 * v.scale * 0.707, h = 1.5 * v.scale * 0.62;
      c.fillStyle = "rgba(225,240,250,.2)";
      c.fillRect(x - rx, y - h, rx * 2, h);
      c.fillStyle = "rgba(255,255,255,.55)";
      c.fillRect(x - rx * 0.72, y - h * 0.92, rx * 0.16, h * 0.8);
      v.tube(i + 1.5, j + 1.5, 1.14, 1.85, 0.22, "#8b93a3");
      v.dome(i + 1.5, j + 1.5, 0.75, 2.07, 0.5, "#a7afbd");
    }],
    mine: [2, (v, i, j) => {
      v.shadow(i + 0.2, j + 0.3, 1.6, 1.5, 0.9);
      v.dome(i + 1, j + 0.9, 0.85, 0, 0.8, "#a89d86");
      v.pane("left", i + 0.55, j + 1.55, 0.1, 0, 0.75, 0.75, "#3a2a1d");
      v.box(i + 0.9, j + 1.35, 0.62, 0.5, 0.12, 0.34, "#7a5a3a");
      v.dome(i + 1.21, j + 1.6, 0.34, 0.46, 0.28, GOLD);
    }],
    drop: [2, (v, i, j) => {
      v.shadow(i + 0.3, j + 0.3, 1.4, 1.4, 1.1);
      v.box(i + 0.25, j + 0.25, 1.5, 1.5, 0, 0.3, WOOD);
      v.tube(i + 1, j + 1, 0.55, 0.3, 0.7, ELIXIR, "#f59be9");
      v.dome(i + 1, j + 1, 0.57, 1, 0.45, "#c9d3df");
    }],
    cannon: [3, (v, i, j) => {
      v.shadow(i + 0.5, j + 0.5, 2, 2, 0.8);
      v.tube(i + 1.5, j + 1.5, 1.15, 0, 0.4, STONE);
      v.tube(i + 1.5, j + 1.5, 0.7, 0.4, 0.4, WOOD);
      const c = v.ctx, [x, y] = v.at(i + 1.5, j + 1.5, 1.05), [x2, y2] = v.at(i + 1.3, j + 3, 1.25);
      c.lineCap = "round";
      for (const [w, col] of [[0.62, "#2f333d"], [0.4, "#565c69"]]) {
        c.strokeStyle = col; c.lineWidth = v.scale * w;
        c.beginPath(); c.moveTo(x, y); c.lineTo(x2, y2); c.stroke();
      }
    }],
    tower: [3, (v, i, j) => {
      v.shadow(i + 0.6, j + 0.6, 1.8, 1.8, 3);
      v.box(i + 0.6, j + 0.6, 1.8, 1.8, 0, 2.1, WOOD, 0.25);
      v.box(i + 0.5, j + 0.5, 2, 2, 2.1, 0.32, "#8a5a2c");
      v.box(i + 0.8, j + 0.8, 1.4, 1.4, 2.42, 0.4, "#d9b787");
      v.roof(i + 0.55, j + 0.55, 1.9, 1.9, 2.82, 0.95, "#2f8f83");
    }],
    crystal: [3, (v, i, j) => {
      v.shadow(i + 0.6, j + 0.6, 1.8, 1.8, 2.4);
      v.box(i + 0.5, j + 0.5, 2, 2, 0, 1.6, "#7d86a0", 0.3);
      v.box(i + 0.7, j + 0.7, 1.6, 1.6, 1.6, 0.25, STONE);
      const [x, y] = v.at(i + 1.5, j + 1.5, 1.85), s = v.scale;
      v.poly([[x, y - s * 1.2], [x - s * 0.36, y - s * 0.55], [x, y]], "#9be4ff");
      v.poly([[x, y - s * 1.2], [x + s * 0.36, y - s * 0.55], [x, y]], "#3f9ed0");
    }],
    mortar: [3, (v, i, j) => {
      v.shadow(i + 0.4, j + 0.4, 2.2, 2.2, 0.6);
      v.tube(i + 1.5, j + 1.5, 1.3, 0, 0.35, "#9b8f7a");
      v.tube(i + 1.5, j + 1.5, 0.75, 0.35, 0.6, DARK);
      v.ellipse(i + 1.5, j + 1.5, 0.95, 0.5, "#15171d");
    }],
    hut: [2, (v, i, j, o) => {
      v.shadow(i + 0.3, j + 0.3, 1.4, 1.4, 1.2);
      v.box(i + 0.3, j + 0.3, 1.4, 1.4, 0, 0.75, "#d9b787");
      v.pane("left", i + 0.3, j + 1.7, 0.45, 0, 0.42, 0.55, o.lit ? "#ffc04d" : "#5b3a24");
      v.roof(i + 0.12, j + 0.12, 1.76, 1.76, 0.75, 1, "#c98b34");
    }],
    camp: [4, (v, i, j) => {
      v.ellipse(i + 2, j + 2, 0, 1.85, "rgba(150,118,70,.55)");
      for (const [a, b] of [[1.2, 2.4], [2.6, 1.4], [2.4, 2.8]]) v.box(i + a, j + b, 0.7, 0.24, 0, 0.18, "#7a5a3a");
      v.dome(i + 2, j + 2, 0.34, 0.05, 0.85, "#ff8a2b");
      v.dome(i + 2, j + 2.05, 0.18, 0.05, 0.5, "#ffe27a");
    }],
  };

  const WALLS = ["#cfc8b4", "#e8b23a", "#8c62c9", "#4f9fd8"];
  const wall = (v, i, j, level = 0, h = 0.85) => {
    v.shadow(i + 0.06, j + 0.06, 0.88, 0.88, h);
    v.box(i + 0.06, j + 0.06, 0.88, 0.88, 0, h, WALLS[level % WALLS.length]);
    v.box(i + 0.2, j + 0.2, 0.6, 0.6, h, 0.14, WALLS[level % WALLS.length]);
  };

  const rubble = (v, i, j, n) => {
    pad(v, i, j, n);
    v.ellipse(i + n / 2, j + n / 2, 0, n * 0.4, "rgba(52,44,38,.6)");
    for (let k = 0; k < 7; k++) {
      const a = k * 2.4, r = n * 0.09 * (1 + k % 3);
      v.box(i + n / 2 + Math.cos(a) * r - 0.2, j + n / 2 + Math.sin(a) * r - 0.2, 0.42, 0.36, 0, 0.16 + 0.1 * (k % 2), k % 2 ? "#8d8573" : "#6f6250", 0.08);
    }
  };

  const building = (v, kind, i, j, options = {}) => { pad(v, i, j, BUILDINGS[kind][0]); BUILDINGS[kind][1](v, i, j, options); };
  const size = kind => BUILDINGS[kind][0];

  const pine = (v, i, j, s = 1, leaf = "#2f7a4d") => {
    const [x, y] = v.at(i, j), u = v.scale * s, c = v.ctx;
    c.fillStyle = "rgba(12,26,30,.24)";
    c.beginPath(); c.ellipse(x + u * 0.55, y + u * 0.12, u * 0.95, u * 0.36, 0.2, 0, 7); c.fill();
    c.fillStyle = "#6b4a2f"; c.fillRect(x - u * 0.12, y - u * 0.35, u * 0.24, u * 0.42);
    for (let k = 0; k < 3; k++) {
      const w = u * (0.92 - 0.2 * k), base = y - u * (0.25 + 0.62 * k), top = base - u * (1.15 - 0.08 * k);
      v.poly([[x, top], [x - w, base - u * 0.06], [x - w * 0.45, base + u * 0.12], [x, base + u * 0.17]], shade(leaf, 0.1 + 0.05 * k));
      v.poly([[x, top], [x + w, base - u * 0.06], [x + w * 0.45, base + u * 0.12], [x, base + u * 0.17]], shade(leaf, -0.3 + 0.05 * k));
    }
  };

  const bush = (v, i, j, s = 1, leaf = "#4c9a45") => {
    const [x, y] = v.at(i, j), u = v.scale * s, c = v.ctx;
    c.fillStyle = "rgba(12,26,30,.22)";
    c.beginPath(); c.ellipse(x + u * 0.3, y + u * 0.06, u * 0.95, u * 0.36, 0, 0, 7); c.fill();
    for (const [a, b, r, f] of [[0.42, -0.3, 0.52, -0.3], [-0.42, -0.32, 0.55, -0.02], [0, -0.62, 0.62, 0.08], [-0.16, -0.78, 0.34, 0.24]]) {
      c.fillStyle = shade(leaf, f); c.beginPath(); c.arc(x + a * u, y + b * u, r * u, 0, 7); c.fill();
    }
  };

  const rock = (v, i, j, s = 1, colour = "#a7a493") => {
    const [x, y] = v.at(i, j), u = v.scale * s;
    v.poly([[x - u * 0.7, y], [x - u * 0.4, y - u * 0.6], [x + u * 0.05, y - u * 0.78], [x + u * 0.1, y + u * 0.12]], shade(colour, 0.1));
    v.poly([[x + u * 0.05, y - u * 0.78], [x + u * 0.62, y - u * 0.36], [x + u * 0.72, y], [x + u * 0.1, y + u * 0.12]], shade(colour, -0.34));
  };

  /* --- what moves ----------------------------------------------------------------------------------------------- */
  const dragon = (v, i, j, time, facing = 1, colour = "#3b8be0") => {
    const c = v.ctx, s = v.scale * 1.5, [gx, gy] = v.at(i, j), y = gy - s * (1.35 + 0.07 * Math.sin(time * 5));
    c.fillStyle = "rgba(12,26,30,.28)";
    c.beginPath(); c.ellipse(gx, gy, s * 0.6, s * 0.24, 0, 0, 7); c.fill();
    const flap = 0.62 + 0.42 * Math.sin(time * 11);
    const shape = (fill, draw) => { c.fillStyle = fill; c.beginPath(); draw(); c.closePath(); c.fill(); };
    const oval = (x, y, rx, ry, fill, turn = 0) => { c.fillStyle = fill; c.beginPath(); c.ellipse(x, y, rx, ry, turn, 0, 7); c.fill(); };
    const wing = (dx, skin, bone) => {
      const up = y => -0.16 + (y + 0.16) * flap;
      shape(skin, () => {
        c.moveTo(0.16 + dx, -0.14); c.quadraticCurveTo(0.06 + dx, up(-0.8), -0.26 + dx, up(-1.24));
        c.quadraticCurveTo(-0.34 + dx, up(-0.9), -0.68 + dx, up(-0.92)); c.quadraticCurveTo(-0.6 + dx, up(-0.6), -0.92 + dx, up(-0.46));
        c.quadraticCurveTo(-0.5 + dx, up(-0.34), -0.3 + dx, -0.02);
      });
      c.strokeStyle = bone; c.lineWidth = 0.075; c.lineCap = c.lineJoin = "round";
      c.beginPath(); c.moveTo(0.12 + dx, -0.14); c.quadraticCurveTo(0.06 + dx, up(-0.8), -0.26 + dx, up(-1.24)); c.stroke();
      c.lineWidth = 0.04;
      c.beginPath(); c.moveTo(0.02 + dx, -0.14); c.lineTo(-0.66 + dx, up(-0.9)); c.moveTo(-0.06 + dx, -0.1); c.lineTo(-0.9 + dx, up(-0.46)); c.stroke();
    };
    const dark = shade(colour, -0.34);
    c.save();
    c.translate(gx, y); c.scale(facing * s, s);
    wing(0.24, shade(colour, -0.2), dark);
    shape(colour, () => { c.moveTo(-0.22, -0.2); c.quadraticCurveTo(-0.8, -0.04, -1, -0.42); c.lineTo(-1.1, -0.36); c.quadraticCurveTo(-0.92, 0.32, -0.2, 0.28); });
    shape(dark, () => { c.moveTo(-1.28, -0.36); c.lineTo(-1.06, -0.72); c.lineTo(-0.9, -0.36); });
    oval(0.2, 0.32, 0.1, 0.14, dark); oval(-0.14, 0.32, 0.12, 0.15, dark);
    oval(0, 0.02, 0.45, 0.33, colour);
    oval(0.12, 0.14, 0.31, 0.19, "#f3e0a6", -0.12);
    c.strokeStyle = colour; c.lineWidth = 0.27; c.lineCap = "round";
    c.beginPath(); c.moveTo(0.26, -0.08); c.quadraticCurveTo(0.5, -0.16, 0.58, -0.44); c.stroke();
    shape("#f3e0a6", () => { c.moveTo(0.5, -0.66); c.lineTo(0.26, -0.98); c.lineTo(0.66, -0.74); });
    oval(0.66, -0.54, 0.25, 0.2, colour); oval(0.88, -0.47, 0.17, 0.12, shade(colour, 0.12));
    oval(0.7, -0.6, 0.075, 0.085, "#fffbe6"); oval(0.73, -0.59, 0.038, 0.05, "#14201d");
    wing(-0.04, shade(colour, 0.38), shade(colour, -0.1));
    c.restore();
    return [gx, y];
  };

  const balloon = (v, i, j, time) => {
    const c = v.ctx, s = v.scale * 1.25, [gx, gy] = v.at(i, j), y = gy - s * (2.1 + 0.08 * Math.sin(time * 3 + i));
    c.fillStyle = "rgba(12,26,30,.28)";
    c.beginPath(); c.ellipse(gx, gy, s * 0.48, s * 0.2, 0, 0, 7); c.fill();
    c.strokeStyle = "#4a3320"; c.lineWidth = s * 0.05;
    c.beginPath(); c.moveTo(gx - s * 0.36, y + s * 0.4); c.lineTo(gx - s * 0.2, y + s * 0.86); c.moveTo(gx + s * 0.36, y + s * 0.4); c.lineTo(gx + s * 0.2, y + s * 0.86); c.stroke();
    c.fillStyle = "#8a5a2c"; c.fillRect(gx - s * 0.24, y + s * 0.8, s * 0.48, s * 0.32);
    c.fillStyle = "#6b4423"; c.fillRect(gx + s * 0.04, y + s * 0.8, s * 0.2, s * 0.32);
    const g = c.createRadialGradient(gx - s * 0.2, y - s * 0.25, s * 0.05, gx, y, s * 0.74);
    g.addColorStop(0, "#ffb199"); g.addColorStop(0.45, "#d8432f"); g.addColorStop(1, "#7d1c26");
    c.fillStyle = g;
    c.beginPath(); c.moveTo(gx - s * 0.2, y + s * 0.7);
    c.bezierCurveTo(gx - s * 0.86, y + s * 0.2, gx - s * 0.72, y - s * 0.66, gx, y - s * 0.66);
    c.bezierCurveTo(gx + s * 0.72, y - s * 0.66, gx + s * 0.86, y + s * 0.2, gx + s * 0.2, y + s * 0.7); c.fill();
    c.fillStyle = "rgba(255,236,190,.5)";
    c.beginPath(); c.moveTo(gx - s * 0.08, y + s * 0.7); c.quadraticCurveTo(gx - s * 0.34, y - s * 0.1, gx, y - s * 0.66);
    c.quadraticCurveTo(gx + s * 0.34, y - s * 0.1, gx + s * 0.08, y + s * 0.7); c.fill();
    return [gx, y];
  };

  /* The hero: a hooded figure on a small cloud, with a staff that glows. */
  const warden = (v, i, j, time) => {
    const c = v.ctx, s = v.scale * 1.3, [gx, gy] = v.at(i, j), y = gy - s * (1.35 + 0.06 * Math.sin(time * 4));
    c.fillStyle = "rgba(12,26,30,.28)";
    c.beginPath(); c.ellipse(gx, gy, s * 0.42, s * 0.18, 0, 0, 7); c.fill();
    v.poly([[gx, y - s * 0.62], [gx - s * 0.42, y + s * 0.42], [gx, y + s * 0.56], [gx + s * 0.42, y + s * 0.42]], "#5b3fa0");
    v.poly([[gx, y - s * 0.62], [gx, y + s * 0.56], [gx + s * 0.42, y + s * 0.42]], "#41297d");
    c.fillStyle = "#f1cda5"; c.beginPath(); c.arc(gx, y - s * 0.42, s * 0.2, 0, 7); c.fill();
    c.fillStyle = "#f4f1ea"; v.poly([[gx - s * 0.17, y - s * 0.36], [gx + s * 0.17, y - s * 0.36], [gx, y + s * 0.12]], "#f4f1ea");
    c.fillStyle = "#6d4bbd"; c.beginPath(); c.arc(gx, y - s * 0.48, s * 0.25, Math.PI, 0); c.fill();
    c.strokeStyle = "#8a5a2c"; c.lineWidth = s * 0.09; c.lineCap = "round";
    c.beginPath(); c.moveTo(gx + s * 0.45, y + s * 0.45); c.lineTo(gx + s * 0.45, y - s * 0.62); c.stroke();
    c.fillStyle = "#ffe27a"; c.beginPath(); c.arc(gx + s * 0.45, y - s * 0.72, s * (0.15 + 0.03 * Math.sin(time * 9)), 0, 7); c.fill();
    return [gx, y];
  };

  const SPELLS = { rage: ["236,74,216", "255,196,250"], heal: ["255,208,72", "255,244,186"] };
  const spell = (v, i, j, r, strength, kind = "rage") => {             // a ring of light on the ground
    const c = v.ctx, [fill, edge] = SPELLS[kind];
    c.lineWidth = v.scale * 0.14;
    v.ellipse(i, j, 0, r, `rgba(${fill},${0.4 * strength})`, `rgba(${edge},${0.95 * strength})`);
    c.lineWidth = v.scale * 0.07;
    v.ellipse(i, j, 0, r * 0.62, `rgba(${fill},${0.16 * strength})`, `rgba(${edge},${0.6 * strength})`);
  };

  const bar = (v, x, y, part, colour) => {            // a health bar: an even strip in a dark frame
    const c = v.ctx, w = v.scale * 1.5, h = Math.max(4, v.scale * 0.26);
    c.fillStyle = "#17191d"; c.fillRect(x - w / 2, y, w, h);
    c.fillStyle = colour; c.fillRect(x - w / 2 + 1, y + 1, (w - 2) * Math.max(0, part), h - 2);
  };

  /* The app's icon in a box of 512 x 512: a raider with a hood in front of the moon. */
  const ICON = [["#0b0911", "M0 0H512V512H0Z"], ["#26164a", "M64 236a192 192 0 1 0 384 0a192 192 0 1 0-384 0Z"],
    ["#8e5bff", "M58 512C64 420 104 366 140 326 110 218 168 98 294 40 290 72 300 94 319 120 372 188 393 262 365 328 402 368 444 420 450 512Z"],
    ["#6a39d9", "M294 40C290 72 300 94 319 120 372 188 393 262 365 328 402 368 444 420 450 512H254V130C268 100 282 72 294 40Z"],
    ["#0b0911", "M254 144C190 178 158 240 164 303 170 360 206 402 254 412 302 402 338 360 344 303 350 240 318 178 254 144Z"],
    ["#f3edff", "M184 268C211 268 234 282 244 309 217 317 191 303 184 268ZM324 268C297 268 274 282 264 309 291 317 317 303 324 268Z"], ["#ffc83d", "M254 424l31 39-31 39-31-39z"]];
  const icon = c => { for (const [fill, path] of ICON) { c.fillStyle = fill; c.fill(new Path2D(path)); } };

  /* --- ground and a whole base ---------------------------------------------------------------------------------- */
  const field = (v, n, [a, b], edge) => {             // a square of n x n tiles with a border
    v.ground(-1.2, -1.2, n + 2.4, n + 2.4, edge);
    for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) v.ground(i, j, 1.02, 1.02, (i + j) % 2 ? a : b);
  };

  const line = (from, to, fixed, along) => Array.from({ length: to - from + 1 }, (_, k) => along === "i" ? [from + k, fixed] : [fixed, from + k]);
  const ring = (a, b) => [...line(a, b, a, "i"), ...line(a, b, b, "i"), ...line(a + 1, b - 1, a, "j"), ...line(a + 1, b - 1, b, "j")];

  /* Three layouts on 28 x 28 tiles. [kind, i, j]; walls as tiles. */
  const LAYOUTS = [
    {
      walls: [...ring(9, 18), ...ring(4, 23), ...line(5, 8, 13, "j"), ...line(19, 22, 14, "j"), ...line(5, 8, 14, "i"), ...line(19, 22, 13, "i")],
      items: [["hall", 12, 12], ["gold", 5, 9], ["elixir", 15, 5], ["gold", 19, 15], ["elixir", 9, 19], ["cannon", 5, 5], ["tower", 10, 5],
        ["crystal", 20, 5], ["mortar", 5, 19], ["cannon", 20, 20], ["tower", 15, 20], ["crystal", 5, 15], ["mortar", 20, 9], ["mine", 1, 8], ["mine", 1, 16],
        ["drop", 8, 1], ["drop", 17, 1], ["mine", 25, 9], ["drop", 25, 17], ["mine", 9, 25], ["drop", 18, 25], ["hut", 1, 1], ["hut", 25, 25], ["hut", 25, 1], ["hut", 1, 25]],
    },
    {
      walls: [...ring(6, 15), ...ring(15, 23), ...ring(6, 23)],
      items: [["hall", 9, 9], ["elixir", 18, 17], ["gold", 18, 20], ["gold", 7, 17], ["elixir", 11, 19], ["tower", 7, 20], ["cannon", 17, 7], ["crystal", 20, 7], ["mortar", 17, 11],
        ["cannon", 20, 11], ["tower", 2, 10], ["crystal", 10, 2], ["cannon", 2, 18], ["mortar", 18, 2], ["mine", 1, 5], ["drop", 5, 1], ["drop", 25, 8],
        ["mine", 25, 14], ["mine", 9, 25], ["drop", 15, 25], ["hut", 1, 1], ["hut", 25, 25], ["camp", 23, 1], ["hut", 1, 25]],
    },
    {
      walls: [...ring(8, 19), ...line(9, 18, 13, "i"), ...line(9, 18, 14, "j")],
      items: [["hall", 15, 9], ["elixir", 24, 6], ["elixir", 24, 10], ["gold", 21, 3], ["gold", 24, 14], ["tower", 9, 9], ["crystal", 9, 15], ["cannon", 15, 15], ["mortar", 11, 15],
        ["cannon", 3, 6], ["tower", 4, 13], ["mortar", 4, 19], ["cannon", 12, 3], ["crystal", 12, 22], ["tower", 20, 21], ["mine", 1, 10], ["mine", 1, 17],
        ["drop", 7, 1], ["drop", 16, 1], ["mine", 8, 25], ["drop", 16, 25], ["hut", 1, 1], ["hut", 25, 25], ["hut", 1, 25], ["camp", 3, 22]],
    },
  ];
  /* The same layout seen from another side. */
  const turned = (layout, flip, swap) => {
    const move = (i, j, n) => { if (flip) i = 28 - n - i; return swap ? [j, i] : [i, j]; };
    return { walls: layout.walls.map(([i, j]) => move(i, j, 1)), items: layout.items.map(([kind, i, j]) => [kind, ...move(i, j, size(kind))]) };
  };

  return { View, TILT, shade, building, size, wall, rubble, pine, bush, rock, dragon, balloon, warden, spell, bar, icon, field, LAYOUTS, turned, GOLD, ELIXIR };
})();
