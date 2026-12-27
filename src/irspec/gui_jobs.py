"""The commands that `irspec gui` runs beside the page: a figure or an export takes seconds, so each is
an `irspec ...` of its own process, and the page asks how it stands.

A process, because then it is the very command that the page shows, matplotlib and the tools' printing
stay out of the server's threads, and a figure that nobody waits for any more can be stopped together
with the TeX it started.
"""
import json
import os
import re
import secrets
import signal
import subprocess
import sys
import tempfile
import threading

PACKAGE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))    # what `import irspec` finds here
# What a command says besides its error: a session's progress, and its warnings, which the window says itself.
ASIDE = re.compile(r"^(moved: |wrote |# |building the PDF |.*: IR_[A-Z_]+: ).*\n?", re.M)
LONGEST = 900                   # characters of a command's error that the page shows: its end
LOOK = 0.1                      # seconds between two looks at a running command


class Job:
    """One run of one or more commands, the words after `irspec`, one after the other. `watch` is
    called while they run, `done` after the last, both from the job's thread."""

    def __init__(self, commands, scratch, watch=None, done=None):
        self.id = secrets.token_urlsafe(12)
        self.state, self.error, self.files = "running", None, []      # files: absolute paths
        self.folder = os.path.join(scratch, self.id)
        self._commands = commands(self.folder) if callable(commands) else commands
        self._watch, self._done = watch, done
        self._process, self._lock = None, threading.Lock()
        self._waiting = 1                     # how many asked for it and have not left
        os.makedirs(os.path.join(self.folder, "tmp"))
        self.thread = threading.Thread(target=self._run, daemon=True)

    def _run(self):
        state, error = "done", None
        try:
            for words in self._commands:
                code, out, err = self._call(words)
                if code:
                    state, error = "failed", self._told(err) or f"irspec {words[0]} failed (exit {code})"
                    break
                self.files += self._written(words, out)
        except Exception as err:              # whatever happens, nobody waits for ever
            state, error = "failed", str(err) or type(err).__name__
        finally:
            if self._done:
                self._done()
            with self._lock:
                if self.state == "running":
                    self.state, self.error = state, error

    def _call(self, words):
        # Its temporary files lie in the job's folder: a command that is stopped cannot clear them away.
        path = os.pathsep.join(filter(None, (PACKAGE, os.environ.get("PYTHONPATH"))))
        temporary = os.path.join(self.folder, "tmp")
        env = {**os.environ, "PYTHONPATH": path, "PYTHONUTF8": "1", **dict.fromkeys(("TMPDIR", "TMP", "TEMP"), temporary)}
        with self._lock:
            if self.state != "running":
                return 1, "", "stopped"
            self._process = subprocess.Popen(
                [sys.executable, "-m", "irspec", *words], cwd=self.folder, env=env, stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8", errors="replace",
                start_new_session=os.name != "nt")
        while True:
            try:
                out, err = self._process.communicate(timeout=LOOK)
                return self._process.returncode, out, err
            except subprocess.TimeoutExpired:
                if self._watch:
                    self._watch()

    @staticmethod
    def _told(err):
        text = ASIDE.sub("", err).strip()
        return "…" + text[-LONGEST:] if len(text) > LONGEST else text

    @staticmethod
    def _written(words, out):
        """The files a command says it wrote."""
        if words[0] != "session":
            return [line[len("wrote "):] for line in out.splitlines() if line.startswith("wrote ")]
        made = json.loads(out)["outputs"]
        names = [made["pdf"], *made["pictures"], made["markdown"], made["tex"], *made.get("calibrations", [])]
        return [os.path.join(words[1], *name.split("/")) for name in names if name]

    def join(self):
        """One more waits for it. False when there is nothing to wait for: it was stopped, or failed."""
        with self._lock:
            self._waiting += 1
            return self.state in ("running", "done")

    def leave(self):
        """One of those who asked does not wait any more; the last one stops it. The page asks twice for
        one figure when it goes away and comes back, and its first question must not end the second."""
        self.stop(all_left=False)

    def stop(self, all_left=True):
        with self._lock:
            self._waiting -= 1
            if self.state != "running" or (self._waiting > 0 and not all_left):
                return
            self.state = "stopped"
            process = self._process
        if process and process.poll() is None:
            try:
                if os.name == "nt":                              # there, too, with the TeX or R it started
                    subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], capture_output=True,
                                   creationflags=subprocess.CREATE_NO_WINDOW)
                else:
                    os.killpg(process.pid, signal.SIGTERM)       # and the TeX or R it started
            except ProcessLookupError:
                pass


class Jobs:
    """The jobs of one open folder. Their pictures lie in a temporary folder until the window ends."""

    def __init__(self):
        self._scratch, self._jobs, self._lock = None, {}, threading.Lock()

    def start(self, commands, hold=False, **calls):
        """`commands`: a list of words, or a function that gives them for the job's own folder. With
        `hold` the caller starts the thread."""
        with self._lock:                          # the page asks for two figures at once
            if self._scratch is None:
                self._scratch = tempfile.TemporaryDirectory(prefix="irspec-gui-")
        job = Job(commands, os.path.realpath(self._scratch.name), **calls)
        self._jobs[job.id] = job
        if not hold:
            job.thread.start()
        return job

    def finished(self, files):
        """A job that has nothing left to do: files that were written already."""
        job = self.start([], hold=True)
        job.state, job.files = "done", files
        return job

    def get(self, name):
        return self._jobs.get(name)

    def close(self):
        for job in self._jobs.values():
            job.stop()
        for job in self._jobs.values():
            if job.thread.ident:
                job.thread.join()
        if self._scratch:
            self._scratch.cleanup()
            self._scratch = None
