"""The geometry every drawing backend shares, so a spectrum looks the same
whichever one draws it. The numbers are measured on the TeX figure (the
reference): the PDF of the author's phenacetin spectrum and four more y ranges
made from it, frame and tick-label positions read with pdfplumber. The R script
(data/irspec.R) repeats these constants; tests/test_backends.py compares them.

What is the same as the TeX figure: the axis box, the x axis (4000 to 650, major
every 500, minor every 100, labels "4,000"), the trace (0.5 pt, #B03A2E), the
peak labels (8 pt, rotated, hanging below their label_y, a 3-unit grey leader
tick up to the curve), where the y limits fall. What is not: tick spacing on y
(pgfplots' rule is its own; here the smallest 1-2-5 step giving at most 12
intervals) and, by a hair, antialiasing.
"""
import math

import numpy as np

from . import kinds

# The IR kind's frame (kinds.IR holds the numbers; these names are kept for the R script's test
# and the callers that draw IR only). Each function below takes a kind, IR by default.
XLIM = kinds.IR.xlim[::-1]       # (left, right): drawn reversed, high wavenumber on the left
X_MAJOR, X_MINOR = 500.0, kinds.IR.x_minor
LOWER_PAD, UPPER_PAD = kinds.IR.pad
# frame bottom = bottom - LOWER_PAD x range  (measured: 0.0984-0.0985 on five ranges)
# frame top    = top    + UPPER_PAD x range  (measured: 0.0016-0.0018)
TRACE_COLOR = "#B03A2E"          # nulabreport's nuirred
TRACE_PT = 0.5
TICK_COLOR = "#ACACAC"           # TeX gray!65
TICK_PT = 0.4                    # TeX `thin`
LEADER_UNITS = 3.0               # the leader tick's length, in y units
LABEL_PT = 8.0                   # \scriptsize at 12 pt
TEXT_PT = 12.0                   # tick labels, axis labels
CAPTION_PT = 10.0
FRAME_PT = 0.4
MAJOR_TICK_PT, MINOR_TICK_PT = 4.2, 2.1   # measured: 4.2 pt major ticks in the PDF
MAX_Y_INTERVALS = 12
MAX_X_INTERVALS = 25             # x ticks of a kind with no tick list (x_ticks)
DEFAULT_SIZE = (10.0, 6.6)       # inches, the picture files' own size

# Labels above the band (`apex`: uvvis, gc; nulabreport's \Lab@apexpeak), measured on the TeX figure
# (2026-11-14: lualatex pages of the author's UV-Vis scan and of LR4's full and cropped chromatogram,
# read with pdfplumber; positions taken from the leaders' ends and the y tick marks). In bp, which is
# a matplotlib point (TeX's pt is 72/72.27 of one). The label is 8 pt STIX Two Text like IR's (TeX:
# \scriptsize, 7.97 bp), centred on the x value as the peak list types it (2.84, not 2.8375), the x
# value on the bottom line and the name, if any, on the line above. The leader is IR's tick (0.4 pt,
# TICK_COLOR) from just above apex_y up to label_y; text, box and leader are not clipped to the frame
# (pgfplots' `clip mode=individual`: only the trace is).
APEX_GAP_PT = 1.494     # the leader starts this far above apex_y ([yshift=1.5pt]; measured 1.494-1.495)
APEX_SEP_PT = 0.199     # the white box starts this far above label_y (TikZ's outer sep, 0.2 pt: the box's
#                         bottom edge measured 0.20 above the leader's end)
APEX_PAD_PT = 0.996     # the box reaches this far beyond the text on every side (inner sep=1pt; measured:
#                         box width = widest line + 1.99, height 17.18 for Methanol over 2.84)
APEX_LINE_PT = 9.465    # the name's baseline above the number's (\scriptsize's 9.5 pt baselineskip;
#                         measured 9.464 on all eleven GC labels)
# The bottom line's baseline is label_y + APEX_SEP_PT + APEX_PAD_PT + that line's ink depth (TeX's box
# depth): measured 1.291 above label_y for "2.84" (depth 0.096) and 1.298 for "510".
APEX_FILL_ALPHA = 0.85  # fill=white, fill opacity=0.85, as IR's labels

# Hanging IR labels again in a frame cut in y (`hang_labels`), in bp of the frame of DEFAULT_SIZE, which
# is as wide as the TeX figure's on its landscape page and lower, so what fits here fits there.
HANG_FRAME_PT = ((DEFAULT_SIZE[0] - 0.95) * 72, (DEFAULT_SIZE[1] - 1.1) * 72)
HANG_WIDE_PT = 10.0     # a rotated label with its white box is this wide: 8 pt and 1 pt on each side
HANG_DIGIT_PT = 4.0     # a digit of the 8 pt label (four digits, the point and a decimal: 21.76 pt)
HANG_GAP_PT = 18.0      # 5 %T of the standard figure, the gap between a band and its label
HANG_APART_PT = 3.0     # free space between two labels, one below the other


def window(x, y, kind=kinds.IR):
    """The part of the spectrum the figure shows: the kind's default frame (IR: 650 to 4000 cm-1),
    or, for a kind whose frame is the data's own ends, every point with a value."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    m = np.isfinite(x) & np.isfinite(y)
    if kind.xlim is not None:
        m &= (x >= min(kind.xlim)) & (x <= max(kind.xlim))
    return x[m], y[m]


def xlimits(xmin=None, xmax=None, kind=kinds.IR, x=None):
    """(left, right) of the x axis: the figure's own `xmin` and `xmax` (a crop), else the kind's
    xlim, or the data's own ends (`x`) for a kind without one; in the kind's direction (IR,
    descending: (xmax, xmin), high wavenumber on the left). For IR the ticks need no change:
    the majors are the XLIM ones that fall inside, the minors every 100 (measured on the TeX
    figure for two crops, 2026-11-10)."""
    if kind.xlim is not None:
        low, high = kind.xlim
    elif x is not None and np.size(x):
        low, high = float(np.nanmin(x)), float(np.nanmax(x))
    else:
        raise ValueError(f"the {kind.name} frame is the data's own ends, and there is no data")
    lo = low if xmin is None else float(xmin)
    hi = high if xmax is None else float(xmax)
    if not lo < hi:
        raise ValueError(f"xmin ({lo:g}) must be below xmax ({hi:g})")
    return (hi, lo) if kind.x_descending else (lo, hi)


def frame(x, y, kind=kinds.IR, xmin=None, xmax=None, ymin=None, ymax=None):
    """(xlim, ylim, xw, yw): the frame of a figure of `kind` and the data it draws, from the
    spectrum (x, y) and the figure's limits. The one place every caller (session, preview, edit,
    matplotlib) works the frame out. The y axis scales on the data inside the x frame, for every
    kind, as TeX does (measured on the TeX figure: UV-Vis on 2026-11-14; IR on 2026-12-27, the phenacetin
    cropped to 700-1500 with ymin=20: TeX's frame is 12.66 to 94.59 and this gives 12.66 to 94.60)."""
    xw, yw = window(x, y, kind)
    xlim = xlimits(xmin, xmax, kind, xw)
    ys = yw[(xw >= min(xlim)) & (xw <= max(xlim))]
    if not ys.size:
        raise ValueError(f"no data between {min(xlim):g} and {max(xlim):g} {kind.x_unit}")
    return xlim, ylimits(ys, ymin, ymax, kind), xw, yw


def ylimits(y, ymin=None, ymax=None, kind=kinds.IR):
    """(bottom, top) of the y axis. `y` is the windowed intensity; `ymin` and `ymax`, when given,
    are the lowest and the highest value the figure must show (the frame goes a little beyond
    both). The padding is the same fraction of the span from `ymin` to `ymax`, wherever they
    come from: measured on the TeX figure with ymax=100 and 110 (ymin -5), ymax=110 alone and
    ymin=20 with ymax=105."""
    top = float(np.max(y)) if ymax is None else float(ymax)
    base = float(np.min(y)) if ymin is None else float(ymin)
    if base == top and (ymin is None or ymax is None):
        # The existing tick rule supplies a finite step even for zero span.
        step = y_step(base, top)
        if ymin is None:
            base -= step
        if ymax is None:
            top += step
    if not base < top:
        raise ValueError(f"ymin ({base:g}) must be below ymax ({top:g})")
    span = top - base
    lower, upper = kind.pad
    return base - lower * span, top + upper * span


def unpadded(ylim, kind=kinds.IR):
    """The (ymin, ymax) that `ylimits` turned into the frame `ylim`: the limits a person sets."""
    lo, hi = ylim
    lower, upper = kind.pad
    span = (hi - lo) / (1 + lower + upper)
    return lo + lower * span, hi - upper * span


def _long(x):
    """The length of the label of `x`, in bp."""
    return HANG_DIGIT_PT * (len(f"{x:.1f}") - 0.5) + 2.0


def hang_labels(peaks, automatic, xlim, ylim, whole):
    """The labels of an IR figure whose y axis shows only a part: ([(x, y, label_y)], leader).
    `peaks`: (x, y of the band, stored label_y); `automatic`: the label_y that irspec itself gives
    each of them. Those are made for the whole axis, `whole` y units high, where a label hangs 5
    below its band and close neighbours are staggered by 5; in a lower frame such steps are too
    large and push labels out of it.

    None when every label fits, so such a figure stays as it is. Otherwise each label hangs as near
    its band as it can without touching another, inside the frame; a band above or below the frame
    has none. A label placed by hand (its height is not the automatic one) stays while it fits.
    The gap and the `leader` shrink with the frame."""
    bottom, top = ylim
    wide, high = HANG_FRAME_PT
    unit, part = (top - bottom) / high, min(1.0, (top - bottom) / whole)
    gap, apart = 5.0 * part, HANG_APART_PT * unit
    near = HANG_WIDE_PT * abs(xlim[0] - xlim[1]) / wide
    shown = [(x, y, ly, _long(x) * unit, abs(ly - own) > 0.15)
             for (x, y, ly), own in zip(peaks, automatic) if min(xlim) <= x <= max(xlim)]

    def fits(ly, long):
        return ly <= top and ly - long >= bottom

    if all(fits(ly, long) and bottom <= y <= top for _, y, ly, long, _ in shown):
        return None
    out = [(x, y, ly) for x, y, ly, long, by_hand in shown if by_hand and fits(ly, long)]
    taken = [(x, ly, ly - long) for x, _, ly, long, by_hand in shown if by_hand and fits(ly, long)]
    for x, y, ly, long, by_hand in shown:
        if not (by_hand and fits(ly, long)) and bottom <= y <= top:
            out.append((x, y, _hang(x, y, long, gap, near, apart, bottom, top, taken)))
    return sorted(out), LEADER_UNITS * part


def _hang(x, y, long, gap, near, apart, bottom, top, taken):
    """The height at which one label, `long` y units, hangs: at `gap` below its band, or under a label
    that is in the way. `taken` has (x, start, end) of the labels so far, and gets this one."""
    beside = [(start, end) for at, start, end in taken if abs(at - x) < near]
    starts = [y - gap] + sorted((end - apart for _, end in beside if end - apart < y - gap), reverse=True)
    free = (s for s in starts if s <= top and s - long >= bottom
            and all(s <= end - apart or s - long >= start + apart for start, end in beside))
    at = next(free, None)
    if at is None:                    # no room below the band: as low as the frame allows
        at = max(bottom + long, min(y - gap, top))
    taken.append((x, at, at - long))
    return at


def hang_together(spectra, xlim, ylim, high=HANG_FRAME_PT[1]):
    """The labels of several IR spectra on one axis: ([[(x, label_y), ...] of each], leader). `spectra`:
    the (x, y) of each one's bands; `high`: the frame's height in bp. All labels keep clear of each
    other, whichever spectrum they are of."""
    bottom, top = ylim
    wide = HANG_FRAME_PT[0]
    unit = (top - bottom) / high
    gap = HANG_GAP_PT * unit * min(1.0, high / HANG_FRAME_PT[1] + 0.25)     # closer in a low frame
    near, taken = HANG_WIDE_PT * abs(xlim[0] - xlim[1]) / wide, []
    out = [[] for _ in spectra]
    for n, (x, y) in sorted(((n, band) for n, bands in enumerate(spectra) for band in bands), key=lambda b: (b[1][0], b[0])):
        if min(xlim) <= x <= max(xlim) and bottom <= y <= top:
            out[n].append((x, _hang(x, y, _long(x) * unit, gap, near, HANG_APART_PT * unit, bottom, top, taken)))
    return out, LEADER_UNITS * gap / 5.0


def y_step(lo, hi):
    """Smallest 1-2-5 x 10^k step with at most MAX_Y_INTERVALS intervals."""
    span = hi - lo
    k = math.floor(math.log10(span / MAX_Y_INTERVALS)) if span > 0 else 0
    for m in (1, 2, 5, 10, 20, 50):
        step = m * 10.0 ** k
        if span / step <= MAX_Y_INTERVALS + 1e-9:
            return step
    return 10.0 ** (k + 2)


def x_ticks(xlim, kind=kinds.IR):
    """(labelled ticks, minor step) of the x axis: the kind's own list, the ones inside the frame;
    for a kind without one, the multiples of the smallest 1-2-5 step that gives at most
    MAX_X_INTERVALS intervals (20 nm for 200-700 nm and 350-700 nm, which is what pgfplots drew
    for the uvvis kind at the session's figure size, and 0.5 min for LR4's 0-12 min chromatogram;
    for its 2.6-9.6 min crop pgfplots drew 0.2: same figure, not same pixels elsewhere), and
    kind.x_minor_num minor ticks between two labelled ones (pgfplots' `minor x tick num`: 4 for
    uvvis, 1 for gc, measured)."""
    lo, hi = min(xlim), max(xlim)
    if kind.x_ticks is not None:
        return [t for t in kind.x_ticks if lo <= t <= hi], kind.x_minor
    span = hi - lo
    k = math.floor(math.log10(span / MAX_X_INTERVALS)) if span > 0 else 0
    step = next((m * 10.0 ** k for m in (1, 2, 5, 10) if span / (m * 10.0 ** k) <= MAX_X_INTERVALS + 1e-9),
                10.0 ** (k + 1))
    ticks = [round(i * step, 10) for i in range(math.ceil(lo / step - 1e-9), math.floor(hi / step + 1e-9) + 1)]
    if kind.x_descending:
        ticks.reverse()
    return ticks, kind.x_minor if kind.x_minor is not None else step / (kind.x_minor_num + 1)


def y_ticks(lo, hi):
    step = y_step(lo, hi)
    first = math.ceil(lo / step - 1e-9)
    last = math.floor(hi / step + 1e-9)
    return [round(i * step, 10) for i in range(first, last + 1)]


def fmt_number(v, sep=","):
    """Tick label: thousands comma (or `sep`: a kind's y_sep), a real minus sign, no trailing .0."""
    s = f"{v:,.0f}" if float(v).is_integer() else f"{v:,g}"
    if sep != ",":
        s = s.replace(",", sep)
    return s.replace("-", "−")


def apex_labels(fig):
    """[(x, apex_y, label_y, x_text, name)] of a figure whose labels stand above the band, as its TeX
    macro gets them: read back from Figure.peaklist(), so a backend prints and places the numbers
    the TeX figure does (GC's x to two decimals, apex_y clamped to ymax; UV-Vis's as %g). `name` is
    the figure's own (plain text, not the TeX-escaped copy in the list); empty: the x value alone."""
    entries, depth, start = [], 0, 0
    text = fig.peaklist()
    for i, ch in enumerate(text + ","):
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
        elif ch == "," and depth == 0:
            if text[start:i].strip():
                entries.append(text[start:i])
            start = i + 1
    names = list(fig.names or [])
    out = []
    for i, entry in enumerate(entries):
        x_text, apex, label_y = entry.split("/", 3)[:3]
        name = names[i] if i < len(names) else ""
        out.append((float(x_text), float(apex), float(label_y), x_text, name or ""))
    return out
