"""The matplotlib backend: the figure list drawn without TeX.

    irspec plot DIR --backend matplotlib --formats png,svg-text,pdf

reads DIR/figures.json (written by `irspec session`; or a path to any such
file) and writes one picture per spectrum into DIR/figures/matplotlib/. It
draws the same figure as the TeX pipeline (geometry in layout.py: the same axis
box, x axis, y limits, trace, peak labels and leader ticks) from the same plain
CSVs and peak lists, so the two agree on everything but the y tick spacing and
antialiasing. IR's labels hang below the band; UV-Vis and GC labels stand above
it (draw_apex: name over x, a leader up from the peak), and a GC crop's
excluded rows are a gap. It needs matplotlib (`pip install irspec[matplotlib]`)
and no TeX.

Formats: png, tiff, pdf, svg (text as outlines, draws the same anywhere),
svg-text (labels stay <text>, editable; the font must be installed where it is
opened). Fonts: STIX Two Text when it is installed, else the copy bundled with
irspec (fonts.py); which one was used is printed.
"""
import argparse
import os
import sys

import numpy as np

from . import fonts, kinds, layout
from .export import ExportError, filenames, parse_formats, stems_of
from .figure import FIGURES_NAME, Figure, read_figures

FORMATS = ("png", "tiff", "pdf", "svg", "svg-text")
EXT = {"png": ".png", "tiff": ".tiff", "pdf": ".pdf", "svg": ".svg", "svg-text": ".svg"}
SUFFIX = {"svg-text": "_text"}
# Unhinted text: with hinting on, glyph advances are rounded to whole pixels and
# an 8 pt label comes out 9% wider than TeX's (measured: 23.8 pt against 21.7;
# unhinted, 21.76).
RC = {"text.hinting": "none"}


def _pyplot():
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        raise ExportError("matplotlib is not installed: pip install matplotlib "
                          "(or pip install 'irspec[matplotlib]')")
    return matplotlib, plt


def pick_font():
    """(family, note): STIX Two Text if matplotlib finds it installed, else the
    copy bundled with irspec."""
    from matplotlib import font_manager as fm
    if not fonts.force_bundled():
        try:
            path = fm.findfont(fm.FontProperties(family="STIX Two Text"), fallback_to_default=False)
            return "STIX Two Text", f"STIX Two Text ({os.path.basename(path)})"
        except ValueError:
            pass
    else:   # pretend it is not installed
        fm.fontManager.ttflist = [f for f in fm.fontManager.ttflist if f.name != "STIX Two Text"]
        getattr(fm.fontManager, "_findfont_cached", None) and fm.fontManager._findfont_cached.cache_clear()
    for name in fonts.TEXT:
        fm.fontManager.addfont(fonts.path(name))
    return "STIX Two Text", "STIX Two Text (bundled with irspec)"


def read_plain(path):
    a = np.genfromtxt(path, delimiter=",", skip_header=1)
    return a[:, 0], a[:, 1]


def processing_svg(x, original, processed, baseline, caption):
    """Show the fit and its result, both in %T, across the entire sampled range."""
    import io
    import textwrap

    matplotlib, plt = _pyplot()
    rc = {**RC, "font.family": pick_font()[0], "svg.fonttype": "none",
          "path.simplify": False}
    with matplotlib.rc_context(rc):
        fig, (top, bottom) = plt.subplots(2, 1, sharex=True, figsize=layout.DEFAULT_SIZE)
        try:
            if baseline is not None:
                top.plot(x, baseline, "--", color="#286789", lw=1.3, label="Baseline",
                         gid="fitted-baseline")
            top.plot(x, original, color="#343434", lw=.9, label="Original", gid="raw-trace")
            bottom.plot(x, processed, color=layout.TRACE_COLOR, lw=.9, label="Processed",
                        gid="processed-trace")
            for ax in (top, bottom):
                ax.set_ylabel("Transmittance %")
                ax.set_xlim(x.max(), x.min())
                ax.legend(loc="lower left", bbox_to_anchor=(0, 1), ncol=2, frameon=False)
            bottom.set_xlabel(kinds.IR.x_label)
            fig.tight_layout()
            fig.text(.5, 0, textwrap.fill(caption, 96), ha="center", va="top",
                     style="italic", fontsize=layout.CAPTION_PT)
            buffer = io.BytesIO()
            fig.savefig(buffer, format="svg", bbox_inches="tight")
            return buffer.getvalue()
        finally:
            plt.close(fig)


def draw(fig: Figure, folder, size=layout.DEFAULT_SIZE, caption=True, family=None):
    """One Figure -> a matplotlib Figure. `folder` is what fig.csv is relative to."""
    matplotlib, plt = _pyplot()
    from matplotlib.ticker import FixedLocator, FuncFormatter, MultipleLocator
    family = family or pick_font()[0]
    kind = kinds.get(fig.kind)   # the frame, the ticks and the x title
    if kind.labels == "apex":
        return draw_apex(fig, folder, kind, size, caption, family)
    if kind.labels != "trough":
        raise ExportError(f"{fig.csv}: matplotlib draws peak labels hanging below the band (IR) "
                          f"and standing above it (UV-Vis, GC); a {kind.name} figure's labels "
                          f"({kind.labels}) are not in yet: use the PDF (irspec session)")
    xlim, (lo, hi), x, y = layout.frame(*read_plain(os.path.join(folder, fig.csv)), kind,
                                       fig.xmin, fig.xmax, fig.ymin, fig.ymax)
    w, h = size
    out = plt.figure(figsize=size)
    ax = out.add_axes([0.85 / w, 1.0 / h, 1 - 0.95 / w, 1 - 1.1 / h])
    mono = layout.TEXT_PT
    ax.plot(x, y, color=layout.TRACE_COLOR, lw=layout.TRACE_PT, solid_joinstyle="round",
            solid_capstyle="butt", zorder=2)
    ax.set_xlim(*xlim)
    ax.set_ylim(lo, hi)
    majors, minor = layout.x_ticks(xlim, kind)
    ax.xaxis.set_major_locator(FixedLocator(majors))
    ax.xaxis.set_minor_locator(MultipleLocator(minor))
    fmt = FuncFormatter(lambda v, _: layout.fmt_number(v))
    ax.xaxis.set_major_formatter(fmt)
    ax.yaxis.set_major_formatter(fmt)
    ax.tick_params(which="major", direction="out", length=layout.MAJOR_TICK_PT, width=0.2,
                   top=True, right=True, labelsize=mono, pad=3)
    ax.tick_params(which="minor", direction="out", length=layout.MINOR_TICK_PT, width=0.2,
                   top=True, bottom=True)
    for s in ax.spines.values():
        s.set_linewidth(layout.FRAME_PT)
    ax.set_xlabel(kind.x_label, fontsize=mono, labelpad=6)
    ax.set_ylabel(fig.axis, fontsize=mono, labelpad=8)
    ax.set_axisbelow(False)

    box_pad = 0.125
    leader = layout.LEADER_UNITS if fig.leader is None else fig.leader
    for px, ly in fig.peaks:
        if not (min(xlim) <= px <= max(xlim)):
            continue
        ax.plot([px, px], [ly, ly + leader], color=layout.TICK_COLOR,
                lw=layout.TICK_PT, solid_capstyle="butt", zorder=3)
        ax.text(px, ly, f"{px:.1f}", rotation=90, ha="center", va="top",
                fontsize=layout.LABEL_PT, zorder=4, clip_on=True,
                bbox=dict(boxstyle=f"square,pad={box_pad}", fc=(1, 1, 1, 0.85), ec="none"))
    if caption and fig.title:
        out.text(0.5, 0.22 / h, fig.title, ha="center", va="bottom", style="italic",
                 fontsize=layout.CAPTION_PT)
    for t in out.findobj(matplotlib.text.Text):
        t.set_fontfamily(family)
    # A rotated label has a fixed height in pixels, even on a short panel.
    # Keep its anchor and leader together. With the top fixed, the fraction
    # below the anchor is (ly - lo) / (hi - lo). Solve for the highest lo
    # that leaves room for the text and its white box.
    renderer = out.canvas.get_renderer()
    pad = renderer.points_to_pixels(layout.LABEL_PT * box_pad)
    for label in ax.texts:
        extent = label.get_window_extent(renderer)
        if extent.height + 2 * pad >= ax.bbox.height:
            label.set_rotation(0)
            extent = label.get_window_extent(renderer)
        if extent.x0 < ax.bbox.x0 or extent.x1 > ax.bbox.x1:
            left = extent.x0 < ax.bbox.x0
            label.set_ha("left" if left else "right")
            edge = ax.bbox.x0 + pad if left else ax.bbox.x1 - pad
            label.set_x(ax.transData.inverted().transform((edge, 0))[0])
        if extent.y0 < ax.bbox.y0:
            fraction = (extent.height + pad) / ax.bbox.height
            if fraction >= 1:
                raise ValueError("panel too short for peak labels")
            ly = label.get_position()[1]
            lo = min(lo, (ly - fraction * hi) / (1 - fraction))
    ax.set_ylim(lo, hi)
    ax.yaxis.set_major_locator(FixedLocator(layout.y_ticks(lo, hi)))
    return out


def text_metrics(s, family, size):
    """(advance width, ascent, descent) of `s` in points, without a renderer: the width is TeX's box
    width (measured: 32.709 for Methanol at 7.97, the same as the TeX figure's), ascent and descent
    the ink's, which is what TeX's box height and depth are for an OpenType font."""
    from matplotlib.font_manager import FontProperties
    from matplotlib.textpath import text_to_path
    w, h, d = text_to_path.get_text_width_height_descent(s, FontProperties(family=family, size=size),
                                                         ismath=False)
    return w, h - d, d


def draw_apex(fig: Figure, folder, kind, size, caption, family):
    """A figure whose labels stand above the band (uvvis, gc): nulabreport's \\Lab@apexpeak, the
    measurements in layout.py. The trace keeps the CSV's empty rows as gaps (a GC crop's excluded
    range: pgfplots' `unbounded coords=jump`) and is clipped to the frame; labels and leaders are
    not (`clip mode=individual`)."""
    matplotlib, plt = _pyplot()
    from matplotlib.patches import Rectangle
    from matplotlib.ticker import FixedLocator, FuncFormatter, MultipleLocator
    from matplotlib.transforms import Affine2D, ScaledTranslation, offset_copy
    x, y = read_plain(os.path.join(folder, fig.csv))
    xlim, (lo, hi), _, _ = layout.frame(x, y, kind, fig.xmin, fig.xmax, fig.ymin, fig.ymax)
    keep = np.isfinite(x)
    x, y = x[keep], y[keep]          # an empty y stays: the line breaks there
    if fig.restrict_y and fig.ymax is not None:   # gc_tool's `restrict y to domain*=-ymax:ymax`
        y = np.clip(y, -fig.ymax, fig.ymax)
    w, h = size
    yticks = layout.y_ticks(lo, hi)
    # room for the y tick labels: IR's 0.85 in fits "100"; a wider label ("1 100 000") moves the
    # frame's left edge right by the difference, as pgfplots does (TeX frame at 120 bp, not 96)
    widest = max([text_metrics(layout.fmt_number(t, kind.y_sep), family, layout.TEXT_PT)[0]
                  for t in yticks] or [0.0])
    left = 0.85 + max(0.0, widest - text_metrics("100", family, layout.TEXT_PT)[0]) / 72
    out = plt.figure(figsize=size)
    ax = out.add_axes([left / w, 1.0 / h, 1 - (left + 0.1) / w, 1 - 1.1 / h])
    mono = layout.TEXT_PT
    ax.plot(x, y, color=layout.TRACE_COLOR, lw=layout.TRACE_PT, solid_joinstyle="round",
            solid_capstyle="butt", zorder=2)
    ax.set_xlim(*xlim)
    ax.set_ylim(lo, hi)
    majors, minor = layout.x_ticks(xlim, kind)
    ax.xaxis.set_major_locator(FixedLocator(majors))
    ax.xaxis.set_minor_locator(MultipleLocator(minor))
    ax.yaxis.set_major_locator(FixedLocator(yticks))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: layout.fmt_number(v)))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: layout.fmt_number(v, kind.y_sep)))
    ax.tick_params(which="major", direction="out", length=layout.MAJOR_TICK_PT, width=0.2,
                   top=True, right=True, labelsize=mono, pad=3)
    ax.tick_params(which="minor", direction="out", length=layout.MINOR_TICK_PT, width=0.2,
                   top=True, bottom=True)
    for s in ax.spines.values():
        s.set_linewidth(layout.FRAME_PT)
    ax.set_xlabel(kind.x_label, fontsize=mono, labelpad=6)
    ax.set_ylabel(fig.axis, fontsize=mono, labelpad=8)
    ax.set_axisbelow(False)

    # points per y unit: the axes box is fixed in inches, so the leader's 1.5 pt gap is a y distance
    pt_per_y = (1 - 1.1 / h) * h * 72 / (hi - lo)
    size_pt = layout.LABEL_PT
    for px, apex, ly, text, name in layout.apex_labels(fig):
        if not (min(xlim) <= px <= max(xlim)):
            continue
        ax.plot([px, px], [apex + layout.APEX_GAP_PT / pt_per_y, ly], color=layout.TICK_COLOR,
                lw=layout.TICK_PT, solid_capstyle="butt", zorder=3, clip_on=False)
        lines = [name, text] if name else [text]          # top to bottom
        metrics = [text_metrics(s, family, size_pt) for s in lines]
        base = layout.APEX_SEP_PT + layout.APEX_PAD_PT + metrics[-1][2]   # the bottom line's baseline
        top = base + layout.APEX_LINE_PT * (len(lines) - 1) + metrics[0][1] + layout.APEX_PAD_PT
        half = max(m[0] for m in metrics) / 2 + layout.APEX_PAD_PT
        at = Affine2D().scale(1 / 72) + out.dpi_scale_trans + ScaledTranslation(px, ly, ax.transData)
        ax.add_patch(Rectangle((-half, layout.APEX_SEP_PT), 2 * half, top - layout.APEX_SEP_PT,
                               transform=at, fc=(1, 1, 1, layout.APEX_FILL_ALPHA), ec="none",
                               zorder=4, clip_on=False))
        for i, s in enumerate(reversed(lines)):          # bottom line first
            ax.text(px, ly, s, ha="center", va="baseline", fontsize=size_pt, zorder=5, clip_on=False,
                    transform=offset_copy(ax.transData, fig=out, y=base + i * layout.APEX_LINE_PT,
                                          units="points"))
    if caption and fig.title:
        out.text(0.5, 0.22 / h, fig.title, ha="center", va="bottom", style="italic",
                 fontsize=layout.CAPTION_PT)
    for t in out.findobj(matplotlib.text.Text):
        t.set_fontfamily(family)
    return out


def render(path, formats, outdir=None, size=layout.DEFAULT_SIZE, dpi=300, caption=True):
    """Draw every figure in `path` (a figures.json, or a session folder) in each
    of `formats`; returns the written paths."""
    matplotlib, plt = _pyplot()
    if os.path.isdir(path):
        path = os.path.join(path, FIGURES_NAME)
    if not os.path.exists(path):
        raise ExportError(f"{path} not found: run `irspec session DIR` first")
    try:
        figures, folder = read_figures(path)
    except (ValueError, OSError) as e:
        raise ExportError(f"{path}: {e}") from e
    outdir = outdir or os.path.join(folder, "figures", "matplotlib")
    destinations = filenames([f.csv for f in figures], stems_of(figures), formats, EXT, SUFFIX)
    os.makedirs(outdir, exist_ok=True)
    family, note = pick_font()
    print(f"matplotlib {matplotlib.__version__}, font: {note}")
    written = []
    for i, fig in enumerate(figures):
        for fmt in formats:
            try:
                f = draw(fig, folder, size, caption, family)
            except (ValueError, OSError) as e:   # invalid limits or unreadable CSV
                raise ExportError(f"{fig.csv}: {e}")
            dest = os.path.join(outdir, destinations[i, fmt])
            kw = {}
            rc = {**RC, "svg.fonttype": "none" if fmt == "svg-text" else "path"}
            if fmt == "png":
                kw = dict(dpi=dpi, format="png")
            elif fmt == "tiff":
                kw = dict(dpi=dpi, format="tiff", pil_kwargs={"compression": "tiff_lzw"})
            elif fmt == "pdf":
                kw = dict(format="pdf")
                rc["pdf.fonttype"] = 42
            else:
                kw = dict(format="svg")
            with matplotlib.rc_context(rc):
                f.savefig(dest, **kw)
            plt.close(f)
            written.append(dest)
    return written


def parse_size(text):
    try:
        w, h = (float(v) for v in text.lower().split("x"))
        assert w > 1 and h > 1
        return w, h
    except Exception:
        raise ExportError(f"--size needs WIDTHxHEIGHT in inches, e.g. 10x6.6; got {text!r}")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="irspec plot --backend matplotlib", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("session", help="a session folder, or its figures.json")
    ap.add_argument("--formats", default="png", help="comma list of: " + ", ".join(FORMATS))
    ap.add_argument("--out", default=None, help="folder (default: DIR/figures/matplotlib)")
    ap.add_argument("--size", default="10x6.6", help="inches, WIDTHxHEIGHT (default 10x6.6)")
    ap.add_argument("--dpi", type=int, default=300)
    ap.add_argument("--no-caption", action="store_true", help="leave the title off the picture")
    a = ap.parse_args(argv)
    formats = parse_formats(a.formats, FORMATS)
    for p in render(a.session, formats, a.out, parse_size(a.size), a.dpi, not a.no_caption):
        print(f"wrote {p}")


if __name__ == "__main__":
    main()
