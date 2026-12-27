"""Several spectra of one kind in one figure, by TeX: `irspec plot DIR --compare FILE FILE ...` and the
Compare tab of `irspec gui`.

Each spectrum is worked out as `irspec plot --only` does it, so its trace, corrections, range and peaks
are the ones of its own figure. Then they are put on one axis (`together`) or one above another on a
common x axis (`stacked`), by the macros irspec.sty has for that. Nothing in manifest.json changes.
"""
import os
import shutil

import numpy as np

from . import kinds, layout, spa_tool
from .export import ExportError
from .filenames import document_path

LAYOUTS = ("together", "stacked")
# One colour for each spectrum, in this order: named in irspec.sty, and the values here are the ones of
# the window on white (app.css, --c1 to --c6). Checked for lightness, contrast and colour blindness on
# 2026-12-27. Six, because a seventh hue can no longer be told apart.
COLORS = {"irspecred": "#b03a2e", "irspecblue": "#2a6fd6", "irspecgreen": "#0f8f6f",
          "irspecviolet": "#8a4fc4", "irspecamber": "#b97a00", "irspecpink": "#c23a7a"}
LONGEST_NAME = 100              # characters of a file name that lists the spectra; a longer one counts them
# The page of `irspec session` has 6.8 in for a figure. pgfplots' own height counts 45 pt for what stands
# around the frame; the names stand above the frames, in the space between them.
TOGETHER_PT, STACK_PT, BETWEEN_PT, AROUND_PT = 460, 400, 26, 45
LEGEND_LINE = 90                # characters of a legend that still stand side by side


def common_kind(entries):
    """The kind of all these manifest entries; ExportError when they cannot share an x axis."""
    if len(entries) < 2:
        raise ExportError("a comparison needs at least two spectra")
    if len(entries) > len(COLORS):
        raise ExportError(f"a comparison takes at most {len(COLORS)} spectra, not {len(entries)}")
    if len({e["file"] for e in entries}) < len(entries):
        raise ExportError("a comparison takes each spectrum once")
    found = {kinds.of(e).name for e in entries}
    if len(found) > 1:
        raise ExportError(f"spectra of different kinds ({', '.join(sorted(found))}) have no axis in common")
    return kinds.get(found.pop())


def file_stem(stems):
    """The name of the comparison's files, from the names of its spectra's own."""
    whole = "_with_".join(stems)
    return whole if len(whole) <= LONGEST_NAME else f"{stems[0][:LONGEST_NAME]}_with_{len(stems) - 1}_others"


class Comparison:
    """What texout draws in the place of one Figure. `figures`: the spectra's own, whose CSVs lie in
    the document's folder; `frames`: (xlim, ylim) of each, as layout.frame has them; `bands`: the
    (x, y) of each one's peaks on its trace."""

    def __init__(self, figures, frames, bands, arrange="together", labels=True):
        if arrange not in LAYOUTS:
            raise ExportError(f"layout must be {' or '.join(LAYOUTS)}")
        self.figures, self.frames, self.bands = figures, frames, bands
        self.kind = kinds.get(figures[0].kind)
        self.together, self.labels = arrange == "together", labels
        axes = sorted({f.axis for f in figures})
        if self.together and len(axes) > 1:
            raise ExportError(f"{' and '.join(axes)} have no y axis in common: use --layout stacked")

    @property
    def csvs(self):
        return [f.csv for f in self.figures]

    def xlim(self):
        ends = [v for x, _ in self.frames for v in x]
        return min(ends), max(ends)

    def ylim(self):
        """The limits of the common y axis, as `ymin` and `ymax` set them."""
        ends = [layout.unpadded(y, self.kind) for _, y in self.frames]
        return min(lo for lo, _ in ends), max(hi for _, hi in ends)

    def tex_block(self, esc=spa_tool.latex_escape):
        kind, (xmin, xmax) = self.kind, self.xlim()
        call, panels = [f"kind={kind.name}", "width=\\linewidth", f"xmin={xmin:g}", f"xmax={xmax:g}"], []
        titles = [f.title for f in self.figures]
        peaks = [f.peaklist() for f in self.figures]
        hangs = kind.labels == "trough" and self.labels
        if self.together:
            ymin, ymax = self.ylim()
            call += [f"height={TOGETHER_PT}pt", f"ymin={ymin:.6g}", f"ymax={ymax:.6g}", f"ylabel={{{esc(self.figures[0].axis)}}}",
                     f"overlay colors={{{','.join(list(COLORS)[:len(titles)])}}}",
                     f"legend entries={{{','.join(f'{{{esc(t)}}}' for t in titles)}}}",
                     f"legend columns={-1 if sum(map(len, titles)) <= LEGEND_LINE else 1}",
                     "legend style={at={(0.5,1.03)},anchor=south,draw=none,font=\\small,/tikz/every even column/.append style={column sep=1em}}"]
            if hangs:
                lists, leader = layout.hang_together(self.bands, (xmin, xmax),
                                                     layout.ylimits((ymin, ymax), ymin, ymax, kind))
                peaks = [",".join(f"{x:.1f}/{ly:.3f}" for x, ly in one) for one in lists]
                call.append(f"trough tick={leader:.3g}")
        else:
            frame = (STACK_PT - BETWEEN_PT * (len(titles) - 1)) / len(titles)
            call += ["layout=stack", f"height={frame + AROUND_PT:.4g}pt", f"stack sep={BETWEEN_PT}pt"]
        for figure, color, title, text, bands, (_, ylim) in zip(self.figures, COLORS, titles, peaks, self.bands, self.frames):
            own = []
            if not self.together:
                own = [f"trace color={color}", f"ylabel={{{esc(figure.axis)}}}",
                       f"title={{{esc(title)}}}",
                       "title style={at={(rel axis cs:0,1)},anchor=south west,yshift=3pt,font=\\small,inner sep=1pt}"]
                own += [f"{key}={getattr(figure, key):g}" for key in ("ymin", "ymax") if getattr(figure, key) is not None]
                if hangs:
                    (one,), leader = layout.hang_together([bands], (xmin, xmax), ylim, frame)
                    text = ",".join(f"{px:.1f}/{ly:.3f}" for px, ly in one)
                    own.append(f"trough tick={leader:.3g}")
            panels.append(f"  \\labpanel{{{document_path(figure.csv)}}}{{{','.join(own)}}}{{{text if self.labels else ''}}}%\n")
        block = (f"\\labstack\n  [{','.join(call)}]\n  [H][{'overlay' if self.together else 'stack'}]\n  {{%\n"
                 + "".join(panels) + f"  }}{{{esc('; '.join(titles))}}}\n\\clearpage\n")
        if any("%" in f.csv for f in self.figures):
            block = "\\begingroup\\catcode`\\%=12\n" + block.replace("%\n", "\n") + "\\endgroup\n"
        return block


def gather(work, parts, arrange, labels):
    """The Comparison of `parts`, (folder, stem, figure) of each spectrum, with their CSVs copied into
    `work`/plain/ under the spectra's own names."""
    from .ir_corr import load
    os.makedirs(os.path.join(work, "plain"))
    figures, frames, bands = [], [], []
    for folder, stem, figure in parts:
        source = os.path.join(folder, *figure.csv.split("/"))
        x, y = load(source)
        frames.append(layout.frame(x, y, kinds.get(figure.kind), figure.xmin, figure.xmax, figure.ymin, figure.ymax)[:2])
        bands.append([(px, float(np.interp(px, x, y))) for px, _ in figure.peaks])
        name, n = f"{stem}.csv", 1
        while os.path.exists(os.path.join(work, "plain", name)):        # a .SPA and a .jdx of the same name
            n += 1
            name = f"{stem}_{n}.csv"
        shutil.copyfile(source, os.path.join(work, "plain", name))
        figure.csv = f"plain/{name}"
        figures.append(figure)
    return Comparison(figures, frames, bands, arrange, labels)
