"""What the page of `irspec gui` asks for, as plain dicts and without any HTTP (gui_server.py has that).

Nothing is worked out here that a command does not work out: the list is session's own plan
(`session.plan_folder`, what `irspec session --preview` prints), a spectrum is the object of
`irspec preview --json --points`, and a change is the words of one `irspec edit` command, run by
edit's own code. The first change in a folder does `irspec session --setup` before it.

The page names a spectrum by the `file` of the list, and only a file of the list is ever opened: a
path made up by a request finds no entry. A change carries the revision the page has seen; when the
folder has changed since, nothing is written.
"""
import collections
import contextlib
import copy
import hashlib
import importlib.util
import io
import json
import math
import os
import re
import secrets
import shlex
import shutil
import subprocess
import sys
import threading

from . import __version__, compare, edit, export, gc, gui_jobs, kinds, layout, mpl, preview, processing, session, single, spa_peaks
from . import ir_organize as _io
from . import ir_corr
from .figure import FIGURES_NAME
from .filenames import filename_component

CONFIG = ("manifest.json", "cas_names.json")   # their text is part of the revision
VERBS = ("set", "unset", "peak")               # what the page may ask of `irspec edit`
MAX_FILE = 200                                 # MB: --max-file-size

# One change made here: the entry's file, the words after `irspec edit DIR`, and the manifest's text
# before and after it (None: there was none). Sorting the loose files is a change of its own: `words` is
# None and `names` are the files that moved.
Step = collections.namedtuple("Step", "file words before after names", defaults=(None,))


SHOWN = {"tex": "svg", "matplotlib": "svg", "r": "png"}   # what the Figure tab asks each program for
PICTURES = {"png": b"\x89PNG\r\n\x1a\n", "svg": b"<?xml"}   # what the page may save, and how each begins
SHOWN_DPI = 200                                # of R's, whose SVG needs a cairo that many a Mac lacks


def drawers():
    """The programs that can draw the figures on this computer, the reference first: `formats` are
    what each can write, `shows` whether the Figure tab can show its figure. None of them has to be
    there: the window saves its own plot (`save_picture`)."""
    has = shutil.which
    tex = [f for f, tools in {"pdf": (), "png": ("pdftoppm", "pdfinfo"), "tiff": ("pdftoppm", "pdfinfo"),
                              "svg": ("pdftocairo", "pdfinfo"), "svg-text": ("mutool", "pdfinfo")}.items()
           if all(map(has, tools))]
    found = [{"id": "tex", "name": "TeX", "formats": [*tex, single.SOURCE]}] if has("lualatex") else []
    if importlib.util.find_spec("matplotlib"):
        found.append({"id": "matplotlib", "name": "Python", "formats": list(mpl.FORMATS)})
    if has("Rscript"):
        found.append({"id": "r", "name": "R", "formats": list(mpl.FORMATS)})
    return [{**d, "shows": SHOWN[d["id"]] in d["formats"]} for d in found]


class ApiError(Exception):
    """A request that cannot be answered: the HTTP status and a sentence for the person."""

    def __init__(self, status, message):
        super().__init__(message)
        self.status, self.message = status, message


def _whole(text):
    """Whether the manifest's text is complete: a session does not write it in one stroke."""
    try:
        return isinstance(json.loads(text or ""), list)
    except ValueError:
        return False


def command_line(words):
    """The words as one would type them in this system's shell."""
    return subprocess.list2cmdline(words) if os.name == "nt" else " ".join(map(shlex.quote, words))


class Api:
    """The calls of one open folder. `check_every`: how often the page asks for the revision, in
    seconds (0: never). `max_file`: the largest file the page may send, in MB. The server answers
    several requests at once, hence the locks: one for the cached plan, one around every change."""

    def __init__(self, folder, check_every=1.0, max_file=MAX_FILE):
        self.given = os.path.normpath(folder)     # as typed, for the command shown under the plot
        self.folder = os.path.abspath(folder)
        self.check_every = check_every
        self.max_bytes = int(max_file * 1e6)
        self._lock = threading.Lock()
        self._writing = threading.RLock()
        self._undo, self._redo = [], []           # Steps, the newest last
        self._cached = None                       # (revision, plan)
        self._exporting = False                   # a session runs in the folder, so nothing else may change it
        self._jobs, self._figures = gui_jobs.Jobs(), {}      # _figures: what is drawn -> its job
        self.drawers = drawers()
        self.calls = {"/api/folder": self.list, "/api/spectrum": self.spectrum,
                      "/api/revision": lambda query: {"revision": self.revision()},
                      "/api/call": self.tex_call, "/api/job": self.job}
        self.changes = {"/api/edit": self.edit, "/api/try": self.attempt, "/api/undo": self.undo, "/api/redo": self.redo,
                        "/api/figure": self.figure, "/api/export": self.export, "/api/stop": self.stop,
                        "/api/compare": self.compare, "/api/call": self.tex_call}

    def handle(self, path, query):
        """(status, answer) of GET `path`."""
        return self._answer(self.calls, path, query)

    def change(self, path, asked):
        """(status, answer) of POST `path` with the JSON object `asked`."""
        return self._answer(self.changes, path, asked)

    def _answer(self, calls, path, *given):
        """Every failure is an answer with an `error`, so the page can say it: SystemExit is how the
        tools complain (session.SessionError is one)."""
        call = calls.get(path)
        if call is None:
            return 404, {"error": f"no such call: {path}"}
        try:
            return 200, call(*given)
        except ApiError as err:
            return err.status, {"error": err.message}
        except (OSError, ValueError, SystemExit, edit.EditError) as err:
            return 422, {"error": self._short(err)}
        except Exception as err:   # a fault of irspec's: said on the terminal too, the server stays
            print(f"irspec gui: {path}: {type(err).__name__}: {self._short(err)}", file=sys.stderr)
            return 500, {"error": f"irspec failed ({type(err).__name__}: {self._short(err)})"}

    def _short(self, err):
        """An error's text without the folder's own path."""
        return (str(err) or type(err).__name__).replace(self.folder + os.sep, "")

    # ---- the folder -----------------------------------------------------------------------------
    def revision(self):
        """A short code that changes when the manifest or an input does: the text of the two
        configuration files, and the name, size and time of every file a session would read, plus
        plain/ (a digitized picture is drawn from there)."""
        digest = hashlib.sha256()
        for name in CONFIG:
            try:
                with open(os.path.join(self.folder, name), "rb") as f:
                    text = f.read()
                digest.update(b"%s %d\0" % (name.encode(), len(text)) + text)
            except OSError:
                digest.update(b"%s -\0" % name.encode())
        for sub in sorted({"", "plain", *(d for d, _ in session.kind_dirs())}):
            try:
                with os.scandir(os.path.join(self.folder, sub)) as found:
                    files = sorted((f.name, f.stat()) for f in found if f.is_file() and not (
                        f.name.startswith(".") or not sub and (
                            f.name in (*CONFIG, FIGURES_NAME)
                            or f.name.lower().endswith(session.GENERATED_EXT))))
            except OSError:
                continue
            for name, st in files:
                digest.update(f"{sub}/{name} {st.st_size} {st.st_mtime_ns}\0".encode(
                    "utf-8", "surrogateescape"))
        return digest.hexdigest()[:16]

    def plan(self):
        """(revision, plan) with session.plan_folder's plan, worked out again only after a change."""
        if not os.path.isdir(self.folder):
            raise ApiError(410, "The folder is gone. Was it moved or renamed?")
        with self._lock:
            revision = self.revision()
            if self._cached is None or self._cached[0] != revision:
                self._cached = revision, session.plan_folder(self.folder)
            return self._cached

    def list(self, query):
        revision, (moves, planned, listed, entries) = self.plan()
        undo, redo = self._history()
        return {"version": __version__, "name": os.path.basename(self.folder) or self.folder,
                "revision": revision, "check_every": self.check_every, "unfiled": len(planned),
                "command": command_line(["irspec", "gui", self.given]),
                "undo": undo, "redo": redo, "setup": self._setup(moves), "drawers": self.drawers,
                "takes": sorted(self._taken()), "max_bytes": self.max_bytes,
                "spectra": [{**self._item(e), "listed": e["file"] in listed} for e in entries]}

    def _setup(self, moves):
        """What the first change would do to the loose files: which go into which folder, and the
        command that does the same."""
        into = collections.defaultdict(list)
        for _, dst in moves:
            into[os.path.relpath(os.path.dirname(dst), self.folder)].append(os.path.basename(dst))
        return {"moves": sorted(into.items()), "command": self._command(None),
                "back": command_line(["irspec", "session", self.given, "--unsort"])}

    def _item(self, entry):
        """One line of the list; `note` when there is nothing to draw, and why."""
        kind = session.CALIBRATION if self._calibration(entry) else kinds.of(entry).name
        note = None
        if self._calibration(entry):
            note = "A calibration: the window does not draw it yet. The command irspec session writes its figure."
        elif self._picture(entry) and not os.path.isfile(self._digitized(entry)):
            note = "This picture has not been read yet. The command irspec session turns it into a trace."
        return {"file": entry["file"], "kind": kind, "title": entry["title"], "note": note}

    @staticmethod
    def _calibration(entry):
        return entry.get("kind") == session.CALIBRATION

    @staticmethod
    def _picture(entry):
        return entry["file"].lower().endswith(session.IMG_EXT)

    def _digitized(self, entry):
        """Where a session writes the trace it read off a picture."""
        return os.path.join(self.folder, *session.planned_names(self.folder, entry)[2].split("/"))

    # ---- changes ----------------------------------------------------------------------------------
    def _text(self):
        """The manifest as it is on disk, or None."""
        try:
            with open(edit.manifest_path(self.folder), "rb") as f:
                return f.read().decode("utf-8")
        except FileNotFoundError:
            return None

    def _history(self):
        """The commands that undo and redo would take back and make again (None: nothing to). A
        manifest that is not as the last change left it was changed elsewhere: putting an old text
        back would lose that, so the history ends there."""
        with self._writing:
            if self._exporting:
                return None, None
            if self._undo or self._redo:
                now = self._text()
                if (self._undo and self._undo[-1].after != now) or (self._redo and self._redo[-1].before != now):
                    self._undo, self._redo = [], []
            return tuple(self._command(steps[-1].words) if steps else None for steps in (self._undo, self._redo))

    def _command(self, words):
        return command_line(["irspec", "session", self.given, "--setup"] if words is None
                            else ["irspec", "edit", self.given, *words])

    def _put(self, text):
        """The manifest's text as it was; None is no manifest."""
        path = edit.manifest_path(self.folder)
        if text is None:
            os.unlink(path)
        else:
            edit.write_atomic(path, text)

    def _fresh(self, asked):
        """The plan, when the page has seen the folder as it is now."""
        if self._exporting:
            raise ApiError(409, "An export is still running. Nothing was changed.")
        revision, plan = self.plan()
        if asked.get("revision") != revision:
            raise ApiError(409, "The folder was changed by another program, so nothing was written. "
                                "This is how it is now.")
        return plan

    def edit(self, asked):
        """Run `irspec edit DIR WORDS...`: `asked` has the `words` (the first is the `file` of the
        list), the `revision` and, when loose files may be filed for it, `file_first`. A change that
        leaves the spectrum impossible to draw is taken back."""
        words = asked.get("words")
        if not (isinstance(words, list) and len(words) > 1 and all(isinstance(w, str) for w in words)
                and words[1] in VERBS):
            raise ApiError(400, f"words must be FILE and one of {', '.join(VERBS)}, as for irspec edit")
        with self._writing:
            moves, _, listed, entries = self._fresh(asked)
            file = words[0]
            self._entry(entries, file)
            args = self._parse(words)
            before = self._text() if file in listed else self._sort_first(asked, moves, file)
            changes = edit.run_verb(args, args.rest)[0]["changes"]
            answer = self._after(file)
            if "error" in answer:
                edit.write_atomic(edit.manifest_path(self.folder), before)
                raise ApiError(422, f"{answer['error']}. Nothing was changed.")
            if changes:
                self._undo.append(Step(file, words, before, self._text()))
                self._redo.clear()
            return {**answer, "folder": self.list({}), "changes": changes, "command": self._command(words)}

    def _sort_first(self, asked, moves, file):
        """Do `irspec session DIR --setup`: sorting the loose files is a step that Undo takes back.
        Returns the manifest's text to go back to when the change itself is undone."""
        if moves and asked.get("file_first") is not True:
            raise ApiError(409, "The loose files are not sorted into folders yet.")
        before = self._text()
        with contextlib.redirect_stdout(sys.stderr):
            moved = session.set_up(self.folder)[0]
        now = self._text()
        if not moved:
            return before or now
        self._undo.append(Step(file, None, before, now, [os.path.basename(p) for _, p in moved]))
        self._redo.clear()
        return now

    def attempt(self, asked):
        """The spectrum as `irspec edit DIR WORDS...` would leave it, with nothing written: what the
        plot shows while a slider of the corrections moves. Only `set` and `unset` of `process`."""
        words = asked.get("words")
        if not (isinstance(words, list) and len(words) > 2 and all(isinstance(w, str) for w in words)
                and words[1] in ("set", "unset") and all(edit.is_process(w.partition("=")[0]) for w in words[2:])):
            raise ApiError(400, "words must be FILE, set or unset, and parts of process")
        _, planned, _, entries = self._fresh(asked)
        entry = copy.deepcopy(self._entry(entries, words[0]))
        plan, _ = edit.parse_change(words[1], words[2:])
        edit.change_entry(self.folder, entry, words[1], words[2:], plan)
        return {"spectrum": self._spectrum(asked["revision"], planned, entry)}

    def _parse(self, words):
        """The words as `irspec edit` reads them, with only the options that belong to a change."""
        parser = edit.build_parser()

        def refuse(message):
            raise ApiError(400, message)
        parser.error = refuse
        if any(w in ("-h", "--help") for w in words):
            refuse("help is on the command line")
        args = parser.parse_intermixed_args([self.folder, *words])
        if args.build or args.json:
            refuse("--build and --json are for the command line")
        edit.check_options(args, args.rest)
        return args

    def _after(self, file):
        try:
            return {"spectrum": self.spectrum({"file": file})}
        except ApiError as err:
            return {"error": err.message.rstrip(".")}

    def undo(self, asked):
        """Put back the manifest's text from before the newest change, and the files when that change
        was sorting them."""
        with self._writing:
            step, notice = self._newest(asked, "undo"), None
            if step.names:
                kept = session.unsort(self.folder, step.names)[1]
                notice = "Not everything could be put back. " + " ".join(
                    f"{name} stays: {why}." for name, why in kept) if kept else None
            self._put(step.before)
            self._redo.append(self._undo.pop())
            return {**self._after(step.file), "file": step.file, "folder": self.list({}), "command": None,
                    "notice": notice}

    def redo(self, asked):
        """Put back the text from after the change that was undone last."""
        with self._writing:
            step = self._newest(asked, "redo")
            self._redo.pop()
            if step.names:                        # a file dropped since then is sorted with the others
                with contextlib.redirect_stdout(sys.stderr):
                    moved = session.organize(self.folder)
                step = step._replace(names=[os.path.basename(p) for _, p in moved])
            self._put(step.after)
            self._undo.append(step)
            return {**self._after(step.file), "file": step.file, "folder": self.list({}),
                    "command": self._command(step.words)}

    def _newest(self, asked, what):
        self._fresh(asked)
        self._history()                           # forgets the steps that another change has overtaken
        steps = self._undo if what == "undo" else self._redo
        if not steps:
            raise ApiError(409, f"There is nothing to {what}.")
        return steps[-1]

    # ---- figures and exports ------------------------------------------------------------------------
    def close(self):
        self._jobs.close()

    def _drawer(self, asked):
        found = next((d for d in self.drawers if d["id"] == asked.get("by")), None)
        if found is None:
            raise ApiError(400, "by must name a program that is installed: "
                                + (", ".join(d["id"] for d in self.drawers) or "there is none"))
        return found

    def figure(self, asked):
        """Start to draw the figure of `file` with the program `by`, or find the one drawn before: the
        same entry and the same input give the same figure."""
        by = self._drawer(asked)
        if not by["shows"]:
            raise ApiError(422, f"{by['name']} cannot draw a figure here: a program it needs is missing.")
        _, (_, planned, _, entries) = self.plan()
        entry = self._entry(entries, asked.get("file"))
        note = self._item(entry)["note"]
        if note:
            raise ApiError(422, note)
        words = ["--only", entry["file"], "--backend", by["id"]]
        source = os.stat(planned.get(entry["file"]) or os.path.join(self.folder, *entry["file"].split("/")))
        key = json.dumps([by["id"], entry, session.reference_name(self.folder, entry), source.st_size, source.st_mtime_ns])
        job = self._figures.get(key)
        if job is None or not job.join():
            dpi = ["--dpi", str(SHOWN_DPI)] if SHOWN[by["id"]] == "png" else []
            job = self._figures[key] = self._jobs.start(lambda out: [
                ["plot", self.folder, *words, "--formats", SHOWN[by["id"]], *dpi, "--out", out]])
        return {**self._told(job), "command": command_line(["irspec", "plot", self.given, *words])}

    def _compared(self, wish, entries):
        """(entries, words) of a comparison {files, layout, labels} that the page wishes for; the words are
        those of `irspec plot DIR`."""
        files, arrange = (wish.get("files"), wish.get("layout", "together")) if isinstance(wish, dict) else (None, None)
        if not (isinstance(files, list) and all(isinstance(f, str) for f in files) and arrange in compare.LAYOUTS):
            raise ApiError(400, f"compare must have files and a layout: {' or '.join(compare.LAYOUTS)}")
        found = [self._entry(entries, f) for f in files]
        for entry in found:
            if self._item(entry)["note"]:
                raise ApiError(422, self._item(entry)["note"])
        compare.common_kind(found)
        return found, ["--compare", *files, *(["--layout", arrange] if arrange != "together" else []),
                       *(["--no-labels"] if wish.get("labels") is False else [])]

    def compare(self, asked):
        """About a comparison: the command that draws it and `r`, how alike each spectrum is to the first
        one (what `irspec corr` prints; null for the first, and where it means nothing)."""
        found, words = self._compared(asked, self.plan()[1][3])
        r = [None] * len(found)
        if kinds.of(found[0]) is kinds.IR:
            told, curves = [self.spectrum({"file": e["file"]}) for e in found], []
            for spectrum in told:
                y = spectrum["trace"]["corrected"] or spectrum["trace"]["raw"]
                curves.append(tuple(zip(*sorted((a, b) for a, b in zip(spectrum["trace"]["x"], y) if b is not None))))
            for i in range(1, len(told)):
                if told[i]["axis"] == told[0]["axis"]:
                    with self._writing, contextlib.redirect_stderr(io.StringIO()), contextlib.suppress(ValueError):
                        value = ir_corr.corr(curves[0], curves[i])
                        r[i] = value if math.isfinite(value) else None
        return {"r": r, "command": command_line(["irspec", "plot", self.given, *words])}

    def export(self, asked):
        """Write the figure of `file`, or with `all` those of the whole folder, or that of the comparison
        `compare`, with the program `by` in each of `formats`: `irspec plot --only`, `irspec session` or
        `irspec plot --compare`. With `only_say` nothing is
        done: the answer has the commands and where the files go."""
        by, formats, every = self._drawer(asked), asked.get("formats"), asked.get("all") is True
        together = asked.get("compare")
        dpi = asked.get("dpi", 300)
        if not isinstance(formats, list) or not all(f in by["formats"] for f in formats):
            raise ApiError(400, f"formats must be a list of {', '.join(by['formats'])}")
        pictures = [f for f in formats if f in export.FORMATS]
        fine = ["--dpi", str(dpi)] if {"png", "tiff"} & set(formats) else []
        if fine and (type(dpi) is not int or dpi < 1):
            raise ApiError(422, "The resolution must be a whole number above 0.")
        tex = by["id"] == "tex"
        if together is not None and (every or not tex):
            raise ApiError(400, "TeX draws a comparison, and one at a time")
        if every and tex:                         # the PDF, the .tex and the .md always come with a session
            lines = [["session", "--build", "latex", *(["--formats", ",".join(pictures), *fine] if pictures else [])]]
        elif not formats:
            raise ApiError(422, "Choose at least one format.")
        elif every:
            lines = [["session", "--build", "none"],
                     ["plot", "--backend", by["id"], "--formats", ",".join(formats), *fine]]
        elif together is not None:
            words = self._compared(together, self.plan()[1][3])[1]
            lines = [["plot", *words, "--backend", "tex", "--formats", ",".join(formats), *fine]]
        else:
            lines = [["plot", "--only", asked.get("file"), "--backend", by["id"], "--formats", ",".join(formats), *fine]]
        with self._writing:
            _, (moves, _, _, entries) = self.plan()
            if not every and together is None:
                note = self._item(self._entry(entries, asked.get("file")))["note"]
                if note:
                    raise ApiError(422, note)
            into = [] if every and tex else ["figures"] if tex else ["figures", by["id"]]
            say = {"commands": [command_line(["irspec", words[0], self.given, *words[1:]]) for words in lines],
                   "into": "/".join([os.path.basename(self.folder), *into]) + "/"}
            if asked.get("only_say") is True:
                return say
            self._fresh(asked)
            commands = [[words[0], self.folder, *words[1:], *(["--json"] if words[0] == "session" else [])]
                        for words in lines]
            if not every:
                return {**self._told(self._jobs.start(commands)), **say}
            if moves:
                self._sort_first(asked, moves, asked.get("file"))
            self._history()
            seen = [self._text()]                 # the manifest before, and as the session saves it

            def watch():
                now = self._text()
                if len(seen) == 1 and now != seen[0] and _whole(now):
                    seen.append(now)

            def done():
                with self._writing:
                    self._exporting = False
                    watch()
                    self._adopt(*seen)
            job = self._jobs.start(commands, watch=watch, done=done, hold=True)
            self._exporting = True
            job.thread.start()
            return {**self._told(job), **say}

    def _adopt(self, before, saved=None):
        """A session saves the manifest too (peaks it picked, names): undo and redo go on from what it
        saved. When somebody else has written it since, they find another text and stay off."""
        if saved is None:
            return
        if self._undo and self._undo[-1].after == before:
            self._undo[-1] = self._undo[-1]._replace(after=saved)
        if self._redo and self._redo[-1].before == before:
            self._redo[-1] = self._redo[-1]._replace(before=saved)

    def picture(self, query, stream, length):
        """(status, answer): save the picture that the page made of its own plot."""
        return self._answer({"picture": self._save_picture}, "picture", query, stream, length)

    def _save_picture(self, query, stream, length):
        """Into figures/window/, under the name the spectrum's other files get, or that of the comparison
        `compare` (a JSON list of files); `part`, the piece of the x axis that is shown, is added to it,
        so that a detail does not replace the whole."""
        ending, part = query.get("as"), query.get("part", "")
        if ending not in PICTURES or not re.fullmatch(r"([0-9.]+-[0-9.]+)?", part):
            raise ApiError(400, "as must be png or svg, and part two numbers")
        _, (_, _, _, entries) = self.plan()
        if "compare" in query:
            try:
                files = json.loads(query["compare"])
            except ValueError:
                files = None
            found = self._compared({"files": files}, entries)[0]
            name = compare.file_stem([session.reference_name(self.folder, e) for e in found])
        else:
            name = session.reference_name(self.folder, self._entry(entries, query.get("file")))
        data = stream.read(length)
        if len(data) != length or not data.startswith(PICTURES[ending]):
            raise ApiError(400, "the picture did not arrive whole")
        folder = os.path.join(self.folder, "figures", "window")
        with self._writing:
            os.makedirs(folder, exist_ok=True)
            path = os.path.join(folder, f"{name}{part and '_' + part}.{ending}")
            held = os.path.join(folder, f".picture-{secrets.token_hex(8)}.tmp")
            try:
                with open(held, "xb") as out:
                    out.write(data)
                os.replace(held, path)
            finally:
                if os.path.exists(held):
                    os.unlink(held)
        return self._told(self._jobs.finished([path]))

    def job(self, query):
        """How a figure or an export stands: running, done, failed or stopped."""
        return self._told(self._job(query))

    def stop(self, asked):
        job = self._job(asked)
        job.leave()
        return self._told(job)

    def _job(self, asked):
        job = self._jobs.get(asked.get("id"))
        if job is None:
            raise ApiError(404, "no such job")
        return job

    def _told(self, job):
        return {"id": job.id, "state": job.state, "error": job.error and self._short(job.error),
                "files": [{"name": self._name(p), "opens": os.path.isfile(p)} for p in job.files]
                if job.state == "done" else []}

    def _name(self, path):
        """A written file as seen from the folder; one in the temporary folder by its name alone."""
        try:
            inside = os.path.relpath(os.path.realpath(path), os.path.realpath(self.folder))
        except ValueError:                        # Windows: another drive, where the temporary folder can be
            return os.path.basename(path)
        return os.path.basename(path) if inside.startswith(os.pardir) else inside.replace(os.sep, "/")

    def made(self, query):
        """The path of file `n` of a job that is done, or None: the only files of the folder that are
        ever sent as they are."""
        job, n = self._jobs.get(query.get("id")), query.get("n", "0")
        if job is None or job.state != "done" or not (n.isascii() and n.isdigit()) or int(n) >= len(job.files):
            return None
        path = job.files[int(n)]
        return path if os.path.isfile(path) else None

    def tex_call(self, query):
        """What `irspec plot DIR --only FILE --tex-call` prints, or with `compare` that of a comparison."""
        _, (_, _, _, entries) = self.plan()
        wish = query.get("compare")
        if wish is not None:
            found = self._compared(wish, entries)[0]
            with self._writing, contextlib.redirect_stderr(io.StringIO()):
                return {"call": single.compare_call(self.folder, [e["file"] for e in found],
                                                    wish.get("layout", "together"), wish.get("labels") is not False)}
        entry = self._entry(entries, query.get("file"))
        with self._writing, contextlib.redirect_stderr(io.StringIO()):       # its warnings are on the page already
            return {"call": single.tex_call(self.folder, entry["file"])}

    # ---- files dropped on the page ------------------------------------------------------------------
    @staticmethod
    def _taken():
        """The endings a session files as spectra by itself; a picture first has to be digitized."""
        return {ext for _, exts in session.kind_dirs() for ext in exts} - set(session.IMG_EXT)

    def add(self, name, stream, length):
        """(status, answer): copy a file of `length` bytes from `stream` into the folder. One that is
        there already is never written over. In a folder with a manifest it goes where a session
        files it, otherwise it lies loose like the others, until the first change."""
        return self._answer({"add": self._add}, "add", name, stream, length)

    def _add(self, name, stream, length):
        filename_component(name)
        if name.startswith(".") or os.path.splitext(name)[1].lower() not in self._taken():
            raise ApiError(415, f"{name}: the window takes {', '.join(sorted(self._taken()))} files")
        with self._writing:
            if not os.path.isdir(self.folder):
                raise ApiError(410, "The folder is gone. Was it moved or renamed?")
            filed = os.path.join(self.folder, session.filing_folder(name), name)
            loose = os.path.join(self.folder, name)
            target = filed if self._text() is not None else loose
            held = os.path.join(self.folder, f".dropped-{secrets.token_hex(8)}.tmp")
            try:
                digest = hashlib.sha256()
                with open(held, "xb") as out:
                    while length > 0:
                        part = stream.read(min(length, 1 << 20))
                        if not part:
                            raise ApiError(400, f"{name}: it did not arrive whole")
                        out.write(part)
                        digest.update(part)
                        length -= len(part)
                for there in (filed, loose):
                    if os.path.lexists(there):
                        same = os.path.isfile(there) and self._digest(there) == digest.digest()
                        if not same:
                            raise ApiError(409, f"{name}: another file with this name is in the folder already")
                        return {"added": None, "name": name}
                os.makedirs(os.path.dirname(target), exist_ok=True)
                os.rename(held, target)
            finally:
                if os.path.exists(held):
                    os.unlink(held)
            return {"added": os.path.relpath(target, self.folder).replace(os.sep, "/"), "name": name}

    @staticmethod
    def _digest(path):
        digest = hashlib.sha256()
        with open(path, "rb") as f:
            for part in iter(lambda: f.read(1 << 20), b""):
                digest.update(part)
        return digest.digest()

    # ---- one spectrum -----------------------------------------------------------------------------
    def spectrum(self, query):
        """The object of `irspec preview FILE --json --points`, and what the page needs to draw it."""
        revision, (_, planned, _, entries) = self.plan()
        return self._spectrum(revision, planned, self._entry(entries, query.get("file", "")))

    @staticmethod
    def _entry(entries, name):
        entry = next((e for e in entries if e["file"] == name), None)
        if entry is None:
            raise ApiError(404, f"{name or 'no file'}: not in this folder's list")
        return entry

    def _spectrum(self, revision, planned, entry):
        name = entry["file"]
        note = self._item(entry)["note"]
        if note:
            raise ApiError(422, note)
        here = planned.get(name) or os.path.join(self.folder, *name.split("/"))
        source = self._digitized(entry) if self._picture(entry) else here
        try:
            info = preview.work_out_entry(source, entry, None)
        except preview.PreviewError as err:
            raise ApiError(422, self._short(err)) from err
        kind = info["_kind"]
        picker = self._picker(info, entry) if kind is kinds.IR else None
        now = os.path.relpath(here, self.folder)
        return {
            **preview.public(info), "file": name, "revision": revision, "title": entry["title"],
            "x_label": kind.x_label, "labels": kind.labels,
            "limits": list(layout.unpadded(info["ylim"], kind)),
            "cleanup": self._cleanup(info, entry, picker) if picker else None,
            "own_range": {k: entry[k] for k in ("xmin", "xmax", "ymin", "ymax") if entry.get(k) is not None},
            "picker": picker,
            "requests": gc.requests(entry) if kind is kinds.GC else None,
            # a picture has no preview of its own, so no command shows the same
            "command": None if self._picture(entry) else command_line(
                ["irspec", "preview", os.path.normpath(os.path.join(self.given, now))]),
            "trace": preview.trace(info),
        }

    @staticmethod
    def _cleanup(info, entry, picker):
        """The corrections of an IR entry: `steps` as the manifest has them, with every default ({}
        for none), the warnings in plain words, and where a baseline through points would begin."""
        record, said = info.get("process"), []
        if record:
            known = {**record, "warnings": [w for w in record["warnings"] if w["id"] != "IR_STORED_PEAKS"]}
            said = processing.plain_words(known)
            if len(known["warnings"]) < len(record["warnings"]):
                many = len(picker["found"][:picker["count"]])
                said.append(f"Your peaks stayed at their places. Pick again would now give {many}.")
        return {"steps": processing.entry_settings(entry) or {}, "said": said,
                "points": processing.suggested_anchors(info["_raw"][0])}

    @staticmethod
    def _picker(info, entry):
        """How automatic picking stands to the peaks that are shown: its settings, which of them the
        entry has itself, every wavenumber it finds, the most prominent first, and whether the
        shown peaks are what it would pick."""
        (x, y), absorbance = info["_picked"], info["_absorbance"]
        settings = _io.picker_settings(entry, _io.trace_height(x, y), absorbance)
        count = settings.pop("count")
        found = [round(px, 1) for px, _ in spa_peaks.rank_peaks(x, y, absorbance=absorbance, **settings)]
        shown = [px for px, _ in info["peaks"]]
        return {"threshold": settings["threshold_pct"], "prominence": settings["prominence"],
                "distance": settings["distance_cm"], "count": count,
                "own": [k for k in edit.PICKER_KEYS if k in entry], "found": found,
                "automatic": sorted(found[:count]) == sorted(shown)}
