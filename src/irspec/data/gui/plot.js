// The plot: draws one spectrum of /api/spectrum and moves a view over it. The numbers (trace, peaks,
// the figure's frame) all come from irspec. The ticks and the places of the labels are chosen here,
// because they change while one zooms; the figure's own label heights are made for its page.
// What a person does to the peaks and the range is only drawn here: app.js has it saved.

const ZOOM_PER_PIXEL = 0.011;     // of a pinch, or of scrolling with Ctrl
export const ZOOM_PER_CLICK = 1.5;       // a button or a key
const ONE_ZOOM = 400;             // ms without a step until the next pinch counts as another zoom
const MOVE_PER_KEY = 0.1;         // of the view, an arrow key
const LEAST_SAMPLES = 12;         // the closest zoom still shows this many samples
const LEAST_PART = 0.002;         // and this part of the whole height
export const CLICK = 4;                  // pixels the pointer may slip and it is still a click
const THIN = 12;                  // a box thinner than this many pixels takes the whole of that axis
export const FAST = 10;              // Shift with an arrow key moves a peak this many steps
const SNAP = 12;                  // pixels around a click in which the top of a band is taken (UV-Vis, GC)
const X_TICK_ROOM = 90, Y_TICK_ROOM = 60;   // pixels a labelled tick wants
export const LABEL = {gap: 20, wide: 13, letter: 6.6, apart: 5};   // of the peak labels, in pixels
export const EDGE = {left: 80, right: 28, top: 36, bottom: 84};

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

// The round step (1, 2 or 5 times a power of ten) that is `unit` or the next above it.
export function roundStep(unit) {
  const power = 10 ** Math.floor(Math.log10(unit) + 1e-9);
  return [1, 2, 5, 10].map(m => m * power).find(s => s >= unit * (1 - 1e-9));
}

// The round number nearest to `value` in steps of at least `unit`: what a dragged handle lands on.
export function round(value, unit) {
  const step = roundStep(unit);
  return Number((Math.round(value / step) * step).toFixed(Math.max(0, -Math.floor(Math.log10(step) + 1e-9))));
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

export const line = run => "M" + run.map(p => `${p.x.toFixed(2)},${p.y.toFixed(2)}`).join("L");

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

// A GC label stands at the top of its peak and nowhere else, the others can be moved.
export const movable = spectrum => ["ir", "uvvis"].includes(spectrum?.kind);
export const isIR = spectrum => spectrum?.kind === "ir";

// How far a spectrum reaches with its data and its figure's frame, and how far apart its samples are.
export function bounds({trace: {x, raw, corrected}, xlim, ylim}) {
  let low = Math.min(...ylim), high = Math.max(...ylim);
  for (const ys of [raw, corrected || []]) for (const v of ys) if (v !== null) {
    if (v < low) low = v;
    if (v > high) high = v;
  }
  const ends = [...xlim, x[0], x[x.length - 1]];
  return {world: {x: [Math.min(...ends), Math.max(...ends)], y: [low, high]},
          step: Math.abs(x[x.length - 1] - x[0]) / (x.length - 1)};
}

// The samples in view and one beyond each end, [from, to).
export function seen(x, view) {
  let from = 0, to = x.length;
  const outside = i => (x[i] - view[0]) * (x[i] - view[1]) > 0;
  while (from < to && outside(from)) from++;
  while (to > from && outside(to - 1)) to--;
  return [Math.max(0, from - 1), Math.min(x.length, to + 1)];
}

export class Plot {
  // `on` has the page's answers: view(isWhole), place(box of the chosen peak or null), choose(i),
  // add(x), nudge(to), range({xmin: ...}), points([x, ...], moving) and pointer([x, y] or null).
  constructor(svg, on) {
    this.svg = svg;
    this.on = on;
    this.spectrum = null;
    this.chosen = null;
    this.shift = null;              // where the chosen peak stands while it is being moved
    this.trial = null;              // wavenumbers shown in place of the peaks, while a slider moves
    this.drag = null;               // the end of the range that is being dragged
    this.original = true;           // whether the trace before the corrections is drawn too
    this.bare = false;              // a picture to save: no handles, no veil (picture.js)
    this.placing = false;           // whether clicks place points of the baseline
    this.pulled = null;             // the point on its way, {rest: [x, ...], x, held}
    this.edge = {...EDGE};          // what stands around the frame, in pixels
    this.past = [];                 // the views from before each zoom, null for the whole; the newest last
    this.box = null;                // the part to zoom to, {x: [left, right], y: [top, bottom]} in the frame's pixels
    this.guide = make("g", {class: "guide"});
    this.listen();
    new ResizeObserver(() => this.draw()).observe(svg);
  }

  // `keep`: the same spectrum again after a change on disk, so the view stays where it is. `trying`: a
  // slider is moving, so the axes may grow but do not jump with each step.
  show(spectrum, keep = false, trying = false) {
    if (!this.pulled?.held) this.pulled = null;
    this.spectrum = spectrum;
    this.shift = this.trial = this.drag = this.box = null;
    this.point(null);
    if (!spectrum) { this.chosen = null; this.svg.replaceChildren(); this.on.view(true); this.on.place(null); return; }
    ({world: this.world, step: this.step} = spectrum.reach || bounds(spectrum));
    const stay = keep && this.view && !this.isWhole();
    const [bottom, top] = spectrum.ylim, was = this.whole?.y;
    this.whole = {x: [...spectrum.xlim], y: trying ? [Math.min(bottom, was[0]), Math.max(top, was[1])] : [bottom, top]};
    if (!stay) { this.view = {x: [...this.whole.x], y: [...this.whole.y]}; this.past = []; }     // a copy: the view moves
    if (!keep || this.chosen >= spectrum.peaks.length) this.chosen = null;
    this.draw();
  }

  // The x of every peak as it is drawn now.
  places() {
    return this.trial || this.spectrum.peaks.map(([x], i) => i === this.chosen && this.shift !== null ? this.shift : x);
  }

  // The range as it is drawn now, {x: [left, right], y: [low, high]}.
  range() {
    const range = {x: [...this.spectrum.xlim], y: [...this.spectrum.limits]};
    if (this.drag) range[this.drag.axis][this.drag.end] = this.drag.value;
    return range;
  }

  // The part in view as limits of the figure, {xmax: 1800, ...}, in steps of `part` of what is shown. An axis
  // that shows its whole range is left out, so it stays automatic; not y with a new x, which it would follow.
  viewAsRange(part) {
    const {limits} = this.spectrum, {view, whole} = this, limitsOf = {}, wanted = {};
    const moved = axis => view[axis].some((v, i) => Math.abs(v - whole[axis][i]) > Math.abs(whole[axis][1] - whole[axis][0]) * 1e-6);
    if (moved("x")) wanted.x = view.x;
    if (moved("y") || wanted.x) {         // the frame goes a little beyond the limits, always by the same part
      const [low, high] = whole.y, inside = v => view.y[0] + (v - low) / (high - low) * (view.y[1] - view.y[0]);
      wanted.y = limits.map(inside);
    }
    for (const [axis, pair] of Object.entries(wanted)) for (const end of [0, 1])
      limitsOf[this.keyOf({axis, end})] = round(pair[end], Math.abs(pair[1] - pair[0]) * part);
    return limitsOf;
  }

  tryPeaks(list) { this.trial = list; this.draw(); }

  // The points of a baseline through points, as they are drawn now.
  anchors() {
    if (this.pulled) return [...this.pulled.rest, this.pulled.x];
    return this.spectrum.cleanup?.steps.baseline?.anchors || [];
  }

  // A place of the pointer as a point: a whole wavenumber inside the data.
  anchorAt(event) {
    const {x} = this.spectrum.trace, at = this.at(event);
    const ends = [x[0], x[x.length - 1]];
    return at && Math.min(Math.floor(Math.max(...ends)), Math.max(Math.ceil(Math.min(...ends)), Math.round(at.x)));
  }

  // Move the chosen peak on the screen: `steps` samples, or pixels where the samples are closer.
  nudge(steps) {
    if (this.chosen === null || !movable(this.spectrum)) return;
    const {x} = this.spectrum.trace, [left, right] = this.view.x, one = Math.max(this.step, Math.abs(right - left) / this.size.w);
    const to = this.places()[this.chosen] + Math.sign(right - left) * steps * one;
    this.shift = Math.round(Math.min(Math.max(x[0], x[x.length - 1]), Math.max(Math.min(x[0], x[x.length - 1]), to)) * 10) / 10;
    this.draw();
    this.on.nudge(this.shift);
  }

  choose(i) {
    this.chosen = i;
    this.shift = null;
    if (i !== null) {              // bring a peak outside the view into it, at the same zoom
      const at = this.spectrum.peaks[i][0], [a, b] = this.view.x;
      if ((at - a) * (at - b) > 0) this.view.x = this.held([at - (b - a) / 2, at + (b - a) / 2], this.world.x);
    }
    this.draw();
  }

  isWhole() {
    if (!this.view) return true;
    const same = (a, b) => a.every((v, i) => Math.abs(v - b[i]) <= Math.abs(b[1] - b[0]) * 1e-6);
    return same(this.view.x, this.whole.x) && same(this.view.y, this.whole.y);
  }

  reset() { this.view = {x: [...this.whole.x], y: [...this.whole.y]}; this.draw(); }

  // Called before a zoom, so that `back` can return here. A pinch is many small steps and one zoom.
  leave(step = false) {
    const now = performance.now(), same = step && now - this.stepped < ONE_ZOOM;
    this.stepped = step ? now : -Infinity;
    if (!same) this.past.push(this.isWhole() ? null : {x: [...this.view.x], y: [...this.view.y]});
  }

  // Back to before the last zoom in, and in the end to the whole: it never zooms in.
  back() {
    const wider = (was, axis, least) => Math.abs(was[axis][1] - was[axis][0]) >= Math.abs(this.view[axis][1] - this.view[axis][0]) * least;
    let was = this.past.pop();
    while (was && !(wider(was, "x", 1 - 1e-6) && wider(was, "y", 1 - 1e-6) && (wider(was, "x", 1 + 1e-6) || wider(was, "y", 1 + 1e-6)))) was = this.past.pop();
    if (!was) { this.reset(); return; }
    this.view = was;
    this.draw();
  }

  // A pair moved back inside the world, keeping its length and direction.
  held([a, b], [low, high]) {
    const lo = Math.min(a, b), hi = Math.max(a, b);
    const move = hi - lo >= high - low ? (low + high - lo - hi) / 2 : lo < low ? low - lo : hi > high ? high - hi : 0;
    return [a + move, b + move];
  }

  // The shortest piece of an axis that the view may show.
  least(axis) {
    const [low, high] = this.world[axis];
    return Math.min(high - low, axis === "x" ? this.step * LEAST_SAMPLES : (high - low) * LEAST_PART);
  }

  // `factor` above 1 zooms in, around the place `at` (0 to 1 along the axis).
  zoom(axis, factor, at) {
    const [a, b] = this.view[axis], [low, high] = this.world[axis];
    const span = Math.min(high - low, Math.max(this.least(axis), Math.abs(b - a) / factor));
    const signed = Math.sign(b - a) * span, fixed = a + (b - a) * at;
    this.view[axis] = this.held([fixed - signed * at, fixed + signed * (1 - at)], this.world[axis]);
  }

  // Both axes grow around the pointer; over the numbers of an axis only that one does.
  zoomAt(event, factor) {
    this.leave(true);
    const box = this.svg.getBoundingClientRect(), {w, h} = this.size, part = v => Math.min(1, Math.max(0, v));
    const px = event.clientX - box.left - this.edge.left, py = event.clientY - box.top - this.edge.top;
    if (px >= 0) this.zoom("x", factor, part(px / w));
    if (px < 0 || py <= h) this.zoom("y", factor, part(1 - py / h));
    this.draw();
    this.point(event);
  }

  // The buttons and the keys have no pointer: they zoom around the chosen peak, or the middle, at the
  // height of the trace there, so the curve does not leave the view.
  zoomBy(factor) {
    this.leave();
    const {x, raw, corrected} = this.spectrum.trace, [a, b] = this.view.x, [low, high] = this.view.y;
    const chosen = this.chosen === null ? null : (this.places()[this.chosen] - a) / (b - a);
    const at = chosen >= 0 && chosen <= 1 && chosen !== null ? chosen : 0.5;
    const height = (nearest(x, corrected || raw, a + (b - a) * at) - low) / (high - low);
    this.zoom("x", factor, at);
    this.zoom("y", factor, Math.min(1, Math.max(0, height)));
    this.draw();
  }

  // The part of the frame between two places of the pointer, or null when it is too small to mean one.
  // A thin one, or one begun over the numbers of an axis, keeps the whole of the other axis.
  boxed(from, to) {
    const box = this.svg.getBoundingClientRect(), {w, h} = this.size;
    const place = event => [event.clientX - box.left - this.edge.left, event.clientY - box.top - this.edge.top];
    const [x0, y0] = place(from), [x1, y1] = place(to);
    const pair = (a, b, most) => [Math.min(a, b), Math.max(a, b)].map(v => Math.min(most, Math.max(0, v)));
    const x = pair(x0, x1, w), y = pair(y0, y1, h);
    const allX = x0 < 0 || x[1] - x[0] < THIN, allY = y0 > h || y[1] - y[0] < THIN;
    return allX && allY ? null : {x: allX ? [0, w] : x, y: allY ? [0, h] : y};
  }

  // The view becomes exactly that part, or the smallest that may be shown around its middle.
  zoomTo({x, y}) {
    const {w, h} = this.size, [a, b] = this.view.x, [low, high] = this.view.y;
    const wanted = {x: x.map(v => a + (b - a) * v / w), y: [y[1], y[0]].map(v => high - (high - low) * v / h)};
    for (const axis of ["x", "y"]) {
      const [p, q] = wanted[axis], half = Math.sign(q - p) * Math.max(this.least(axis), Math.abs(q - p)) / 2;
      this.view[axis] = this.held([(p + q) / 2 - half, (p + q) / 2 + half], this.world[axis]);
    }
  }

  move(axis, part) {
    const [a, b] = this.view[axis], by = (b - a) * part;
    this.view[axis] = this.held([a + by, b + by], this.world[axis]);
  }

  listen() {
    const svg = this.svg;
    // Two fingers move the view and a pinch zooms, as on a map. Chrome, Edge and Firefox send a pinch
    // as scrolling with Ctrl; Safari has events of its own for it.
    svg.addEventListener("wheel", event => {
      if (!this.spectrum) return;
      event.preventDefault();
      const {w, h} = this.size, unit = event.deltaMode === 1 ? 16 : event.deltaMode === 2 ? h : 1;   // lines, pages, pixels
      const dx = event.deltaX * unit, dy = event.deltaY * unit;
      if (event.ctrlKey || event.metaKey) { this.zoomAt(event, Math.exp(-dy * ZOOM_PER_PIXEL)); return; }
      const aside = event.shiftKey && !dx;           // a mouse wheel with Shift
      this.move("x", (aside ? dy : dx) / w);
      if (!aside) this.move("y", -dy / h);
      this.draw();
      this.point(event);
    }, {passive: false});
    let scale = 1;
    svg.addEventListener("gesturestart", event => { event.preventDefault(); scale = 1; });
    svg.addEventListener("gesturechange", event => {
      event.preventDefault();
      if (this.spectrum && event.scale > 0) this.zoomAt(event, event.scale / scale);
      scale = event.scale;
    });

    // Down on a handle drags that end of the range; elsewhere it draws a box to zoom to, or with Shift
    // moves the view. When the pointer stays where it is, it was a click, on a peak or on a free place.
    let first = null, last = null, start = null, peak = null;
    svg.addEventListener("pointerdown", event => {
      if (!this.spectrum || event.button !== 0) return;
      const handle = event.target.closest(".handle"), anchor = event.target.closest(".anchor");
      peak = event.target.closest(".peak");
      first = last = start = event;
      svg.setPointerCapture(event.pointerId);
      this.point(null);
      if (handle) {
        const axis = handle.dataset.axis, end = Number(handle.dataset.end);
        this.drag = {axis, end, value: this.range()[axis][end], moved: false};
      } else if (anchor && this.placing) {
        const all = this.anchors(), x = all[Number(anchor.dataset.i)];
        this.pulled = {rest: all.filter(a => a !== x), x, held: true};
      }
    });
    svg.addEventListener("pointermove", event => {
      if (!this.spectrum) return;
      if (!last) { this.point(event); return; }
      if (start && Math.hypot(event.clientX - start.clientX, event.clientY - start.clientY) < CLICK) return;
      start = null;
      if (this.drag) this.pull(event);
      else if (this.pulled) {
        this.pulled.x = this.anchorAt(event) ?? this.pulled.x;
        this.on.points(this.anchors(), true);
      }
      else if (!first.shiftKey) this.box = this.boxed(first, event);
      else {
        svg.classList.add("moving");
        this.move("x", (last.clientX - event.clientX) / this.size.w);
        this.move("y", (event.clientY - last.clientY) / this.size.h);
      }
      last = event;
      this.draw();
    });
    svg.addEventListener("pointerup", event => {
      const {drag, box, pulled} = this, clicked = start;
      last = start = this.box = null;
      svg.classList.remove("moving");
      if (drag) {
        if (drag.moved) this.on.range(this.keyOf(drag), drag.value);     // drawn so until the answer is here
        else this.drag = null;
      } else if (pulled?.held) {
        pulled.held = false;                                               // drawn so until the answer is here
        if (clicked) this.pulled = null;
        this.on.points(clicked ? pulled.rest : this.anchors(), false);
      } else if (box) {
        this.leave();
        this.zoomTo(box);
        this.draw();
      } else if (clicked && this.spectrum) {
        const at = this.at(event);
        if (this.placing) {
          if (at) this.on.points([...this.anchors(), this.anchorAt(event)], false);
        } else if (peak) this.on.choose(Number(peak.dataset.i));
        else if (at) this.on.add(this.bandAt(at.x));
      }
    });
    const letGo = () => {
      last = start = this.drag = this.box = this.pulled = null;
      svg.classList.remove("moving");
      this.draw();
    };
    svg.addEventListener("pointercancel", letGo);
    svg.addEventListener("pointerleave", () => this.point(null));
    // A right click, or a click with two fingers, goes back. With Ctrl a Mac sends it in the middle of a click.
    svg.addEventListener("contextmenu", event => {
      event.preventDefault();
      if (last) letGo();
      if (this.spectrum && !this.isWhole()) this.back();
    });
    svg.addEventListener("dblclick", event => this.spectrum && !this.at(event) && this.reset());
    svg.addEventListener("keydown", event => {
      if (!this.spectrum || event.metaKey || event.ctrlKey || event.altKey) return;
      if (event.key === "Escape" && last) { event.stopImmediatePropagation(); letGo(); return; }
      const steps = {ArrowLeft: -1, ArrowRight: 1}[event.key];
      if (steps && this.chosen !== null && movable(this.spectrum)) {
        event.preventDefault();
        this.nudge(steps * (event.shiftKey ? FAST : 1));
        return;
      }
      const act = {
        "+": () => this.zoomBy(ZOOM_PER_CLICK), "=": () => this.zoomBy(ZOOM_PER_CLICK),
        "-": () => this.zoomBy(1 / ZOOM_PER_CLICK), "0": () => this.reset(),
        Backspace: this.chosen === null && (() => this.back()),
        ArrowLeft: () => this.move("x", -MOVE_PER_KEY), ArrowRight: () => this.move("x", MOVE_PER_KEY),
        ArrowUp: () => this.move("y", MOVE_PER_KEY), ArrowDown: () => this.move("y", -MOVE_PER_KEY),
      }[event.key];
      if (!act) return;
      event.preventDefault();
      act();
      this.draw();
    });
  }

  // Which key of the manifest an end of the range is.
  keyOf({axis, end}) {
    const pair = this.spectrum[axis === "x" ? "xlim" : "limits"];
    return axis + (pair[end] > pair[1 - end] ? "max" : "min");
  }

  // The place of the pointer in the spectrum's units, or null outside the frame.
  at(event) {
    const box = this.svg.getBoundingClientRect(), {w, h} = this.size, {x, y} = this.view;
    const px = (event.clientX - box.left - this.edge.left) / w, py = (event.clientY - box.top - this.edge.top) / h;
    return px < 0 || px > 1 || py < 0 || py > 1 ? null : {x: x[0] + (x[1] - x[0]) * px, y: y[1] + (y[0] - y[1]) * py};
  }

  // What a click at `at` means. irspec itself looks for the band of an IR spectrum; elsewhere it is the top
  // of the band under the pointer, or on a slope the sample there.
  bandAt(at) {
    if (isIR(this.spectrum)) return at;
    const {x, raw} = this.spectrum.trace, near = SNAP * Math.abs(this.view.x[1] - this.view.x[0]) / this.size.w;
    let top = null, closest = 0;
    for (let i = 0; i < x.length; i++) {
      if (Math.abs(x[i] - at) < Math.abs(x[closest] - at)) closest = i;
      if (Math.abs(x[i] - at) <= near && raw[i] !== null && (top === null || raw[i] > raw[top])) top = i;
    }
    const peak = top > 0 && top < x.length - 1 && raw[top] >= raw[top - 1] && raw[top] >= raw[top + 1];
    return x[peak ? top : closest];
  }

  // The label of the chosen peak, also while it is on its way.
  chosenText(at, i) {
    return isIR(this.spectrum) ? {value: at.toFixed(1), name: ""} : this.shift === null ? peakText(this.spectrum, i) : {value: String(at), name: ""};
  }

  // A handle follows the pointer, on round numbers.
  pull(event) {
    const box = this.svg.getBoundingClientRect(), {w, h} = this.size, {axis} = this.drag, [a, b] = this.view[axis];
    const part = axis === "x" ? (event.clientX - box.left - this.edge.left) / w : 1 - (event.clientY - box.top - this.edge.top) / h;
    this.put(a + (b - a) * Math.min(1, Math.max(0, part)), Math.abs(b - a) / (axis === "x" ? w : h));
  }

  // The dragged end at `value`, in steps of `unit`; it stays in the data and stops short of the other end.
  put(value, unit) {
    const {drag} = this, [low, high] = this.world[drag.axis];
    const other = this.range()[drag.axis][1 - drag.end], up = this.keyOf(drag).endsWith("max");
    const room = Math.max(unit * 20, drag.axis === "x" ? this.step * LEAST_SAMPLES : 0);
    value = round(value, unit);
    value = up ? Math.max(value, round(other + room, unit)) : Math.min(value, round(other - room, unit));
    drag.value = Math.min(Math.max(value, low), high);
    drag.moved = true;
  }

  // The same for a number that slides in its field: drawn, not saved. Returns where the end stands.
  // An end outside the view brings the whole range back, or one would not see what changes.
  tryEnd(axis, end, value, unit) {
    this.drag = {axis, end, value};
    this.put(value, unit);
    if ((this.drag.value - this.view[axis][0]) * (this.drag.value - this.view[axis][1]) > 0) this.reset();
    this.draw();
    return this.drag.value;
  }

  letEnd() { if (this.drag) { this.drag = null; this.draw(); } }

  // The line and the numbers under the pointer.
  point(event) {
    const at = event && !event.target.closest?.(".handle, .peak, .anchor") && this.at(event);
    this.guide.replaceChildren();
    this.hovered = Boolean(at);
    if (!at) { this.on.pointer(null); return; }
    const {x, raw, corrected} = this.spectrum.trace, value = nearest(x, corrected || raw, at.x);
    const px = this.edge.left + (at.x - this.view.x[0]) / (this.view.x[1] - this.view.x[0]) * this.size.w;
    const py = this.edge.top + (this.view.y[1] - value) / (this.view.y[1] - this.view.y[0]) * this.size.h;
    this.guide.append(make("line", {x1: px, x2: px, y1: this.edge.top, y2: this.edge.top + this.size.h}));
    if (py >= this.edge.top && py <= this.edge.top + this.size.h) this.guide.append(make("circle", {cx: px, cy: py, r: 3.5}));
    this.on.pointer([at.x, value]);
  }

  // The numbers and lines of a y axis `h` pixels high.
  yAxis(y, toY, h) {
    const {left} = this.edge, {values, digits} = ticks(...y, h / Y_TICK_ROOM);
    return values.flatMap(v => [make("line", {class: "grid", x1: left, x2: left + this.size.w, y1: toY(v), y2: toY(v)}),
                                make("text", {x: left - 22, y: toY(v) + 4.5, "text-anchor": "end"}, number(v, digits))]);
  }

  xAxis(toX, base, name) {
    const {left} = this.edge, {w} = this.size, {values, digits} = ticks(...this.view.x, w / X_TICK_ROOM);
    return [make("line", {class: "axis", x1: left, x2: left + w, y1: base, y2: base}),
            ...values.flatMap(v => [make("line", {class: "axis", x1: toX(v), x2: toX(v), y1: base, y2: base + 6}),
                                    make("text", {x: toX(v), y: base + 32, "text-anchor": "middle"}, number(v, digits))]),
            make("text", {class: "name", x: left + w / 2, y: base + 64, "text-anchor": "middle"}, name)];
  }

  draw() {
    if (!this.spectrum) return;
    const {width, height} = this.svg.getBoundingClientRect();
    const w = width - this.edge.left - this.edge.right, h = height - this.edge.top - this.edge.bottom;
    if (w < 40 || h < 40) return;
    this.size = {w, h};
    this.full = {width, height};
    if (this.isWhole()) this.past = [];
    const s = this.spectrum, {view} = this;
    const toX = v => this.edge.left + (v - view.x[0]) / (view.x[1] - view.x[0]) * w;
    const toY = v => this.edge.top + (view.y[1] - v) / (view.y[1] - view.y[0]) * h;
    const base = this.edge.top + h, right = this.edge.left + w;

    const frame = make("g"), labels = make("g");
    frame.append(...this.yAxis(view.y, toY, h), ...this.xAxis(toX, base, s.x_label),
                 make("text", {x: this.edge.left, y: 18}, s.axis));

    const {x, raw, corrected} = s.trace, [from, to] = seen(x, view.x);
    const curves = make("g", {"clip-path": "url(#inside)"});
    if (corrected && (this.original || this.placing)) {
      const runs = path(x, raw, toX, toY, from, to);
      curves.append(make("path", {class: "original", d: runs.map(line).join("")}));
      if (runs.length) {
        const start = runs[0].find(p => p.x >= this.edge.left) || runs[0][0];
        labels.append(make("text", {class: "note", x: this.edge.left + 12,
          y: Math.min(base - 8, Math.max(this.edge.top + 12, start.y + 18))}, "original"));
      }
    }
    const runs = path(x, corrected || raw, toX, toY, from, to);
    curves.append(
      make("path", {fill: "url(#shade)", d: runs.map(r => `${line(r)}L${r[r.length - 1].x},${base}L${r[0].x},${base}Z`).join("")}),
      make("path", {class: "trace", d: runs.map(line).join("")}));

    const points = make("g");
    this.anchors().forEach((at, i) => {
      const cx = toX(at), cy = toY(nearest(x, raw, at));
      if (cx < this.edge.left - 1 || cx > right + 1 || cy < this.edge.top - 1 || cy > base + 1) return;
      points.append(make("rect", {class: this.pulled?.held && at === this.pulled.x ? "anchor held" : "anchor", "data-i": i,
                                  x: cx - 5.5, y: cy - 5.5, width: 11, height: 11, rx: 2.5}));
    });
    this.svg.classList.toggle("placing", this.placing);

    this.svg.replaceChildren(make("defs", {},
      make("clipPath", {id: "inside"}, make("rect", {x: this.edge.left, y: this.edge.top, width: w, height: h})),
      make("linearGradient", {id: "shade", x1: 0, x2: 0, y1: this.edge.top, y2: base, gradientUnits: "userSpaceOnUse"},
        make("stop", {class: "top", offset: 0}), make("stop", {class: "end", offset: 1}))),
      frame, curves, ...this.bare ? [labels, this.peaks(toX, toY, base)] : [
        this.outside(toX, toY, base), labels, this.guide, this.peaks(toX, toY, base), points, this.handles(toX, toY, base)]);
    if (this.box) this.svg.append(make("rect", {class: "box", x: this.edge.left + this.box.x[0], y: this.edge.top + this.box.y[0],
      width: this.box.x[1] - this.box.x[0], height: this.box.y[1] - this.box.y[0]}));
    this.svg.setAttribute("aria-label", `${s.title}: ${s.axis} against ${s.x_label}, ${s.peaks.length} peaks`);
    this.on.view(this.isWhole());
  }

  // What lies outside the figure's range is veiled.
  outside(toX, toY, base) {
    const {x: [left, right], y: [low, high]} = this.range(), group = make("g", {class: "outside", "clip-path": "url(#inside)"});
    const {w, h} = this.size, l = toX(left), r = toX(right);
    group.append(make("rect", {x: this.edge.left, y: this.edge.top, width: Math.max(0, l - this.edge.left), height: h}),
                 make("rect", {x: r, y: this.edge.top, width: Math.max(0, this.edge.left + w - r), height: h}));
    if (this.drag?.axis === "y") {               // the frame stands a little beyond the y range, so only while it moves
      const t = toY(high), b = toY(low);
      group.append(make("rect", {x: this.edge.left, y: this.edge.top, width: w, height: Math.max(0, t - this.edge.top)}),
                   make("rect", {x: this.edge.left, y: b, width: w, height: Math.max(0, base - b)}));
    }
    return group;
  }

  handles(toX, toY, base) {
    const group = make("g"), range = this.range(), right = this.edge.left + this.size.w;
    const add = (axis, end, cx, cy) => {
      const [w, h] = axis === "x" ? [11, 28] : [28, 11], active = this.drag?.axis === axis && this.drag.end === end;
      const node = make("g", {class: `handle ${axis}${active ? " active" : ""}`, "data-axis": axis, "data-end": end},
        make("title", {}, "Drag to set the figure's range"),
        make("rect", {class: "reach", x: cx - w / 2 - 8, y: cy - h / 2 - 8, width: w + 16, height: h + 16}),
        make("rect", {class: "knob", x: cx - w / 2, y: cy - h / 2, width: w, height: h, rx: 5.5}));
      if (active) {
        const value = number(this.drag.value, Math.max(0, 2 - Math.floor(Math.log10(Math.abs(range[axis][1] - range[axis][0])))));
        node.append(axis === "x" ? make("text", {x: cx, y: cy - 24, "text-anchor": "middle"}, value)
                                 : make("text", {x: cx + 24, y: cy + 4.5}, value));
      }
      group.append(node);
    };
    range.x.forEach((v, end) => { const px = toX(v); if (px > this.edge.left - 1 && px < right + 1) add("x", end, px, base); });
    range.y.forEach((v, end) => {
      const py = toY(v);
      if (py > this.edge.top - 1 && py < base + 1) add("y", end, this.edge.left, Math.min(py, base - 26));   // clear of the x handle
    });
    return group;
  }

  peaks(toX, toY, base) {
    const s = this.spectrum, {x, raw, corrected} = s.trace, y = corrected || raw;
    const group = make("g"), up = s.labels === "apex", drawn = [], taken = [], {trial} = this;
    let box = null;
    this.places().forEach((at, i) => {
      const px = toX(at);
      if (px < this.edge.left - 0.5 || px > this.edge.left + this.size.w + 0.5) return;
      const top = toY(nearest(x, y, at));
      if (top < this.edge.top - 0.5 || top > base + 0.5) return;
      const chosen = i === this.chosen && !trial;
      const {value, name} = trial || chosen ? this.chosenText(at, i) : peakText(s, i), long = (name || value).length * LABEL.letter;
      const label = freePlace(taken, px, top, long, up ? -1 : 1);
      const text = make("text", {transform: `translate(${px + 4.5},${label}) rotate(-90)`,
                                 "text-anchor": up ? "start" : "end"}, name || value);
      const upper = up ? label - long : label, peak = make("g", {class: chosen ? "peak chosen" : "peak", "data-i": i},
        make("line", {x1: px, x2: px, y1: top, y2: up ? label + 3 : label - 3}),
        make("circle", {cx: px, cy: top, r: chosen ? 5.5 : 2.6}),
        make("rect", {class: "reach", x: px - 9, y: Math.min(top - 8, upper - 4), width: 18, height: Math.abs(label - top) + long + 12}));
      if (chosen) {
        peak.append(make("rect", {class: "pill", x: px - 11, y: upper - 8, width: 22, height: long + 16, rx: 11}));
        box = {x: px, y: upper + long / 2, at, value: nearest(x, y, at)};
      }
      peak.append(text);
      drawn.push([chosen, peak]);
    });
    this.on.place(box);
    group.append(...drawn.sort((a, b) => a[0] - b[0]).map(d => d[1]));      // the chosen one on top
    return group;
  }
}

// Where a label starts: as near its band as it can without lying on a label already placed. `way` is 1
// for labels that hang below the band, -1 for labels that stand above it.
export function freePlace(taken, px, top, long, way, gap = LABEL.gap) {
  const near = taken.filter(t => Math.abs(t.px - px) < LABEL.wide);
  const starts = [top * way + gap, ...near.map(t => t.end + LABEL.apart)].sort((a, b) => a - b);
  const free = starts.find(start => start >= top * way + gap && near.every(
    t => start >= t.end + LABEL.apart || start + long + LABEL.apart <= t.start));
  taken.push({px, start: free, end: free + long});
  return free * way;
}

export function nearest(x, y, at) {
  let best = 0;
  for (let i = 1; i < x.length; i++) if (y[i] !== null && Math.abs(x[i] - at) < Math.abs(x[best] - at)) best = i;
  return y[best];
}
