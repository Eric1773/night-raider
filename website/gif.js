/* Writes a moving GIF: 255 colours for all pictures together, and of each picture only what changed. */
const Gif = (() => {
  const BINS = 32768, bin = (r, g, b) => r >> 3 << 10 | g >> 3 << 5 | b >> 3;      // colours that differ very little count as one
  const breathe = () => new Promise(done => setTimeout(done));

  /* The colours: those of the large flat areas as they are, the soft edges between them share what is left. */
  const palette = samples => {
    const count = new Uint32Array(BINS), sums = new Float64Array(BINS * 3);
    for (const data of samples) for (let i = 0; i < data.length; i += 4) {
      const k = bin(data[i], data[i + 1], data[i + 2]);
      count[k]++;
      for (let n = 0; n < 3; n++) sums[k * 3 + n] += data[i + n];
    }
    const mean = list => { const all = list.reduce((s, b) => s + b.n, 0); return [0, 1, 2].map(n => list.reduce((s, b) => s + b.c[n] * b.n, 0) / all); };
    const bins = [...count].flatMap((n, k) => n ? { n, k, c: [0, 1, 2].map(m => sums[k * 3 + m] / n) } : []).sort((a, b) => b.n - a.n);
    const box = list => {                              // how much a group of colours would gain when it is cut in two
      const wide = [0, 1, 2].map(n => list.reduce((m, b) => Math.max(m, b.c[n]), 0) - list.reduce((m, b) => Math.min(m, b.c[n]), 255)), most = Math.max(...wide);
      return { list, by: wide.indexOf(most), gain: list.length > 1 ? most * Math.sqrt(list.reduce((s, b) => s + b.n, 0)) : 0 };
    };
    const flat = bins.slice(0, 128), boxes = bins.length > 128 ? [box(bins.slice(128))] : [];
    while (boxes.length && flat.length + boxes.length < 255) {
      const at = boxes.reduce((a, b, k) => b.gain > boxes[a].gain ? k : a, 0), { list, by, gain } = boxes[at];
      if (!gain) break;
      list.sort((a, b) => a.c[by] - b.c[by]);
      let half = list.reduce((s, b) => s + b.n, 0) / 2, cut = 0;
      while (cut < list.length - 1 && (half -= list[cut].n) > 0) cut++;
      cut = Math.min(list.length - 1, Math.max(1, cut));
      boxes.splice(at, 1, box(list.slice(0, cut)), box(list.slice(cut)));
    }
    const colours = [...flat.map(b => b.c), ...boxes.map(b => mean(b.list))];
    const near = new Int16Array(BINS).fill(-1), nearest = c => {
      let best = 0, least = Infinity;
      colours.forEach((o, k) => { const d = 2 * (o[0] - c[0]) ** 2 + 4 * (o[1] - c[1]) ** 2 + 3 * (o[2] - c[2]) ** 2; if (d < least) { least = d; best = k; } });
      return best;
    };
    for (const b of bins) near[b.k] = nearest(b.c);
    return { colours, of: k => near[k] < 0 ? near[k] = nearest([(k >> 10 << 3) + 4, (k >> 5 & 31) * 8 + 4, (k & 31) * 8 + 4]) : near[k] };
  };

  /* Bytes in a file whose length is not known yet. */
  class Bytes {
    constructor() { this.data = new Uint8Array(1 << 20); this.length = 0; }
    one(b) { if (this.length === this.data.length) { const more = new Uint8Array(this.data.length * 2); more.set(this.data); this.data = more; } this.data[this.length++] = b; }
    add(...bytes) { for (const b of bytes) this.one(b); }
    words(...list) { for (const n of list) this.add(n & 255, n >> 8 & 255); }
    text(s) { for (const c of s) this.one(c.charCodeAt(0)); }
  }

  /* The compression of the format (LZW): runs that came before are named by a number. */
  const tree = new Uint16Array(4096 * 256);
  const pack = (out, px) => {
    let size = 9, next = 258, bits = 0, held = 0, run = px[0], begin;
    const block = () => { begin = out.length; out.add(0); }, close = () => { out.data[begin] = out.length - begin - 1; };
    const byte = b => { out.one(b); if (out.length - begin === 256) { close(); block(); } };
    const say = code => { bits |= code << held; held += size; while (held >= 8) { byte(bits & 255); bits >>>= 8; held -= 8; } };
    out.add(8);
    block();
    tree.fill(0);
    say(256);
    for (let i = 1; i < px.length; i++) {
      const key = run << 8 | px[i], known = tree[key];
      if (known) { run = known; continue; }
      say(run);
      if (next === 4096) { say(256); tree.fill(0); next = 258; size = 9; }
      else { if (next >= 1 << size) size++; tree[key] = next++; }
      run = px[i];
    }
    say(run);
    say(257);
    if (held) byte(bits & 255);
    close();
    if (out.length - begin > 1) out.add(0);
  };

  /* `draw(k)` gives the data of picture k (red, green, blue, opacity). The last one stays for `hold` hundredths of a second, the others for `delay`.
     `tell(part)` hears how far it is, and may answer false to give up. */
  const write = async ({ width, height, count, delay, hold, draw, tell }) => {
    const samples = [];
    for (let k = 0; k < 9; k++) { samples.push(draw(Math.round((count - 1) * k / 8)).slice()); await breathe(); }
    const { colours, of } = palette(samples), out = new Bytes(), clear = 255;
    out.text("GIF89a");
    out.words(width, height);
    out.add(0xf7, 0, 0);
    for (let k = 0; k < 256; k++) out.add(...(colours[k] || [0, 0, 0]).map(Math.round));
    out.add(0x21, 0xff, 11); out.text("NETSCAPE2.0"); out.add(3, 1, 0, 0, 0);          // again and again
    const before = new Uint8Array(width * height).fill(clear), now = new Uint8Array(width * height);
    let paused = performance.now(), shown = 0;                                          // where the time of the last written picture stands
    for (let k = 0; k < count; k++) {
      const data = draw(k), time = k === count - 1 ? hold : delay;
      let left = width, right = -1, top = height, bottom = -1;
      for (let y = 0, i = 0; y < height; y++) for (let x = 0; x < width; x++, i++) {
        const j = i * 4, c = now[i] = of(bin(data[j], data[j + 1], data[j + 2]));
        if (c !== before[i]) { if (x < left) left = x; if (x > right) right = x; if (y < top) top = y; bottom = y; }
      }
      if (right < 0) { const all = out.data[shown] + out.data[shown + 1] * 256 + time; out.data[shown] = all & 255; out.data[shown + 1] = all >> 8; }
      else {
        const w = right - left + 1, h = bottom - top + 1, px = new Uint8Array(w * h);
        for (let y = 0, i = 0; y < h; y++) for (let x = 0, j = (top + y) * width + left; x < w; x++, i++, j++) px[i] = now[j] === before[j] ? clear : now[j];
        out.add(0x21, 0xf9, 4, 0x05); shown = out.length; out.words(time); out.add(clear, 0);
        out.add(0x2c); out.words(left, top, w, h); out.add(0);
        pack(out, px);
        before.set(now);
      }
      if (performance.now() - paused > 30) { if (tell?.((k + 1) / count) === false) return null; await breathe(); paused = performance.now(); }
    }
    out.add(0x3b);
    return new Blob([out.data.subarray(0, out.length)], { type: "image/gif" });
  };
  return { write };
})();
