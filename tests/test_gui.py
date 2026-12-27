"""irspec gui: what the page is told (gui_api), who may ask (gui_server) and the command itself.

The page is looked at in a real browser by hand; here its files are checked for what the server's rules
would silently block, and everything it shows is compared with what the commands print.
"""
import contextlib
import http.client
import importlib.util
import io
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from irspec import cli, edit, gui, gui_api, gui_jobs, gui_server, layout, kinds, processing, session  # noqa: E402

DATA = ROOT / "tests" / "data"
PAGE = ROOT / "src" / "irspec" / "data" / "gui"
SPA = "PHENACETIN_CRUDE_LR1-2.SPA"
LOOSE = {SPA: SPA, "phenacetin_T.jdx": "62-44-2-IR.jdx", "uvvis.vspd": "uvvis.vspd",
         "gc_lab4.RAW": "gc_lab4.RAW", "quant_510nm.vqud": "quant_510nm.vqud"}


def lab(d, *names):
    """A folder "my lab" with sample files lying loose in it, the way one arrives (default: all)."""
    folder = Path(d) / "my lab"
    folder.mkdir()
    for name in names or LOOSE:
        shutil.copy(DATA / name, folder / LOOSE[name])
    return folder


def organized(d, *names):
    folder = lab(d, *names)
    run("session", folder, "--build", "none")
    return folder


def run(*argv):
    """stdout of `irspec <argv>`, in this process."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        try:
            cli.main([str(a) for a in argv])
        except SystemExit as e:
            if e.code:
                raise AssertionError(f"irspec {argv}: {e.code}") from e
    return out.getvalue()


def tree(folder):
    return sorted((str(p.relative_to(folder)), p.stat().st_size, p.stat().st_mtime_ns)
                  for p in Path(folder).rglob("*"))


class Folder(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = tmp.name

    def ask(self, api, path, **query):
        status, answer = api.handle(path, query)
        self.assertEqual(status, 200, answer)
        return answer

    def refused(self, api, path, **query):
        status, answer = api.handle(path, query)
        self.assertNotEqual(status, 200)
        self.assertEqual(set(answer), {"error"})
        self.assertNotIn(self.tmp, answer["error"])       # not the folder's own path
        return status, answer["error"]


class Listing(Folder):
    def test_a_loose_folder_lists_what_a_session_would_make(self):
        folder = lab(self.tmp)
        answer = self.ask(gui_api.Api(folder), "/api/folder")
        planned = json.loads(run("session", folder, "--preview", "--json"))
        self.assertEqual({(s["file"], s["kind"], s["title"]) for s in answer["spectra"]
                          if s["kind"] != "calibration"},
                         {(s["will_be_filed_as"], s["kind"], s["title"]) for s in planned["spectra"]})
        self.assertEqual([s["file"] for s in answer["spectra"] if s["kind"] == "calibration"],
                         planned["calibrations"])
        self.assertEqual((answer["name"], answer["unfiled"]), ("my lab", len(LOOSE)))

    def test_looking_writes_nothing(self):
        loose, filed = lab(self.tmp), Path(self.tmp) / "filed"
        shutil.copytree(loose, filed)
        run("session", filed, "--build", "none")
        for folder in (loose, filed):
            with self.subTest(folder=folder.name):
                before, api = tree(folder), gui_api.Api(folder)
                for item in self.ask(api, "/api/folder")["spectra"]:
                    api.handle("/api/spectrum", {"file": item["file"]})
                self.ask(api, "/api/revision")
                self.assertEqual(tree(folder), before)

    def test_the_manifests_order_and_titles(self):
        folder = organized(self.tmp, SPA, "phenacetin_T.jdx")
        run("edit", folder, "62-44-2-IR", "move", "--to", "1")
        run("edit", folder, "62-44-2-IR", "set", "title=Phenacetin <NIST>")
        spectra = self.ask(gui_api.Api(folder), "/api/folder")["spectra"]
        self.assertEqual([s["title"] for s in spectra], ["Phenacetin <NIST>", "PHENACETIN_CRUDE_LR1-2"])

    def test_an_empty_folder_is_an_empty_list(self):
        self.assertEqual(self.ask(gui_api.Api(self.tmp), "/api/folder")["spectra"], [])

    def test_a_broken_manifest_is_said_and_mended(self):
        folder = organized(self.tmp, SPA)
        api, manifest = gui_api.Api(folder), folder / "manifest.json"
        good = manifest.read_bytes()
        manifest.write_text("[{", encoding="utf-8")
        status, error = self.refused(api, "/api/folder")
        self.assertEqual(status, 422)
        self.assertIn("manifest.json cannot be used", error)
        manifest.write_bytes(good)
        self.assertEqual(len(self.ask(api, "/api/folder")["spectra"]), 1)

    def test_a_name_that_no_file_can_have_is_an_answer(self):
        """SessionError is a SystemExit: in a thread of the server it must not end the request."""
        folder = organized(self.tmp, SPA)
        manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
        manifest[0]["name"] = "../elsewhere"
        (folder / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        self.assertEqual(self.refused(gui_api.Api(folder), "/api/folder")[0], 422)

    def test_a_folder_that_went_away(self):
        folder = lab(self.tmp, SPA)
        api = gui_api.Api(folder)
        folder.rename(Path(self.tmp) / "renamed")
        self.assertEqual(self.refused(api, "/api/folder")[0], 410)


class Revision(Folder):
    def test_it_follows_the_inputs_and_nothing_else(self):
        folder = organized(self.tmp, SPA)
        api = gui_api.Api(folder)
        first = api.revision()
        self.assertEqual(first, api.revision())
        self.assertEqual(first, self.ask(api, "/api/folder")["revision"])
        for name in ("figures.json", "report.pdf", ".hidden"):
            (folder / name).write_text("something else", encoding="utf-8")
        self.assertEqual(first, api.revision())
        seen = [first]
        for change in (lambda: run("edit", folder, SPA, "set", "title=New"),
                       lambda: shutil.copy(DATA / "uvvis.vspd", folder),
                       lambda: (folder / "cas_names.json").write_text("{}", encoding="utf-8"),
                       lambda: os.utime(folder / "SPA" / SPA, (1, 1)),
                       lambda: (folder / "plain" / "PICTURE.csv").write_text("x", encoding="utf-8")):
            change()
            seen.append(api.revision())
        self.assertEqual(len(set(seen)), len(seen))

    def test_the_list_and_the_spectrum_follow_an_edit(self):
        folder = organized(self.tmp, SPA)
        api, file = gui_api.Api(folder), f"SPA/{SPA}"
        old = self.ask(api, "/api/spectrum", file=file)
        run("edit", folder, SPA, "set", "title=Crude", "xmin=1000")
        run("edit", folder, SPA, "peak", "remove", "1656.6")
        new = self.ask(api, "/api/spectrum", file=file)
        self.assertEqual((new["title"], new["xlim"]), ("Crude", [4000, 1000]))
        self.assertEqual(len(new["peaks"]), len(old["peaks"]) - 1)
        self.assertNotEqual(new["revision"], old["revision"])


class Spectrum(Folder):
    def test_it_is_the_previews_own_object(self):
        folder = organized(self.tmp)
        run("edit", folder, SPA, "set", "process.baseline=asls", "process.smooth=9")
        api = gui_api.Api(folder)
        drawn = [s for s in self.ask(api, "/api/folder")["spectra"] if not s["note"]]
        self.assertEqual({s["kind"] for s in drawn}, {"ir", "uvvis", "gc"})
        for item in drawn:
            with self.subTest(file=item["file"]):
                told = self.ask(api, "/api/spectrum", file=item["file"])
                shown = json.loads(run("preview", folder / item["file"], "--json", "--points"))
                self.assertEqual({k: told[k] for k in shown if k != "file"},
                                 {k: v for k, v in shown.items() if k != "file"})
                self.assertEqual((told["file"], told["title"]), (item["file"], item["title"]))
                json.dumps(told, allow_nan=False)
        corrected = self.ask(api, "/api/spectrum", file=f"SPA/{SPA}")
        self.assertEqual(corrected["cleanup"]["steps"], {
            "baseline": {"method": "asls", "lam": 1e6, "p": 0.01}, "smooth": {"window": 9, "order": 3}, "depth_warn": 0.02})
        self.assertTrue(corrected["cleanup"]["said"])
        self.assertIsNone(self.ask(api, "/api/spectrum", file="uv/uvvis.vspd")["cleanup"])
        self.assertNotEqual(corrected["trace"]["raw"], corrected["trace"]["corrected"])

    def test_the_command_shows_the_same_when_typed(self):
        lab(self.tmp, SPA)
        here = os.getcwd()
        os.chdir(self.tmp)
        self.addCleanup(os.chdir, here)
        told = self.ask(gui_api.Api("my lab"), "/api/spectrum", file=f"SPA/{SPA}")
        if os.name != "nt":
            self.assertEqual(told["command"], f"irspec preview 'my lab/{SPA}'")    # where it is now
        import shlex
        words = shlex.split(told["command"].replace("\\", "/"))
        self.assertEqual(json.loads(run(*words[1:], "--json"))["peaks"], told["peaks"])

    def test_the_limits_are_the_ones_a_person_sets(self):
        folder = organized(self.tmp, SPA)
        run("edit", folder, SPA, "set", "ymin=20", "ymax=105")
        told = self.ask(gui_api.Api(folder), "/api/spectrum", file=f"SPA/{SPA}")
        for got, wanted in zip(told["limits"], (20, 105)):
            self.assertAlmostEqual(got, wanted)
        for kind in kinds.all_kinds():
            for got, wanted in zip(layout.unpadded(layout.ylimits([1, 7], None, None, kind), kind), (1, 7)):
                self.assertAlmostEqual(got, wanted)

    def test_a_part_in_view_can_become_the_range(self):
        """What "Use zoom" in the page counts on: the limits lie in the frame at the same fractions
        whatever the range, and a crop of x can move an automatic y axis."""
        for name, x, y in ((SPA, (700, 1500), (40, 90)), ("uvvis.vspd", (300, 400), (0.5, 2)),
                           ("gc_lab4.RAW", (2, 4), (7e5, 9e5))):
            with self.subTest(name=name):
                folder = organized(Path(tempfile.mkdtemp(dir=self.tmp)), name)
                api = gui_api.Api(folder)
                file = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))[0]["file"]
                whole = self.ask(api, "/api/spectrum", file=file)
                run("edit", folder, file, "set", f"xmin={x[0]}", f"xmax={x[1]}")
                self.assertNotEqual(self.ask(api, "/api/spectrum", file=file)["ylim"], whole["ylim"])
                low, high = whole["ylim"]                       # the part in view, y as the frame shows it
                wanted = [y[0] + (v - low) / (high - low) * (y[1] - y[0]) for v in whole["limits"]]
                run("edit", folder, file, "set", f"ymin={wanted[0]!r}", f"ymax={wanted[1]!r}")
                for got, seen in zip(self.ask(api, "/api/spectrum", file=file)["ylim"], y):
                    self.assertAlmostEqual(got / seen, 1)

    def test_gc_names_go_with_their_peaks(self):
        folder = organized(self.tmp, "gc_lab4.RAW")
        manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
        manifest[0].update(compounds="3.02=Ethanol,5.30", solvent="3.30=Acetone")
        (folder / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        told = self.ask(gui_api.Api(folder), "/api/spectrum", file="gc/gc_lab4.RAW")
        self.assertEqual([(round(x, 1), n) for (x, _), n in zip(told["peaks"], told["names"])],
                         [(3.0, "Ethanol"), (3.3, "Acetone"), (5.3, "")])
        self.assertEqual(len(told["names"]), len(told["peaks"]))

    def test_only_files_of_the_list(self):
        folder = lab(self.tmp, SPA)
        shutil.copy(DATA / SPA, Path(self.tmp) / "secret.SPA")
        api = gui_api.Api(folder)
        for name in ("", "../secret.SPA", "SPA/../../secret.SPA", str(Path(self.tmp) / "secret.SPA"), SPA):
            with self.subTest(name=name):
                self.assertEqual(api.handle("/api/spectrum", {"file": name})[0], 404)
        self.assertEqual(api.handle("/api/spectrum", {})[0], 404)

    def test_a_calibration_has_no_plot(self):
        api = gui_api.Api(lab(self.tmp, "quant_510nm.vqud"))
        item, = self.ask(api, "/api/folder")["spectra"]
        self.assertIn("calibration", item["note"])
        self.assertEqual(self.refused(api, "/api/spectrum", file=item["file"]), (422, item["note"]))

    def test_a_picture_shows_once_a_session_has_read_it(self):
        folder = lab(self.tmp, SPA)
        (folder / "img").mkdir()
        (folder / "img" / "plot.gif").write_bytes(b"GIF89a")
        api = gui_api.Api(folder)
        note = {s["file"]: s["note"] for s in self.ask(api, "/api/folder")["spectra"]}["img/plot.gif"]
        self.assertIn("not been read", note)
        self.assertEqual(self.refused(api, "/api/spectrum", file="img/plot.gif")[0], 422)
        (folder / "plain").mkdir()
        shutil.copy(DATA / "golden_plain.csv", folder / "plain" / "plot.csv")
        told = self.ask(api, "/api/spectrum", file="img/plot.gif")
        self.assertIsNone(told["command"])
        self.assertGreater(len(told["trace"]["x"]), 1000)
        self.assertGreater(len(told["peaks"]), 5)

    def test_a_file_that_cannot_be_read_is_one_answer(self):
        folder = lab(self.tmp, SPA)
        (folder / "broken.jdx").write_text("nothing", encoding="utf-8")
        api = gui_api.Api(folder)
        self.assertEqual(len(self.ask(api, "/api/folder")["spectra"]), 2)
        self.assertEqual(self.refused(api, "/api/spectrum", file="jdx/broken.jdx")[0], 422)
        self.ask(api, "/api/spectrum", file=f"SPA/{SPA}")

    def test_a_fault_is_an_answer_and_is_said_on_the_terminal(self):
        api, err = gui_api.Api(lab(self.tmp, SPA)), io.StringIO()
        with mock.patch.object(session, "plan_folder", side_effect=KeyError("lost")), \
                contextlib.redirect_stderr(err):
            self.assertEqual(self.refused(api, "/api/folder")[0], 500)
        self.assertIn("KeyError", err.getvalue())


class Lab(Folder):
    """A sorted folder with an open window."""

    def setUp(self):
        super().setUp()
        self.folder = organized(self.tmp, SPA, "phenacetin_T.jdx", "uvvis.vspd")
        self.api, self.file = gui_api.Api(self.folder), f"SPA/{SPA}"

    @property
    def text(self):
        return (self.folder / "manifest.json").read_bytes()

    def post(self, path, api=None, **asked):
        api = api or self.api
        return api.change(path, {"revision": api.revision(), **asked})

    def made(self, *words, **asked):
        status, answer = self.post("/api/edit", words=[self.file, *words], **asked)
        self.assertEqual(status, 200, answer)
        return answer


class Changing(Lab):
    """A change made in the window is the one the command makes, and nothing else is ever lost."""

    def test_it_writes_what_the_command_writes(self):
        import shlex
        other = Path(self.tmp) / "other"
        for words in (("set", "title=Crude, 50% <b>"), ("set", "xmin=700", "xmax=3900.5"), ("unset", "xmin"),
                      ("peak", "add", "1720"), ("peak", "move", "1656.6", "--to", "1650"),
                      ("peak", "remove", "3253"), ("peak", "auto", "--count", "12", "--prominence", "4"),
                      ("peak", "auto", "--count", "default"), ("peak", "clear")):
            with self.subTest(words=words):
                shutil.copytree(self.folder, other)
                answer = self.made(*words)
                told = json.loads(run("edit", other, self.file, *words, "--json"))
                self.assertEqual(self.text, (other / "manifest.json").read_bytes())
                self.assertEqual(answer["changes"], told["changes"])
                self.assertTrue(told["changes"])
                self.assertEqual(answer["spectrum"], self.ask(self.api, "/api/spectrum", file=self.file))
                self.assertEqual(answer["folder"], self.ask(self.api, "/api/folder"))
                shutil.rmtree(other)
                if os.name != "nt":
                    self.assertEqual(shlex.split(answer["command"]), ["irspec", "edit", str(self.folder), self.file, *words])

    def test_undo_and_redo_give_the_file_back_byte_for_byte(self):
        texts = [self.text]
        for words in (("set", "title=One"), ("peak", "remove", "3253"), ("set", "ymin=20")):
            self.made(*words)
            texts.append(self.text)
        self.made("set", "title=One")                                 # changes nothing: no step
        for wanted in texts[-2::-1]:
            status, answer = self.post("/api/undo")
            self.assertEqual((status, answer["file"], self.text), (200, self.file, wanted))
        self.assertEqual(self.post("/api/undo")[0], 409)
        self.assertIsNone(answer["folder"]["undo"])
        for wanted in texts[1:]:
            status, answer = self.post("/api/redo")
            self.assertEqual((status, self.text), (200, wanted))
        self.assertIn("ymin=20", answer["folder"]["undo"])
        self.post("/api/undo")
        self.made("set", "title=Two")                                 # a new change ends what could be redone
        self.assertIsNotNone(self.ask(self.api, "/api/folder")["undo"])
        self.assertEqual(self.post("/api/redo")[0], 409)
        self.assertEqual((self.post("/api/undo")[0], self.text), (200, texts[-2]))

    def test_a_change_from_outside_is_never_written_over(self):
        self.made("set", "title=Mine")
        seen = self.api.revision()
        run("edit", self.folder, SPA, "set", "ymax=110")
        theirs = self.text
        for path, asked in (("/api/edit", {"words": [self.file, "set", "title=Again"]}), ("/api/undo", {}),
                            ("/api/redo", {})):
            with self.subTest(path=path):
                status, answer = self.api.change(path, {"revision": seen, **asked})
                self.assertEqual((status, self.text), (409, theirs))
                self.assertIn("another program", answer["error"])
        self.assertEqual(self.api.change("/api/edit", {"words": [self.file, "set", "title=x"]})[0], 409)   # none given
        self.assertIsNone(self.ask(self.api, "/api/folder")["undo"])  # undo would take their change back too
        self.assertEqual((self.post("/api/undo")[0], self.text), (409, theirs))
        self.made("set", "title=Again")
        self.assertIn(b'"ymax": 110', self.text)

    def test_a_change_in_the_last_moment_is_kept_too(self):
        read, theirs = edit.read_manifest, self.text.replace(b"PHENACETIN_CRUDE_LR1-2\",", b"Theirs\",")
        calls = []

        def reading(folder):
            calls.append(folder)
            if len(calls) == 3:                                       # after the edit has read it, before it writes
                (self.folder / "manifest.json").write_bytes(theirs)
            return read(folder)
        with mock.patch.object(edit, "read_manifest", reading):
            status, answer = self.post("/api/edit", words=[self.file, "set", "title=Mine"])
        self.assertEqual((status, self.text), (422, theirs), answer)

    def test_what_cannot_be_drawn_is_taken_back(self):
        before, uv = self.text, "uv/uvvis.vspd"
        status, answer = self.post("/api/edit", words=[uv, "set", "xmin=5000"])
        self.assertEqual((status, self.text), (422, before))
        self.assertIn("Nothing was changed", answer["error"])
        self.assertIsNone(self.ask(self.api, "/api/folder")["undo"])

    def test_only_the_changes_of_the_page(self):
        before = tree(self.folder)
        for words in (None, [], [self.file], "SPA set x=1", [self.file, "remove"], [self.file, "move", "--to", "1"],
                      [self.file, "set", 5], ["show", self.file], [self.file, "set", "title=x", "--build", "none"],
                      [self.file, "set", "title=x", "--bui", "none"], [self.file, "peak", "add", "--json", "1720"],
                      [self.file, "set", "title=x", "--help"], [self.file, "set", "title=x", "--to", "3"],
                      [self.file, "peak", "auto", "--none"], [self.file, "set", "file=x"], [self.file, "peak", "add", "nine"],
                      ["../x.SPA", "set", "title=x"], [SPA, "set", "title=x"], ["", "set", "title=x"]):
            with self.subTest(words=words), contextlib.redirect_stderr(io.StringIO()):
                status, answer = self.post("/api/edit", words=words)
                self.assertIn(status, (400, 404, 422), answer)
                self.assertTrue(answer["error"])
        self.assertEqual(tree(self.folder), before)
        self.assertEqual(self.post("/api/remove")[0], 404)

    def test_loose_files_are_sorted_only_when_that_was_agreed(self):
        loose = Path(self.tmp) / "loose"
        loose.mkdir()
        for name in (SPA, "phenacetin_quantir.jdx", "gc_lab4.RAW"):      # the second cannot be drawn: no peak_a
            shutil.copy(DATA / name, loose / name)
        (loose / "notes.txt").write_text("mine", encoding="utf-8")
        api, before = gui_api.Api(loose), tree(loose)
        told = self.ask(api, "/api/folder")
        self.assertEqual(told["setup"]["moves"], [("SPA", [SPA]), ("gc", ["gc_lab4.RAW"]),
                                                  ("jdx", ["phenacetin_quantir.jdx"]), ("other", ["notes.txt"])])
        self.assertTrue(told["setup"]["command"].endswith("--setup"))
        self.assertTrue(told["setup"]["back"].endswith("--unsort"))
        self.assertEqual({s["listed"] for s in told["spectra"]}, {False})
        words = [self.file, "set", "title=Mine"]
        for given in ({}, {"file_first": "yes"}):
            self.assertEqual((self.post("/api/edit", api, words=words, **given)[0], tree(loose)), (409, before))
        with contextlib.redirect_stderr(io.StringIO()):
            status, answer = self.post("/api/edit", api, words=words, file_first=True)
        self.assertEqual((status, answer["spectrum"]["title"]), (200, "Mine"))
        self.assertEqual({s["listed"] for s in answer["folder"]["spectra"]}, {True})
        self.assertEqual(sorted(p.name for p in loose.iterdir()),
                         [".irspec-sorted.json", "SPA", "gc", "jdx", "manifest.json", "other"])
        self.assertEqual((loose / "SPA" / SPA).read_bytes(), (DATA / SPA).read_bytes())
        done = [found[:2] for found in tree(loose)]
        self.post("/api/undo", api)
        self.assertEqual(self.ask(api, "/api/spectrum", file=self.file)["title"], "PHENACETIN_CRUDE_LR1-2")
        told = self.ask(api, "/api/folder")
        self.assertTrue(told["undo"].endswith("--setup"))
        status, answer = self.post("/api/undo", api)                     # sorting is a change of its own
        self.assertEqual((status, answer["notice"], answer["folder"]["undo"]), (200, None, None))
        self.assertEqual(tree(loose), before)
        self.assertEqual({s["listed"] for s in answer["folder"]["spectra"]}, {False})
        with contextlib.redirect_stderr(io.StringIO()):
            self.post("/api/redo", api)
        self.post("/api/redo", api)
        self.assertEqual([found[:2] for found in tree(loose)], done)
        for _ in range(2):
            self.post("/api/undo", api)
        shutil.copy(DATA / "uvvis.vspd", loose / "uvvis.vspd")            # sorted by the redo, so put back with the rest
        before = [found[:2] for found in tree(loose)]
        with contextlib.redirect_stderr(io.StringIO()):
            self.post("/api/redo", api)
        self.assertTrue((loose / "uv" / "uvvis.vspd").exists())
        self.post("/api/undo", api)
        self.assertEqual([found[:2] for found in tree(loose)], before)

    def test_undo_puts_back_only_what_this_window_sorted(self):
        loose = Path(self.tmp) / "loose"
        loose.mkdir()
        shutil.copy(DATA / SPA, loose / SPA)
        run("session", loose, "--setup")
        for name in ("gc_lab4.RAW", "phenacetin_T.jdx"):
            shutil.copy(DATA / name, loose / name)
        api, text = gui_api.Api(loose), (loose / "manifest.json").read_bytes()
        with contextlib.redirect_stderr(io.StringIO()):
            self.post("/api/edit", api, words=["gc/gc_lab4.RAW", "set", "title=Run"], file_first=True)
        self.post("/api/undo", api)
        (loose / "gc_lab4.RAW").write_text("another", encoding="utf-8")
        status, answer = self.post("/api/undo", api)
        self.assertEqual(status, 200, answer)
        self.assertIn("gc/gc_lab4.RAW stays", answer["notice"])
        self.assertEqual((loose / "manifest.json").read_bytes(), text)
        self.assertTrue((loose / "SPA" / SPA).exists() and (loose / "phenacetin_T.jdx").exists())
        self.assertEqual((loose / "gc_lab4.RAW").read_text(encoding="utf-8"), "another")

    def test_a_new_file_in_its_folder_needs_no_question(self):
        shutil.copy(DATA / "gc_lab4.RAW", self.folder / "gc_lab4.RAW")
        (self.folder / "gc").mkdir()
        (self.folder / "gc_lab4.RAW").rename(self.folder / "gc" / "gc_lab4.RAW")
        old = self.text
        with contextlib.redirect_stderr(io.StringIO()):
            status, answer = self.post("/api/edit", words=["gc/gc_lab4.RAW", "set", "title=Run 1"])
        self.assertEqual(status, 200, answer)
        self.assertEqual(json.loads(self.text)[-1]["title"], "Run 1")
        self.post("/api/undo")
        self.assertEqual(self.text, old)

    def test_a_reference_is_edited_before_any_session_has_run(self):
        loose = Path(self.tmp) / "loose"
        loose.mkdir()
        shutil.copy(DATA / "phenacetin_T.jdx", loose / "62-44-2-IR.jdx")
        run("session", loose, "--setup")
        answer = self.post("/api/edit", gui_api.Api(loose), words=["jdx/62-44-2-IR.jdx", "peak", "remove", "3253"])[1]
        self.assertEqual(len(answer["spectrum"]["peaks"]), 30)
        self.assertEqual(sorted(p.name for p in loose.iterdir()), [".irspec-sorted.json", "jdx", "manifest.json"])

    def test_the_picker_says_what_it_would_find(self):
        run("edit", self.folder, SPA, "set", "process.baseline=asls")
        run("edit", self.folder, SPA, "peak", "auto")
        for file in (self.file, "jdx/62-44-2-IR.jdx"):
            self.file = file
            picker = self.ask(self.api, "/api/spectrum", file=file)["picker"]
            self.assertEqual((picker["automatic"], picker["own"], picker["count"]), (True, [], None))
            for count in (1, 7, len(picker["found"])):                # what the slider shows is what it saves
                told = self.made("peak", "auto", "--count", str(count))["spectrum"]
                self.assertEqual([x for x, _ in told["peaks"]], sorted(picker["found"][:count]))
                self.assertEqual((told["picker"]["found"], told["picker"]["automatic"]), (picker["found"], True))
            gone = str(told["peaks"][0][0])
            self.assertFalse(self.made("peak", "remove", gone)["spectrum"]["picker"]["automatic"])
        self.assertIsNone(self.ask(self.api, "/api/spectrum", file="uv/uvvis.vspd")["picker"])


class CleaningUp(Lab):
    TRIES = (("set", "process.baseline=asls"), ("set", "process.baseline=asls", "process.baseline.lam=3e7"),
             ("set", "process.smooth=9"), ("set", "process.despike=on"), ("set", "process.baseline=offset"),
             ("set", "process.baseline=anchors", "process.baseline.anchors=3800,2600,1825"), ("unset", "process"))

    def test_a_try_shows_what_saving_gives_and_writes_nothing(self):
        for start in ((), ("peak", "auto"), ("set", "process.smooth=15")):       # picked, stored and corrected already
            if start:
                self.made(*start)
            for words in self.TRIES:
                with self.subTest(start=start, words=words):
                    before, was = tree(self.folder), self.ask(self.api, "/api/spectrum", file=self.file)
                    status, tried = self.post("/api/try", words=[self.file, *words])
                    self.assertEqual(self.ask(self.api, "/api/spectrum", file=self.file), was)
                    self.assertEqual((status, tree(self.folder)), (200, before), tried)
                    saved = self.made(*words)["spectrum"]
                    self.assertEqual({k: v for k, v in tried["spectrum"].items() if k != "revision"},
                                     {k: v for k, v in saved.items() if k != "revision"})
                    self.post("/api/undo")

    def test_a_loose_file_can_be_tried_before_it_is_sorted(self):
        loose = Path(self.tmp) / "loose"
        loose.mkdir()
        shutil.copy(DATA / SPA, loose / SPA)
        before = tree(loose)
        status, tried = self.post("/api/try", gui_api.Api(loose), words=[self.file, "set", "process.baseline=asls"])
        self.assertEqual((status, tree(loose)), (200, before))
        self.assertIsNotNone(tried["spectrum"]["trace"]["corrected"])

    def test_only_corrections_can_be_tried(self):
        for words in (None, [self.file], [self.file, "set"], [self.file, "set", "title=x"], [self.file, "peak", "clear"],
                      [self.file, "set", "process.smooth=9", "ymin=3"], [self.file, "set", "process.smooth=8"],
                      [self.file, "set", "process.none=1"], ["../x", "set", "process.smooth=9"],
                      ["uv/uvvis.vspd", "set", "process.smooth=9"], [self.file, "set", "process.baseline=anchors"]):
            with self.subTest(words=words):
                self.assertIn(self.post("/api/try", words=words)[0], (400, 404, 422))
        status, _ = self.api.change("/api/try", {"words": [self.file, "set", "process.smooth=9"], "revision": "old"})
        self.assertEqual(status, 409)

    def test_the_points_to_begin_with_make_a_baseline(self):
        for file in (self.file, "jdx/62-44-2-IR.jdx"):
            points = self.ask(self.api, "/api/spectrum", file=file)["cleanup"]["points"]
            self.assertEqual(points, [3800, 2600, 1825])
        self.assertEqual(processing.suggested_anchors([650, 2700]), [2600, 1825])

    def test_warnings_in_plain_words(self):
        band = {"wavenumber": 3253.3, "raw_depth": .06, "processed_depth": .01, "change": -.05}
        def said(record=(), **warning):
            return processing.plain_words({"new_minima": 2, "corrected_max": 103.96, **dict(record), "warnings": [{"text": "T", **warning}]})[0]
        self.assertEqual(said(id="IR_NEW_MINIMA"), "2 new dips came up. Check them against the original.")
        self.assertEqual(said({"new_minima": 1}, id="IR_NEW_MINIMA"), "1 new dip came up. Check it against the original.")
        self.assertIn("The band at 3253 became shallower.", said(id="IR_BAND_DEPTH_CHANGE", bands=[band]))
        self.assertIn("became deeper.", said(id="IR_BAND_DEPTH_CHANGE", bands=[{**band, "change": .05}]))
        self.assertIn("2 bands became deeper or shallower: 3253 and 3253.", said(id="IR_BAND_DEPTH_CHANGE", bands=[band] * 2))
        self.assertIn("4 bands became deeper or shallower, most of all 3253, 3253 and 3253.",
                      said(id="IR_BAND_DEPTH_CHANGE", bands=[band] * 4))
        self.assertIn("up to 104 %T", said(id="IR_WORSE_OVERSHOOT"))
        self.assertIn("between 3900 and 3700", said(id="IR_WINDOW_BAND", window=[3900., 3700.]))
        self.assertEqual(said(id="IR_SOMETHING_NEW"), "T")
        source = (ROOT / "src" / "irspec" / "processing.py").read_text(encoding="utf-8")
        for name in set(re.findall(r'"id": "(IR_\w+)"', source)):          # a new warning needs its plain words
            self.assertIn(f'w["id"] == "{name}"', source)

    def test_stored_peaks_that_stayed_are_told_with_a_number(self):
        self.made("peak", "auto")
        self.assertFalse(any("Pick again" in s for s in self.made("set", "title=x")["spectrum"]["cleanup"]["said"]))
        told = self.made("set", "process.smooth=31")["spectrum"]
        found = len(told["picker"]["found"])
        self.assertIn(f"Pick again would now give {found}.", told["cleanup"]["said"][-1])
        again = self.made("peak", "auto")["spectrum"]
        self.assertEqual(len(again["peaks"]), found)
        self.assertFalse(any("Pick again" in s for s in again["cleanup"]["said"]))


MPL = importlib.util.find_spec("matplotlib") is not None


class Exporting(Folder):
    """The Figure tab and Export: commands that run beside the page."""

    def api(self, *names):
        api = gui_api.Api(organized(self.tmp, *(names or ("uvvis.vspd", "gc_lab4.RAW"))))
        self.addCleanup(api.close)
        return api

    def post(self, api, path, status=200, **asked):
        got, answer = api.change(path, asked)
        self.assertEqual(got, status, answer)
        return answer

    def ended(self, api, answer):
        for _ in range(600):
            if answer["state"] != "running":
                return answer
            time.sleep(0.05)
            answer = self.ask(api, "/api/job", id=answer["id"])
        self.fail("it does not end")

    def with_tex(self, api):
        """As where TeX is installed: writing the source needs no program, but it is offered only there."""
        patch = mock.patch.object(api, "drawers", [{"id": "tex", "name": "TeX", "formats": ["pdf", "source"], "shows": True}])
        patch.start()
        self.addCleanup(patch.stop)
        return api

    def export(self, api, **asked):
        return self.post(api, "/api/export", **{"by": "tex", "formats": ["source"], "file": "uv/uvvis.vspd",
                                                "revision": api.revision(), **asked})

    def command(self, api, *calls):
        """Every command of the next exports is one of `calls` instead: a function, given the words."""
        calls = iter(calls)
        return mock.patch.object(gui_jobs.Job, "_call", lambda job, words: next(calls)(words))

    @staticmethod
    def session(api, then=lambda: None):
        """A stand-in for a session that saves the manifest with a key more."""
        def call(words):
            entries = json.loads((Path(api.folder) / "manifest.json").read_text(encoding="utf-8"))
            session._io.save_manifest(api.folder, [{**e, "name": "of_session"} for e in entries])
            time.sleep(0)
            then()
            return 0, json.dumps({"outputs": {"pdf": None, "pictures": [], "markdown": "a.md", "tex": None}}), ""
        return call

    @unittest.skipUnless(MPL, "matplotlib not installed")
    def test_a_figure_is_drawn_once_and_leaves_the_folder_alone(self):
        api = self.api()
        before = tree(api.folder)
        first = self.post(api, "/api/figure", file="uv/uvvis.vspd", by="matplotlib")
        self.assertEqual(first["command"], f"irspec plot {gui_api.command_line([api.given])} --only uv/uvvis.vspd --backend matplotlib")
        done = self.ended(api, first)
        self.assertEqual((done["state"], done["files"]), ("done", [{"name": "uvvis.svg", "opens": True}]))
        path = api.made({"id": done["id"], "n": "0"})
        self.assertIn("<svg", Path(path).read_text(encoding="utf-8")[:800])
        self.assertEqual(tree(api.folder), before)
        again = self.post(api, "/api/figure", file="uv/uvvis.vspd", by="matplotlib")
        self.assertEqual((again["id"], again["state"]), (done["id"], "done"))
        self.post(api, "/api/edit", words=["uv/uvvis.vspd", "set", "title=New"], revision=api.revision())
        other = self.post(api, "/api/figure", file="uv/uvvis.vspd", by="matplotlib")
        self.assertNotEqual(other["id"], done["id"])
        self.assertEqual(self.post(api, "/api/stop", id=other["id"])["state"], "stopped")
        api.close()
        self.assertFalse(os.path.exists(path))

    def test_the_commands_an_export_stands_for(self):
        api = self.api()
        d, only = gui_api.command_line([api.given]), "--only uv/uvvis.vspd"
        every = [{**x, "formats": [*gui_api.mpl.FORMATS, "source"]} for x in ({"id": "tex", "name": "TeX"}, {"id": "r", "name": "R"})]
        with mock.patch.object(api, "drawers", every):
            for asked, commands, into in (
                    ({"formats": ["pdf"]}, [f"irspec plot {d} {only} --backend tex --formats pdf"], "my lab/figures/"),
                    ({"formats": ["png", "source"], "dpi": 600},
                     [f"irspec plot {d} {only} --backend tex --formats png,source --dpi 600"], "my lab/figures/"),
                    ({"by": "r", "formats": ["svg"], "dpi": 0}, [f"irspec plot {d} {only} --backend r --formats svg"], "my lab/figures/r/"),
                    ({"all": True, "formats": ["pdf"]}, [f"irspec session {d} --build latex"], "my lab/"),
                    ({"all": True, "formats": ["pdf", "tiff"]}, [f"irspec session {d} --build latex --formats tiff --dpi 300"], "my lab/"),
                    ({"all": True, "by": "r", "formats": ["png"]},
                     [f"irspec session {d} --build none", f"irspec plot {d} --backend r --formats png --dpi 300"], "my lab/figures/r/")):
                with self.subTest(asked=asked):
                    before = tree(api.folder)
                    self.assertEqual(self.export(api, only_say=True, **asked), {"commands": commands, "into": into})
                    self.assertEqual(tree(api.folder), before)

    def test_a_file_on_another_drive_goes_by_its_name(self):
        """On Windows the temporary folder can be on another drive than the spectra."""
        api = self.api("uvvis.vspd")
        with mock.patch.object(gui_api.os.path, "relpath", side_effect=ValueError("path is on mount 'C:', start on mount 'D:'")):
            self.assertEqual(api._name(os.path.join(self.tmp, "uvvis.svg")), "uvvis.svg")

    def test_what_cannot_be_exported(self):
        api = self.with_tex(self.api("uvvis.vspd", "quant_510nm.vqud"))
        for status, asked in ((400, {"by": "word"}), (400, {"formats": "pdf"}), (400, {"formats": ["docx"]}), (422, {"formats": []}),
                              (404, {"file": "../x"}), (404, {"file": None}), (422, {"file": "uv/quant_510nm.vqud"}),
                              (409, {"revision": "old"})):
            with self.subTest(asked=asked):
                self.post(api, "/api/export", status, **{"by": "tex", "formats": ["source"], "file": "uv/uvvis.vspd",
                                                         "revision": api.revision(), **asked})
        with mock.patch.object(api, "drawers", [{"id": "r", "name": "R", "formats": ["png"], "shows": False}]):
            self.post(api, "/api/export", 422, by="r", formats=["png"], dpi=0, file="uv/uvvis.vspd", revision=api.revision())
            self.post(api, "/api/figure", 422, by="r", file="uv/uvvis.vspd")
        self.assertFalse((Path(api.folder) / "figures").exists())
        self.refused(api, "/api/job", id="none")
        self.assertIsNone(api.made({"id": "none"}))

    def test_one_spectrum_is_written_by_the_command_itself(self):
        api = self.with_tex(self.api())
        text = api._text()
        done = self.ended(api, self.export(api))
        self.assertEqual((done["state"], done["error"]), ("done", None))
        self.assertEqual(done["files"], [{"name": "figures/uvvis_source", "opens": False}])
        self.assertIsNone(api.made({"id": done["id"], "n": "0"}))              # a folder is not sent
        self.assertTrue((Path(api.folder) / "figures/uvvis_source/uvvis.tex").is_file())
        self.assertEqual(api._text(), text)

    def test_the_whole_folder_and_undo_goes_on(self):
        api = self.api()
        title = self.ask(api, "/api/spectrum", file="uv/uvvis.vspd")["title"]
        for name in ("One", "Two"):
            self.post(api, "/api/edit", words=["uv/uvvis.vspd", "set", f"title={name}"], revision=api.revision())
        self.post(api, "/api/undo", revision=api.revision())
        both = [{"id": "matplotlib", "name": "Python", "formats": ["png"], "shows": True}]
        with mock.patch.object(api, "drawers", both), self.command(api, self.session(api), lambda words: (0, "font\nwrote /x/a.png\n", "")):
            job = self.export(api, all=True, by="matplotlib", formats=["png"])
            self.assertEqual([f["name"] for f in self.ended(api, job)["files"]], ["a.md", "a.png"])
        self.assertIn("of_session", api._text())
        folder = self.ask(api, "/api/folder")
        self.assertTrue(folder["undo"].endswith("title=One"))
        self.assertTrue(folder["redo"].endswith("title=Two"))
        self.assertEqual(self.post(api, "/api/redo", revision=api.revision())["spectrum"]["title"], "Two")
        self.post(api, "/api/undo", revision=api.revision())
        self.assertEqual(self.post(api, "/api/undo", revision=api.revision())["spectrum"]["title"], title)

    def test_a_change_from_outside_during_an_export_ends_undo(self):
        api = self.api()
        self.post(api, "/api/edit", words=["uv/uvvis.vspd", "set", "title=One"], revision=api.revision())
        job = {}

        def outside():
            job["watch"]()                       # the export looks: the session has saved
            run("edit", api.folder, "uv/uvvis.vspd", "set", "title=Theirs")
        start = api._jobs.start

        def started(*args, **calls):
            job["watch"] = calls["watch"]
            return start(*args, **calls)
        with mock.patch.object(api._jobs, "start", started), self.command(api, self.session(api, outside)), \
                mock.patch.object(api, "drawers", [{"id": "tex", "name": "TeX", "formats": ["pdf"]}]):
            self.assertEqual(self.ended(api, self.export(api, all=True, formats=["pdf"]))["state"], "done")
        self.assertIsNone(self.ask(api, "/api/folder")["undo"])
        self.assertIn("Theirs", api._text())

    def test_nothing_changes_the_folder_during_an_export(self):
        api = self.api()
        self.post(api, "/api/edit", words=["uv/uvvis.vspd", "set", "title=One"], revision=api.revision())
        go, words = threading.Event(), ["uv/uvvis.vspd", "set", "title=Two"]
        with mock.patch.object(api, "drawers", [{"id": "tex", "name": "TeX", "formats": ["pdf"]}]), \
                self.command(api, self.session(api, lambda: go.wait(20))):
            job = self.export(api, all=True, formats=["pdf"])
            self.post(api, "/api/edit", 409, words=words, revision=api.revision())
            self.post(api, "/api/undo", 409, revision=api.revision())
            self.assertIsNone(self.ask(api, "/api/folder")["undo"])
            go.set()
            self.ended(api, job)
        self.assertTrue(self.ask(api, "/api/folder")["undo"])
        self.post(api, "/api/edit", words=words, revision=api.revision())

    def test_loose_files_are_sorted_only_when_agreed(self):
        api = gui_api.Api(lab(self.tmp, "uvvis.vspd"))
        self.addCleanup(api.close)
        before = tree(api.folder)
        asked = {"by": "tex", "formats": ["pdf"], "file": "uv/uvvis.vspd", "all": True, "revision": api.revision()}
        with mock.patch.object(api, "drawers", [{"id": "tex", "name": "TeX", "formats": ["pdf"]}]), self.command(api, self.session(api)):
            self.post(api, "/api/export", 409, **asked)
            self.assertEqual(tree(api.folder), before)
            self.ended(api, self.post(api, "/api/export", file_first=True, **asked))
        self.assertTrue((Path(api.folder) / "uv/uvvis.vspd").is_file())
        self.post(api, "/api/undo", revision=api.revision())
        self.assertTrue((Path(api.folder) / "uvvis.vspd").is_file())

    def test_a_session_that_stops_says_why(self):
        api = self.api("uvvis.vspd")
        (Path(api.folder) / "jdx").mkdir(exist_ok=True)
        shutil.copy(DATA / "phenacetin_quantir.jdx", Path(api.folder) / "jdx")
        with mock.patch.object(api, "drawers", [{"id": "r", "name": "R", "formats": ["png"]}]):
            done = self.ended(api, self.export(api, all=True, by="r", formats=["png"]))
        self.assertEqual((done["state"], done["files"]), ("failed", []))
        self.assertTrue(done["error"].startswith("jdx/phenacetin_quantir.jdx is a NIST QUANT-IR"), done["error"])
        self.assertNotIn(self.tmp, done["error"])
        self.post(api, "/api/edit", words=["uv/uvvis.vspd", "set", "title=Goes on"], revision=api.revision())

    def test_two_first_jobs_at_once_share_the_temporary_folder(self):
        jobs, made = gui_jobs.Jobs(), tempfile.TemporaryDirectory
        self.addCleanup(jobs.close)

        waits = iter((0.1, 0.5))                  # the second is still at it when the first has its job

        def slowly(**options):
            time.sleep(next(waits))
            return made(**options)
        started = []
        with mock.patch.object(gui_jobs.tempfile, "TemporaryDirectory", slowly):
            threads = [threading.Thread(target=lambda: started.append(jobs.start([]))) for _ in range(2)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
        self.assertEqual(len({os.path.dirname(job.folder) for job in started}), 1)

    @unittest.skipIf(os.name == "nt", "process groups are POSIX")
    def test_a_figure_two_wait_for_goes_on_when_one_leaves(self):
        api, go_on = self.api(), threading.Event()
        self.addCleanup(go_on.set)

        def slow(words):
            go_on.wait(10)
            return -15, "", ""
        with mock.patch.object(api, "drawers", [{"id": "r", "name": "R", "formats": ["png"], "shows": True}]), \
                self.command(api, slow, slow):
            first, second = (self.post(api, "/api/figure", file="uv/uvvis.vspd", by="r") for _ in range(2))
            self.assertEqual(first["id"], second["id"])
            self.assertEqual(self.post(api, "/api/stop", id=first["id"])["state"], "running")
            self.assertEqual(self.post(api, "/api/stop", id=first["id"])["state"], "stopped")
            third = self.post(api, "/api/figure", file="uv/uvvis.vspd", by="r")
            self.assertEqual((third["id"] != first["id"], third["state"]), (True, "running"))
            go_on.set()
            self.assertEqual(self.ended(api, third)["error"], "irspec plot failed (exit -15)")
            self.assertIsNone(self.ask(api, "/api/job", id=first["id"]).get("error"))   # it did not fail

    def test_a_stopped_command_takes_its_own_with_it(self):
        jobs = gui_jobs.Jobs()
        self.addCleanup(jobs.close)
        job = jobs.start([["session", self.tmp]], hold=True)
        script = Path(self.tmp) / "slow.py"
        script.write_text("import subprocess, sys\np = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])\nprint(p.pid, file=open(sys.argv[1], 'w'), flush=True)\np.wait()\n",
                          encoding="utf-8")
        note, popen = Path(self.tmp) / "pid", subprocess.Popen
        with mock.patch.object(gui_jobs.subprocess, "Popen", lambda words, **o: popen([sys.executable, str(script), str(note)], **o)):
            job.thread.start()
            for _ in range(200):
                if note.exists() and note.read_text().strip():
                    break
                time.sleep(0.05)
            job.stop()
            job.thread.join(10)
        self.assertEqual((job.state, job.thread.is_alive()), ("stopped", False))
        time.sleep(0.2)
        left = int(note.read_text())
        if os.name == "nt":                 # where os.kill(left, 0) would end it
            told = subprocess.run(["tasklist", "/FI", f"PID eq {left}", "/NH", "/FO", "CSV"], capture_output=True).stdout
            self.assertNotIn(f'"{left}"'.encode(), told)
        else:
            with self.assertRaises(ProcessLookupError):
                os.kill(left, 0)

    def test_who_can_draw(self):
        def found(tools, matplotlib=False):
            with mock.patch.object(gui_api.shutil, "which", lambda name: name in tools), \
                    mock.patch.object(gui_api.importlib.util, "find_spec", lambda name: matplotlib or None):
                return {d["id"]: (d["formats"], d["shows"]) for d in gui_api.drawers()}
        five = list(gui_api.mpl.FORMATS)
        self.assertEqual(found(()), {})                              # each is there only when it is installed
        self.assertEqual(found(("pdftocairo", "pdfinfo", "Rscript")), {"r": (five, True)})
        self.assertEqual(found(("lualatex",), True), {"tex": (["pdf", "source"], False), "matplotlib": (five, True)})
        self.assertEqual(found(("lualatex", "pdftocairo", "pdftoppm", "pdfinfo", "mutool")),
                         {"tex": (["pdf", "png", "tiff", "svg", "svg-text", "source"], True)})

    def test_a_picture_of_the_window_is_saved(self):
        api = self.api()
        png, svg = b"\x89PNG\r\n\x1a\nold", b"<?xml version='1.0'?><svg/>"

        def save(data, short=0, **query):
            return api.picture({"file": "uv/uvvis.vspd", "as": "png", **query}, io.BytesIO(data), len(data) + short)
        before, folder = api._text(), Path(api.folder) / "figures" / "window"
        for data, query, name in ((png, {}, "uvvis.png"), (svg, {"as": "svg"}, "uvvis.svg"),
                                  (png, {"part": "250.5-300"}, "uvvis_250.5-300.png"), (png[:-3] + b"new", {}, "uvvis.png")):
            status, answer = save(data, **query)
            self.assertEqual((status, answer["files"]), (200, [{"name": f"figures/window/{name}", "opens": True}]))
            self.assertEqual(Path(api.made({"id": answer["id"]})).read_bytes(), data)
        kept = tree(folder)
        self.assertEqual([k[0] for k in kept], ["uvvis.png", "uvvis.svg", "uvvis_250.5-300.png"])
        for data, query in ((svg, {}), (png, {"as": "svg"}), (png, {"as": "html"}), (png, {"part": "../x"}), (png, {"short": 1}),
                            (png, {"file": "../x"}), (png, {"part": "1-2-3"})):
            self.assertIn(save(data, **query)[0], (400, 404), query)
        self.assertEqual((tree(folder), api._text()), (kept, before))

    def test_the_tex_call_is_the_commands(self):
        api = self.api()
        self.assertEqual(self.ask(api, "/api/call", file="gc/gc_lab4.RAW")["call"],
                         run("plot", api.folder, "--only", "gc/gc_lab4.RAW", "--tex-call"))


class Dropping(Folder):
    def add(self, api, name, data, length=None):
        return api.add(name, io.BytesIO(data), len(data) if length is None else length)

    def test_a_file_is_copied_where_it_belongs_and_never_over_another(self):
        data = (DATA / "phenacetin_T.jdx").read_bytes()
        for folder, place in ((organized(self.tmp, SPA), "jdx/new é.jdx"), (Path(self.tmp) / "loose", "new é.jdx")):
            with self.subTest(place=place):
                folder.mkdir(exist_ok=True)
                api = gui_api.Api(folder)
                self.assertEqual(self.add(api, "new é.jdx", data), (200, {"added": place, "name": "new é.jdx"}))
                self.assertEqual((folder / place).read_bytes(), data)
                self.assertIn("jdx/new é.jdx", [s["file"] for s in self.ask(api, "/api/folder")["spectra"]])
                before = tree(folder)
                self.assertEqual(self.add(api, "new é.jdx", data)[1]["added"], None)
                self.assertEqual(self.add(api, "new é.jdx", data + b" ")[0], 409)
                self.assertEqual(tree(folder), before)

    def test_what_is_not_taken_leaves_nothing_behind(self):
        folder = organized(self.tmp, SPA)
        api, before = gui_api.Api(folder), tree(folder)
        for name in ("", ".", "..", "../x.SPA", "a/b.SPA", "a\\b.SPA", "C:x.SPA", "/x.SPA", "x\0.SPA", ".x.SPA", "x.txt",
                     "x.png", "manifest.json", "x"):
            with self.subTest(name=name):
                self.assertIn(self.add(api, name, b"data")[0], (415, 422))
        self.assertEqual(self.add(api, "short.SPA", b"data", 100)[0], 400)
        self.assertEqual(tree(folder), before)


class Asking(unittest.TestCase):
    """The checks of the server, over a real connection."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.server = gui_server.Server(gui_api.Api(lab(cls.tmp.name, "uvvis.vspd")))
        cls.addClassCleanup(cls.server.server_close)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.addClassCleanup(cls.server.shutdown)
        cls.port = cls.server.server_address[1]
        cls.key = {"Authorization": f"Bearer {cls.server.token}"}

    def ask(self, path, headers=None, method="GET", body=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        self.addCleanup(connection.close)
        connection.request(method, path, body, headers or {})
        response = connection.getresponse()
        return response, response.read()

    def test_this_computer_only(self):
        self.assertEqual(self.server.server_address[0], "127.0.0.1")
        self.assertGreater(len(self.server.token), 30)
        other = gui_server.Server(self.server.api)
        other.server_close()
        self.assertNotEqual(other.token, self.server.token)

    def test_the_address_trades_its_key_for_a_cookie(self):
        response, _ = self.ask("/?t=" + self.server.token)
        self.assertEqual((response.status, response.headers["Location"]), (302, "/"))
        cookie = response.headers["Set-Cookie"]
        for part in ("HttpOnly", "SameSite=Strict", "Path=/"):
            self.assertIn(part, cookie)
        cookie = {"Cookie": cookie.split(";")[0]}
        self.assertIn(b"<title>irspec</title>", self.ask("/", cookie)[1])
        self.assertEqual(json.loads(self.ask("/api/folder", cookie)[1])["name"], "my lab")

    def test_a_picture_travels_as_a_file(self):
        folder, data = Path(self.server.api.folder), b"\x89PNG\r\n\x1a\n"
        self.addCleanup(shutil.rmtree, folder / "figures")
        send = {**self.key, "Content-Type": "application/octet-stream"}
        path = "/api/picture?file=uv/uvvis.vspd&as=png"
        response, body = self.ask(path, send, "POST", data)
        self.assertEqual(response.status, 200, body)
        self.assertEqual(self.ask(f"/made?id={json.loads(body)['id']}", self.key)[1], data)
        self.assertEqual(self.ask(path, {**send, "Content-Type": "image/png"}, "POST", data)[0].status, 415)
        self.assertEqual(self.ask(path, {"Content-Type": "application/octet-stream"}, "POST", data)[0].status, 403)

    def test_a_made_file_is_sent_and_nothing_else(self):
        folder = Path(self.server.api.folder)
        self.addCleanup(shutil.rmtree, folder / "made")
        (folder / "made").mkdir()
        job = mock.Mock(state="done", files=[])
        for name in ("a b\u00e9.svg", "a.pdf", "a.md", "a.html", "gone.png"):
            job.files.append(str(folder / "made" / name))
            if name != "gone.png":
                (folder / "made" / name).write_text(name, encoding="utf-8")
        with mock.patch.object(self.server.api._jobs, "get", {"j": job}.get):
            response, body = self.ask("/made?id=j&n=0", self.key)
            self.assertEqual((response.status, body.decode()), (200, "a b\u00e9.svg"))
            self.assertEqual(response.headers["Content-Type"], "image/svg+xml")
            self.assertEqual(response.headers["Content-Disposition"], "inline; filename*=UTF-8''a%20b%C3%A9.svg")
            self.assertIn("sandbox", response.headers["Content-Security-Policy"])
            self.assertNotIn("script-src", response.headers["Content-Security-Policy"])
            self.assertEqual(self.ask("/made?id=j&n=1", self.key)[0].headers["Content-Type"], "application/pdf")
            self.assertTrue(self.ask("/made?id=j&n=2", self.key)[0].headers["Content-Type"].startswith("text/plain"))
            for bad in ("id=j&n=3", "id=j&n=4", "id=j&n=5", "id=j&n=-1", "id=j&n=x", "id=k", ""):
                self.assertEqual(self.ask("/made?" + bad, self.key)[0].status, 404, bad)
            self.assertEqual(self.ask("/made?id=j&n=0")[0].status, 403)
            job.state = "running"
            self.assertEqual(self.ask("/made?id=j&n=0", self.key)[0].status, 404)

    def test_without_the_key_nothing_is_said(self):
        port = self.port
        for headers in ({}, {"Authorization": "Bearer wrong"}, {"Authorization": "Bearer "},
                        {"Cookie": f"irspec_token_{port}=wrong"}, {"Cookie": "%%%;;="},
                        {"Cookie": f"other={self.server.token}"}):
            for path in ("/", "/gui/app.js", "/api/folder", "/api/none", "/?t=wrong", "/?t="):
                with self.subTest(headers=headers, path=path):
                    response, body = self.ask(path, headers)
                    self.assertEqual(response.status, 403)
                    self.assertNotIn(b"my lab", body)
                    self.assertNotIn("Set-Cookie", response.headers)

    def test_the_key_in_another_address_opens_nothing(self):
        self.assertEqual(self.ask("/api/folder?t=" + self.server.token)[0].status, 403)

    def test_another_sites_name_or_page_is_refused(self):
        for bad in ({"Host": f"evil.example:{self.port}"}, {"Host": "127.0.0.1"}, {"Host": ""},
                    {"Origin": "http://evil.example"}, {"Origin": "null"},
                    {"Origin": f"https://127.0.0.1:{self.port}"}, {"Origin": "http://127.0.0.1:1"}):
            with self.subTest(bad=bad):
                self.assertEqual(self.ask("/api/folder", {**self.key, **bad})[0].status, 403)
        for good in ({"Host": f"localhost:{self.port}"}, {"Origin": f"http://127.0.0.1:{self.port}"}):
            with self.subTest(good=good):
                self.assertEqual(self.ask("/api/folder", {**self.key, **good})[0].status, 200)

    def test_only_get_and_post(self):
        for method in ("PUT", "PATCH", "DELETE", "OPTIONS"):
            with self.subTest(method=method):
                self.assertEqual(self.ask("/api/edit", self.key, method)[0].status, 405)
        self.assertEqual(self.ask("/api/folder", self.key, "POST")[0].status, 405)
        self.assertEqual(self.ask("/api/edit", self.key)[0].status, 404)

    def test_a_change_comes_only_from_the_page(self):
        own, kind = f"http://127.0.0.1:{self.port}", {"Content-Type": "application/json"}
        cookie = {"Cookie": f"{self.server.cookie}={self.server.token}"}
        for path in ("/api/edit", "/api/undo", "/api/redo", "/api/add?name=x.SPA"):
            for headers in (kind, {**cookie, **kind}, {**cookie, **kind, "Origin": "http://evil.example"},
                            {**cookie, **kind, "Origin": "null"}, {**kind, "Origin": own}):
                with self.subTest(path=path, headers=headers):
                    response, _ = self.ask(path, headers, "POST", b"{}")
                    self.assertEqual((response.status, response.headers["Connection"]), (403, "close"))
        self.assertEqual(self.ask("/api/undo", {**cookie, **kind, "Origin": own}, "POST", b"{}")[0].status, 409)

    def test_the_body_of_a_change(self):
        kind = {**self.key, "Content-Type": "application/json"}
        for wanted, headers, body in ((415, self.key, b"{}"), (415, {**kind, "Content-Type": "text/plain"}, b"{}"),
                                      (400, kind, b"{"), (400, kind, b"[]"), (400, kind, b"\xff"), (400, kind, b""),
                                      (411, {**kind, "Transfer-Encoding": "chunked"}, None),
                                      (411, {**kind, "Content-Length": "-1"}, None),
                                      (413, {**kind, "Content-Length": str(10 ** 12)}, None)):
            with self.subTest(wanted=wanted, body=body):
                response, answer = self.ask("/api/undo", headers, "POST", body)
                self.assertEqual((response.status, response.headers["Connection"]), (wanted, "close"), answer)

    def test_a_file_and_a_change_over_one_connection(self):
        folder = Path(self.tmp.name) / "dropped here"
        folder.mkdir()
        with mock.patch.object(self.server, "api", gui_api.Api(folder)), contextlib.redirect_stderr(io.StringIO()):
            connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=20)
            self.addCleanup(connection.close)

            def post(path, kind, body):
                connection.request("POST", path, body, {**self.key, "Content-Type": kind})
                response = connection.getresponse()
                self.assertNotIn("Connection", response.headers)
                return response.status, json.loads(response.read())
            self.assertEqual(post("/api/add?name=a%20b.vspd", "application/octet-stream", (DATA / "uvvis.vspd").read_bytes()),
                             (200, {"added": "a b.vspd", "name": "a b.vspd"}))
            connection.request("GET", "/api/revision", headers=self.key)
            revision = json.loads(connection.getresponse().read())["revision"]
            status, answer = post("/api/edit", "application/json", json.dumps(
                {"words": ["uv/a b.vspd", "set", "title=Ünder 1 µM"], "revision": revision, "file_first": True}))
        self.assertEqual((status, answer["spectrum"]["title"]), (200, "Ünder 1 µM"))
        self.assertEqual((folder / "uv" / "a b.vspd").read_bytes(), (DATA / "uvvis.vspd").read_bytes())

    def test_a_body_is_not_read_and_ends_the_connection(self):
        for headers, body in ((self.key, b"x" * 100), ({**self.key, "Transfer-Encoding": "chunked"}, None)):
            with self.subTest(headers=list(headers)):
                response, _ = self.ask("/api/folder", headers, "GET", body)
                self.assertEqual((response.status, response.headers["Connection"]), (413, "close"))

    def test_only_the_pages_files(self):
        for path in ("/gui/../gui_api.py", "/gui/%2e%2e/gui_api.py", "/fonts/../irspec.sty", "/irspec.R",
                     "/gui/", "/gui", "/gui/none.js", "/etc/passwd"):
            with self.subTest(path=path):
                self.assertEqual(self.ask(path, self.key)[0].status, 404)

    def test_every_answer_carries_the_rules(self):
        for path in ("/", "/gui/app.js", "/api/folder", "/api/none"):
            headers = self.ask(path, self.key)[0].headers
            with self.subTest(path=path):
                self.assertIn("default-src 'none'", headers["Content-Security-Policy"])
                self.assertNotIn("unsafe", headers["Content-Security-Policy"])
                self.assertEqual((headers["X-Content-Type-Options"], headers["Cache-Control"]),
                                 ("nosniff", "no-store"))
                self.assertNotIn("Access-Control-Allow-Origin", headers)

    def test_head_has_no_body(self):
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        self.addCleanup(connection.close)
        size = (PAGE / "index.html").stat().st_size
        for method, length in (("HEAD", 0), ("GET", size)):    # a body after HEAD would spoil the GET
            connection.request(method, "/", headers=self.key)
            response = connection.getresponse()
            self.assertEqual((response.status, len(response.read())), (200, length))
            self.assertEqual(int(response.headers["Content-Length"]), size)

    def test_a_file_name_with_odd_letters(self):
        folder = Path(self.tmp.name) / "odd"
        folder.mkdir()
        shutil.copy(DATA / "uvvis.vspd", folder / "50% & é #1.vspd")
        with mock.patch.object(self.server, "api", gui_api.Api(folder)):
            item, = json.loads(self.ask("/api/folder", self.key)[1])["spectra"]
            from urllib.parse import quote
            answer = json.loads(self.ask("/api/spectrum?file=" + quote(item["file"], safe=""), self.key)[1])
        self.assertEqual(answer["file"], item["file"])


class Page(unittest.TestCase):
    """What the content rules or a missing file would break without a word in Python."""

    def test_everything_it_names_is_served(self):
        served = gui_server.static_files()
        named = set()
        for file in PAGE.iterdir():
            if file.suffix in (".html", ".css", ".js"):
                named |= set(re.findall(r"/(?:gui|fonts)/[\w.-]+", file.read_text(encoding="utf-8")))
        self.assertLessEqual({"/gui/app.js", "/gui/app.css", "/gui/plot.js", "/fonts/STIXTwoText-Regular.ttf"}, named)
        self.assertLessEqual(named, set(served))
        self.assertIn("/", served)

    def test_nothing_from_elsewhere_and_nothing_inline(self):
        html = (PAGE / "index.html").read_text(encoding="utf-8")
        self.assertNotRegex(html, r"<style|\sstyle=|\son\w+=|<script[^>]*>[^<]")
        for file in PAGE.iterdir():
            text = file.read_text(encoding="utf-8").replace("http://www.w3.org/2000/svg", "")
            with self.subTest(file=file.name):
                self.assertNotRegex(text, r"https?://")
        for name in ("app.js", "plot.js"):
            self.assertNotRegex((PAGE / name).read_text(encoding="utf-8"),
                                r"innerHTML|outerHTML|insertAdjacentHTML|document\.write|\beval\(")

    def test_the_pages_kinds_are_irspecs(self):
        groups = re.search(r"const GROUPS = \{(.*?)\}", (PAGE / "app.js").read_text(encoding="utf-8")).group(1)
        self.assertEqual(set(re.findall(r"(\w+):", groups)), {*kinds.REGISTRY, session.CALIBRATION})

    def test_the_package_ships_it(self):
        self.assertIn('"data/gui/*"', (ROOT / "pyproject.toml").read_text(encoding="utf-8"))


class Command(unittest.TestCase):
    def main(self, *argv):
        out, err, code = io.StringIO(), io.StringIO(), 0
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), \
                mock.patch.object(gui_server.Server, "serve_forever", side_effect=KeyboardInterrupt), \
                mock.patch.object(gui.webbrowser, "open") as opened:
            try:
                gui.main([str(a) for a in argv])
            except SystemExit as e:
                code = e.code
        return code, out.getvalue(), err.getvalue(), opened

    def test_it_opens_the_address_it_prints(self):
        with tempfile.TemporaryDirectory() as d:
            code, out, _, opened = self.main(d)
            self.assertEqual(code, 0)
            opened.assert_called_once()
            self.assertIn(opened.call_args[0][0], out)
            opened = self.main(d, "--no-browser")[3]
            opened.assert_not_called()

    def test_refusals(self):
        with tempfile.TemporaryDirectory() as d:
            for argv in ((Path(d) / "none",), (d, "--check-every", "-1"), (d, "--check-every", "nan"),
                         (d, "--check-every", "often"), (d, "--max-file-size", "0"), (d, "--max-file-size", "inf")):
                with self.subTest(argv=argv[1:]):
                    code, out, err, opened = self.main(*argv)
                    self.assertEqual((code, out), (2, ""))
                    self.assertTrue(err)
                    opened.assert_not_called()

    def test_max_file_size_reaches_the_page(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(gui_api.Api(d, 1, 0.5).list({})["max_bytes"], 500000)
            self.assertEqual(gui_api.MAX_FILE, gui.build_parser().parse_args([]).max_file_size)

    def test_check_every_reaches_the_page(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(gui_api.Api(d, 0).list({})["check_every"], 0)
            self.assertEqual(gui_api.Api(d).list({})["check_every"],
                             gui.build_parser().parse_args([]).check_every)

    @unittest.skipIf(os.name == "nt", "Ctrl-C is a POSIX signal here")
    def test_ctrl_c_ends_it_quietly(self):
        with tempfile.TemporaryDirectory() as d:
            env = {**os.environ, "PYTHONPATH": str(ROOT / "src")}
            process = subprocess.Popen([sys.executable, "-m", "irspec", "gui", d, "--no-browser"], env=env,
                                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            try:
                self.assertIn("http://127.0.0.1:", process.stdout.readline())
                process.stdout.readline()
                time.sleep(0.3)               # until it serves
                process.send_signal(signal.SIGINT)
                _, err = process.communicate(timeout=20)
            finally:
                process.kill()
            self.assertEqual((process.returncode, err), (0, ""))

    def test_for_an_app_it_ends_with_its_input(self):
        """What the apps for Mac and Windows rely on: one line of JSON, and no irspec left behind."""
        with tempfile.TemporaryDirectory() as d:
            env = {**os.environ, "PYTHONPATH": str(ROOT / "src")}
            process = subprocess.Popen([sys.executable, "-m", "irspec", "gui", d, "--for-app"], env=env, stdin=subprocess.PIPE,
                                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            try:
                told = json.loads(process.stdout.readline())
                self.assertEqual((os.path.realpath(told["folder"]), told["version"]), (os.path.realpath(d), gui.__version__))
                self.assertTrue(told["url"].startswith("http://127.0.0.1:"))
                time.sleep(0.3)
                self.assertIsNone(process.poll())             # as long as the app holds the other end
                out, err = process.communicate(timeout=20)    # closes it
            finally:
                process.kill()
            self.assertEqual((process.returncode, out, err), (0, "", ""))

    def test_the_page_knows_every_command_of_the_apps(self):
        page = (PAGE / "app.js").read_text(encoding="utf-8")
        known = page[page.index("window.appCommand ="):page.index("window.appSettled =")]
        found = re.findall(r'\bid: "(\w+)"', (ROOT / "gui" / "mac" / "Sources" / "App.swift").read_text(encoding="utf-8"))
        self.assertGreater(len(found), 8)
        for name in found:
            self.assertIn(f'"{name}"', known)

    @unittest.skipIf(os.name == "nt", "Windows has no such signals")
    def test_a_closed_terminal_leaves_nothing_behind(self):
        for sent in (signal.SIGHUP, signal.SIGTERM):
            with self.subTest(sent=sent.name), tempfile.TemporaryDirectory() as d:
                folder, scratch = lab(d, "uvvis.vspd"), Path(d) / "scratch"
                scratch.mkdir()
                env = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "TMPDIR": str(scratch)}
                process = subprocess.Popen([sys.executable, "-m", "irspec", "gui", str(folder), "--no-browser"], env=env,
                                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                try:
                    port, token = re.search(r":(\d+)/\S*?([\w-]{20,})", process.stdout.readline()).groups()
                    connection = http.client.HTTPConnection("127.0.0.1", int(port), timeout=20)
                    connection.request("POST", "/api/picture?file=uv/uvvis.vspd&as=png", b"\x89PNG\r\n\x1a\n",
                                       {"Authorization": f"Bearer {token}", "Content-Type": "application/octet-stream"})
                    response = connection.getresponse()
                    self.assertEqual((response.status, bool(response.read())), (200, True))
                    connection.close()
                    self.assertEqual(len(list(scratch.glob("irspec-gui-*"))), 1)
                    process.send_signal(sent)
                    _, err = process.communicate(timeout=20)
                finally:
                    process.kill()
                self.assertEqual((process.returncode, err, list(scratch.glob("irspec-gui-*"))), (0, "", []))


if __name__ == "__main__":
    unittest.main()
