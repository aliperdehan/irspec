"""What the page of `irspec gui` asks for, as plain dicts and without any HTTP (gui_server.py has that).

Nothing is worked out here that a command does not work out: the list is session's own plan
(`session.plan_folder`, what `irspec session --preview` prints), a spectrum is the object of
`irspec preview --json --points`. Nothing is written.

The page names a spectrum by the `file` of the list, and only a file of the list is ever opened: a
path made up by a request finds no entry.
"""
import hashlib
import os
import shlex
import subprocess
import sys
import threading

from . import __version__, kinds, layout, preview, processing, session
from . import ir_organize as _io
from .figure import FIGURES_NAME

CONFIG = ("manifest.json", "cas_names.json")   # their text is part of the revision


class ApiError(Exception):
    """A request that cannot be answered: the HTTP status and a sentence for the person."""

    def __init__(self, status, message):
        super().__init__(message)
        self.status, self.message = status, message


def command_line(words):
    """The words as one would type them in this system's shell."""
    return subprocess.list2cmdline(words) if os.name == "nt" else " ".join(map(shlex.quote, words))


class Api:
    """The calls of one open folder. `check_every`: how often the page asks for the revision, in
    seconds (0: never). The server answers several requests at once, hence the lock."""

    def __init__(self, folder, check_every=1.0):
        self.given = os.path.normpath(folder)     # as typed, for the command shown under the plot
        self.folder = os.path.abspath(folder)
        self.check_every = check_every
        self._lock = threading.Lock()
        self._cached = None                       # (revision, plan)
        self.calls = {"/api/folder": self.list, "/api/spectrum": self.spectrum,
                      "/api/revision": lambda query: {"revision": self.revision()}}

    def handle(self, path, query):
        """(status, answer) of GET `path`. Every failure is an answer with an `error`, so the page
        can say it: SystemExit is how the tools complain (session.SessionError is one)."""
        call = self.calls.get(path)
        if call is None:
            return 404, {"error": f"no such call: {path}"}
        try:
            return 200, call(query)
        except ApiError as err:
            return err.status, {"error": err.message}
        except (OSError, ValueError, SystemExit) as err:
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
        revision, (_, planned, _, entries) = self.plan()
        return {"version": __version__, "name": os.path.basename(self.folder) or self.folder,
                "revision": revision, "check_every": self.check_every, "unfiled": len(planned),
                "command": command_line(["irspec", "gui", self.given]),
                "spectra": [self._item(e) for e in entries]}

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

    # ---- one spectrum -----------------------------------------------------------------------------
    def spectrum(self, query):
        """The object of `irspec preview FILE --json --points`, and what the page needs to draw it."""
        name = query.get("file", "")
        revision, (_, planned, _, entries) = self.plan()
        entry = next((e for e in entries if e["file"] == name), None)
        if entry is None:
            raise ApiError(404, f"{name or 'no file'}: not in this folder's list")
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
        record = info.get("process")
        now = os.path.relpath(here, self.folder)
        return {
            **preview.public(info), "file": name, "revision": revision, "title": entry["title"],
            "x_label": kind.x_label, "labels": kind.labels,
            "limits": list(layout.unpadded(info["ylim"], kind)),
            "correction": processing.caption_note(record["operations"]) if record else None,
            # a picture has no preview of its own, so no command shows the same
            "command": None if self._picture(entry) else command_line(
                ["irspec", "preview", os.path.normpath(os.path.join(self.given, now))]),
            "trace": preview.trace(info),
        }
