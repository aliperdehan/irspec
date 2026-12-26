// The plot: draws one spectrum of /api/spectrum and moves a view over it. The numbers (trace, peaks,
// the figure's frame) all come from irspec. The ticks and the places of the labels are chosen here,
// because they change while one zooms; the figure's own label heights are made for its page.

const ZOOM_PER_PIXEL = 0.0022;    // of scrolling
export const ZOOM_PER_CLICK = 1.5;       // a button or a key
const MOVE_PER_KEY = 0.1;         // of the view, an arrow key
const LEAST_SAMPLES = 12;         // the closest zoom still shows this many samples
const LEAST_PART = 0.002;         // and this part of the whole height
const X_TICK_ROOM = 90, Y_TICK_ROOM = 60;   // pixels a labelled tick wants
const LABEL = {gap: 14, wide: 13, letter: 6.6, apart: 5};   // of the peak labels, in pixels
const EDGE = {left: 74, right: 26, top: 34, bottom: 74};

const SVG = "http://www.w3.org/2000/svg";

export function make(tag, attributes = {}, ...children) {
  const node = document.createElementNS(SVG, tag);
  for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
  node.append(...children);
  return node;
}

export function number(value, digits) {
  const [whole, part] = Math.abs(value).toFixed(digits).split(".");
  const grouped = whole.length > 4 ? whole.replace(/\B(?=(\d{3})+$)/g, "\u2009") : whole;
  const text = grouped + (part ? "." + part : "");
  return value < 0 && /[1-9]/.test(text) ? "−" + text : text;
}

// Round steps (1, 2 or 5 times a power of ten), at most `most` of them.
export function ticks(a, b, most) {
  const lo = Math.min(a, b), hi = Math.max(a, b);
  const rough = (hi - lo) / Math.max(1, most);
  const power = 10 ** Math.floor(Math.log10(rough));
  const step = [1, 2, 5, 10].map(m => m * power).find(s => s >= rough * (1 - 1e-9));
  const digits = Math.max(0, -Math.floor(Math.log10(step) + 1e-9));
  const values = [];
  for (let i = Math.ceil(lo / step - 1e-9); i * step <= hi + step * 1e-9; i++) values.push(i * step);
  return {values, digits};
}

// The path of the samples in the view. Where several fall on one pixel column its lowest and highest are
// drawn, in their order, so no band is lost; a sample without a number breaks the line.
export function path(xs, ys, toX, toY, from, to) {
  const runs = [];
  let run = null, column = null;
  const flush = () => {
    if (!column) return;
    const {first, low, high, last} = column;
    const kept = [first, ...(low.i < high.i ? [low, high] : [high, low]), last];
    kept.forEach((p, n) => { if (n === 0 || p.i !== kept[n - 1].i) run.push(p); });
    column = null;
  };
  for (let i = from; i < to; i++) {
    if (ys[i] === null) { flush(); run = null; continue; }
    if (!run) runs.push(run = []);
    const p = {i, x: toX(xs[i]), y: toY(ys[i])}, at = Math.floor(p.x);
    if (column && column.at === at) {
      if (p.y < column.low.y) column.low = p;
      if (p.y > column.high.y) column.high = p;
      column.last = p;
    } else {
      flush();
      column = {at, first: p, low: p, high: p, last: p};
    }
  }
  flush();
  return runs.filter(r => r.length > 1);
}

const line = run => "M" + run.map(p => `${p.x.toFixed(2)},${p.y.toFixed(2)}`).join("L");

export function thumbnail(spectrum, width, height) {
  const {x, raw, corrected} = spectrum.trace, y = corrected || raw;
  const [left, right] = spectrum.xlim;
  const inside = x.map((v, i) => i).filter(i => (x[i] - left) * (x[i] - right) <= 0 && y[i] !== null);
  if (!inside.length) return "";
  const top = inside.reduce((m, i) => Math.max(m, y[i]), -Infinity);
  const bottom = Math.min(inside.reduce((m, i) => Math.min(m, y[i]), Infinity), top - 1e-9);
  return path(x, y, v => (v - left) / (right - left) * width,
              v => (top - v) / (top - bottom) * height,
              inside[0], inside[inside.length - 1] + 1).map(line).join("");
}

export function peakText(spectrum, i) {
  const [x] = spectrum.peaks[i];
  const value = spectrum.kind === "ir" ? x.toFixed(1) : spectrum.kind === "gc" ? x.toFixed(2) : String(x);
  return {value, name: (spectrum.names || [])[i] || ""};
}

export class Plot {
  constructor(svg, onview) {
    this.svg = svg;
    this.onview = onview;
    this.spectrum = null;
    this.chosen = null;
    this.listen();
    new ResizeObserver(() => this.draw()).observe(svg);
  }

  // `keep`: the same spectrum again after a change on disk, so the view stays where it is.
  show(spectrum, keep = false) {
    this.spectrum = spectrum;
    if (!spectrum) { this.svg.replaceChildren(); this.onview(true); return; }
    const {x, raw, corrected} = spectrum.trace;
    let low = Math.min(...spectrum.ylim), high = Math.max(...spectrum.ylim);
    for (const ys of [raw, corrected || []]) for (const v of ys) if (v !== null) {
      if (v < low) low = v;
      if (v > high) high = v;
    }
    const ends = [...spectrum.xlim, x[0], x[x.length - 1]];
    this.world = {x: [Math.min(...ends), Math.max(...ends)], y: [low, high]};
    this.step = Math.abs(x[x.length - 1] - x[0]) / (x.length - 1);
    const stay = keep && this.view && !this.isWhole();
    this.whole = {x: [...spectrum.xlim], y: [...spectrum.ylim]};
    if (!stay) this.view = {x: [...this.whole.x], y: [...this.whole.y]};     // a copy: the view moves
    if (!keep) this.chosen = null;
    this.draw();
  }

  choose(i) {
    this.chosen = i;
    if (i !== null) {              // bring a peak outside the view into it, at the same zoom
      const at = this.spectrum.peaks[i][0], [a, b] = this.view.x;
      if ((at - a) * (at - b) > 0) this.view.x = this.held([at - (b - a) / 2, at + (b - a) / 2], this.world.x);
    }
    this.draw();
  }

  isWhole() {
    const same = (a, b) => a.every((v, i) => Math.abs(v - b[i]) <= Math.abs(b[1] - b[0]) * 1e-6);
    return same(this.view.x, this.whole.x) && same(this.view.y, this.whole.y);
  }

  reset() { this.view = {x: [...this.whole.x], y: [...this.whole.y]}; this.draw(); }

  // A pair moved back inside the world, keeping its length and direction.
  held([a, b], [low, high]) {
    const lo = Math.min(a, b), hi = Math.max(a, b);
    const move = hi - lo >= high - low ? (low + high - lo - hi) / 2 : lo < low ? low - lo : hi > high ? high - hi : 0;
    return [a + move, b + move];
  }

  // `factor` above 1 zooms in, around the place `at` (0 to 1 along the axis).
  zoom(axis, factor, at) {
    const [a, b] = this.view[axis], [low, high] = this.world[axis];
    const least = axis === "x" ? this.step * LEAST_SAMPLES : (high - low) * LEAST_PART;
    const span = Math.min(high - low, Math.max(Math.min(least, high - low), Math.abs(b - a) / factor));
    const signed = Math.sign(b - a) * span, fixed = a + (b - a) * at;
    this.view[axis] = this.held([fixed - signed * at, fixed + signed * (1 - at)], this.world[axis]);
  }

  move(axis, part) {
    const [a, b] = this.view[axis], by = (b - a) * part;
    this.view[axis] = this.held([a + by, b + by], this.world[axis]);
  }

  zoomBy(factor) { this.zoom("x", factor, 0.5); this.draw(); }

  listen() {
    const svg = this.svg;
    svg.addEventListener("wheel", event => {
      if (!this.spectrum) return;
      event.preventDefault();
      const box = svg.getBoundingClientRect(), {w, h} = this.size;
      const px = event.clientX - box.left - EDGE.left, py = event.clientY - box.top - EDGE.top;
      const unit = event.deltaMode === 1 ? 16 : event.deltaMode === 2 ? h : 1;    // lines, pages, pixels
      const dx = event.deltaX * unit, dy = event.deltaY * unit;
      if (Math.abs(dx) > Math.abs(dy)) this.move("x", dx / w);
      else if (event.shiftKey) this.move("x", dy / w);
      else {
        const factor = Math.exp(-dy * ZOOM_PER_PIXEL * (event.ctrlKey ? 5 : 1));   // a pinch sends small steps
        if (px < 0) this.zoom("y", factor, 1 - Math.min(1, Math.max(0, py / h)));  // over the y numbers
        else this.zoom("x", factor, Math.min(1, px / w));
      }
      this.draw();
    }, {passive: false});

    let last = null;
    svg.addEventListener("pointerdown", event => {
      if (!this.spectrum || event.button !== 0) return;
      last = event;
      svg.setPointerCapture(event.pointerId);
      svg.classList.add("moving");
    });
    svg.addEventListener("pointermove", event => {
      if (!last) return;
      this.move("x", (last.clientX - event.clientX) / this.size.w);
      this.move("y", (event.clientY - last.clientY) / this.size.h);
      last = event;
      this.draw();
    });
    for (const end of ["pointerup", "pointercancel"]) svg.addEventListener(end, () => {
      last = null;
      svg.classList.remove("moving");
    });
    svg.addEventListener("dblclick", () => this.spectrum && this.reset());
    svg.addEventListener("keydown", event => {
      if (!this.spectrum || event.metaKey || event.ctrlKey || event.altKey) return;
      const act = {
        "+": () => this.zoom("x", ZOOM_PER_CLICK, 0.5), "=": () => this.zoom("x", ZOOM_PER_CLICK, 0.5),
        "-": () => this.zoom("x", 1 / ZOOM_PER_CLICK, 0.5), "0": () => this.reset(),
        ArrowLeft: () => this.move("x", -MOVE_PER_KEY), ArrowRight: () => this.move("x", MOVE_PER_KEY),
        ArrowUp: () => this.move("y", MOVE_PER_KEY), ArrowDown: () => this.move("y", -MOVE_PER_KEY),
      }[event.key];
      if (!act) return;
      event.preventDefault();
      act();
      this.draw();
    });
  }

  draw() {
    if (!this.spectrum) return;
    const {width, height} = this.svg.getBoundingClientRect();
    const w = width - EDGE.left - EDGE.right, h = height - EDGE.top - EDGE.bottom;
    if (w < 40 || h < 40) return;
    this.size = {w, h};
    const s = this.spectrum, {view} = this;
    const toX = v => EDGE.left + (v - view.x[0]) / (view.x[1] - view.x[0]) * w;
    const toY = v => EDGE.top + (view.y[1] - v) / (view.y[1] - view.y[0]) * h;
    const base = EDGE.top + h, right = EDGE.left + w;

    const frame = make("g"), labels = make("g");
    const ys = ticks(...view.y, h / Y_TICK_ROOM);
    for (const v of ys.values) {
      frame.append(make("line", {class: "grid", x1: EDGE.left, x2: right, y1: toY(v), y2: toY(v)}),
                   make("text", {x: EDGE.left - 12, y: toY(v) + 4.5, "text-anchor": "end"}, number(v, ys.digits)));
    }
    frame.append(make("line", {class: "axis", x1: EDGE.left, x2: right, y1: base, y2: base}));
    const xs = ticks(...view.x, w / X_TICK_ROOM);
    for (const v of xs.values) {
      frame.append(make("line", {class: "axis", x1: toX(v), x2: toX(v), y1: base, y2: base + 6}),
                   make("text", {x: toX(v), y: base + 23, "text-anchor": "middle"}, number(v, xs.digits)));
    }
    frame.append(make("text", {class: "name", x: EDGE.left + w / 2, y: base + 54, "text-anchor": "middle"}, s.x_label),
                 make("text", {x: EDGE.left, y: 18}, s.axis));

    const {x, raw, corrected} = s.trace;
    let from = 0, to = x.length;                       // the samples in view and one beyond each end
    const outside = i => (x[i] - view.x[0]) * (x[i] - view.x[1]) > 0;
    while (from < to && outside(from)) from++;
    while (to > from && outside(to - 1)) to--;
    from = Math.max(0, from - 1); to = Math.min(x.length, to + 1);
    const curves = make("g", {"clip-path": "url(#inside)"});
    if (corrected) {
      const runs = path(x, raw, toX, toY, from, to);
      curves.append(make("path", {class: "original", d: runs.map(line).join("")}));
      if (runs.length) {
        const start = runs[0].find(p => p.x >= EDGE.left) || runs[0][0];
        labels.append(make("text", {class: "note", x: EDGE.left + 12,
          y: Math.min(base - 8, Math.max(EDGE.top + 12, start.y + 18))}, "original"));
      }
    }
    const runs = path(x, corrected || raw, toX, toY, from, to);
    curves.append(
      make("path", {fill: "url(#shade)", d: runs.map(r => `${line(r)}L${r[r.length - 1].x},${base}L${r[0].x},${base}Z`).join("")}),
      make("path", {class: "trace", d: runs.map(line).join("")}));

    this.svg.replaceChildren(make("defs", {},
      make("clipPath", {id: "inside"}, make("rect", {x: EDGE.left, y: EDGE.top, width: w, height: h})),
      make("linearGradient", {id: "shade", x1: 0, x2: 0, y1: EDGE.top, y2: base, gradientUnits: "userSpaceOnUse"},
        make("stop", {class: "top", offset: 0}), make("stop", {class: "end", offset: 1}))),
      frame, curves, labels, this.peaks(toX, toY, base));
    this.svg.setAttribute("aria-label", `${s.title}: ${s.axis} against ${s.x_label}, ${s.peaks.length} peaks`);
    this.onview(this.isWhole());
  }

  peaks(toX, toY, base) {
    const s = this.spectrum, {x, raw, corrected} = s.trace, y = corrected || raw;
    const group = make("g"), up = s.labels === "apex", drawn = [], taken = [];
    s.peaks.forEach(([at], i) => {
      const px = toX(at);
      if (px < EDGE.left - 0.5 || px > EDGE.left + this.size.w + 0.5) return;
      const top = toY(nearest(x, y, at));
      if (top < EDGE.top - 0.5 || top > base + 0.5) return;
      const {value, name} = peakText(s, i), long = (name || value).length * LABEL.letter;
      const label = freePlace(taken, px, top, long, up ? -1 : 1);
      const text = make("text", {transform: `translate(${px + 4.5},${label}) rotate(-90)`,
                                 "text-anchor": up ? "start" : "end"}, name || value);
      const peak = make("g", {class: i === this.chosen ? "peak chosen" : "peak"},
        make("line", {x1: px, x2: px, y1: top, y2: up ? label + 3 : label - 3}),
        make("circle", {cx: px, cy: top, r: i === this.chosen ? 5 : 2.4}));
      if (i === this.chosen) {
        peak.append(make("rect", {x: px - 10, y: (up ? label - long : label) - 7, width: 20, height: long + 14, rx: 10}));
      }
      peak.append(text);
      drawn.push([i === this.chosen, peak]);
    });
    group.append(...drawn.sort((a, b) => a[0] - b[0]).map(d => d[1]));      // the chosen one on top
    return group;
  }
}

// Where a label starts: as near its band as it can without lying on a label already placed. `way` is 1
// for labels that hang below the band, -1 for labels that stand above it.
function freePlace(taken, px, top, long, way) {
  const near = taken.filter(t => Math.abs(t.px - px) < LABEL.wide);
  const starts = [top * way + LABEL.gap, ...near.map(t => t.end + LABEL.apart)].sort((a, b) => a - b);
  const free = starts.find(start => start >= top * way + LABEL.gap && near.every(
    t => start >= t.end + LABEL.apart || start + long + LABEL.apart <= t.start));
  taken.push({px, start: free, end: free + long});
  return free * way;
}

function nearest(x, y, at) {
  let best = 0;
  for (let i = 1; i < x.length; i++) if (y[i] !== null && Math.abs(x[i] - at) < Math.abs(x[best] - at)) best = i;
  return y[best];
}
