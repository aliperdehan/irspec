"""irspec edit: change one session's manifest.json from the command line.

    irspec edit DIR FILE set KEY=VALUE [KEY=VALUE ...]
    irspec edit DIR FILE unset KEY [KEY ...]
    irspec edit DIR FILE peak add X [X ...]
    irspec edit DIR FILE peak remove X [X ...]
    irspec edit DIR FILE peak clear
    irspec edit DIR FILE peak move X --to Y
    irspec edit DIR FILE peak auto [--count N] [--threshold N] [--prominence N] [--distance N]
    irspec edit DIR FILE move --to POSITION
    irspec edit DIR FILE remove
    irspec edit DIR show [FILE] [--json]
    ... any edit above: [--build auto|pdfmd|latex|none] [--md-name NAME] [--pdfmd PATH]

DIR is a session folder (the one holding manifest.json). FILE names one
manifest entry: its "file" value (`SPA/PHENACETIN_CRUDE_LR1-2.SPA`), or just
the file name or the stem (`PHENACETIN_CRUDE_LR1-2`) when only one entry has it.

Keys that `set` and `unset` accept:

    title, axis, name                   text
    ymin, ymax, xmin, xmax              numbers (the axis limits)
    threshold, prominence, distance     numbers (peak-picking sensitivity)
    count                               a whole number (automatic picking keeps this many)
    compounds, solvent                  GC: times and names, 2.84=Methanol,3.02 (`peak` edits compounds)
    baseline, known                     GC: text, as in the README
    min_prominence, window              GC: numbers (the least height in units of the noise, minutes)
    process.*                           IR corrections made before the peaks (docs/process.md)

`process` (IR) goes by its parts: process.despike=on (.window, .threshold), process.baseline=
offset|anchors|asls (.flat_windows=3900-3700,2700-2500; .anchors=660,1850,2600; .lam, .p),
process.smooth=N samples (.order), process.depth_warn. A step is stored with all its settings,
defaults included; another baseline method starts from its own defaults. `unset process.baseline`
drops a step, `unset process.smooth.order` puts a default back, `unset process` drops everything.
The correction is tried on the spectrum first: one that cannot be made is exit 2, nothing written.
Stored peaks keep their wavenumbers, and their label heights are worked out again on the trace as
it then is (heights typed by hand are replaced; --json lists the old ones). A note says when
automatic picking would find other peaks now.

xmin and xmax (cm-1, wavenumbers; xmax is the left edge) crop the x axis, ymax is the top of the y
axis (ymin the bottom): the TeX figure, `irspec plot` and `irspec preview` all take them (a crop
shows less of the spectrum; the top of the y axis then fits the part that is left, unless ymax is set).
`set` refuses a lower limit that is not below its upper one, or, for x set alone, below the other's
default (650 and 4000) (exit 2, nothing written).

Peaks (IR). `peak add X` snaps each X (a wavenumber) to the nearest local band of the file's own
spectrum with `find_peaks_manual`, and puts it in the entry's "peaks" with the label height
`irspec session` gives a band that is only named by its wavenumber. `peak remove X` takes out
the stored peak nearest X, if one is within PEAK_TOLERANCE cm-1. `peak move X --to Y` puts that
same peak at Y exactly (one decimal), without looking for a band there, and its label keeps its
distance from the trace. `peak clear` leaves the entry
with no peaks. `peak auto` picks again with the entry's threshold, prominence, distance and count
(given as --threshold, --prominence, --distance, --count they are stored in the entry first;
`default` takes one out again). --count N keeps the N most prominent of the bands the other three
let through, so there can be fewer
(`find_peaks_auto`, `assign_label_y`) and replaces whatever is stored, hand edits included.
Each of them writes an explicit "peaks" list, which `session` always keeps (an empty list
means no peaks). They are worked out from what `session` would draw now: an entry with no
"peaks" yet starts from the automatic list. The spectrum is read as `session` reads it: an own
.SPA entry from the .SPA (else from the CSV copies in plain/ or csv/), a reference spectrum
from its plain/ CSV (a .jdx without one from the .jdx); with none of them, exit 2. A peak already
there, or none near an X to remove, changes nothing and is not an error.

UV-Vis: add an exact wavelength (nm), labelled above the interpolated trace by 6% of the
visible data span, rounded to four decimals; remove the nearest pick within 5 nm; move puts it at
the wavelength given with --to; clear stores an empty peaks list; auto deletes peaks to restore
the file's stored picks on the next session.
GC: add TIME=NAME or TIME to compounds, where TIME=NAME also names a request that is there (TIME=
takes its name off), and a name cannot have a comma; remove the nearest request within window (default
0.08 min); clear and auto delete compounds for automatic picking. Solvent stays unchanged.
Added/removed GC requests use the same peak change records with [time, name] as the value;
restoring automatic mode reports the removed manifest key.

Order and removal. `move --to POSITION` puts the entry at POSITION in manifest.json (1 is first,
`last` is allowed, a number past the end means last, below 1 is exit 2) and keeps the order of
all the others; the figures follow the manifest order. Moving an entry to where it is changes
nothing. `remove` takes the entry out of manifest.json and moves its spectrum file to
DIR/removed/ (same name; the folder is created; nothing is deleted, put the file back to
restore it). A file left in SPA/, jdx/ or img/ would be listed again by the next `session` run;
`removed/` is not scanned by it, and not filed into other/. csv/ and plain/ files made for the
spectrum stay where they are. If removed/NAME already exists, nothing is changed and the exit
status is 2 (a file is never overwritten). The manifest is written first and the file moved
second; if the move fails the manifest is put back. The removed entry (its peaks, title, ...) is
kept nowhere else: with --json it is printed whole. A manifest entry whose file is no longer
on disk is just taken out. {"file", "removed": <entry>, "moved_to": "removed/NAME" or null}.
`move --json` prints the changes with key "position" ({"key": "position", "old": 3, "new": 1},
no change listed when it is already there).

It changes manifest.json (and, for `remove`, moves one file) and nothing else, unless --build is
given: then it re-runs `irspec session DIR` afterwards (`--build` has the meaning it has there, and
--md-name and --pdfmd are passed on) so the markdown, figures.json and PDF follow the edit; without
it, run `irspec session DIR` yourself (a re-run keeps what is edited). An edit that changes nothing
still rebuilds. If the rebuild fails the edit stays written and the exit status is 3. With --json
the one object gets "build": {"mode", "ok"} (and "error" when not ok), and the session's progress
lines go to stderr. `show` takes no --build.
The write is atomic (a temporary file in the same folder, then a rename), the
order of the entries and of each entry's keys is kept, a new key goes last, and
the file keeps its layout: the layout `irspec session` writes (one key per line,
each peak pair on its own line), or else the file's own indentation. A command
that changes nothing does not touch the file, so running it twice leaves
identical bytes. Nothing is ever asked: a question would be a flag.

Every `set`/`unset`/`peak` prints what it changed (a peak is {"key": "peak", "old": null,
"new": [wavenumber, label_y]} when added, the other way round when removed); with --json it prints exactly one
JSON object on stdout, {"file": ..., "changes": [{"key", "old", "new"}, ...]}
("old" is null for a key that was not there, "new" is null after `unset`;
a key whose value does not change is not listed). Errors go to stderr with a
non-zero exit: 2 for a command that cannot be carried out (unknown key, a text
where a number belongs, no such entry, no spectrum to snap to), 1 when manifest.json is missing or
unreadable.

`show` prints one entry (or all of them) as text; with --json, the entry as a
JSON object, or all entries as a JSON list, exactly as stored.
"""
import argparse
import contextlib
import json
import math
import os
import re
import shutil
import struct
import sys
import tempfile

from . import kinds, processing
from .figure import KIND

GC_REQUESTS = ("compounds", "solvent")
GC_KEYS = (*GC_REQUESTS, "baseline", "known", "min_prominence", "window")
NUMERIC_KEYS = ("ymin", "ymax", "xmin", "xmax", "threshold", "prominence", "distance", "count", "min_prominence", "window")
TEXT_KEYS = ("title", "axis", "name", *GC_REQUESTS, "baseline", "known")
ALLOWED_KEYS = ("title", "axis", "ymin", "ymax", "xmin", "xmax",
                "threshold", "prominence", "distance", "count", "name", *GC_KEYS)

PICKER_KEYS = ("threshold", "prominence", "distance", "count")
PICKER_FLAGS = "--threshold, --prominence, --distance and --count"
# "process" and its parts, as set and unset name them: PROCESS_LEAVES[step] are step's settings
PROCESS_LEAVES = {"despike": ("window", "threshold"),
                  "baseline": ("flat_windows", "anchors", "lam", "p"),
                  "smooth": ("window", "order"), "depth_warn": ()}
PROCESS_WHOLE = ("window", "order")   # whole numbers

PEAK_ACTIONS = ("add", "remove", "move", "clear", "auto")
REMOVED_DIR = "removed"  # where `remove` puts the spectrum; session never scans it
PEAK_TOLERANCE = 15.0  # cm-1: the window find_peaks_manual snaps within, and `remove` matches within
UVVIS_TOLERANCE = 5.0  # nm: the same for UV-Vis, whose peaks are not snapped

_NUMBER = re.compile(r"^[+-]?(\d+(\.\d*)?|\.\d+)([eE][+-]?\d+)?$")
_INT = re.compile(r"^[+-]?\d+$")


class EditError(Exception):
    """A reason to stop; `code` is the exit status (2: the command, 1: the file)."""

    def __init__(self, message, code=2):
        super().__init__(message)
        self.code = code


# -----------------------------------------------------------------------------
# values and keys
# -----------------------------------------------------------------------------
def is_process(key):
    return key == "process" or key.startswith("process.")


def process_keys():
    return [f"process.{step}{leaf}" for step, leaves in PROCESS_LEAVES.items()
            for leaf in ("", *("." + name for name in leaves))]


def check_key(key):
    if key in ALLOWED_KEYS or key == "process" or key in process_keys():
        return
    raise EditError(f"unknown key {key!r}; the keys you can set or unset are: "
                    f"{', '.join(ALLOWED_KEYS)}, {', '.join(process_keys())}")


def _process_number(key, text, whole=False):
    s = text.strip()
    if not (_INT if whole else _NUMBER).match(s):
        raise EditError(f"{key} needs a {'whole ' if whole else ''}number, got {text!r}")
    return int(s) if whole else float(s)


def parse_process_value(key, text):
    """The value of process.STEP or process.STEP.SETTING as the manifest stores it."""
    step, _, leaf = key[len("process."):].partition(".")
    if key == "process":
        raise EditError("set the parts of process, for example process.baseline=asls "
                        "(unset process removes all of it)")
    if leaf == "anchors":
        return [_process_number(key, v) for v in text.split(",")]
    if leaf == "flat_windows":
        pairs = [pair.split("-") for pair in text.split(",")]
        if any(len(pair) != 2 for pair in pairs):
            raise EditError(f"{key} needs ranges such as 3900-3700,2700-2500, got {text!r}")
        return [[_process_number(key, v) for v in pair] for pair in pairs]
    if leaf:
        return _process_number(key, text, leaf in PROCESS_WHOLE)
    if step == "despike":
        if text.strip().lower() != "on":
            raise EditError("process.despike takes only 'on' (unset process.despike turns it off)")
        return "on"
    if step == "baseline":
        method = text.strip().lower()
        if method not in ("offset", "anchors", "asls"):
            raise EditError(f"process.baseline needs offset, anchors or asls, got {text!r}")
        return method
    return _process_number(key, text, step == "smooth")


def parse_value(key, text):
    """The JSON value for KEY=text: a number for the numeric keys, else the text."""
    check_key(key)
    if is_process(key):
        return parse_process_value(key, text)
    if key in GC_REQUESTS:
        from .gc_tool import parse_peak_spec
        try:
            parse_peak_spec(text)
        except ValueError:
            raise EditError(f"{key} needs times with or without a name, such as 2.84=Methanol,3.02 "
                            f"(a name cannot have a comma), got {text!r}") from None
    if key in TEXT_KEYS:
        return text
    s = text.strip()
    if key == "count" and not (_INT.match(s) and int(s) > 0):
        raise EditError(f"count needs a whole number above 0, got {text!r} (no peaks: peak clear)")
    if not _NUMBER.match(s):
        raise EditError(f"{key} needs a number, got {text!r}")
    value = int(s) if _INT.match(s) else float(s)
    if isinstance(value, float) and not math.isfinite(value):
        raise EditError(f"{key} needs a finite number, got {text!r}")
    return value


def parse_assignments(items):
    """['ymin=-5', 'title=X'] -> [('ymin', -5), ('title', 'X')], all checked."""
    out, seen = [], set()
    for item in items:
        key, eq, text = item.partition("=")
        if not eq:
            raise EditError(f"{item!r} is not KEY=VALUE (for example ymin=-5)")
        key = key.strip()
        value = parse_value(key, text)
        if key in seen:
            raise EditError(f"{key} is given twice")
        seen.add(key)
        out.append((key, value))
    if not out:
        raise EditError("set needs at least one KEY=VALUE")
    return out


def parse_unset_keys(keys):
    if not keys:
        raise EditError("unset needs at least one KEY")
    seen = []
    for k in keys:
        check_key(k)
        if k not in seen:
            seen.append(k)
    return seen


# -----------------------------------------------------------------------------
# reading and writing manifest.json
# -----------------------------------------------------------------------------
def manifest_path(folder):
    return os.path.join(folder, "manifest.json")


def read_manifest(folder):
    """(entries, text) of DIR/manifest.json; EditError(code 1) if it cannot be used."""
    path = manifest_path(folder)
    if not os.path.isdir(folder):
        raise EditError(f"{folder}: not a folder", 1)
    try:
        with open(path, "rb") as f:
            raw = f.read()
    except FileNotFoundError:
        raise EditError(f"{path}: no manifest.json here (run `irspec session` on the folder first)", 1)
    except OSError as e:
        raise EditError(f"{path}: {e.strerror or e}", 1)
    try:
        text = raw.decode("utf-8")
        entries = json.loads(text)
    except ValueError as e:
        raise EditError(f"{path}: not valid JSON ({e})", 1)
    if not isinstance(entries, list) or not all(isinstance(e, dict) for e in entries):
        raise EditError(f"{path}: expected a list of entries (objects)", 1)
    return entries, text


def entry_file(e):
    """The file of an entry; "spa"/"jdx" are the old spellings of "file"."""
    return e.get("file") or e.get("spa") or e.get("jdx")


def _session_style(entries, ensure_ascii=False):
    """The layout ir_organize.save_manifest writes: one key per line, one peak pair per line."""
    out = []
    for e in entries:
        lines = []
        for k, v in e.items():
            if k == "peaks" and isinstance(v, list):
                body = ",\n".join(f"      {json.dumps(p, ensure_ascii=ensure_ascii)}" for p in v)
                lines.append(f'    "peaks": [\n{body}\n    ]' if v else '    "peaks": []')
            else:
                lines.append(f"    {json.dumps(k, ensure_ascii=ensure_ascii)}: "
                             f"{json.dumps(v, ensure_ascii=ensure_ascii)}")
        out.append("  {\n" + ",\n".join(lines) + "\n  }" if lines else "  {}")
    return "[\n" + ",\n".join(out) + "\n]\n" if out else "[]\n"


def serialize(entries, original):
    """`entries` as text in the layout of `original` (see the module docstring)."""
    eol = "\r\n" if "\r\n" in original else "\n"
    text = original.replace("\r\n", "\n")
    ascii_only = "\\u" in text and all(ord(c) < 128 for c in text)
    nl = "\n" if text.endswith("\n") else ""
    peaks_per_line = re.search(r'^ {4}"peaks": \[\n {6}[\[\d+-]', text, re.M)
    try:
        exact = _session_style(json.loads(text), ascii_only) == text
    except ValueError:
        exact = False
    if exact or peaks_per_line:
        out = _session_style(entries, ascii_only)
        out = out if nl else out.rstrip("\n")
    else:
        m = re.search(r"^([ \t]+)\S", text, re.M)
        indent = None
        if m:
            indent = "\t" if m.group(1).startswith("\t") else len(m.group(1))
        out = json.dumps(entries, indent=indent, ensure_ascii=ascii_only) + nl
    return out.replace("\n", eol)


def save(folder, entries, text):
    """Write `entries` over the manifest that was read as `text`. EditError when it says something
    else by now: another program's change is never written over."""
    if read_manifest(folder)[1] != text:
        raise EditError("manifest.json was changed by another program meanwhile; nothing was written", 1)
    write_atomic(manifest_path(folder), serialize(entries, text))


def write_atomic(path, text):
    """Write `text` to `path` through a temporary file in the same folder and os.replace."""
    folder = os.path.dirname(os.path.abspath(path))
    fd, tmp = tempfile.mkstemp(prefix=".manifest-", suffix=".tmp", dir=folder)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(text.encode("utf-8"))
            f.flush()
            os.fsync(f.fileno())
        try:
            os.chmod(tmp, os.stat(path).st_mode & 0o7777)
        except OSError:
            pass
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


# -----------------------------------------------------------------------------
# choosing the entry
# -----------------------------------------------------------------------------
def _norm(p):
    p = p.replace("\\", "/")
    while p.startswith("./"):
        p = p[2:]
    return os.path.normpath(p).replace("\\", "/") if p else p


def find_entry(entries, name):
    """The index of the one entry that `name` means: its "file" value, else a file
    name, else a stem. EditError if there is none or more than one."""
    want = _norm(name)
    files = [_norm(entry_file(e) or "") for e in entries]
    for rule in (lambda f: f == want,
                 lambda f: os.path.basename(f) == want,
                 lambda f: os.path.splitext(os.path.basename(f))[0] == want):
        hits = [i for i, f in enumerate(files) if f and rule(f)]
        if len(hits) == 1:
            return hits[0]
        if len(hits) > 1:
            raise EditError(f"{name!r} is ambiguous; it matches "
                            f"{', '.join(files[i] for i in hits)}; give the whole path "
                            f"(as listed by `irspec edit DIR show`)")
    listing = ", ".join(f for f in files if f) or "(the manifest is empty)"
    raise EditError(f"no manifest entry for {name!r}; the entries are: {listing}")


# -----------------------------------------------------------------------------
# the operations (pure: they change the entry and return what changed)
# -----------------------------------------------------------------------------
def apply_set(entry, assignments):
    changes = []
    for key, new in assignments:
        old = entry.get(key)
        if key in entry and old == new:  # 5 and 5.0 are the same limit
            continue
        entry[key] = new
        changes.append({"key": key, "old": old, "new": new})
    return changes


def apply_unset(entry, keys):
    changes = []
    for key in keys:
        if key in entry:
            changes.append({"key": key, "old": entry.pop(key), "new": None})
    return changes


def _process_changes(old, new):
    """What differs between two "process" objects, one change per step."""
    return [{"key": f"process.{k}", "old": old.get(k), "new": new.get(k)}
            for k in PROCESS_LEAVES if old.get(k) != new.get(k)]


def apply_process(entry, assignments=(), unset=()):
    """Set or unset parts of the entry's "process". What is stored is complete: every setting of
    each step, defaults included, so a later default cannot change an old figure."""
    if "process" not in entry and not assignments:
        return []
    stored = entry.get("process", {})
    if "process" in unset:
        entry.pop("process", None)
        return _process_changes(stored, {}) or [{"key": "process", "old": stored, "new": None}]
    if not isinstance(stored, dict) or not all(isinstance(stored.get(k, {}), dict)
                                               for k in processing.STEPS):
        raise EditError("the stored \"process\" is not an object of steps; unset process first")
    spec = {k: dict(v) if isinstance(v, dict) else v for k, v in stored.items()}
    # A step's own value first (it can start the step, or change the method), then its settings.
    for key, value in sorted(assignments, key=lambda a: a[0].count(".")):
        step, _, leaf = key[len("process."):].partition(".")
        if leaf:
            if step == "baseline" and step not in spec:
                raise EditError(f"{key}: choose the method too, for example process.baseline=asls")
            spec.setdefault(step, {})[leaf] = value
        elif step == "depth_warn":
            spec[step] = value
        elif step == "despike":
            spec.setdefault(step, {})
        elif step == "smooth":
            spec.setdefault(step, {})["window"] = value
        elif spec.get(step, {}).get("method") != value:   # another method has other settings
            spec[step] = {"method": value}
    touched = False
    for key in unset:
        step, _, leaf = key[len("process."):].partition(".")
        where, name = (spec.get(step, {}), leaf) if leaf else (spec, step)
        touched |= where.pop(name, None) is not None
    if unset and not touched:
        return []
    if unset and not any(step in spec for step in processing.STEPS):
        entry.pop("process")
        return _process_changes(stored, {})
    try:
        new = processing.process_settings(spec)
    except ValueError as err:
        raise EditError(f"process: {err}")
    changes = _process_changes(stored, new)
    if changes:
        entry["process"] = new
    return changes


def after_process(folder, entry):
    """After "process" changed: try it on the entry's own spectrum, hang the labels of the stored
    peaks on the trace as it is now (the wavenumbers stay) and return (changes, note).
    EditError, before anything is written, for a correction the spectrum refuses, or when there
    are labels to hang and no spectrum to hang them on."""
    from . import ir_organize as _io
    peaks = entry.get("peaks")
    pairs = (isinstance(peaks, list) and bool(peaks)
             and all(isinstance(p, (list, tuple)) and len(p) == 2 for p in peaks))
    try:
        raw = load_raw_ir(folder, entry)
    except EditError:
        if pairs:
            raise
        return [], None   # nothing drawn yet: the first session checks the correction
    x, y, axis, _ = correct_ir(entry, raw)
    changes = []
    if pairs:
        new = _io.relabel(peaks, x, y)
        changes = [{"key": "peak", "old": list(a), "new": b}
                   for a, b in zip(sorted(peaks, key=lambda p: p[0]), new) if list(a) != b]
        if changes:
            entry["peaks"] = new
    return changes, _io.stored_peaks_note(entry, x, y, axis)


def parse_peak_args(items, named=False):
    """['add', '1720', '3253'] -> ('add', [1720, 3253]), checked."""
    if not items:
        raise EditError(f"peak needs an action: {', '.join(PEAK_ACTIONS)}")
    action, rest = items[0], items[1:]
    if action not in PEAK_ACTIONS:
        raise EditError(f"unknown peak action {action!r}; use {', '.join(PEAK_ACTIONS)}")
    if action in ("add", "remove", "move"):
        if action == "move" and len(rest) != 1:
            raise EditError("peak move takes one wavenumber and --to, for example: peak move 1656.6 --to 1655")
        if not rest:
            raise EditError(f"peak {action} needs at least one wavenumber")
        xs = []
        for text in rest:
            s = text.strip()
            number, eq, label = s.partition("=")
            if named and action == "add" and eq:
                s = number.strip()
            if not _NUMBER.match(s):
                raise EditError(f"peak {action} needs wavenumbers (numbers), got {text!r}")
            value = float(s)
            if not math.isfinite(value):
                raise EditError(f"peak {action} needs finite wavenumbers, got {text!r}")
            if "," in label:
                raise EditError(f"a name cannot have a comma, because `compounds` is a list with commas: {label.strip()}")
            xs.append((value, label.strip() if eq else None) if named and action == "add" else value)
        return action, xs
    if rest:
        raise EditError(f"peak {action} takes no wavenumbers")
    return action, []


def load_spectrum(folder, entry):
    """(x, y, axis, absorbance) of the entry as `irspec session` sees it, by its kind's own code
    (kinds.py). EditError (2) for a kind this irspec does not know."""
    try:
        kind = kinds.of(entry)
    except ValueError as e:
        raise EditError(str(e))
    return kind.function("load_saved")(folder, entry)


def load_saved_ir(folder, entry):
    """(x, y, axis, absorbance) of an IR entry as `irspec session` draws it: load_raw_ir, then the
    corrections of its "process" key."""
    return correct_ir(entry, load_raw_ir(folder, entry))


def correct_ir(entry, spectrum):
    """The spectrum of load_raw_ir with the entry's "process" applied, as the session applies it."""
    from . import spa_tool
    x, y, axis, absorbance = spectrum
    try:
        settings = processing.entry_settings(entry)
        if settings is None:
            return spectrum
        x, _, y, _ = processing.correct_drawn(x, y, settings, spa_tool.CLIP_CM)
    except ValueError as err:
        raise EditError(f"process: {err}")
    return x, y, axis, absorbance


def load_raw_ir(folder, entry):
    """(x, y, axis, absorbance) of an IR entry before any correction: for an own .SPA entry
    the .SPA itself (session reads that), else the plain/ CSV session wrote, else csv/; for a
    reference spectrum the plain/ CSV. EditError (2) if there is none."""
    from . import ir_organize as _io
    from . import session, spa_peaks, spa_tool
    f = entry_file(entry)
    if not f:
        raise EditError("this manifest entry has no \"file\", so there is no spectrum to snap to")
    if f.lower().endswith(_io.SPA_EXT):
        stem = entry.get("name") or spa_tool.clean_stem(f)
        plain = os.path.join(folder, "plain", f"{stem}_plain.csv")
        archival = os.path.join(folder, "csv", f"{stem}.csv")
        x = None
        if os.path.exists(os.path.join(folder, f)):  # what session reads, so a pick is the same pick
            try:
                x, y = spa_tool.read_spa(os.path.join(folder, f))
            except (OSError, ValueError, struct.error):
                x = None
        if x is not None:
            pass
        elif os.path.exists(plain):
            x, y = session.read_plain(plain)
            return x, y, session.TRANSMITTANCE, False
        elif os.path.exists(archival):
            x, y, _ = spa_peaks.read_house_csv(archival)
            keep = x >= spa_tool.CLIP_CM  # as the plain CSV is clipped
            x, y = x[keep], y[keep]
        else:
            raise EditError(f"no spectrum for {f}: neither {os.path.relpath(plain, folder)} nor "
                            f"{os.path.relpath(archival, folder)} exists (run `irspec session` "
                            f"on the folder first)")
        axis = entry.get("axis") or spa_tool.axis_of(y, x >= spa_tool.CLIP_CM)
        if axis.startswith("Absorbance"):
            y = 100.0 * 10.0 ** -y
        return x, y, session.TRANSMITTANCE, False
    plain = os.path.join(folder, "plain", f"{session.reference_name(folder, entry)}.csv")
    source = os.path.join(folder, f)
    if not os.path.exists(plain) and f.lower().endswith(_io.JDX_EXT) and os.path.exists(source):
        from . import preview   # no session has run yet: its numbers, straight from the .jdx
        try:
            return preview.read_spectrum(source, entry)[:4]
        except preview.PreviewError as err:
            raise EditError(str(err).replace(folder + os.sep, "")) from err
    if not os.path.exists(plain):
        raise EditError(f"no spectrum for {f}: {os.path.relpath(plain, folder)} does not exist "
                        f"(run `irspec session` on the folder first)")
    x, y = session.read_plain(plain)
    return x, y, session.TRANSMITTANCE, False


def resolve_peaks(entry, spectrum, spec="keep"):
    """The peaks `irspec session` would draw for `entry`, as sorted [x, label_y] pairs.
    spec "keep": its own "peaks" (the automatic list if it has none); "auto": the automatic
    list whatever is stored; else the "peaks" value to try instead. Runs session's own code
    (ir_organize._finish), so snapping, label heights and rounding are session's."""
    from . import ir_organize as _io
    x, y, axis, absorbance = spectrum
    probe = dict(entry)
    if spec == "auto":
        probe.pop("peaks", None)
    elif spec != "keep":
        probe["peaks"] = spec
    _io._finish(probe, "", x, y, axis, absorbance, "", "")
    return [[px, ly] for px, ly in probe["peaks"]]


def _peak_changes(old, new):
    """What differs between two peak lists, as `set`-style changes (pairs are compared by x)."""
    near = lambda a, b: abs(a[0] - b[0]) < 0.05 and abs(a[1] - b[1]) < 0.05  # noqa: E731
    changes = [{"key": "peak", "old": p, "new": None} for p in old if not any(near(p, q) for q in new)]
    changes += [{"key": "peak", "old": None, "new": q} for q in new if not any(near(p, q) for p in old)]
    return sorted(changes, key=lambda c: (c["old"] or c["new"])[0])


def move_peak(entry, folder, x, to):
    """Put the IR peak nearest `x` at `to`, without snapping; the label keeps its distance from the
    trace. Returns the changes."""
    import numpy as np
    spectrum = load_spectrum(folder, entry)
    current = resolve_peaks(entry, spectrum)
    near = min(current, key=lambda p: abs(p[0] - x), default=None)
    if near is None or abs(near[0] - x) > PEAK_TOLERANCE:
        raise EditError(f"no stored peak within {PEAK_TOLERANCE:g} cm-1 of {x:g}")
    xs, ys = spectrum[0], spectrum[1]
    to = round(to, 1)
    if not xs.min() <= to <= xs.max():
        raise EditError(f"{to:g} is outside the spectrum ({xs.min():g} to {xs.max():g})")
    others = [p for p in current if p is not near]
    if any(abs(p[0] - to) < 0.05 for p in others):
        raise EditError(f"there is a peak at {to:g} already")
    if abs(near[0] - to) < 0.05:
        return []
    order = np.argsort(xs)
    was, now = np.interp([near[0], to], xs[order], ys[order])
    moved = [to, round(near[1] + float(now - was), 1)]
    entry["peaks"] = sorted([*others, moved])
    return [{"key": "peak", "old": near, "new": moved}]


def apply_uvvis_peaks(entry, folder, action, xs):
    """UV-Vis picks keep their exact wavelength; auto restores the file's picks."""
    from . import layout, uvvis
    import numpy as np
    if action == "auto":
        return apply_unset(entry, ["peaks"])
    if action == "clear":
        current = entry.get("peaks", [])
        changes = _peak_changes(current, [])
        if "peaks" not in entry:
            changes = [{"key": "peaks", "old": None, "new": []}]
        entry["peaks"] = []
        return changes
    if action == "remove" and "peaks" in entry:
        current = entry["peaks"]
    else:
        x, y, _, _ = load_spectrum(folder, entry)
        path = os.path.join(folder, entry_file(entry))
        try:
            current = uvvis.peaks_and_limits(entry, x, y, path if os.path.isfile(path) else None)["peaks"]
            # Stored picks outside the frame remain editable too.
            current = entry.get("peaks", current)
            lo, hi = sorted(layout.xlimits(entry.get("xmin"), entry.get("xmax"), kinds.UVVIS, x))
            win = y[(x >= lo) & (x <= hi)]
            offset = uvvis.LABEL_OFFSET * float(win.max() - win.min())
        except (OSError, ValueError) as err:
            raise EditError(str(err)) from err
    new = list(current)
    for wanted in xs:
        if action == "add":
            if not any(p[0] == wanted for p in new):
                new.append([wanted, round(float(np.interp(wanted, x, y)) + offset, 4)])
        else:
            near = min(new, key=lambda p: abs(p[0] - wanted), default=None)
            if near is not None and abs(near[0] - wanted) <= UVVIS_TOLERANCE:
                new.remove(near)
            else:
                print(f"irspec edit: no stored peak within {UVVIS_TOLERANCE:g} nm of {wanted:g}", file=sys.stderr)
    new.sort()
    # Exact wavelengths matter here (IR's comparison allows snapping tolerance).
    changes = [{"key": "peak", "old": p, "new": None} for p in current if p not in new]
    changes += [{"key": "peak", "old": None, "new": p} for p in new if p not in current]
    if changes:
        entry["peaks"] = new
    return changes


def move_uvvis_peak(entry, folder, x, to):
    """Put the UV-Vis peak nearest `x` at `to`; the label keeps its distance from the trace."""
    from . import uvvis
    import numpy as np
    xs, ys, _, _ = load_spectrum(folder, entry)
    path = os.path.join(folder, entry_file(entry))
    try:
        current = entry.get("peaks") or uvvis.peaks_and_limits(entry, xs, ys, path if os.path.isfile(path) else None)["peaks"]
    except (OSError, ValueError) as err:
        raise EditError(str(err)) from err
    near = min(current, key=lambda p: abs(p[0] - x), default=None)
    if near is None or abs(near[0] - x) > UVVIS_TOLERANCE:
        raise EditError(f"no stored peak within {UVVIS_TOLERANCE:g} nm of {x:g}")
    if not xs[0] <= to <= xs[-1]:
        raise EditError(f"{to:g} nm is outside the scan ({xs[0]:g} to {xs[-1]:g})")
    if near[0] == to:
        return []
    others = [p for p in current if p is not near]
    if any(p[0] == to for p in others):
        raise EditError(f"there is a peak at {to:g} already")
    heights = np.interp([near[0], to], xs, ys)
    moved = [to, round(float(near[1] + heights[1] - heights[0]), 4)]
    entry["peaks"] = sorted([*others, moved])
    return [{"key": "peak", "old": near, "new": moved}]


def apply_gc_peaks(entry, action, xs):
    """Edit requests, without snapping, reading a trace, or changing solvent. `add X=NAME` names the
    request at X when there is one."""
    from .gc import DEFAULTS
    from .gc_tool import parse_peak_spec
    if action in ("clear", "auto"):
        return apply_unset(entry, ["compounds"])
    try:
        current = [[x, name] for x, name, _ in parse_peak_spec(entry.get("compounds", ""))]
    except ValueError as err:
        raise EditError(str(err)) from err
    new = list(current)
    for wanted in xs:
        if action == "add":
            x, name = wanted
            at = next((i for i, p in enumerate(new) if p[0] == x), None)
            if at is None:
                new.append([x, name or ""])
            elif name is not None:                # a request that is there gets the name
                new[at] = [x, name]
        else:
            near = min(new, key=lambda p: abs(p[0] - wanted), default=None)
            window = entry.get("window", DEFAULTS["window"])
            if near is not None and abs(near[0] - wanted) <= window:
                new.remove(near)
            else:
                print(f"irspec edit: no stored peak within {window:g} min of {wanted:g}", file=sys.stderr)
    changes = [{"key": "peak", "old": p, "new": None} for p in current if p not in new]
    changes += [{"key": "peak", "old": None, "new": p} for p in new if p not in current]
    if changes:
        if new:
            entry["compounds"] = ",".join(str(x) + (f"={name}" if name else "") for x, name in new)
        else:
            entry.pop("compounds", None)
    return changes


def apply_peaks(entry, folder, action, xs):
    """Run a peak action on `entry`; returns the changes (the entry's "peaks" is set if any)."""
    spectrum = load_spectrum(folder, entry)
    current = resolve_peaks(entry, spectrum)
    if action == "clear":
        new = []
    elif action == "auto":
        new = resolve_peaks(entry, spectrum, "auto")
    elif action == "add":
        new = list(current)
        for wanted in xs:
            hit = resolve_peaks(entry, spectrum, [wanted])
            if not hit:
                raise EditError(f"no data within {PEAK_TOLERANCE:g} cm-1 of {wanted:g}, "
                                f"so there is no band to snap to")
            if not any(abs(hit[0][0] - p[0]) < 0.05 for p in new):
                new.append(hit[0])
    else:  # remove
        new = list(current)
        for wanted in xs:
            near = min(new, key=lambda p: abs(p[0] - wanted), default=None)
            if near is not None and abs(near[0] - wanted) <= PEAK_TOLERANCE:
                new.remove(near)
            else:
                print(f"irspec edit: no stored peak within {PEAK_TOLERANCE:g} cm-1 of {wanted:g}",
                      file=sys.stderr)
    new.sort()
    changes = _peak_changes(current, new)
    if action == "clear" and "peaks" not in entry and not changes:
        changes = [{"key": "peaks", "old": None, "new": []}]
    if changes:
        entry["peaks"] = new
    return changes


# -----------------------------------------------------------------------------
# output
# -----------------------------------------------------------------------------
def _show_value(v):
    return v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)


def _peaks_text(peaks):
    parts = []
    for p in peaks:
        if isinstance(p, (list, tuple)) and p:
            parts.append(str(p[0]))  # the position; the label height is in --json
        else:
            parts.append(str(p))
    return f"{len(peaks)} at " + ", ".join(parts) if parts else "none"


def format_entry(entry, indent="  "):
    lines = []
    for k, v in entry.items():
        if k == "file" or (k in ("spa", "jdx") and v == entry_file(entry)):
            continue
        if k == "peaks" and isinstance(v, list):
            lines.append(f"{indent}peaks: {_peaks_text(v)}")
        else:
            lines.append(f"{indent}{k}: {_show_value(v)}")
    return "\n".join(lines)


def format_changes(file, changes):
    if not changes:
        return f"{file}: no change"
    lines = [file]
    moved = [c for c in changes if c["key"] == "peak" and c["old"] and c["new"]
             and c["old"][0] == c["new"][0]]
    for c in changes:
        if c in moved:
            continue
        old = "(not set)" if c["old"] is None else _show_value(c["old"])
        new = "(removed)" if c["new"] is None else _show_value(c["new"])
        lines.append(f"  {c['key']}: {old} -> {new}")
    if moved:
        lines.append(f"  peaks: {len(moved)} label heights worked out again")
    return "\n".join(lines)


# -----------------------------------------------------------------------------
# commands
# -----------------------------------------------------------------------------
def check_limits(entry):
    """A figure whose lower limit is not below its upper one cannot be drawn: refuse the edit
    (nothing has been written yet). An x limit set alone is checked against the other one's
    default (the kind's xlim, IR's layout.XLIM): `xmin=4000` with no `xmax` meets the default
    left edge, 4000. A kind this irspec does not know is not checked (it is not drawn either); a
    kind whose frame is the data's own ends is checked when both are set (`irspec session` checks
    the rest against the data)."""
    try:
        xlim = kinds.of(entry).xlim
    except ValueError:
        return
    for lo, hi in (("xmin", "xmax"), ("ymin", "ymax")):
        a, b = entry.get(lo), entry.get(hi)
        a = a if isinstance(a, (int, float)) else None
        b = b if isinstance(b, (int, float)) else None
        said = {lo: f"{a:g}" if a is not None else "", hi: f"{b:g}" if b is not None else ""}
        if lo == "xmin" and xlim is not None and (a is None) != (b is None):
            if a is None:
                a = min(xlim)
                said[lo] = f"the default, {a:g}"
            else:
                b = max(xlim)
                said[hi] = f"the default, {b:g}"
        if a is not None and b is not None and not a < b:
            raise EditError(f"{lo} ({said[lo]}) must be below {hi} ({said[hi]})")


def edit(folder, name, verb, items, picker=(), notes=None, to=None):
    """Run `set`, `unset` or `peak` on the entry `name`. Returns (file, changes); writes only if
    needed. `picker`: (key, value) pairs of PICKER_KEYS that `peak auto` stores and then uses (None
    takes the key out). `to`: where `peak move` puts the peak.
    `notes`, a list, gets the sentence about stored peaks after a change of "process"."""
    plan, to = parse_change(verb, items, picker, to)  # checked before the manifest is even read
    entries, text = read_manifest(folder)
    entry = entries[find_entry(entries, name)]
    changes = change_entry(folder, entry, verb, items, plan, picker, notes, to)
    if changes:
        save(folder, entries, text)
    return entry_file(entry), changes


def parse_change(verb, items, picker=(), to=None):
    """The words after the verb, checked: (plan for change_entry, to)."""
    if verb == "set":
        plan = parse_assignments(items)
    elif verb == "unset":
        plan = parse_unset_keys(items)
    elif verb == "peak":
        plan = parse_peak_args(items, named=True)
        if picker and plan[0] != "auto":
            raise EditError(f"{PICKER_FLAGS} go with peak auto")
        if (plan[0] == "move") != (to is not None):
            raise EditError("peak move needs --to" if to is None else "--to goes with peak move only")
        if to is not None:
            to = _process_number("--to", to)
    else:
        raise EditError(f"unknown action {verb!r}; use set, unset, peak, move or remove "
                        f"(or: irspec edit DIR show)")
    return plan, to


def change_entry(folder, entry, verb, items, plan, picker=(), notes=None, to=None):
    """Make the change (`plan` is parse_change's, of `items`) in the dict `entry` and return the list of changes. Writes nothing, so a caller
    can also try a change on a copy (the window does, while a slider moves)."""
    if picker and (verb != "peak" or entry.get("kind", KIND) != KIND):
        raise EditError(f"{PICKER_FLAGS} go with peak auto on an IR entry")
    if to is not None and entry.get("kind", KIND) not in (KIND, "uvvis"):
        raise EditError("peak move is for IR and UV-Vis peaks: a GC label always stands at its peak's top")
    if verb == "peak":
        kind = kinds.of(entry) if entry.get("kind", kinds.DEFAULT.name) in kinds.REGISTRY else None
        if kind is kinds.GC:
            changes = apply_gc_peaks(entry, *plan)
        elif kind is kinds.UVVIS and to is not None:
            changes = move_uvvis_peak(entry, folder, plan[1][0], to)
        elif kind is kinds.UVVIS:
            changes = apply_uvvis_peaks(entry, folder, *parse_peak_args(items))
        elif to is not None:
            changes = move_peak(entry, folder, plan[1][0], to)
        else:
            changes = apply_set(entry, [p for p in picker if p[1] is not None])
            changes += apply_unset(entry, [k for k, value in picker if value is None])
            changes += apply_peaks(entry, folder, *parse_peak_args(items))
    else:
        if verb == "set":
            process = [a for a in plan if is_process(a[0])]
            changes = apply_set(entry, [a for a in plan if not is_process(a[0])])
            check_limits(entry)
        else:
            process = [k for k in plan if is_process(k)]
            changes = apply_unset(entry, [k for k in plan if not is_process(k)])
        wrong = [k for k in (a[0] if verb == "set" else a for a in plan) if k in GC_KEYS]
        if wrong and entry.get("kind") != "gc":
            raise EditError(f"{wrong[0]} is for GC only")
        if process:
            if entry.get("kind", KIND) != KIND:
                raise EditError("process is for IR spectra only")
            corrected = (apply_process(entry, assignments=process) if verb == "set"
                         else apply_process(entry, unset=process))
            if corrected:
                labels, note = after_process(folder, entry)
                changes += corrected + labels
                if note and notes is not None:
                    notes.append(note)
    return changes


def parse_position(text):
    """`--to` value -> an int >= 1, or "last"."""
    if text is None:
        raise EditError("move needs --to POSITION (1 is first, or last)")
    s = text.strip()
    if s.lower() == "last":
        return "last"
    if not _INT.match(s):
        raise EditError(f"--to needs a whole number or 'last', got {text!r}")
    value = int(s)
    if value < 1:
        raise EditError(f"--to must be 1 or more (1 is first), got {value}")
    return value


def move_entry(folder, name, to):
    """Put the entry `name` at position `to` (1-based, or "last"). Returns (file, changes, position)."""
    target = parse_position(to)
    entries, text = read_manifest(folder)
    i = find_entry(entries, name)
    new = len(entries) if target == "last" else min(target, len(entries))
    changes = []
    if new - 1 != i:
        entries.insert(new - 1, entries.pop(i))
        changes.append({"key": "position", "old": i + 1, "new": new})
        save(folder, entries, text)
    return entry_file(entries[new - 1]), changes, new


def _disk_path(folder, f):
    """Where the entry's file is, if it is a file inside `folder`; else None. A path from another
    machine is matched on its SPA/, jdx/ or img/ tail, as `session` does."""
    p = f.replace("\\", "/")
    m = re.search(r"(?:^|/)((?:SPA|jdx|img)/[^/]+)$", p)
    path = os.path.join(folder, m.group(1) if m else p)
    root = os.path.realpath(folder)
    real = os.path.realpath(path)
    if os.path.commonpath([root, real]) != root or not os.path.isfile(path):
        return None
    return path


def remove_entry(folder, name):
    """Take the entry `name` out of manifest.json and move its file to DIR/removed/.
    Returns (file, entry, moved_to); moved_to is "removed/NAME", or None if the file was not there."""
    entries, text = read_manifest(folder)
    i = find_entry(entries, name)
    entry = entries[i]
    f = entry_file(entry)
    src = _disk_path(folder, f)
    dst = None
    if src is not None:
        dst = os.path.join(folder, REMOVED_DIR, os.path.basename(src))
        if os.path.lexists(dst):
            raise EditError(f"{REMOVED_DIR}/{os.path.basename(src)} already exists; nothing was "
                            f"changed (move or rename it first)")
    del entries[i]
    save(folder, entries, text)
    if src is None:
        return f, entry, None
    try:
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.move(src, dst)
    except OSError as e:
        try:
            write_atomic(manifest_path(folder), text)
        except OSError as e2:
            raise EditError(f"could not move {f} to {REMOVED_DIR}/ ({e.strerror or e}) and could "
                            f"not put manifest.json back ({e2.strerror or e2}); the entry "
                            f"{json.dumps(entry, ensure_ascii=False)} is missing from it")
        raise EditError(f"could not move {f} to {REMOVED_DIR}/ ({e.strerror or e}); "
                        f"manifest.json is as it was")
    return f, entry, f"{REMOVED_DIR}/{os.path.basename(dst)}"


def show(folder, name=None):
    """The entry `name`, or the list of all entries."""
    entries, _ = read_manifest(folder)
    return entries[find_entry(entries, name)] if name else entries


BUILD_MODES = ("auto", "pdfmd", "latex", "none")
BUILD_FAILED = 3  # the edit is written, the rebuild after it failed


def rebuild(folder, mode, md_name=None, pdfmd=None, quiet=False):
    """Re-run `irspec session` on the folder (what a hand-run `session` does after an edit).
    With quiet=True its progress lines go to stderr, so stdout stays one JSON object."""
    from . import session
    out = sys.stderr if quiet else sys.stdout
    try:
        with contextlib.redirect_stdout(out):
            session.run(folder, mode, md_name=md_name, pdfmd=pdfmd)
    except (session.SessionError, OSError, ValueError) as err:
        raise EditError(f"the edit was written, but the rebuild failed: {err}", BUILD_FAILED)


def build_parser():
    p = argparse.ArgumentParser(
        prog="irspec edit",
        usage="irspec edit DIR FILE set KEY=VALUE [KEY=VALUE ...]\n"
              "       irspec edit DIR FILE unset KEY [KEY ...]\n"
              "       irspec edit DIR FILE peak add|remove X [X ...]\n"
              "       irspec edit DIR FILE peak move X --to Y\n"
              "       irspec edit DIR FILE peak clear|auto\n"
              "       irspec edit DIR FILE move --to POSITION\n"
              "       irspec edit DIR FILE remove\n"
              "       irspec edit DIR show [FILE] [--json]\n"
              "       (any edit:) [--build auto|pdfmd|latex|none]",
        description="Change or show a session's manifest.json. Keys: " + ", ".join(ALLOWED_KEYS)
                    + ". FILE is an entry's \"file\" value, or its file name or stem if that is "
                      "unambiguous. `peak` snaps, removes, moves, clears or re-picks the entry's peaks (`peak auto` "
                      "replaces hand edits). `move --to POSITION` reorders the entry (1 is first, or 'last'); "
                      "`remove` takes it out of the manifest and moves its file to DIR/removed/. "
                      "Changes manifest.json only (and that one file); run `irspec session DIR` to redraw, "
                      "or give --build.",
        epilog="Exit status: 0 done; 2 the command cannot be carried out; 1 manifest.json missing "
               "or unreadable; 3 the edit is written but the --build rebuild failed.")
    p.add_argument("dir", metavar="DIR", help="the session folder (holds manifest.json)")
    p.add_argument("rest", nargs="*", metavar="FILE ACTION ...",
                   help="FILE set KEY=VALUE ... | FILE unset KEY ... | "
                        "FILE peak add|remove X ... | FILE peak move X | FILE peak clear|auto | FILE move --to POSITION | "
                        "FILE remove | show [FILE]")
    p.add_argument("--to", metavar="POSITION", default=None,
                   help="move: the new position of the entry (1 is first, or 'last'); "
                        "peak move: the peak's new wavenumber")
    for key in PICKER_KEYS:
        p.add_argument(f"--{key}", metavar="N", default=None,
                       help=f"peak auto (IR): store this {key} in the entry and pick with it"
                            + (" (the most prominent peaks, this many)" if key == "count" else "")
                            + "; default takes it out")
    p.add_argument("--json", action="store_true",
                   help="print one JSON object (set/unset/peak/move/remove) or the entries (show) on stdout")
    p.add_argument("--build", choices=BUILD_MODES, default=None,
                   help="after the edit, re-run `irspec session DIR` with this build mode so the "
                        "markdown, figures.json and PDF follow (not for show)")
    p.add_argument("--md-name", default=None, help="--build: the output basename, as for session")
    p.add_argument("--pdfmd", default=None, help="--build: where pdfmd is, as for session")
    return p


def run_verb(args, rest):
    """Carry out `rest` = [FILE, VERB, ...] (set, unset, peak, move, remove); return the JSON
    payload and the text printed without --json."""
    folder, file_arg, verb = args.dir, rest[0], rest[1]
    kind = stored_kind(folder, file_arg)
    if verb == "move":
        if rest[2:]:
            raise EditError("move takes no arguments but --to POSITION")
        file, changes, position = move_entry(folder, file_arg, args.to)
        text = (format_changes(file, changes) if changes
                else f"{file}: no change (already at position {position})")
        return {"kind": kind, "file": file, "changes": changes}, text
    if verb == "remove":
        if rest[2:]:
            raise EditError("remove takes no arguments")
        file, entry, moved_to = remove_entry(folder, file_arg)
        text = (f"{file}: removed from manifest.json\n"
                + (f"  moved to {moved_to}" if moved_to else
                   "  (no such file on disk; only the manifest entry was removed)")
                + "\n  csv/ and plain/ files made for it are left in place; "
                  "run `irspec session` to redraw")
        return {"kind": kind, "file": file, "removed": entry, "moved_to": moved_to}, text
    picker = [(k, None if getattr(args, k).strip() == "default" else parse_value(k, getattr(args, k)))
              for k in PICKER_KEYS if getattr(args, k) is not None]
    notes = []
    file, changes = edit(folder, file_arg, verb, rest[2:], picker, notes, args.to)
    text = "\n".join([format_changes(file, changes), *(f"note: {n}" for n in notes)])
    if verb == "peak" and rest[2:3] == ["auto"] and kind == kinds.IR.name:
        dropped = [str(c["old"][0]) for c in changes if c["key"] == "peak" and c["new"] is None]
        text += ("\npeak auto replaces the stored peaks, hand edits included"
                 + (f"; dropped: {', '.join(dropped)}" if dropped else ""))
    payload = {"kind": kind, "file": file, "changes": changes}
    if notes:
        payload["notes"] = notes
    return payload, text


def check_options(args, rest):
    """The options that go with some actions only (EditError)."""
    if args.to is not None and rest[1] != "move" and rest[1:3] != ["peak", "move"]:
        raise EditError("--to goes with move and peak move only")
    if any(getattr(args, k) is not None for k in PICKER_KEYS) and rest[1:3] != ["peak", "auto"]:
        raise EditError(f"{PICKER_FLAGS} go with peak auto")
    if (args.md_name or args.pdfmd) and not args.build:
        raise EditError("--md-name and --pdfmd go with --build")


def stored_kind(folder, name):
    """The `kind` of the entry `name` as manifest.json stores it (absent: the default), for the
    --json object; the default when there is no such entry (the action then says why)."""
    try:
        entries = read_manifest(folder)[0]
        entry = entries[find_entry(entries, name)]
    except (EditError, SystemExit):
        return KIND
    return entry.get("kind", KIND) if isinstance(entry, dict) else KIND


def main(argv=None):
    parser = build_parser()
    args = parser.parse_intermixed_args(sys.argv[1:] if argv is None else argv)
    rest = args.rest
    try:
        if rest and rest[0] == "show":
            if len(rest) > 2:
                raise EditError("show takes at most one FILE")
            if args.build or args.md_name or args.pdfmd:
                raise EditError("--build goes with an edit, not show")
            result = show(args.dir, rest[1] if len(rest) == 2 else None)
            if args.json:
                print(json.dumps(result, indent=2, ensure_ascii=False))
            elif isinstance(result, dict):
                print(entry_file(result) or "(no file)")
                body = format_entry(result)
                if body:
                    print(body)
            else:
                for n, e in enumerate(result, 1):
                    print(("" if n == 1 else "\n") + f"[{n}] {entry_file(e) or '(no file)'}")
                    body = format_entry(e)
                    if body:
                        print(body)
                if not result:
                    print("(no entries)")
            return 0
        if len(rest) < 2:
            raise EditError("expected: irspec edit DIR FILE set|unset|peak|move|remove ...  "
                            "or  irspec edit DIR show [FILE]")
        check_options(args, rest)
        payload, lines = run_verb(args, rest)
        failure = None
        if not args.json:
            print(lines)
        if args.build:
            try:
                rebuild(args.dir, args.build, args.md_name, args.pdfmd, quiet=args.json)
                payload["build"] = {"mode": args.build, "ok": True}
            except EditError as e:
                failure = e
                payload["build"] = {"mode": args.build, "ok": False, "error": str(e)}
        if args.json:   # exactly one object, whether or not the rebuild worked
            print(json.dumps(payload, ensure_ascii=False))
        if failure:
            raise failure
        return 0
    except EditError as e:
        print(f"irspec edit: {e}", file=sys.stderr)
        sys.exit(e.code)


if __name__ == "__main__":
    main()
