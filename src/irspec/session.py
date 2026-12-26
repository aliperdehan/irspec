"""irspec session -- one command for a folder of spectra, whatever their source.

    irspec session DIR [--build auto|pdfmd|latex|none] [--sort time|name]
                       [--title STEM=TITLE ...] [--md-name NAME] [--dry-run]
                       [--preview [--width N] [--height N] [--ascii]] [--json]
                       [--setup | --unsort]
                       [--formats png,tiff,svg,svg-text] [--dpi 300]

It does for NIST WebBook files and SDBS pictures what ir_organize.py already
did for the instrument's own .SPA files, in the same folder layout:

    DIR/
      SPA/   *.SPA          the instrument's own spectra
      jdx/   *.jdx          JCAMP-DX reference spectra (NIST WebBook, QUANT-IR)
      img/   *.gif|jpg|...  spectra published only as a picture (SDBS)
      uv/    *.vspd, *.vqud       Shimadzu scans and quantitation runs
      csv/   archival CSVs        plain/  the CSVs the trace figures read
      check/ digitiser logs and overlays          manifest.json
      ir_<dd-mm>.md / .tex / .pdf  (uvvis_, gc_ for those folders, figures_ for several kinds)

Loose .SPA/.jdx/other files in DIR are filed first (images are NOT: put them in
img/ yourself, an OMNIC screenshot and an SDBS plot are both "an image").
--setup stops after that and writes manifest.json, which `irspec edit` needs: no CSV, no peak
list, no figure. A later run goes on from there and makes the same as if it had been the first.
--unsort moves the files that were sorted back to where they lay. Every run that sorts writes what it
moves into DIR/.irspec-sorted.json first, so this works later too. manifest.json and what was made stay.

Naming. An own .SPA spectrum keeps its file's stem: csv/STEM.csv and
plain/STEM_plain.csv. A reference spectrum (jdx/ or img/) gets a name,
csv/NAME.csv and plain/NAME.csv, taken from the manifest entry's "name", else
from DIR/cas_names.json ({"67-56-1": "METHANOL_GAS"}, looked up by the CAS number
a WebBook/SDBS file name starts with), else from the file's stem. Names are
caps with underscores, no spaces.

The manifest is the one place anything is configured. Per-entry keys beyond
the ones ir_organize knows (file, title, peaks, axis, ymin, threshold,
prominence, distance):

    name     the compound name above (written back by the first run)
    peak_a   QUANT-IR gas files only: scale the strongest band to this
             absorbance (the file states neither concentration nor path
             length; say so in the caption). Or "cl": c x L, if known.
    check    images only: the peak table printed under the plot, typed as
             "3490:84,2977:6,...", for ir_digitize's own cross-check
    args     images only: more ir_digitize flags, as a list
    process  IR only: corrections made before the peaks are picked and the
             figure is drawn (docs/process.md). The corrected trace is
             plain/NAME_corrected.csv; the other files stay raw.
    model, weights, equation, block, degree
             .vqud only: calibration settings (see docs/schema.md). The run
             writes calibration_STEM.tex for a report to input.

What it does to a reference spectrum is exactly what the WebBook/SDBS HOWTO
recipes did by hand, so the CSVs are byte-identical to the ones made that way
(tests/test_session.py, against the LR6 folders):
  .jdx Transmittance   jdx_tool convert
  .jdx Absorbance      jdx_tool convert, then absorbance_to_transmittance
  .jdx QUANT-IR        absorptivity_to_absorbance (needs peak_a or cl), then
                       absorbance_to_transmittance
  image                ir_digitize convert (a failed calibration or redraw
                       check stops the session and names the log)
IR figures are %Transmittance. Peaks are picked (or taken from the manifest,
where you can edit them) and the figure list is written as a Markdown file for
pdfmd and, with --build latex, as a plain .tex built by lualatex. Both load
irspec.sty.
"""
import argparse
import contextlib
import csv
import importlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np

from . import ir_organize as _io
from . import calibrate, export, jdx_tool, kinds, layout, processing, spa_tool, texout
from .figure import FIGURES_NAME, Figure, write_figures
from .filenames import contained_path, filename_component
from .naming import allocate

IMG_EXT = kinds.IMG_EXT
CAS_RE = re.compile(r"^(\d{2,7}-\d\d-\d)")
KIND_DIRS = kinds.IR.folders   # SPA/, jdx/, img/: IR's; kind_dirs() has every registered kind's
CALIBRATION = "calibration"
QUANT_DIR, QUANT_EXT = "uv", (".vqud",)


def kind_dirs():
    """Session input folders, including quantitation tables and the registered trace kinds."""
    return ((QUANT_DIR, QUANT_EXT), *(d for k in kinds.all_kinds() for d in k.folders))
TRANSMITTANCE = "Transmittance %"


class SessionError(SystemExit):
    """A message for the user, not a traceback."""


def call(module, argv):
    """Run one irspec tool's main() in-process; return (exit code, stdout, stderr)."""
    mod = importlib.import_module(f"irspec.{module}")
    old = sys.argv
    sys.argv = [f"{module}.py", *[str(a) for a in argv]]
    out, err = io.StringIO(), io.StringIO()
    code = 0
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            mod.main()
    except SystemExit as e:
        if isinstance(e.code, int):
            code = e.code
        elif e.code is not None:
            code = 1
            err.write(str(e.code) + "\n")
    finally:
        sys.argv = old
    return code, out.getvalue(), err.getvalue()


def must(module, argv, what):
    code, out, err = call(module, argv)
    if code:
        raise SessionError(f"{what} failed ({module}, exit {code}):\n{(err or out).strip()}")
    return out, err


# -----------------------------------------------------------------------------
# Filing: ir_organize's, minus the files that configure the session
# -----------------------------------------------------------------------------
KEEP_IN_PLACE = {"manifest.json", "cas_names.json", FIGURES_NAME}
SORTED = ".irspec-sorted.json"     # what organize() moved, for unsort()
# What a build leaves in the folder: the report (.md, .pdf), the style and
# --build latex's .tex, plus its .aux and .log after a failed build.
GENERATED_EXT = _io.GENERATED_EXT + (".tex", ".sty", ".aux", ".log")


def filing_folder(name):
    """The subfolder a loose file goes to: a kind's own (other than IR's, whose filing is
    ir_organize.classify: SPA/, jdx/, other/, and pictures are not filed), else classify's."""
    if name.lower().endswith(QUANT_EXT):
        return QUANT_DIR
    for k in kinds.all_kinds():
        if k is kinds.IR:
            continue
        for sub, exts in k.folders:
            if name.lower().endswith(exts):
                return sub
    return _io.classify(name)


def input_kind(rel):
    """The manifest kind of a filed input, including non-trace calibration figures."""
    if rel.startswith(QUANT_DIR + "/") and rel.lower().endswith(QUANT_EXT):
        return CALIBRATION
    kind = kinds.for_path(rel)
    return kind.name if kind is not None else None


def folder_kind(rels):
    """The `kind` of a folder's --json object: the one kind of all its inputs, the default when
    there are none, "mixed" when there are several. Files no kind owns (other/) do not count."""
    names = set(map(input_kind, rels)) - {None}
    return names.pop() if len(names) == 1 else ("mixed" if names else kinds.DEFAULT.name)


def md_prefix(rels):
    """The report's name starts with the folder's kind (ir_, uvvis_, gc_), figures_ when it holds
    several kinds."""
    kind = folder_kind(rels)
    return "figures" if kind == "mixed" else kind


def organize(folder, dry_run=False):
    """ir_organize.organize, except manifest.json, cas_names.json, figures.json and what a
    build writes (GENERATED_EXT) stay put (the original would file the name map into other/
    before it is read, and the figure list or the .tex this command wrote on its last run into
    other/ on the next)."""
    moves = []
    for name in sorted(os.listdir(folder)):
        src = os.path.join(folder, name)
        if (not os.path.isfile(src) or name.startswith(".") or name in KEEP_IN_PLACE
                or name.lower().endswith(GENERATED_EXT)):
            continue
        dst = os.path.join(folder, filing_folder(name), name)
        if os.path.exists(dst):
            print(f"warning: {dst} already exists; leaving {name} in place", file=sys.stderr)
            continue
        moves.append((src, dst))
    if moves and not dry_run:
        _remember(folder, moves)
        for src, dst in moves:
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.move(src, dst)
    return moves


def read_sorted(folder):
    """{"moves": [{"from", "to"}], "folders": [...]} of what was sorted in `folder` and not put back,
    empty when nothing was. A file that says anything but NAME -> SUBFOLDER/NAME is refused: it may
    have come with a folder from someone else."""
    path = os.path.join(folder, SORTED)
    try:
        with open(path, encoding="utf-8") as f:
            record = json.load(f)
    except FileNotFoundError:
        return {"moves": [], "folders": []}
    except ValueError as err:
        raise ValueError(f"{path} cannot be read ({err})")
    try:
        moves = [{"from": filename_component(m["from"]), "to": m["to"]} for m in record["moves"]]
        for m in moves:
            sub, name = m["to"].split("/")
            filename_component(sub)
            if name != m["from"]:
                raise ValueError(f"{m['from']!r} and {m['to']!r} are not the same file")
        return {"moves": moves, "folders": [filename_component(d) for d in record["folders"]]}
    except (AttributeError, KeyError, TypeError, ValueError) as err:
        raise ValueError(f"{path} is not what irspec writes ({err})")


def _write_sorted(folder, record):
    path = os.path.join(folder, SORTED)
    if not record["moves"]:
        if os.path.exists(path):
            os.unlink(path)
        return
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(record, f, ensure_ascii=False, indent=1)
    os.replace(path + ".tmp", path)


def _remember(folder, moves):
    """Add `moves` to the record, before the first file moves: a run that is cut off can be put back too."""
    try:
        record = read_sorted(folder)
    except ValueError as err:
        print(f"warning: {err}; starting it again", file=sys.stderr)
        record = {"moves": [], "folders": []}
    new = [{"from": os.path.basename(a), "to": _rel(folder, b)} for a, b in moves]
    names = {m["from"] for m in new}
    folders = {m["to"].split("/")[0] for m in new}
    record["moves"] = [m for m in record["moves"] if m["from"] not in names] + new
    record["folders"] = sorted({*record["folders"], *(d for d in folders if not os.path.exists(os.path.join(folder, d)))})
    _write_sorted(folder, record)


def unsort(folder, only=None, dry_run=False):
    """Move the files that organize() sorted back to where they lay. Returns (moves, kept): the
    moves as organize() gives them, and [(name in its folder, why)] of those that stay. Nothing is
    written over. A folder that the sorting made goes when it is empty. `only`: just these names."""
    record = read_sorted(folder)
    moves, kept, left = [], [], []
    for m in record["moves"]:
        src, dst = os.path.join(folder, *m["to"].split("/")), os.path.join(folder, m["from"])
        if only is not None and m["from"] not in only:
            left.append(m)
        elif not os.path.isfile(src):
            if not os.path.isfile(dst):              # else it lies there already
                kept.append((m["to"], "it is not there any more"))
        elif os.path.lexists(dst):
            kept.append((m["to"], f"another {m['from']} lies in the folder now"))
            left.append(m)
        else:
            moves.append((src, dst))
            if not dry_run:
                shutil.move(src, dst)
    if not dry_run:
        still = {m["to"].split("/")[0] for m in left}
        for sub in record["folders"]:
            path = os.path.join(folder, sub)
            if sub not in still and os.path.isdir(path) and not os.listdir(path):
                os.rmdir(path)
        _write_sorted(folder, {"moves": left, "folders": [d for d in record["folders"] if d in still]})
    return moves, kept


# -----------------------------------------------------------------------------
# Manifest: ir_organize's, plus img/
# -----------------------------------------------------------------------------
def spectra_on_disk(folder):
    out = []
    for sub, exts in kind_dirs():
        d = os.path.join(folder, sub)
        if os.path.isdir(d):
            out += [f"{sub}/{n}" for n in os.listdir(d)
                    if n.lower().endswith(exts) and not n.startswith(".")]
    return out


def default_title(folder, rel, entry=None, path=None):
    """The title a NEW entry starts with (edit it in manifest.json): an own .SPA spectrum has
    its file stem; a reference spectrum has its compound name from cas_names.json
    ("METHYL_CINNAMATE_GAS" -> "Methyl cinnamate gas"), else the title inside the .jdx
    (WebBook's "METHANOL" -> "Methanol"), else the stem. `path` is where the file is now when
    it is not yet at folder/rel (--preview, before filing)."""
    stem = spa_tool.clean_stem(rel)
    if rel.startswith("SPA/"):
        return stem
    name = reference_name(folder, {**(entry or {}), "file": rel})
    if name != stem:
        return name.replace("_", " ").capitalize()
    if rel.lower().endswith(_io.JDX_EXT):
        try:
            title = (jdx_tool.read_jdx(path or os.path.join(folder, rel))[2].get("title")
                     or "").strip()
        except Exception:  # an unreadable file is reported when it is processed, not here
            title = ""
        if title:
            return title.capitalize() if title.isupper() else title
    return stem


def build_manifest(folder, titles, sort, planned=None):
    """ir_organize.build_manifest with img/ added: existing entries keep their
    order, titles and overrides, new files are appended, vanished ones dropped.
    `planned` ({"SPA/x.SPA": current path}) lists files that are not filed yet but will be
    (--preview): they count as on disk, and are read from where they are."""
    planned = planned or {}
    old = _io.load_manifest(folder)

    def rel(p):
        p = p.replace("\\", "/")
        m = re.search(r"(?:^|/)((?:%s)/[^/]+)$" % "|".join(re.escape(s) for s, _ in kind_dirs()), p)
        return m.group(1) if m else p

    disk = set(spectra_on_disk(folder)) | set(planned)
    entries, seen = [], set()
    for e in old:
        r = rel(_io.entry_file(e) or "")
        if r in disk and r in seen:
            raise ValueError(f"same input file twice: {r}")
        if r in disk and r not in seen:
            e = {k: v for k, v in e.items() if k not in ("spa", "jdx")}
            e["file"] = r
            if not e.get("title"):  # a hand-written entry (just "file" and "name") gets one too
                e["title"] = default_title(folder, r, e, planned.get(r))
            entries.append(e)
            seen.add(r)
    new = sorted(disk - seen)
    if sort == "time":
        new.sort(key=lambda r: (os.path.getmtime(planned.get(r) or os.path.join(folder, r)), r))
    for r in new:
        stem = spa_tool.clean_stem(r)
        entries.append({"file": r, "title": titles.get(stem)
                        or default_title(folder, r, path=planned.get(r))})
    for e in entries:
        stem = spa_tool.clean_stem(_io.entry_file(e))
        if stem in titles:
            e["title"] = titles[stem]
        owner = input_kind(e["file"])
        if owner == CALIBRATION:
            if e.setdefault("kind", CALIBRATION) != CALIBRATION:
                raise ValueError(f"{e['file']}: its kind must be {CALIBRATION!r}")
            e.setdefault("model", "file")
            e.setdefault("equation", True)
            continue
        try:
            stated = kinds.of(e)
        except ValueError as err:   # a `kind` this irspec does not draw: refused, never drawn as IR
            raise ValueError(f"{e['file']}: {err}")
        if "kind" not in e and owner is not None and owner != kinds.DEFAULT.name:
            e["kind"] = owner           # absent means IR, so a file of another kind says so
        elif owner is not None and stated.name != owner:
            raise ValueError(f"{e['file']}: its kind is {stated.name!r}, but it is in "
                             f"{e['file'].rsplit('/', 1)[0]}/, the folder of {owner!r} files")
    return entries


def reference_name(folder, e):
    """The NAME of a jdx/img spectrum: manifest, else cas_names.json, else stem."""
    stem = spa_tool.clean_stem(e["file"])
    name = e.get("name", stem)
    if "name" not in e:
        cas = CAS_RE.match(stem)
        mp = os.path.join(folder, "cas_names.json")
        if cas and os.path.exists(mp):
            with open(mp, encoding="utf-8") as f:
                names = json.load(f)
            name = names.get(cas.group(1), stem)
    try:
        return filename_component(name)
    except ValueError as err:
        raise SessionError(f"{e['file']}: invalid reference name: {err}") from err


def reference_output(directory, filename, e):
    try:
        return contained_path(directory, filename)
    except ValueError as err:
        raise SessionError(f"{e['file']}: {err}") from err


# -----------------------------------------------------------------------------
# Processing, one source kind at a time
# -----------------------------------------------------------------------------
def read_plain(path):
    a = np.genfromtxt(path, delimiter=",", skip_header=1)
    return a[:, 0], a[:, 1]


def _jdx_kind(path):
    _, _, meta = jdx_tool.read_jdx(path)
    if meta["yunits"].startswith("(MICROMOL/MOL)-1M-1"):
        return "quantir"
    return "absorbance" if meta["axis_label"] == "Absorbance" else "transmittance"


def process_jdx_reference(folder, e, csv_dir, plain_dir):
    path = os.path.join(folder, e["file"])
    name = reference_name(folder, e)
    e["name"] = name
    csv, plain = (reference_output(csv_dir, f"{name}.csv", e),
                  reference_output(plain_dir, f"{name}.csv", e))
    kind = _jdx_kind(path)
    if kind == "quantir":
        from .absorptivity_to_absorbance import scale_option
        try:
            key, value = scale_option(e)
        except ValueError as err:
            raise SessionError(
                f"{e['file']} is a NIST QUANT-IR gas file (absorptivity, not an absorbance): "
                f'its c x L is not in the file. Put "peak_a": 1 in its manifest entry to scale '
                f'the strongest band to A = 1 (and say so in the caption), or "cl": <c x L>.') from err
        scale = ["--" + key.replace("_", "-"), value]
        must("absorptivity_to_absorbance",
             [path, "--name", name, "--out", csv, "--plain-out", plain, *scale], e["file"])
    else:
        must("jdx_tool", ["convert", path, "--name", name, "--out", csv, "--plain-out", plain],
             e["file"])
    if kind in ("absorbance", "quantir"):
        must("absorbance_to_transmittance", [plain, "--out", plain], f"{e['file']} (A to %T)")
    x, y = read_plain(plain)
    return finish_ir(e, name, x, y, csv, plain)


def finish_ir(e, name, x, y, csv, plain, raw_labels=False):
    """Peaks and limits of a %T trace, after the corrections its "process" key asks for. The
    corrected trace gets its own plain/NAME_corrected.csv, which the figure reads; `plain` stays
    raw. `raw_labels`: the entry's peaks were just made from the raw trace, so hang them again."""
    try:
        settings = processing.entry_settings(e)
        if settings is None:
            return _io._finish(e, name, x, y, TRANSMITTANCE, False, csv, plain)
        x, _, y, record = processing.correct_drawn(*read_plain(plain), settings, spa_tool.CLIP_CM)
    except ValueError as err:
        raise SessionError(f"{e['file']}: process: {err} (in manifest.json; `irspec edit` can "
                           f"change or unset it)") from err
    if raw_labels:
        e["peaks"] = _io.relabel(e["peaks"], x, y)
    note = _io.stored_peaks_note(e, x, y, TRANSMITTANCE)
    if note:
        record["warnings"].append({"id": "IR_STORED_PEAKS", "text": f"{note}."})
    directory = os.path.dirname(plain)
    reference_output(directory, f"{name}_corrected.csv", e)
    corrected = spa_tool.write_plain_csv(x, y, os.path.join(directory, name), suffix="_corrected")
    r = _io._finish(e, name, x, y, TRANSMITTANCE, False, csv, corrected)
    r["title"] = f"{r['title'].rstrip('.')}. {processing.caption_note(record['operations'])}"
    r.update(raw_plain_path=plain, process=record)
    return r


def process_image(folder, e, csv_dir, plain_dir):
    path = os.path.join(folder, e["file"])
    name = reference_name(folder, e)
    e["name"] = name
    check_dir = os.path.join(folder, "check")
    overlay = reference_output(check_dir, f"{name}_overlay.png", e)
    log = reference_output(check_dir, f"{name}.log", e)
    os.makedirs(check_dir, exist_ok=True)
    csv, plain = (reference_output(csv_dir, f"{name}.csv", e),
                  reference_output(plain_dir, f"{name}.csv", e))
    argv = ["convert", path, "--name", name, "--out", csv, "--plain-out", plain,
            "--overlay", overlay]
    if e.get("check"):
        argv += ["--check", e["check"]]
    argv += [str(a) for a in e.get("args", [])]
    # A book figure (--palleros) prints its band positions under the troughs: with --check they are
    # the peak list the report should label, so ask for it (ir_digitize --peaklist).
    book = "--palleros" in argv and e.get("check") and "--peaklist" not in argv
    if book:
        argv.append("--peaklist")
    code, out, err = call("ir_digitize", argv)
    with open(log, "w", encoding="utf-8") as f:
        f.write(out + err)
    if code:
        raise SessionError(f"{e['file']}: ir_digitize stopped (exit {code}); "
                           f"see check/{name}.log\n{(err or out).strip()[-600:]}")
    printed = re.search(r"^\s*peaklist:\s*(\S+)\s*$", out, re.M)
    fresh = bool(printed and "peaks" not in e)
    if fresh:  # the manifest's own "peaks" always wins
        e["peaks"] = [[float(a), float(b)] for a, b in
                      (pair.split("/") for pair in printed.group(1).split(","))]
    x, y = read_plain(plain)
    return finish_ir(e, name, x, y, csv, plain, raw_labels=fresh)


def process(folder, e, csv_dir, plain_dir):
    """One manifest entry -> its CSVs, by its kind's own code (kinds.py)."""
    if "process" in e and kinds.of(e) is not kinds.IR:
        raise SessionError(f"{e['file']}: the \"process\" key is for IR spectra only")
    return kinds.of(e).function("process")(folder, e, csv_dir, plain_dir)


def process_ir(folder, e, csv_dir, plain_dir):
    f = e["file"]
    if f.lower().endswith(_io.SPA_EXT):
        path = os.path.join(folder, f)
        stem = reference_name(folder, e)
        x, y = spa_tool.read_spa(path)
        axis = e.get("axis") or spa_tool.axis_of(y, x >= spa_tool.CLIP_CM)
        archival = spa_tool.write_archival_csv(x, y, os.path.join(csv_dir, stem), axis)
        if axis.startswith("Absorbance"):
            y = 100.0 * np.power(10.0, -y)
        plain = spa_tool.write_plain_csv(x, y, os.path.join(plain_dir, stem))
        return finish_ir(e, stem, x, y, archival, plain)
    if f.lower().endswith(_io.JDX_EXT):
        return process_jdx_reference(folder, e, csv_dir, plain_dir)
    return process_image(folder, e, csv_dir, plain_dir)


# -----------------------------------------------------------------------------
# Output
# -----------------------------------------------------------------------------
find_pdfmd = _io.find_pdfmd


def build_latex(folder, base, figures):
    """Write BASE.tex, supply the style if absent, then build with lualatex.
    Return the PDF path."""
    lualatex = shutil.which("lualatex")
    if not lualatex:
        raise SessionError("lualatex not found: install TeX Live or MacTeX, or build the "
                           ".md with pdfmd (--build pdfmd)")
    tex = os.path.join(folder, base + ".tex")
    with open(tex, "w", encoding="utf-8") as f:
        f.write(texout.render_tex(figures))
    texout.write_style(folder, with_fonts=True)
    r = subprocess.run([lualatex, "-interaction=nonstopmode", "-halt-on-error", base + ".tex"],
                       cwd=folder, capture_output=True, text=True)
    pdf = os.path.join(folder, base + ".pdf")
    for ext in (".aux", ".log"):
        if r.returncode == 0 and os.path.exists(os.path.join(folder, base + ext)):
            os.remove(os.path.join(folder, base + ext))
    if r.returncode or not os.path.exists(pdf):
        raise SessionError(f"lualatex failed on {tex} (log kept beside it):\n{r.stdout[-800:]}")
    return pdf


def check_frame(fig, plain_path):
    """ValueError when the figure's limits make no frame, in its own kind's geometry."""
    layout.frame(*read_plain(plain_path), kinds.get(fig.kind), fig.xmin, fig.xmax, fig.ymin, fig.ymax)


def move_line(folder, src, dst, dry_run):
    return (f"{'would move' if dry_run else 'moved'}: "
            f"{os.path.relpath(src, folder)} -> {os.path.relpath(dst, folder)}")


# -----------------------------------------------------------------------------
# --preview: what a run would do with every spectrum, written nowhere
# -----------------------------------------------------------------------------
def _rel(folder, path):
    return os.path.relpath(path, folder).replace(os.sep, "/")


def spectrum_record(folder, e, r, fig):
    """One `spectra` item of the --json object of a real run: what was made of manifest entry `e`
    (result `r` of `process`, Figure `fig`). Paths are relative to the folder."""
    record = {"file": e["file"], "kind": fig.kind, "title": fig.title, "name": r["stem"],
            "axis": fig.axis, "peaks": [[x, ly] for x, ly in fig.peaks], "n_peaks": r["n_peaks"],
            "ymin": fig.ymin, "csv": _rel(folder, r["archival_path"]),
            "plain": _rel(folder, r.get("raw_plain_path", r["plain_path"]))}
    if r.get("process"):
        record["corrected"] = _rel(folder, r["plain_path"])
        record["process"] = r["process"]
    if r.get("integrate_path"):
        record["integrate"] = _rel(folder, r["integrate_path"])
    return record


def allocate_output_names(folder, entries):
    try:
        _io.allocate_output_names(
            entries, [reference_name(folder, e) for e in entries],
            ["_plain" if e["file"].lower().endswith(_io.SPA_EXT) else kinds.of(e).plain_suffix
             for e in entries])
    except ValueError as err:
        raise SessionError(str(err)) from err


def write_calibrations(folder, entries, csv_dir):
    if not entries:
        return []
    directory = Path(csv_dir) / CALIBRATION
    directory.mkdir(exist_ok=True)
    names = allocate([e["file"] for e in entries], [reference_name(folder, e) for e in entries])
    snippets = []
    for e, name in zip(entries, names):
        snippet = Path(reference_output(folder, f"calibration_{name}.tex", e))
        try:
            calibrate.write_session(Path(folder), e, directory / name, snippet)
        except (OSError, ValueError, csv.Error) as err:
            raise SessionError(f"{e['file']}: {err} (see manifest.json)") from err
        snippets.append(snippet.name)
        print(f"wrote {snippet}")
    return snippets


def planned_names(folder, e):
    """(name, csv, plain) a spectrum's CSVs get, relative to the folder, as `process` writes them."""
    if e["file"].startswith("SPA/"):
        stem = reference_name(folder, e)
        return stem, f"csv/{stem}.csv", f"plain/{stem}_plain.csv"
    if kinds.of(e) is not kinds.IR:   # another kind's file keeps its stem, as session writes it
        stem = reference_name(folder, e)
        kind = kinds.of(e)
        plain = (kind.function("preview_plain")(e, stem) if kind.preview_plain
                 else f"{stem}{kind.plain_suffix}.csv")
        return stem, f"csv/{stem}.csv", f"plain/{plain}"
    name = reference_name(folder, e)
    return name, f"csv/{name}.csv", f"plain/{name}.csv"


def plan_folder(folder, titles=None, sort="time"):
    """(moves, planned, listed, entries) of what a run would do with `folder`, for a caller that only
    looks (--preview, `irspec gui`); writes nothing. `planned` is {"SPA/x.SPA": where it is now} for
    the inputs that are not filed yet, `listed` the files manifest.json already has, `entries` the
    manifest the run would start from. ValueError when manifest.json cannot be used."""
    moves = organize(folder, dry_run=True)
    planned = {}
    for src, dst in moves:
        r = _rel(folder, dst)
        if input_kind(r) is not None and not r.lower().endswith(IMG_EXT):
            planned[r] = src
    mpath = os.path.join(folder, "manifest.json")
    listed = set()
    try:
        if os.path.exists(mpath):
            with open(mpath, encoding="utf-8") as f:
                listed = {_io.entry_file(e) for e in json.load(f)}
        entries = build_manifest(folder, titles or {}, sort, planned)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as err:
        raise ValueError(f"manifest.json cannot be used ({str(err) or type(err).__name__})") from err
    allocate_output_names(folder, [e for e in entries if e.get("kind") != CALIBRATION])
    return moves, planned, listed, entries


def set_up(folder, titles=None, sort="time"):
    """The first step of a run on its own (--setup): file the loose inputs and write manifest.json,
    process nothing. Returns (moves, entries). A manifest that cannot be used is found before any
    file is moved; one that already says the same is left alone."""
    entries = plan_folder(folder, titles, sort)[3]
    if not entries:
        raise SessionError("no spectra found (SPA/, jdx/ or img/)")
    moves = organize(folder)
    if _io.load_manifest(folder) != entries:
        _io.save_manifest(folder, entries)
    return moves, entries


def preview_folder(folder, titles, sort, width, height, braille, as_json):
    """The planned moves (as --dry-run prints them), then for every spectrum the preview of
    `irspec preview`, headed by where it will be filed. Writes nothing. Returns the exit status:
    0, or 1 when a spectrum could not be read (the others are still shown); a folder that is not
    one, or has no spectra, exits 2."""
    from . import preview as pv

    def stop(msg):
        print(f"irspec session: {msg}", file=sys.stderr)
        sys.exit(2)

    folder = os.path.abspath(folder)
    if not os.path.isdir(folder):
        stop(f"not a directory: {folder}")
    if width < pv.MIN_WIDTH:
        stop(f"--width must be at least {pv.MIN_WIDTH} (got {width})")
    if height < pv.MIN_HEIGHT:
        stop(f"--height must be at least {pv.MIN_HEIGHT} (got {height})")
    mpath = os.path.join(folder, "manifest.json")
    try:
        moves, planned, listed, entries = plan_folder(folder, titles, sort)
    except ValueError as err:
        stop(str(err))
    if not entries:
        stop("no spectra found (SPA/, jdx/ or img/)")

    calibrations = [e["file"] for e in entries if e.get("kind") == CALIBRATION]
    traces = [e for e in entries if e.get("kind") != CALIBRATION]
    spectra, images, blocks, failed = [], [], [], False
    for e in traces:
        rel = e["file"]
        name, csv, plain = planned_names(folder, e)
        if rel.lower().endswith(IMG_EXT):
            images.append({"file": rel, "kind": kinds.of(e).name, "name": name, "csv": csv, "plain": plain,
                           "note": "digitized by `irspec session`, not drawn here"})
            continue
        src = planned.get(rel) or os.path.join(folder, rel)
        head = {"kind": kinds.of(e).name, "will_be_filed_as": rel, "title": e.get("title"), "csv": csv, "plain": plain}
        try:
            info = pv.work_out_entry(src, e, mpath if rel in listed else None)
            info["file"] = _rel(folder, src)
            record = {**pv.public(info), **head}
            text = "" if as_json else pv.render(info, width, height, braille)
        except pv.PreviewError as err:
            failed = True
            reason = str(err).replace(src, _rel(folder, src))   # not the absolute path
            record = {"file": _rel(folder, src), **head, "error": reason}
            text = f"error:   {reason}\n"
        spectra.append(record)
        where = f"now {_rel(folder, src)}" if rel in planned else "already there"
        blocks.append(f"=== {rel}  ({where}) ===\ntitle:   {head['title']}\n"
                      f"csv:     {csv}\nplain:   {plain}\n\n{text}")
    if as_json:
        report = {"kind": folder_kind(e["file"] for e in entries),
                  "moves": [{"from": _rel(folder, a), "to": _rel(folder, b)} for a, b in moves],
                  "spectra": spectra, "images": images}
        if calibrations:
            report["calibrations"] = calibrations
        print(json.dumps(report, ensure_ascii=False))
        return 1 if failed else 0
    for src, dst in moves:
        print(move_line(folder, src, dst, True))
    for b in blocks:
        print(b)
    if images:
        print("=== pictures: digitized by `irspec session`, not drawn here ===")
        for im in images:
            print(f"{im['file']}  ->  {im['csv']}, {im['plain']}")
        print()
    for rel in calibrations:
        print(f"{rel}: calibration snippet written by a full session")
    print("preview only: nothing was written.")
    return 1 if failed else 0


def run(folder, build="auto", sort="time", titles=None, md_name=None, dry_run=False, pdfmd=None,
        formats=(), dpi=300, report=None):
    """Process one folder; returns the list of Figure. Prints what it does.

    `report`, a dict, is filled in as the run goes with what --json prints (docs/schema.md): the
    caller reads it after the run, or after a SessionError, when "build" in it says how far it got.
    """
    folder = os.path.abspath(folder)
    if not os.path.isdir(folder):
        raise SessionError(f"not a directory: {folder}")
    moves = organize(folder, dry_run)
    for src, dst in moves:
        print(move_line(folder, src, dst, dry_run))
    if report is not None:
        report.update({"kind": folder_kind([*spectra_on_disk(folder), *(_rel(folder, b) for _, b in moves)]),
                       "folder": folder, "dry_run": bool(dry_run),
                       "moves": [{"from": _rel(folder, a), "to": _rel(folder, b)}
                                 for a, b in moves]})
    if dry_run:
        return []
    try:
        entries = build_manifest(folder, titles or {}, sort)
    except ValueError as err:
        raise SessionError(f"manifest.json cannot be used ({err})")
    if not entries:
        raise SessionError("no spectra found (SPA/, jdx/ or img/)")
    calibrations = [e for e in entries if e.get("kind") == CALIBRATION]
    traces = [e for e in entries if e.get("kind") != CALIBRATION]
    allocate_output_names(folder, traces)
    csv_dir, plain_dir = os.path.join(folder, "csv"), os.path.join(folder, "plain")
    os.makedirs(csv_dir, exist_ok=True)
    os.makedirs(plain_dir, exist_ok=True)
    results = []
    for e in traces:
        r = process(folder, e, csv_dir, plain_dir)
        for result in (r if isinstance(r, list) else [r]):
            results.append((e, result))
            print(f"# {result['stem']}: axis={result['axis_label']} "
                  f"peaks={result['n_peaks']} ymin={result['ymin']}")
            for warning in result.get("process", {}).get("warnings", []):
                print(f"{e['file']}: {warning['id']}: {warning['text']}", file=sys.stderr)
    _io.save_manifest(folder, entries)
    snippets = write_calibrations(folder, calibrations, csv_dir)
    if report is not None:
        report["kind"] = folder_kind(e["file"] for e in entries)
    figures = [Figure.from_organize_result(r, folder, kinds.of(e).name)
               for e, r in results]
    for (e, r), fig in zip(results, figures):
        try:  # a hand-edited limit that cannot make a frame stops here, not inside lualatex
            check_frame(fig, r["plain_path"])
        except (TypeError, ValueError) as err:
            raise SessionError(f"{e['file']}: {err} (in manifest.json; `irspec edit` can "
                               f"change or unset it)")
    write_figures(figures, os.path.join(folder, FIGURES_NAME))
    base = md_name or _io.default_md_name(folder, md_prefix(e["file"] for e in traces))
    md = None
    if figures:
        md = os.path.join(folder, base + ".md")
        with open(md, "w", encoding="utf-8") as f:
            f.write(texout.render_md(figures))
        print(f"wrote {md} ({len(figures)} spectra)")

    if not figures:
        build = "none"
    elif build == "auto":
        build = "pdfmd" if find_pdfmd(pdfmd) else "latex"
    out = {"manifest": "manifest.json", "figures": FIGURES_NAME,
           "markdown": _rel(folder, md) if md else None,
           "tex": None, "pdf": None, "pictures": []}
    if snippets:
        out["calibrations"] = snippets
    tables = [_rel(folder, r["integrate_path"]) for _, r in results if r.get("integrate_path")]
    if tables:
        out["integrate"] = tables
    if report is not None:
        report["spectra"] = [spectrum_record(folder, e, r, fig)
                             for (e, r), fig in zip(results, figures)]
        report["outputs"] = out
    try:
        if build in ("pdfmd", "latex"):
            print(f"building the PDF with {'pdfmd' if build == 'pdfmd' else 'lualatex alone'}")
        if build == "pdfmd":
            exe = find_pdfmd(pdfmd)
            if not exe:
                raise SessionError("pdfmd not found (use --pdfmd or $PDFMD, or --build latex)")
            pdf = _io.build_pdf(md, exe)
            out["pdf"] = _rel(folder, pdf)
            print(f"wrote {pdf}")
        elif build == "latex":
            tex = os.path.join(folder, base + ".tex")
            pdf = build_latex(folder, base, figures)
            out["tex"], out["pdf"] = _rel(folder, tex), _rel(folder, pdf)
            print(f"wrote {pdf}")
        if formats:
            pdf = os.path.join(folder, base + ".pdf")
            if not figures:
                raise SessionError("--formats needs a spectrum or chromatogram in the session")
            if not os.path.exists(pdf):
                raise SessionError("--formats needs the PDF: use --build pdfmd or latex")
            for p in export.export_pdf(pdf, formats, os.path.join(folder, "figures"),
                                       export.stems_of(figures), dpi, sources=[f.csv for f in figures]):
                out["pictures"].append(_rel(folder, p))
                print(f"wrote {p}")
    except (SessionError, export.ExportError, subprocess.CalledProcessError) as err:
        if not isinstance(err, SessionError):
            err = SessionError(str(err))
        if report is not None:
            report["build"] = {"mode": build, "ok": False, "error": str(err)}
        raise err
    if report is not None:
        report["build"] = {"mode": build, "ok": True}
    return figures


def setup_command(folder, titles, sort, as_json):
    folder = os.path.abspath(folder)
    if not os.path.isdir(folder):
        raise SessionError(f"not a directory: {folder}")
    try:
        moves, entries = set_up(folder, titles, sort)
    except ValueError as err:
        raise SessionError(str(err))
    if as_json:
        print(json.dumps({"kind": folder_kind(e["file"] for e in entries), "folder": folder,
                          "moves": [{"from": _rel(folder, a), "to": _rel(folder, b)} for a, b in moves],
                          "manifest": "manifest.json", "files": [e["file"] for e in entries]},
                         ensure_ascii=False))
        return 0
    for src, dst in moves:
        print(move_line(folder, src, dst, False))
    print(f"wrote {os.path.join(folder, 'manifest.json')} ({len(entries)} entries)")
    return 0


def unsort_command(folder, dry_run, as_json):
    folder = os.path.abspath(folder)
    if not os.path.isdir(folder):
        raise SessionError(f"not a directory: {folder}")
    try:
        moves, kept = unsort(folder, dry_run=dry_run)
    except ValueError as err:
        raise SessionError(str(err))
    if as_json:
        print(json.dumps({"folder": folder, "kept": [{"file": name, "reason": why} for name, why in kept],
                          "moves": [{"from": _rel(folder, a), "to": _rel(folder, b)} for a, b in moves]},
                         ensure_ascii=False))
        return 0
    for src, dst in moves:
        print(move_line(folder, src, dst, dry_run))
    for name, why in kept:
        print(f"stays: {name} ({why})")
    if not moves and not kept:
        print("nothing to put back: no record of sorted files in this folder")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="irspec session", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder", nargs="?", default=".")
    ap.add_argument("--build", choices=["auto", "pdfmd", "latex", "none"], default="auto",
                    help="how to make the PDF: pdfmd (from the .md), "
                         "latex (plain lualatex, from a .tex), none; auto uses pdfmd "
                         "when available, else latex")
    ap.add_argument("--no-pdf", action="store_true", help="same as --build none")
    ap.add_argument("--sort", choices=["time", "name"], default="time")
    ap.add_argument("--title", action="append", default=[], metavar="STEM=TITLE")
    ap.add_argument("--md-name", default=None, help="output basename (default KIND_<dd-mm>: ir_, uvvis_, gc_, figures_ for several kinds)")
    ap.add_argument("--dry-run", action="store_true", help="print the planned file moves, stop")
    ap.add_argument("--setup", action="store_true",
                    help="only file the loose spectra and write manifest.json, ready for "
                         "`irspec edit`; make nothing else")
    ap.add_argument("--unsort", action="store_true",
                    help="move the files that were sorted into folders back to where they lay; "
                         "manifest.json and everything irspec made stay (with --dry-run: only say so)")
    ap.add_argument("--preview", action="store_true",
                    help="--dry-run, and then each spectrum drawn as text as `irspec preview` "
                         "does, headed by the name and folder it will get; writes nothing "
                         "(with --dry-run it means the same). Takes --width, --height, --ascii, "
                         "--json; --build, --formats and --dpi are ignored")
    ap.add_argument("--width", type=int, metavar="N", help="--preview: columns (default: the "
                    "terminal's width, or 80 when piped)")
    ap.add_argument("--height", type=int, metavar="N", help="--preview: rows of plot (default 20)")
    ap.add_argument("--ascii", action="store_true", help="--preview: . : * | instead of Braille")
    ap.add_argument("--json", action="store_true",
                    help="one JSON object on stdout (docs/schema.md) and the usual progress "
                         "lines on stderr. With --preview: {moves, spectra, images} and no plot; "
                         "with --dry-run: the moves only; with --setup: the moves and the "
                         "entries; with --unsort: the moves and what stays; otherwise what the "
                         "run made")
    ap.add_argument("--pdfmd", default=None)
    ap.add_argument("--formats", default="", metavar="LIST",
                    help="also write one picture per spectrum into DIR/figures/, from the PDF: "
                         "comma list of " + ", ".join(export.FORMATS) + " (see irspec export --help)")
    ap.add_argument("--dpi", type=int, default=300, help="resolution of png/tiff (default 300)")
    a = ap.parse_args(argv)
    titles = {}
    for t in a.title:
        if "=" not in t:
            raise SessionError(f"--title needs STEM=TITLE, got {t!r}")
        k, v = t.split("=", 1)
        titles[k] = v
    if a.unsort:
        if a.setup or a.preview:
            ap.error("--unsort goes without --setup and --preview")
        sys.exit(unsort_command(a.folder, a.dry_run, a.json))
    if a.preview:
        from . import preview as pv
        sys.exit(preview_folder(
            a.folder, titles, a.sort,
            a.width if a.width is not None else pv.default_width(),
            a.height if a.height is not None else pv.DEFAULT_HEIGHT,
            pv.utf8_stdout() and not a.ascii, a.json))
    for flag in ("width", "height", "ascii"):
        if getattr(a, flag) not in (None, False):
            ap.error(f"--{flag} goes with --preview")
    if a.setup and not a.dry_run:
        sys.exit(setup_command(a.folder, titles, a.sort, a.json))
    report = {} if a.json else None
    progress = contextlib.redirect_stdout(sys.stderr) if a.json else contextlib.nullcontext()
    try:
        with progress:
            run(a.folder, "none" if a.no_pdf else a.build, a.sort, titles, a.md_name, a.dry_run,
                a.pdfmd, export.parse_formats(a.formats), a.dpi, report=report)
    except SessionError:
        if report and "build" in report:   # the run got as far as the build, which failed
            print(json.dumps(report, ensure_ascii=False))
        raise
    if report is not None:
        print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
