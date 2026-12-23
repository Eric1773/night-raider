/* How much a base must have: every base of a night as a dot, and what an hour would bring with other limits. */
const Limits = (() => {
  const { svg } = Nights, STEP = 50_000;
  const takes = ([g, e], { gold, elixir, rule }) => rule === "both" ? g >= gold && e >= elixir : g >= gold || e >= elixir;

  /* An attack brings a part of what the base has, and the bonus. Both are the average of the night, and so are the times. */
  const model = night => {
    const known = night.battles.filter(b => b[2] + b[3]), all = night.seen, [attack, skip] = night.pace;
    if (known.length < 5 || all.length < 20) return null;
    const mean = f => known.reduce((s, b) => s + f(b), 0) / known.length, won = mean(b => b[4] + b[5]), had = mean(b => b[2] + b[3]);
    const bonus = Math.min(500_000, won * 0.3), share = Math.min(0.95, Math.max(0.05, (won - bonus) / had));
    const top = Math.max(1_000_000, Math.ceil(Math.max(...all.map(b => Math.max(b[0], b[1]))) / 500_000) * 500_000);
    const of = limits => {
      const taken = all.filter(b => takes(b, limits)), loot = taken.reduce((s, [g, e]) => s + bonus + share * (g + e), 0), fight = taken.length * attack, seconds = fight + (all.length - taken.length) * skip;
      return { attacks: taken.length, each: taken.length ? loot / taken.length : 0, rate: loot / seconds * 3600, fight: fight / seconds };
    };
    const every = rule => Array.from({ length: top / STEP + 1 }, (_, k) => ({ gold: k * STEP, elixir: k * STEP, rule }));
    const best = rule => {                             // the same limit for gold and elixir, and all that come close to it
      const tries = every(rule).map(l => ({ at: l.gold, ...of(l) })).filter(t => t.attacks >= Math.max(5, all.length * 0.04)), most = Math.max(...tries.map(t => t.rate)), k = tries.findIndex(t => t.rate === most);
      let from = k, to = k;
      while (tries[from - 1]?.rate > most * 0.97) from--;
      while (tries[to + 1]?.rate > most * 0.97) to++;
      return { ...tries[k], from: tries[from].at, to: tries[to].at };
    };
    /* The limits that the bot had, as far as its choices show them. */
    const right = l => all.filter(b => takes(b, l) === !!b[2]).length, skipped = all.some(b => !b[2]);
    const began = skipped ? [...every("either"), ...every("both")].map(l => [right(l), l]).reduce((a, b) => b[0] > a[0] ? b : a)[1] : { gold: best("either").at, elixir: best("either").at, rule: "either" };
    return { of, best, top, share, bonus, attack, skip, skipped, began };
  };

  const draw = (box, night, m, { say, move }) => {
    const W = box.clientWidth, H = Math.round(Math.min(580, Math.max(300, W * 0.92))), left = 32, right = 12, top = 30, bottom = 48, w = W - left - right, h = H - top - bottom;
    if (!W) return null;
    const X = n => left + w * n / m.top, Y = n => top + h * (1 - n / m.top), r = W < 460 ? 4 : 5;
    const root = svg("svg", { viewBox: `0 0 ${W} ${H}`, height: H, role: "img", "aria-label": `The ${night.seen.length} bases of the night by their gold and elixir. Those with less than the limits are skipped. The sliders beside the picture move the limits.` });
    const text = (x, y, words, anchor = "middle") => { svg("text", { x, y, "text-anchor": anchor }, root).textContent = words; };
    const area = svg("path", { fill: "rgba(5,3,10,.55)" }, root), step = m.top > 5e6 ? 2e6 : m.top > 3e6 ? 1e6 : 5e5;
    for (let n = 0; n <= m.top; n += step) {
      svg("path", { d: `M${X(n)} ${top}V${top + h}M${left} ${Y(n)}H${left + w}`, stroke: n ? "rgba(243,237,255,.12)" : "rgba(243,237,255,.45)" }, root);
      text(X(n), top + h + 19, String(n / 1e6));
      if (n) text(left - 9, Y(n) + 4, String(n / 1e6), "end");
    }
    text(left + w, H - 7, "Gold in the base, in millions", "end");
    text(0, 13, "Elixir in the base, in millions", "start");
    const dots = night.seen.map(b => ({ b, x: X(b[0]), y: Y(b[1]), el: svg("circle", { cx: X(b[0]), cy: Y(b[1]), r }, root) }));
    const line = svg("path", { fill: "none", stroke: "#ffc83d", "stroke-width": 2, "stroke-linejoin": "round" }, root);
    const handle = svg("g", { class: "handle" }, root);
    svg("circle", { r: 24, fill: "transparent" }, handle);
    svg("circle", { r: 12, fill: "#ffc83d", stroke: "#1b1132", "stroke-width": 3 }, handle);
    svg("path", { d: "M-6 0H6M0-6V6M-6 0l2.4-2.4M-6 0l2.4 2.4M6 0l-2.4-2.4M6 0l-2.4 2.4M0-6l-2.4 2.4M0-6l2.4 2.4M0 6l-2.4-2.4M0 6l2.4-2.4", stroke: "#3b2a05", "stroke-width": 1.6, "stroke-linecap": "round", fill: "none" }, handle);

    const set = limits => {
      const x = X(limits.gold), y = Y(limits.elixir), l = left, b = top + h, e = left + w;
      area.setAttribute("d", limits.rule === "both" ? `M${l} ${top}H${x}V${y}H${e}V${b}H${l}z` : `M${l} ${y}H${x}V${b}H${l}z`);
      line.setAttribute("d", limits.rule === "both" ? `M${x} ${top}V${y}H${e}` : `M${l} ${y}H${x}V${b}`);
      handle.setAttribute("transform", `translate(${x} ${y})`);
      for (const d of dots) d.el.setAttribute("class", takes(d.b, limits) ? "taken" : "left");
    };
    const at = e => { const home = root.getBoundingClientRect(), k = W / home.width; return [(e.clientX - home.left) * k, (e.clientY - home.top) * k]; };
    const near = (n, from, size) => Math.min(m.top, Math.max(0, Math.round((n - from) / size * m.top / STEP) * STEP));
    let held = false, shown = null;
    const show = d => { shown?.el.classList.remove("shown"); shown = d; d?.el.classList.add("shown"); say(d); };
    handle.addEventListener("pointerdown", e => { held = true; handle.setPointerCapture(e.pointerId); show(null); e.preventDefault(); });
    handle.addEventListener("pointermove", e => { if (held) { const [x, y] = at(e); move(near(x, left, w), near(top + h - y, 0, h)); } });
    handle.addEventListener("touchstart", e => e.preventDefault(), { passive: false });      // the page stays where it is while a finger moves the corner
    for (const type of ["pointerup", "pointercancel"]) handle.addEventListener(type, () => { held = false; });
    const find = e => { if (held) return; const [x, y] = at(e), far = d => Math.hypot(d.x - x, d.y - y), d = dots.reduce((a, b) => far(b) < far(a) ? b : a); show(far(d) < 26 ? d : null); };
    root.addEventListener("pointermove", find);
    root.addEventListener("pointerdown", find);
    root.addEventListener("pointerleave", e => { if (e.pointerType === "mouse" && !held) show(null); });
    box.replaceChildren(root);
    say(null);
    return set;
  };
  return { model, takes, draw, STEP };
})();
