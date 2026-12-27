// The plot of the Compare tab: up to six spectra of one kind, on one axis or one above another. The
// view over them (zooming, moving, the way back) is that of the Edit tab's plot; nothing can be changed.
// A spectrum's colour goes by its place in the list, here, in the list on the left and in the figure
// of `irspec plot --compare`: the first is always the red one.
import {EDGE, LABEL, Plot, bounds, freePlace, line, make, nearest, path, peakText, seen} from "/gui/plot.js";

const BETWEEN = 34;               // pixels between two panels, with the name of the lower one
const CLOSE = 9;                  // from a band to its label in the lower panels, instead of LABEL.gap
const LEGEND = {row: 20, mark: 22, gap: 24};     // of a saved picture, in pixels

const drawn = ({trace: {corrected, raw}}) => corrected || raw;

export class Comparison extends Plot {
  // `list`: spectra of /api/spectrum, all of one kind; `stacked`: one above another. When the arrangement
  // changes, the zoomed part of the x axis stays in view and y starts anew.
  compare(list, {stacked, labelled}, keep = false) {
    const zoomed = keep && this.spectrum && stacked !== this.stacked && !this.isWhole() ? [...this.view.x] : null;
    Object.assign(this, {list, stacked, labelled});
    if (!list.length) { this.show(null); return; }
    const [first] = list, reach = list.map(bounds), ends = pairs => [Math.min(...pairs.flat()), Math.max(...pairs.flat())];
    const x = ends(list.map(s => s.xlim)), limits = ends(list.map(s => s.limits));
    // The frame goes beyond the limits by the same part as in each one's own figure.
    const part = i => (first.ylim[i] - first.limits[i]) / (first.limits[1] - first.limits[0]);
    const ylim = stacked ? [0, 1] : [0, 1].map(i => limits[i] + part(i) * (limits[1] - limits[0]));
    this.show({...first, title: list.map(s => s.title).join(", "), peaks: [], names: [], limits,
               xlim: first.xlim[0] > first.xlim[1] ? x.reverse() : x, ylim,
               reach: {step: Math.min(...reach.map(r => r.step)),
                       world: {x: ends(reach.map(r => r.world.x)), y: stacked ? [0, 1] : ends([ylim, ...reach.map(r => r.world.y)])}}},
              keep && !zoomed);
    if (zoomed) { this.leave(); this.view.x = zoomed; this.draw(); }
  }

  // One above another, each has its own y axis and shows the whole of it.
  zoom(axis, factor, at) { if (axis === "x" || !this.stacked) super.zoom(axis, factor, at); }
  move(axis, part) { if (axis === "x" || !this.stacked) super.move(axis, part); }
  boxed(from, to) {
    const box = super.boxed(from, to);
    if (!box || !this.stacked) return box;
    return box.x[1] - box.x[0] >= this.size.w ? null : {x: box.x, y: [0, this.size.h]};
  }

  point(event) {
    const at = event && this.at(event);
    this.guide.replaceChildren();
    this.hovered = Boolean(at);
    if (!at || !this.panels) { this.on.pointer(null); return; }
    const px = this.edge.left + (at.x - this.view.x[0]) / (this.view.x[1] - this.view.x[0]) * this.size.w;
    this.guide.append(make("line", {x1: px, x2: px, y1: this.edge.top, y2: this.edge.top + this.size.h}));
    const values = this.list.map(s => {
      const {x} = s.trace, y = nearest(x, drawn(s), at.x);
      return (at.x - x[0]) * (at.x - x[x.length - 1]) > 0 ? null : y;
    });
    for (const {top, base, toY, of} of this.panels) for (const i of of) {
      if (values[i] === null || toY(values[i]) < top || toY(values[i]) > base) continue;
      this.guide.append(make("circle", {class: `own c${i + 1}`, cx: px, cy: toY(values[i]), r: 3.5}));
    }
    this.on.pointer({x: at.x, values});
  }

  draw() {
    if (!this.spectrum) return;
    const {width, height} = this.svg.getBoundingClientRect(), {list, stacked, edge, spectrum} = this;
    const legend = this.bare && !stacked ? this.legend(width - EDGE.left - EDGE.right) : [];
    edge.top = EDGE.top + legend.length * LEGEND.row;
    const w = width - edge.left - edge.right, h = height - edge.top - edge.bottom;
    if (w < 40 || h < 40) return;
    this.size = {w, h};
    this.full = {width, height};
    if (this.isWhole()) this.past = [];
    const {view} = this, toX = v => edge.left + (v - view.x[0]) / (view.x[1] - view.x[0]) * w;
    const high = stacked ? (h - BETWEEN * (list.length - 1)) / list.length : h;
    this.panels = (stacked ? list.map((s, i) => [i]) : [list.map((s, i) => i)]).map((of, n) => {
      const top = edge.top + n * (high + BETWEEN), y = stacked ? list[n].ylim : view.y;
      return {of, top, base: top + high, y, toY: v => top + (y[1] - v) / (y[1] - y[0]) * high};
    });
    const defs = make("defs"), frame = make("g"), curves = make("g"), labels = make("g");
    this.panels.forEach(({of, top, base, y, toY}, n) => {
      const id = `${this.bare ? "saved" : "panel"}${n}`, clipped = make("g", {"clip-path": `url(#${id})`}), taken = [];
      defs.append(make("clipPath", {id}, make("rect", {x: edge.left, y: top, width: w, height: high})));
      frame.append(...this.yAxis(y, toY, high));
      if (n < this.panels.length - 1) frame.append(make("line", {class: "axis", x1: edge.left, x2: edge.left + w, y1: base, y2: base}));
      if (stacked) frame.append(...this.name(of[0], edge.left, top - 12, list[n].axis));
      for (const i of of) {
        const {x} = list[i].trace, runs = path(x, drawn(list[i]), toX, toY, ...seen(x, view.x));
        clipped.append(make("path", {class: `trace own c${i + 1}`, d: runs.map(line).join("")}));
        if (this.labelled) labels.append(this.labels(i, toX, toY, top, base, taken));
      }
      curves.append(clipped);
    });
    frame.append(...this.xAxis(toX, this.panels[this.panels.length - 1].base, spectrum.x_label));
    if (!stacked) frame.append(make("text", {x: edge.left, y: edge.top - 18}, spectrum.axis));
    legend.forEach((row, n) => row.forEach(({i, at}) => frame.append(...this.name(i, edge.left + at, 18 + n * LEGEND.row))));
    this.svg.replaceChildren(defs, frame, curves, labels, ...this.bare ? [] : [this.guide]);
    if (this.box) this.svg.append(make("rect", {class: "box", x: edge.left + this.box.x[0], y: edge.top + this.box.y[0],
      width: this.box.x[1] - this.box.x[0], height: this.box.y[1] - this.box.y[0]}));
    this.svg.setAttribute("aria-label", `${spectrum.title}, compared: ${spectrum.axis} against ${spectrum.x_label}`);
    this.on.view(this.isWhole());
  }

  // The colour and the name of a spectrum, and what its y axis is.
  name(i, x, y, axis) {
    const text = make("text", {class: "title", x: x + LEGEND.mark, y}, this.list[i].title);
    if (axis) text.append(make("tspan", {class: "of", dx: 10}, axis));
    return [make("line", {class: `mark own c${i + 1}`, x1: x, x2: x + LEGEND.mark - 7, y1: y - 4, y2: y - 4}), text];
  }

  // Where the names of a saved picture stand: rows of {i, at} that fit the width.
  legend(width) {
    const rows = [[]];
    let at = 0;
    this.list.forEach(({title}, i) => {
      const text = make("text", {class: "title"}, title);
      this.svg.append(text);                          // measured in place, in its font
      const long = LEGEND.mark + text.getComputedTextLength();
      text.remove();
      if (at && at + long > width) { rows.push([]); at = 0; }
      rows[rows.length - 1].push({i, at});
      at += long + LEGEND.gap;
    });
    return rows;
  }

  // The peak labels of one spectrum, the strongest bands first: where the room ends, weak ones go without.
  // `taken` has the places of the labels before them on the same axis.
  labels(i, toX, toY, top, base, taken) {
    const s = this.list[i], {left} = this.edge, up = s.labels === "apex", group = make("g", {class: `labels own c${i + 1}`});
    const bands = s.peaks.map(([at], n) => ({n, px: toX(at), py: toY(nearest(s.trace.x, drawn(s), at))}));
    bands.sort((a, b) => up ? a.py - b.py : b.py - a.py).forEach(({n, px, py}) => {
      if (px < left - 0.5 || px > left + this.size.w + 0.5 || py < top - 0.5 || py > base + 0.5) return;
      const {value, name} = peakText(s, n), text = name || value, long = text.length * LABEL.letter;
      const start = freePlace(taken, px, py, long, up ? -1 : 1, this.stacked ? CLOSE : LABEL.gap), end = up ? start - long : start + long;
      if (Math.min(start, end) < top - (up ? BETWEEN / 2 : 0) || Math.max(start, end) > base) { taken.pop(); return; }
      group.append(make("line", {x1: px, x2: px, y1: py, y2: up ? start + 3 : start - 3}), make("circle", {cx: px, cy: py, r: 2.4}),
                   make("text", {transform: `translate(${px + 4.5},${start}) rotate(-90)`, "text-anchor": up ? "start" : "end"}, text));
    });
    return group;
  }
}
