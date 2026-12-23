/* A picture of a night, to send to somebody: 1200 x 675, drawn from the same numbers as the chart. And the same night as a short film. */
const Card = (() => {
  const W = 1200, H = 675, INK = "#f1ecff", SOFT = "#bdb0e2", BACK = "#05030b", CYAN = "#2ce6ff", LILAC = "#b39bff";
  const text = (c, words, x, y, font, fill = INK, align = "left") => { c.font = font; c.fillStyle = fill; c.textAlign = align; c.textBaseline = "alphabetic"; c.fillText(words, x, y); };
  const big = size => `700 ${size}px Oxanium, sans-serif`, small = (size, weight = 500) => `${weight} ${size}px Figtree, sans-serif`;

  const brand = (c, x, y, size) => { c.save(); c.beginPath(); c.roundRect(x, y, size, size, size * 0.22); c.clip(); c.translate(x, y); c.scale(size / 512, size / 512); World.icon(c); c.restore(); };

  const cut = (c, x, y, w, h, size) => { c.beginPath(); c.moveTo(x, y); c.lineTo(x + w - size, y); c.lineTo(x + w, y + size); c.lineTo(x + w, y + h); c.lineTo(x + size, y + h); c.lineTo(x, y + h - size); c.closePath(); };
  const dark = (c, w, h) => {      // the same ground as the page: nearly black, a fine grid, light from two corners
    c.fillStyle = BACK; c.fillRect(0, 0, w, h);
    for (const [x, y, r, colour] of [[w * 0.9, 0, w * 0.75, "rgba(122, 66, 255, .34)"], [0, h, w * 0.55, "rgba(44, 230, 255, .10)"]]) {
      const light = c.createRadialGradient(x, y, 0, x, y, r); light.addColorStop(0, colour); light.addColorStop(1, "rgba(0, 0, 0, 0)");
      c.fillStyle = light; c.fillRect(0, 0, w, h);
    }
    c.fillStyle = "rgba(140, 110, 255, .07)";
    for (let x = 48; x < w; x += 48) c.fillRect(x, 0, 1, h);
    for (let y = 48; y < h; y += 48) c.fillRect(0, y, w, 1);
  };
  const rim = (c, x, y, w, h, size) => { const g = c.createLinearGradient(x, y, x + w, y + h); g.addColorStop(0, CYAN); g.addColorStop(0.3, "#8a52ff"); g.addColorStop(1, "#ff5ccf"); c.strokeStyle = g; c.lineWidth = 2; cut(c, x, y, w, h, size); c.stroke(); };

  const draw = night => {
    const canvas = document.createElement("canvas"), c = canvas.getContext("2d"), f = Nights.facts(night), { amount, clock } = Nights;
    canvas.width = W; canvas.height = H;
    dark(c, W, H);
    const shine = c.createLinearGradient(48, 0, 520, 0); shine.addColorStop(0, "#ffffff"); shine.addColorStop(1, LILAC);
    c.fillStyle = CYAN; c.fillRect(48, 42, 64, 3);
    text(c, "ONE NIGHT OF FARMING", 47, 92, big(42), shine);
    text(c, `${Nights.day(night.zero)}, ${clock(night.zero + night.battles[0][0])} to ${clock(night.zero + night.end)}`, 48, 136, small(25), SOFT);

    // the village at the end of the night, with the walls that were upgraded
    const film = new Replay.Film(document.createElement("canvas"), [540, 276]);
    film.load(night);
    film.draw(film.to);
    c.save(); cut(c, 612, 40, 540, 276, 26); c.clip(); c.drawImage(film.canvas, 612, 40); c.restore(); rim(c, 612, 40, 540, 276, 26);

    // the four numbers
    const numbers = [[amount(f.gold), "gold", "#c58a1a"], [amount(f.elixir), "elixir", "#d964d0"], [Math.round(f.attacks).toLocaleString("en-US"), f.attacks === 1 ? "attack" : "attacks"], [Math.round(f.walls).toLocaleString("en-US"), f.walls === 1 ? "wall upgraded" : "walls upgraded"]];
    numbers.forEach(([n, name, colour], k) => {
      const x = 48 + 282 * (k % 2), y = 204 + 85 * (k >> 1);
      text(c, n, x, y, big(40));
      if (colour) { c.fillStyle = colour; c.beginPath(); c.roundRect(x, y + 16, 15, 15, 3); c.fill(); }
      text(c, name, x + (colour ? 24 : 0), y + 31, small(22), SOFT);
    });

    // the chart
    const p = Nights.plan(night, 1104, 240, false, 34);
    text(c, p.title, 48, 370, small(21, 700));
    let x = W - 48;
    for (const [name, fill, w, h] of [[p.brick, INK, 13, 8], ["Elixir", "#d964d0", 14, 14], ["Gold", "#c58a1a", 14, 14]]) {
      text(c, name, x, 370, small(19), SOFT, "right"); x -= c.measureText(name).width + 12 + w;
      c.fillStyle = fill; c.beginPath(); c.roundRect(x, 363 - h / 2, w, h, 3); c.fill(); x -= 26;
    }
    c.save(); c.translate(48, 381);
    c.lineWidth = 1; for (const [x1, y1, x2, y2, stroke] of p.lines) { c.strokeStyle = stroke; c.beginPath(); c.moveTo(x1, y1); c.lineTo(x2, y2); c.stroke(); }
    for (const m of p.marks) for (const [d, fill] of m.bars) { c.fillStyle = fill; c.fill(new Path2D(d)); }
    c.fillStyle = INK; for (const [bx, by] of p.bricks) c.fillRect(bx, by, 7, 4);
    for (const [tx, ty, words, anchor, strong] of p.texts) text(c, words, tx, ty, small(16, strong ? 700 : 500), strong ? INK : SOFT, { start: "left", middle: "center" }[anchor]);
    c.restore();
    brand(c, 48, 626, 34); text(c, "Night Raider", 92, 652, big(23)); text(c, `${amount(f.rate)} per hour, ${amount(f.each, 2)} per attack`, W - 48, 652, small(20), SOFT, "right");
    return canvas;
  };

  /* The same night as a film: data(t) is its picture at that time, `seconds` is how long it plays. */
  const film = (night, seconds) => {
    const wide = 800, high = 540, sky = 286, canvas = Object.assign(document.createElement("canvas"), { width: wide, height: high }), c = canvas.getContext("2d", { willReadFrequently: true });
    const scene = new Replay.Film(document.createElement("canvas"), [wide, sky]), p = Nights.plan(night, wide - 64, 184, false, 30), { amount, clock, day } = Nights;
    const bars = p.marks.map(m => ({ x: m.x, bars: m.bars.map(([d, fill]) => [new Path2D(d), fill]) })), half = p.each ? 0 : (p.X(p.step) - p.X(0)) / 2;
    scene.load(night);
    scene.speed = Math.max(1, (scene.to - scene.from) / seconds);
    scene.coin = Replay.COIN * Math.max(1, night.battles.length / seconds / 6);       // in a long night a coin stands for more, or the sky would be full of them
    const sign = (words, x, y, size, room = 0) => {      // white words on a black plate, because the sky gets bright; right of the middle x is its right end
      c.font = big(size);
      const w = c.measureText(words).width + 28 + room, left = x > wide / 2 ? x - w : x;
      c.fillStyle = BACK; c.beginPath(); c.roundRect(left, y, w, 40, 9); c.fill();
      text(c, words, left + 14 + room, y + 20 + size * 0.36, big(size), "#fff");
    };
    const draw = t => {
      const over = t >= scene.to, sum = scene.sum(t), x = over ? Infinity : p.X(night.zero + t);
      c.fillStyle = BACK; c.fillRect(0, 0, wide, high);
      scene.draw(t);
      c.drawImage(scene.canvas, 0, 0);
      sign("Night Raider", 20, 18, 21, 30); brand(c, 26, 23, 30);
      sign(day(night.zero + t), wide - 20, 18, 21);
      sign(clock(night.zero + t), 20, sky - 58, 25);

      [[amount(sum.gold), "gold", "#c58a1a"], [amount(sum.elixir), "elixir", "#d964d0"], [sum.attacks.toLocaleString("en-US"), sum.attacks === 1 ? "attack" : "attacks"], [sum.walls.toLocaleString("en-US"), sum.walls === 1 ? "wall upgraded" : "walls upgraded", INK]].forEach(([n, name, colour], k) => {
        const left = 32 + [0, 218, 436, 584][k];
        text(c, n, left, sky + 42, big(31));
        if (colour) { c.fillStyle = colour; c.beginPath(); k < 3 ? c.roundRect(left, sky + 54, 12, 12, 3) : c.roundRect(left, sky + 57, 12, 7, 2); c.fill(); }
        text(c, name, left + (colour ? 19 : 0), sky + 65, small(16), SOFT);
      });

      c.save(); c.translate(32, high - 186);
      c.lineWidth = 1; for (const [x1, y1, x2, y2, stroke] of p.lines) { c.strokeStyle = stroke; c.beginPath(); c.moveTo(x1, y1); c.lineTo(x2, y2); c.stroke(); }
      for (const m of bars) { c.globalAlpha = m.x - half <= x ? 1 : 0.13; for (const [path, fill] of m.bars) { c.fillStyle = fill; c.fill(path); } }
      c.globalAlpha = 1;
      c.fillStyle = INK; for (const [bx, by] of p.bricks) if (bx <= x) c.fillRect(bx, by, 7, 4);
      for (const [tx, ty, words, anchor, strong] of p.texts) if (!strong || tx <= x) text(c, strong || anchor === "start" ? `${words}M` : words, tx, ty, small(13, strong ? 700 : 500), strong ? INK : SOFT, { start: "left", middle: "center" }[anchor]);
      if (!over) { c.fillStyle = "#ffc83d"; c.fillRect(Math.round(x), 18, 2, p.floor - 18); }
      c.restore();
    };
    return { width: wide, height: high, from: scene.from, to: scene.to, data: t => { draw(t); return c.getImageData(0, 0, wide, high).data; } };
  };
  return { draw, film };
})();
