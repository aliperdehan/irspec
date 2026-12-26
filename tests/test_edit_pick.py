"""irspec edit ... peak move and peak auto --count, and irspec session --setup."""
import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from irspec import cli, edit, spa_peaks  # noqa: E402

DATA = ROOT / "tests" / "data"
SPA = "PHENACETIN_CRUDE_LR1-2.SPA"


def irspec(*argv):
    out, err, code = io.StringIO(), io.StringIO(), 0
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            cli.main([str(a) for a in argv])
        except SystemExit as e:
            code = e.code or 0
    return code, out.getvalue(), err.getvalue()


class Base(unittest.TestCase):
    files = {SPA: SPA}

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name) / "lab"
        self.dir.mkdir()
        for name, called in self.files.items():
            shutil.copy(DATA / name, self.dir / called)

    def manifest(self):
        return json.loads((self.dir / "manifest.json").read_text(encoding="utf-8"))

    def ok(self, *argv):
        code, out, err = irspec(*argv)
        self.assertEqual(code, 0, err)
        return out


class Session(Base):
    def setUp(self):
        super().setUp()
        self.ok("session", self.dir, "--build", "none")

    def peaks(self):
        return dict(self.manifest()[0]["peaks"])

    def peak(self, *words):
        return irspec("edit", self.dir, SPA, "peak", *words)


class Move(Session):
    def test_it_stands_where_it_was_put_and_its_label_keeps_its_distance(self):
        old, entry = self.peaks(), self.manifest()[0]
        x, y, _, _ = edit.load_spectrum(str(self.dir), entry)
        code, out, _ = self.peak("move", "1657", "--to", "1650.04", "--json")
        new, told = self.peaks(), json.loads(out)["changes"]
        self.assertEqual(code, 0)
        self.assertEqual(set(old) ^ set(new), {1656.6, 1650.0})          # no band is looked for near 1650
        at = lambda v: float(y[abs(x - v).argmin()])  # noqa: E731
        self.assertGreater(abs(at(1650) - at(1656.6)), 5)
        self.assertAlmostEqual(new[1650.0] - at(1650), old[1656.6] - at(1656.6), delta=0.7)
        self.assertEqual(told, [{"key": "peak", "old": [1656.6, old[1656.6]], "new": [1650.0, new[1650.0]]}])
        self.assertEqual(list(new), sorted(new))
        before = (self.dir / "manifest.json").read_bytes()
        self.ok("session", self.dir, "--build", "none")                  # and a session leaves it there
        self.assertEqual((self.dir / "manifest.json").read_bytes(), before)
        self.assertIn("peak: [1650.0", self.peak("move", "1650", "--to", "1656.6")[1])
        self.assertEqual(self.peaks(), old)

    def test_to_the_same_place_changes_nothing(self):
        before = (self.dir / "manifest.json").read_bytes()
        self.assertIn("no change", self.peak("move", "1656.6", "--to", "1656.6")[1])
        self.assertEqual((self.dir / "manifest.json").read_bytes(), before)

    def test_refusals(self):
        before = (self.dir / "manifest.json").read_bytes()
        for words, said in ((("move", "1656.6"), "needs --to"), (("move", "--to", "1650"), "one wavenumber"),
                            (("move", "1656.6", "1644", "--to", "1650"), "one wavenumber"),
                            (("move", "1656.6", "--to", "left"), "--to needs a number"),
                            (("move", "1656.6", "--to", "9999"), "outside"), (("move", "1656.6", "--to", "1e999"), "outside"),
                            (("move", "1656.6", "--to", "1644"), "already"), (("move", "2500", "--to", "2510"), "no stored peak"),
                            (("add", "1720", "--to", "1650"), "--to goes with"), (("auto", "--to", "3"), "--to goes with"),
                            (("move", "1656.6", "--to", "1650", "--count", "3"), "go with peak auto")):
            with self.subTest(words=words):
                code, out, err = self.peak(*words)
                self.assertEqual((code, out), (2, ""))
                self.assertIn(said, err)
        self.assertEqual((self.dir / "manifest.json").read_bytes(), before)


class Elsewhere(Base):
    files = {"uvvis.vspd": "uvvis.vspd", "gc_lab4.RAW": "gc_lab4.RAW"}

    def test_move_and_count_are_for_ir(self):
        self.ok("session", self.dir, "--setup")
        for stem in ("uvvis", "gc_lab4"):
            for words, said in ((("move", "3", "--to", "4"), "for IR peaks"), (("auto", "--count", "3"), "IR entry")):
                with self.subTest(stem=stem, words=words):
                    code, _, err = irspec("edit", self.dir, stem, "peak", *words)
                    self.assertEqual(code, 2)
                    self.assertIn(said, err)


class Count(Session):
    def test_the_most_prominent_ones_of_those_it_finds(self):
        every, entry = self.peaks(), self.manifest()[0]
        x, y, _, _ = edit.load_spectrum(str(self.dir), entry)
        from scipy.signal import peak_prominences
        drawn = x >= 650
        xw, yw = x[drawn], y[drawn]
        at = [int(abs(xw - v).argmin()) for v in every]
        height = dict(zip(every, peak_prominences(-yw, at)[0]))
        for count in (1, 5, 18, 31, 500):
            with self.subTest(count=count):
                self.assertEqual(self.peak("auto", "--count", count)[0], 0)
                self.assertEqual(set(self.peaks()), set(sorted(every, key=height.get, reverse=True)[:count]))
                self.assertEqual(self.manifest()[0]["count"], count)
        self.assertEqual(self.peak("auto", "--count", "default")[0], 0)
        self.assertEqual((self.peaks(), "count" in self.manifest()[0]), (every, False))

    def test_a_session_picks_that_many(self):
        self.ok("edit", self.dir, SPA, "set", "count=6")
        entry, = self.manifest()
        del entry["peaks"]
        (self.dir / "manifest.json").write_text(json.dumps([entry]), encoding="utf-8")
        self.ok("session", self.dir, "--build", "none")
        self.assertEqual(len(self.peaks()), 6)

    def test_default_takes_any_setting_out(self):
        every = self.peaks()
        self.ok("edit", self.dir, SPA, "peak", "auto", "--threshold", "30", "--distance", "50", "--prominence", "9")
        self.assertLess(len(self.peaks()), len(every))
        out = self.ok("edit", self.dir, SPA, "peak", "auto", "--threshold", "default", "--distance", "default",
                      "--prominence", "default")
        self.assertIn("distance: 50 -> (removed)", out)
        self.assertEqual(self.peaks(), every)
        self.assertFalse({"threshold", "distance", "prominence"} & set(self.manifest()[0]))

    def test_refusals(self):
        for count in ("0", "-2", "1.5", "many"):
            with self.subTest(count=count):
                self.assertEqual(self.peak("auto", f"--count={count}")[0], 2)
                self.assertEqual(irspec("edit", self.dir, SPA, "set", f"count={count}")[0], 2)

    def test_without_a_count_nothing_changed(self):
        x, y, _, _ = edit.load_spectrum(str(self.dir), self.manifest()[0])
        found = spa_peaks.find_peaks_auto(x, y)
        self.assertEqual(found, sorted(found))
        self.assertEqual([round(p, 1) for p, _ in found], list(self.peaks()))


class Setup(Base):
    files = {SPA: SPA, "phenacetin_T.jdx": "62-44-2-IR.jdx", "phenacetin_quantir.jdx": "gas.jdx", "uvvis.vspd": "uvvis.vspd"}

    def test_it_files_and_lists_and_stops_there(self):
        self.ok("session", self.dir, "--setup")
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()), ["SPA", "jdx", "manifest.json", "uv"])
        self.assertEqual({e["file"] for e in self.manifest()},
                         {f"SPA/{SPA}", "jdx/62-44-2-IR.jdx", "jdx/gas.jdx", "uv/uvvis.vspd"})
        self.assertFalse(any("peaks" in e for e in self.manifest()))
        before = (self.dir / "manifest.json").stat().st_mtime_ns
        self.ok("session", self.dir, "--setup")
        self.assertEqual((self.dir / "manifest.json").stat().st_mtime_ns, before)

    def test_a_session_after_it_makes_the_same(self):
        (self.dir / "gas.jdx").unlink()                                 # a session needs its peak_a
        other = self.dir.parent / "other"
        shutil.copytree(self.dir, other)
        self.ok("session", self.dir, "--setup")
        for folder in (self.dir, other):
            self.ok("session", folder, "--build", "none", "--md-name", "report")
        made = [{str(p.relative_to(f)): p.read_bytes() for p in f.rglob("*") if p.is_file()} for f in (self.dir, other)]
        self.assertEqual(*made)
        self.assertIn("figures.json", made[0])

    def test_json_dry_run_titles_and_refusals(self):
        dry = json.loads(self.ok("session", self.dir, "--setup", "--dry-run", "--json"))
        self.assertFalse((self.dir / "SPA").exists())
        told = json.loads(self.ok("session", self.dir, "--setup", "--json", "--title", "uvvis=Scan"))
        self.assertEqual(told["moves"], dry["moves"])
        self.assertEqual((told["kind"], told["manifest"]), ("mixed", "manifest.json"))
        self.assertEqual(told["files"], [e["file"] for e in self.manifest()])
        self.assertIn("Scan", [e["title"] for e in self.manifest()])
        shutil.copy(DATA / "gc_lab4.RAW", self.dir)
        (self.dir / "manifest.json").write_text("[{", encoding="utf-8")
        self.assertNotEqual(irspec("session", self.dir, "--setup")[0], 0)
        self.assertTrue((self.dir / "gc_lab4.RAW").exists())            # nothing moved for a manifest it cannot use
        self.assertNotEqual(irspec("session", self.dir / "none", "--setup")[0], 0)
        (self.dir / "empty").mkdir()
        self.assertNotEqual(irspec("session", self.dir / "empty", "--setup")[0], 0)


if __name__ == "__main__":
    unittest.main()
