"""irspec plot -- draw a session's figures without TeX, with matplotlib or R.

    irspec plot DIR [--backend matplotlib|r] [--formats png,svg,...] [--out DIR]
                    [--size 10x6.6] [--dpi 300] [--no-caption]
    irspec plot DIR --only FILE [--backend tex|matplotlib|r] [the options above]
    irspec plot DIR --only FILE --tex-call
    irspec plot DIR --compare FILE FILE [...] [--layout together|stacked] [--no-labels]
                    [--formats pdf,png,...] [--out DIR] [--dpi 300] [--tex-call]

DIR is a session folder (the one `irspec session` wrote, with figures.json in
it) or the figures.json itself. Pictures go to DIR/figures/matplotlib/ or
DIR/figures/r/, so they never overwrite the ones made from the TeX PDF
(DIR/figures/, `irspec session --formats`). The three drawings share their
geometry (layout.py) and agree on everything but the y tick spacing.

  matplotlib   png, tiff, pdf, svg (outlined text), svg-text (editable text)
  r            the same five; pdf and svg need an R with working cairo (macOS:
               XQuartz). Needs R with ggplot2 and jsonlite (ragg, svglite
               recommended). The script is data/irspec.R and runs on its own:
               Rscript irspec.R DIR --formats png   (`--print-r-script` says where)

--only FILE draws one spectrum as `irspec session` would, straight from its file and manifest.json:
no session has to run before, and nothing else in DIR is written. FILE is named as for `irspec edit`.
The pictures go where those of the whole folder go. It has one backend more:

  tex          pdf (the default), png, tiff, svg, svg-text, made as `irspec session --build latex
               --formats` makes them, into DIR/figures/; and `source`, the folder NAME_source/ with
               the .tex, the .md and everything they read (this one needs no TeX). The page has its
               own size, so --size and --no-caption are not for it.

--tex-call prints the TeX that draws the figure, for a document of your own that loads irspec.sty.

--compare draws two to six spectra of one kind in one figure, each as its own figure has it (range,
corrections, peaks) and in its own colour. `--layout together` (the default) puts them on one axis,
`stacked` one above another on a common x axis. --no-labels leaves the peak labels out. Only TeX draws
it, in the formats named under `tex` above, into DIR/figures/NAME_with_NAME.pdf.
"""
import argparse
import shutil
import subprocess
import sys
from importlib import resources

from .export import ExportError, parse_formats

BACKENDS = ("matplotlib", "r")
ONE_BACKENDS = ("tex", *BACKENDS)   # with --only
R_KINDS = ("ir", "uvvis", "gc")   # what data/irspec.R draws (its KINDS table)


def r_script_path():
    return str(resources.files("irspec").joinpath("data", "irspec.R"))


def r_target(argv):
    """The session folder or figures.json among the R backend's arguments (the first that is not
    an option or an option's value), or None."""
    takes_value = {"--formats", "--out", "--size", "--dpi"}
    skip = False
    for a in argv:
        if skip:
            skip = False
        elif a in takes_value:
            skip = True
        elif not a.startswith("-"):
            return a
    return None


def refuse_other_kinds(argv):
    """The R script draws the kinds in R_KINDS: say so before R starts, for a figure of another kind."""
    import os

    from .figure import FIGURES_NAME, read_figures
    target = r_target(argv)
    if target is None:
        return
    path = os.path.join(target, FIGURES_NAME) if os.path.isdir(target) else target
    if not os.path.exists(path):
        return   # the R script says what is missing
    try:
        figures, _ = read_figures(path)
    except ValueError as e:
        raise ExportError(str(e))
    for f in figures:
        if f.kind not in R_KINDS:
            raise ExportError(f"{f.csv} is a {f.kind} figure; the R backend draws "
                              f"{', '.join(R_KINDS)} figures (use the PDF: irspec session)")


def run_r(argv):
    refuse_other_kinds(argv)
    exe = shutil.which("Rscript")
    if not exe:
        raise ExportError("Rscript not found: install R (https://cran.r-project.org) and "
                          'install.packages(c("ggplot2", "jsonlite", "ragg", "svglite"))')
    code = subprocess.run([exe, r_script_path(), *argv]).returncode
    if code:
        raise ExportError(f"the R backend failed (exit {code})")


def plot_one(argv):
    """--only: one spectrum (single.py)."""
    from . import layout, mpl, single
    ap = argparse.ArgumentParser(prog="irspec plot DIR --only FILE", add_help=False)
    ap.add_argument("folder")
    ap.add_argument("--only", required=True)
    ap.add_argument("--backend", choices=ONE_BACKENDS, default="matplotlib")
    ap.add_argument("--formats")
    ap.add_argument("--out")
    ap.add_argument("--size")
    ap.add_argument("--dpi", type=int, default=300)
    ap.add_argument("--no-caption", action="store_true")
    ap.add_argument("--tex-call", action="store_true")
    a = ap.parse_args(argv)
    if a.tex_call:
        print(single.tex_call(a.folder, a.only), end="")
        return
    tex = a.backend == "tex"
    if tex and (a.size or a.no_caption):
        ap.error("--size and --no-caption are not for --backend tex")
    formats = parse_formats(a.formats or ("pdf" if tex else "png"), single.TEX_FORMATS if tex else mpl.FORMATS)
    size = mpl.parse_size(a.size) if a.size else layout.DEFAULT_SIZE
    single.draw(a.folder, a.only, a.backend, formats, a.out, a.dpi, size, not a.no_caption)


def plot_compared(argv):
    """--compare: several spectra in one figure (compare.py)."""
    from . import compare, single
    ap = argparse.ArgumentParser(prog="irspec plot DIR --compare FILE FILE", add_help=False)
    ap.add_argument("folder")
    ap.add_argument("--compare", required=True, nargs="+", metavar="FILE")
    ap.add_argument("--layout", choices=compare.LAYOUTS, default="together")
    ap.add_argument("--no-labels", action="store_true")
    ap.add_argument("--backend", choices=ONE_BACKENDS, default="tex")
    ap.add_argument("--formats")
    ap.add_argument("--out")
    ap.add_argument("--dpi", type=int, default=300)
    ap.add_argument("--tex-call", action="store_true")
    a = ap.parse_args(argv)
    if a.backend != "tex":
        ap.error("only --backend tex draws a comparison")
    if a.tex_call:
        print(single.compare_call(a.folder, a.compare, a.layout, not a.no_labels), end="")
        return
    single.draw_compared(a.folder, a.compare, parse_formats(a.formats or "pdf", single.TEX_FORMATS), a.out, a.dpi,
                         a.layout, not a.no_labels)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    ap = argparse.ArgumentParser(prog="irspec plot", description=__doc__, add_help=False,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--backend", choices=ONE_BACKENDS, default="matplotlib")
    ap.add_argument("--print-r-script", action="store_true", help="print the R script's path and stop")
    ap.add_argument("-h", "--help", action="store_true")
    a, rest = ap.parse_known_args(argv)
    if a.print_r_script:
        print(r_script_path())
        return
    if a.help:
        print(__doc__.strip())
        return
    if "--compare" in argv:
        plot_compared(argv)
    elif any(w == "--only" or w.startswith("--only=") for w in argv):
        plot_one(argv)
    elif a.backend == "tex":
        ap.error("--backend tex needs --only FILE; for the whole folder: irspec session DIR --build latex")
    elif "--tex-call" in argv:
        ap.error("--tex-call needs --only FILE")
    elif a.backend == "r":
        run_r(rest)
    else:
        from . import mpl
        mpl.main(rest)


if __name__ == "__main__":
    main()
