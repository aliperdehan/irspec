"""irspec gui: what the page is told (gui_api), who may ask (gui_server) and the command itself.

The page is looked at in a real browser by hand; here its files are checked for what the server's rules
would silently block, and everything it shows is compared with what the commands print.
"""
import contextlib
import http.client
import io
import json
import os
import re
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
from irspec import cli, edit, gui, gui_api, gui_server, layout, kinds, processing, session  # noqa: E402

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


if __name__ == "__main__":
    unittest.main()
