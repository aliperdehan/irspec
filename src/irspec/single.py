"""One spectrum's figure on its own: `irspec plot DIR --only FILE`, and the Figure tab of `irspec gui`.

It is what `irspec session DIR` would draw for that spectrum, because the session does it: the entry
and its input file are copied into a temporary folder and `session.run` works there. So nothing in
DIR changes but the files that were asked for, it needs no session run before, and another spectrum
that cannot be drawn does not stand in the way.
"""
import contextlib
import io
import os
import shutil
import tempfile

from . import compare, edit, export, layout, mpl, plot, session, texout
from . import ir_organize as _io
from .export import ExportError

SOURCE = "source"                       # a folder with the .tex, the .md and all they read
TEX_FORMATS = ("pdf", *export.FORMATS, SOURCE)
DOC = "figure"                          # the document's name in the temporary folder


@contextlib.contextmanager
def worked_out(folder, name):
    """(work, stem, figures) of the entry that `name` means (as for `irspec edit`): the temporary folder
    with its CSVs and figures.json, the name its files get, and its Figures."""
    folder = os.path.abspath(folder)
    if not os.path.isdir(folder):
        raise ExportError(f"--only needs the folder of spectra, not {folder}")
    try:
        _, planned, _, entries = session.plan_folder(folder)
        entry = entries[edit.find_entry(entries, name)]
    except (ValueError, edit.EditError) as err:
        raise ExportError(str(err)) from err
    if entry.get("kind") == session.CALIBRATION:
        raise ExportError(f"{entry['file']} is a calibration; `irspec session` writes its figure")
    stem = entry["name"] = session.reference_name(folder, entry)
    with tempfile.TemporaryDirectory(prefix="irspec-") as work:
        work = os.path.realpath(work)
        here = os.path.join(work, *entry["file"].split("/"))
        os.makedirs(os.path.dirname(here))
        shutil.copy2(planned.get(entry["file"]) or os.path.join(folder, *entry["file"].split("/")), here)
        _io.save_manifest(work, [entry])
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                figures = session.run(work, build="none", md_name=DOC)
            yield work, stem, figures
        except (session.SessionError, ExportError) as err:      # the temporary folder means nothing to a reader
            text = str(err).replace(work + os.sep, "").replace(" (log kept beside it)", "")
            raise ExportError(text) from err


@contextlib.contextmanager
def compared(folder, names, arrange="together", labels=True):
    """(work, stem, [Comparison]) of the entries that `names` mean, like `worked_out` for one."""
    try:
        _, _, _, entries = session.plan_folder(os.path.abspath(folder))
        wanted = [entries[edit.find_entry(entries, name)] for name in names]
        compare.common_kind([e for e in wanted if e.get("kind") != session.CALIBRATION])
    except (OSError, ValueError, edit.EditError) as err:
        raise ExportError(str(err)) from err
    with contextlib.ExitStack() as opened:
        parts = []
        for entry in wanted:
            work, stem, figures = opened.enter_context(worked_out(folder, entry["file"]))
            parts.append((work, stem, figures[0]))
        work = os.path.realpath(opened.enter_context(tempfile.TemporaryDirectory(prefix="irspec-")))
        both = compare.gather(work, parts, arrange, labels)
        yield work, compare.file_stem([stem for _, stem, _ in parts]), [both]


def compare_call(folder, names, arrange="together", labels=True):
    """The TeX that draws the comparison, for a document of one's own that loads irspec.sty."""
    with compared(folder, names, arrange, labels) as (_, _, figures):
        return texout.tex_calls(figures)


def draw_compared(folder, names, formats=("pdf",), out=None, dpi=300, arrange="together", labels=True):
    """Draw several spectra in one figure, by TeX, and print each path written."""
    out = os.path.abspath(out or os.path.join(folder, "figures"))
    with compared(folder, names, arrange, labels) as (work, stem, figures):
        try:
            for path in _draw_tex(work, stem, figures, formats, out, dpi):
                print(f"wrote {path}")
        except session.SessionError as err:
            raise ExportError(str(err).replace(work + os.sep, "")) from err


def tex_call(folder, name):
    """The TeX that draws the figure, for a document of one's own that loads irspec.sty."""
    with worked_out(folder, name) as (_, _, figures):
        return texout.tex_calls(figures)


def draw(folder, name, backend="matplotlib", formats=("png",), out=None, dpi=300,
         size=layout.DEFAULT_SIZE, caption=True):
    """Draw one spectrum in each of `formats` and print each path written. `out` is DIR/figures for
    TeX and DIR/figures/BACKEND for the others, where the figures of the whole folder go too."""
    out = os.path.abspath(out or os.path.join(folder, "figures", *([] if backend == "tex" else [backend])))
    with worked_out(folder, name) as (work, stem, figures):
        if backend == "r":                        # the script prints the paths itself
            plot.run_r([work, "--formats", ",".join(formats), "--out", out, "--dpi", str(dpi),
                        "--size", "x".join(f"{v:g}" for v in size), *([] if caption else ["--no-caption"])])
            return
        for path in (_draw_tex(work, stem, figures, formats, out, dpi) if backend == "tex"
                     else mpl.render(work, formats, out, size, dpi, caption)):
            print(f"wrote {path}")


def _draw_tex(work, stem, figures, formats, out, dpi):
    os.makedirs(out, exist_ok=True)
    written, pictures = [], [f for f in formats if f in export.FORMATS]
    if pictures or "pdf" in formats:
        pdf = session.build_latex(work, DOC, figures)
        if "pdf" in formats:
            written.append(shutil.copyfile(pdf, os.path.join(out, stem + ".pdf")))
        if pictures:
            alone = isinstance(figures[0], compare.Comparison)
            written += export.export_pdf(pdf, pictures, out, [stem] if alone else export.stems_of(figures), dpi,
                                         sources=None if alone else [f.csv for f in figures])
    if SOURCE in formats:
        written.append(_write_source(work, stem, figures, os.path.join(out, f"{stem}_{SOURCE}")))
    return written


def _write_source(work, stem, figures, folder):
    """The figure as a document that can be built, changed or handed on; returns its folder."""
    for csv in (c for f in figures for c in (f.csvs if isinstance(f, compare.Comparison) else [f.csv])):
        target = os.path.join(folder, *csv.split("/"))
        os.makedirs(os.path.dirname(target), exist_ok=True)
        shutil.copyfile(os.path.join(work, *csv.split("/")), target)
    for ending, text in ((".tex", texout.render_tex(figures)), (".md", texout.render_md(figures))):
        with open(os.path.join(folder, stem + ending), "w", encoding="utf-8") as out:
            out.write(text)
    texout.write_style(folder, with_fonts=True)
    return folder
