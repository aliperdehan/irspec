"""Editing the peaks of UV-Vis and GC the way the window does: naming, moving, before a first session."""
import io
import contextlib
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))
from irspec import edit, gui_api  # noqa: E402
from test_single import DATA, run  # noqa: E402


class Peaks(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        for name in ("uvvis.vspd", "gc_lab4.RAW", "PHENACETIN_CRUDE_LR1-2.SPA"):
            shutil.copy(DATA / name, self.dir)
        run("session", self.dir, "--setup")               # only sorted: there is no plain/ yet
        self.assertFalse((self.dir / "plain").exists())

    def edit(self, file, *words):
        self.assertEqual(run("edit", self.dir, file, *words)[0], 0)
        return self.entry(file)

    def entry(self, file):
        return next(e for e in json.loads((self.dir / "manifest.json").read_text(encoding="utf-8")) if file in e["file"])

    def refused(self, file, *words):
        before = (self.dir / "manifest.json").read_bytes()
        err = io.StringIO()
        with contextlib.redirect_stderr(err), self.assertRaises(SystemExit) as stop:
            edit.main([str(self.dir), file, *words])
        self.assertEqual(stop.exception.code, 2)
        self.assertEqual((self.dir / "manifest.json").read_bytes(), before)
        return err.getvalue()

    def spectrum(self, file):
        api = gui_api.Api(self.dir)
        self.addCleanup(api.close)
        status, answer = api.handle("/api/spectrum", {"file": file})
        self.assertEqual(status, 200, answer)
        return answer

    def test_a_gc_name_is_set_changed_and_taken_off(self):
        self.assertEqual(self.edit("gc_lab4", "peak", "add", "9.05=Toluene", "5.3")["compounds"], "9.05=Toluene,5.3")
        self.assertEqual(self.edit("gc_lab4", "peak", "add", "9.05=Xylene")["compounds"], "9.05=Xylene,5.3")
        self.assertEqual(self.edit("gc_lab4", "peak", "add", "9.05")["compounds"], "9.05=Xylene,5.3")
        self.assertEqual(self.edit("gc_lab4", "peak", "add", "9.05=")["compounds"], "9.05,5.3")

    def test_a_comma_in_a_name_is_refused(self):
        self.edit("gc_lab4", "peak", "add", "5.3")
        self.assertIn("comma", self.refused("gc_lab4", "peak", "add", "9.05=1,2-dichlorobenzene"))
        self.assertIn("comma", self.refused("gc_lab4", "set", "compounds=9.05=1,2-dichlorobenzene"))

    def test_gc_keys_are_for_gc(self):
        e = self.edit("gc_lab4", "set", "solvent=3.3=Acetone", "min_prominence=200", "window=0.1")
        self.assertEqual((e["solvent"], e["min_prominence"], e["window"]), ("3.3=Acetone", 200, 0.1))
        self.assertNotIn("solvent", self.edit("gc_lab4", "unset", "solvent", "min_prominence"))
        self.assertIn("GC only", self.refused("uvvis", "set", "solvent=3.3"))
        self.assertIn("GC only", self.refused("PHENACETIN_CRUDE_LR1-2", "unset", "window"))
        self.assertIn("top", self.refused("gc_lab4", "peak", "move", "3.3", "--to", "3.4"))

    def test_asking_for_what_is_shown_changes_no_label(self):
        """What the window sends with the first name: every label, by its time with two decimals."""
        shown = self.spectrum("gc/gc_lab4.RAW")
        self.assertTrue(shown["requests"]["automatic"])
        self.edit("gc_lab4", "peak", "add", *(f"{round(x, 2):g}" for x, _ in shown["peaks"]))
        now = self.spectrum("gc/gc_lab4.RAW")
        self.assertFalse(now["requests"]["automatic"])
        self.assertEqual(now["peaks"], shown["peaks"])

    def test_uvvis_before_a_session_and_move(self):
        file = self.spectrum("uv/uvvis.vspd")
        first = file["peaks"][0]
        self.assertEqual(self.edit("uvvis", "peak", "move", str(first[0]), "--to", "270")["peaks"][0][0], 270)
        x, y = file["trace"]["x"], file["trace"]["raw"]
        moved = self.entry("uvvis")["peaks"][0]
        self.assertAlmostEqual(moved[1] - y[x.index(270)], first[1] - y[x.index(first[0])], 3)
        self.edit("uvvis", "peak", "move", "270", "--to", str(first[0]))
        self.assertAlmostEqual(self.entry("uvvis")["peaks"][0][1], first[1], 3)
        self.assertIn("within 5 nm", self.refused("uvvis", "peak", "move", "400", "--to", "410"))
        self.assertIn("outside the scan", self.refused("uvvis", "peak", "move", str(first[0]), "--to", "5000"))
        self.assertIn("already", self.refused("uvvis", "peak", "move", str(first[0]), "--to", str(file["peaks"][1][0])))


if __name__ == "__main__":
    unittest.main()
