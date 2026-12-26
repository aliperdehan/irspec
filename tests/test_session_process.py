"""The manifest's "process" key: session, edit and preview draw the corrected trace, by the one
implementation `irspec process` has, and leave everything raw as it was."""
import contextlib
import importlib.util
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from irspec import cli, export, figure, processing, session

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_backends import r_ready  # noqa: E402

DATA = Path(__file__).resolve().parent / "data"
STEM = "PHENACETIN_CRUDE_LR1-2"
SPA = f"SPA/{STEM}.SPA"
JDX = "jdx/50-00-0-IR.jdx"
ASLS = {"baseline": {"method": "asls", "lam": 1e5}, "smooth": {"window": 9}}


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    code = 0
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            cli.main([str(a) for a in argv])
        except SystemExit as e:
            code = e.code if isinstance(e.code, int) else (1 if e.code else 0)
            if isinstance(e.code, str):
                err.write(e.code)
    return code, out.getvalue(), err.getvalue()


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name) / "lab_29-09"
        (self.dir / "SPA").mkdir(parents=True)
        (self.dir / "jdx").mkdir()
        shutil.copy(DATA / f"{STEM}.SPA", self.dir / SPA)
        shutil.copy(DATA / "phenacetin_A.jdx", self.dir / JDX)

    def session(self, *args):
        code, out, err = run("session", self.dir, "--build", "none", "--json", *args)
        self.assertEqual(code, 0, err)
        self.err = err
        return {s["file"]: s for s in json.loads(out)["spectra"]}

    def edit(self, *args, file=SPA, code=0):
        got, out, err = run("edit", self.dir, file, *args, "--json")
        self.assertEqual(got, code, err)
        return json.loads(out) if code == 0 else err

    def manifest(self):
        return {e["file"]: e for e in self.read("manifest.json")}

    def read(self, name):
        return json.loads((self.dir / name).read_text(encoding="utf-8"))

    def patch(self, file, **keys):
        entries = self.read("manifest.json")
        next(e for e in entries if e["file"] == file).update(keys)
        (self.dir / "manifest.json").write_text(json.dumps(entries), encoding="utf-8")

    def tree(self):
        return {p.relative_to(self.dir).as_posix(): p.read_bytes()
                for p in self.dir.rglob("*") if p.is_file()}


class Session(Base):
    def test_the_figure_reads_the_corrected_trace_and_the_rest_stays_raw(self):
        self.session()
        before = self.tree()
        for file in (SPA, JDX):
            with self.subTest(file=file):
                self.patch(file, process=ASLS)
                s = self.session()[file]
                self.assertEqual(s["corrected"], f"plain/{s['name']}_corrected.csv")
                fig = next(f for f in self.read("figures.json") if f["csv"] == s["corrected"])
                self.assertIn("Corrected trace: asymmetric least squares", fig["title"])
                self.assertNotIn("Corrected", self.manifest()[file]["title"])
                after = self.tree()
                for name in (file, s["csv"], s["plain"]):
                    self.assertEqual(after[name], before[name], name)

    def test_it_is_what_irspec_process_makes_of_the_plain_csv(self):
        self.session()
        for file in (SPA, JDX):
            with self.subTest(file=file):
                self.patch(file, process=ASLS)
                s = self.session()[file]
                out = self.dir.parent / file[:3]
                code, text, _ = run("process", self.dir / s["plain"], "--baseline", "asls", "--lam",
                                    "1e5", "--smooth", "9", "--out", out, "--json")
                self.assertEqual(code, 0)
                record = json.loads(text)["spectra"][0]
                x, y = np.loadtxt(record["csv"], delimiter=",", skiprows=1, unpack=True)
                gx, gy = np.loadtxt(self.dir / s["corrected"], delimiter=",", skiprows=1, unpack=True)
                np.testing.assert_array_equal(gx, x)
                np.testing.assert_allclose(gy, y, atol=.5001e-4, rtol=0)
                for key in ("operations", "new_minima", "max_depth_change", "raw_max",
                            "corrected_max", "prominence_tolerance", "depth_warn"):
                    self.assertEqual(s["process"][key], record[key], key)
                mine = [w for w in s["process"]["warnings"] if w["id"] != "IR_STORED_PEAKS"]
                self.assertEqual(mine, record["warnings"])
                self.assertTrue(mine)
                self.assertIn(f"{file}: {mine[0]['id']}: ", self.err)

    def test_peaks_are_picked_on_the_corrected_trace(self):
        self.session()
        entry = self.manifest()[SPA]
        self.patch(SPA, process={"smooth": {"window": 51}})
        entries = self.read("manifest.json")
        for e in entries:
            e.pop("peaks")
        (self.dir / "manifest.json").write_text(json.dumps(entries), encoding="utf-8")
        s = self.session()[SPA]
        self.assertLess(s["n_peaks"], len(entry["peaks"]))
        self.assertNotIn("IR_STORED_PEAKS", [w["id"] for w in s["process"]["warnings"]])

    def test_depth_warn_is_the_entrys(self):
        self.session()
        for limit, warned in ((0.02, True), (5, False), (0, False)):
            self.patch(SPA, process={**ASLS, "depth_warn": limit})
            got = self.session()[SPA]["process"]
            self.assertEqual(got["depth_warn"], limit)
            self.assertEqual("IR_BAND_DEPTH_CHANGE" in [w["id"] for w in got["warnings"]], warned)

    def test_the_printed_peaks_of_a_new_picture_hang_on_the_corrected_trace(self):
        # A book picture brings its peak list from the raw trace on its first run. The digitiser
        # is replaced: it leaves a trace lifted by a flat background and prints two bands.
        x = np.arange(4000., 649., -1)
        y = 80 - 40 * np.exp(-.5 * ((x - 1700) / 9)**2) - 20 * np.exp(-.5 * ((x - 1000) / 9)**2)
        plain = self.dir / "plain" / "BOOK.csv"
        plain.parent.mkdir()

        def digitize(module, argv):
            np.savetxt(plain, np.column_stack((x, y)), delimiter=",", fmt="%.4f",
                       header="wavenumber,intensity", comments="")
            return 0, "peaklist: 1000.0/55.0,1700.0/35.0\n", ""

        for process, labels in ((None, [[1000, 55], [1700, 35]]),
                                ({"baseline": {"method": "offset", "flat_windows": [[2700, 2500]]}},
                                 [[1000, 70], [1700, 45]])):
            e = {"file": "img/BOOK.png", "check": "1700:40,1000:60", "args": ["--palleros"]}
            if process:
                e["process"] = process
            with mock.patch.object(session, "call", digitize):
                session.process_image(str(self.dir), e, str(self.dir / "csv"), str(plain.parent))
            self.assertEqual(e["peaks"], labels)

    def test_an_empty_process_changes_no_file(self):
        self.session()
        before = self.tree()
        for value in ({}, {"depth_warn": 0.1}):
            self.patch(SPA, process=value)
            s = self.session()[SPA]
            self.assertNotIn("process", s)
            after = self.tree()
            before.pop("manifest.json", None), after.pop("manifest.json")
            self.assertEqual(after, before)

    def test_a_bad_process_stops_the_session(self):
        self.session()
        for value, text in (({"basline": {}}, "no key 'basline'"),
                            ({"baseline": {"method": "asls", "lamda": 1}}, "no setting 'lamda'"),
                            ({"baseline": {"method": "anchors", "anchors": [100, 900]}}, "outside"),
                            ({"smooth": {"window": 8}}, "odd window"),
                            ({"smooth": {"window": 9, "order": None}}, "whole number"),
                            ([1], "must be an object")):
            with self.subTest(value=value):
                self.patch(SPA, process=value)
                code, out, err = run("session", self.dir, "--build", "none", "--json")
                self.assertNotEqual(code, 0)
                self.assertEqual(out, "")
                self.assertIn(SPA, err)
                self.assertIn(text, err)

    def test_a_reference_already_named_corrected_keeps_its_own_file(self):
        self.session()
        shutil.copy(DATA / "phenacetin_T.jdx", self.dir / "jdx" / "50-00-0-IR_corrected.jdx")
        self.patch(JDX, process=ASLS)
        s = self.session()
        paths = [v[k] for v in s.values() for k in ("plain", "corrected") if k in v]
        self.assertEqual(len(set(paths)), 5 - 1, paths)


class Pictures(Base):
    def names(self, *backend):
        out = self.dir.parent / "_".join(("out", *backend)).replace("-", "")
        code, _, err = run("plot", self.dir, "--formats", "svg", "--out", out, *backend)
        self.assertEqual(code, 0, err)
        return sorted(p.name for p in out.iterdir())

    def corrected_session(self):
        # beside it, a spectrum whose own name ends in _corrected
        shutil.copy(DATA / "phenacetin_T.jdx", self.dir / "jdx" / "OTHER_corrected.jdx")
        self.session()
        self.raw = figure.read_figures(self.dir / "figures.json")[0]
        self.patch(SPA, process=ASLS)
        self.patch(JDX, process=ASLS)
        self.session()
        return figure.read_figures(self.dir / "figures.json")[0]

    def test_a_picture_keeps_its_name(self):
        figs = self.corrected_session()
        self.assertEqual(export.stems_of(figs), export.stems_of(self.raw))
        self.assertEqual(set(export.stems_of(figs)), {STEM, "50-00-0-IR", "OTHER_corrected"})
        stored = {f["csv"]: f.get("corrected") for f in self.read("figures.json")}
        self.assertEqual(stored, {f"plain/{STEM}_corrected.csv": True, "plain/OTHER_corrected.csv": None,
                                  "plain/50-00-0-IR_corrected.csv": True})

    @unittest.skipUnless(importlib.util.find_spec("matplotlib"), "needs matplotlib")
    def test_matplotlib(self):
        self.corrected_session()
        self.assertEqual(self.names(), ["50-00-0-IR.svg", "OTHER_corrected.svg", f"{STEM}.svg"])

    @unittest.skipUnless(r_ready(), "needs R with the packages of irspec.R")
    def test_r(self):
        self.corrected_session()
        self.assertEqual(self.names("--backend", "r"),
                         ["50-00-0-IR.svg", "OTHER_corrected.svg", f"{STEM}.svg"])


class Edit(Base):
    def setUp(self):
        super().setUp()
        self.session()

    def test_the_stored_object_is_complete(self):
        self.edit("set", "process.despike=on", "process.baseline=offset", "process.smooth=9")
        self.assertEqual(self.manifest()[SPA]["process"], {
            "despike": {"window": 5, "threshold": 8},
            "baseline": {"method": "offset",
                         "flat_windows": [[3900, 3700], [2700, 2500], [1850, 1800]]},
            "smooth": {"window": 9, "order": 3}, "depth_warn": 0.02})

    def test_settings_in_any_order_and_another_method_starts_afresh(self):
        self.edit("set", "process.baseline.lam=1e5", "process.baseline=asls")
        self.edit("set", "process.baseline=asls", "process.baseline.p=0.02")
        self.assertEqual(self.manifest()[SPA]["process"]["baseline"],
                         {"method": "asls", "lam": 1e5, "p": 0.02})
        self.edit("set", "process.baseline=anchors", "process.baseline.anchors=2600,660,3900")
        self.assertEqual(self.manifest()[SPA]["process"]["baseline"],
                         {"method": "anchors", "anchors": [660, 2600, 3900]})
        self.edit("set", "process.baseline=offset", "process.baseline.flat_windows=2700-2500")
        self.assertEqual(self.manifest()[SPA]["process"]["baseline"],
                         {"method": "offset", "flat_windows": [[2700, 2500]]})

    def test_labels_follow_the_trace_and_come_back(self):
        for file in (SPA, JDX):
            with self.subTest(file=file):
                before = (self.dir / "manifest.json").read_bytes()
                old = self.manifest()[file]["peaks"]
                obj = self.edit("set", "process.baseline=asls", "process.baseline.lam=1e5", file=file)
                new = self.manifest()[file]["peaks"]
                self.assertEqual([p[0] for p in new], [p[0] for p in old])
                self.assertNotEqual(new, old)
                moved = [c for c in obj["changes"] if c["key"] == "peak"]
                self.assertEqual([(c["old"], c["new"]) for c in moved],
                                 [(a, b) for a, b in zip(old, new) if a != b])
                self.assertIn("stored peaks keep their wavenumbers", obj["notes"][0])
                s = self.session()[file]
                self.assertEqual(s["peaks"], new)
                x, y = np.loadtxt(self.dir / s["corrected"], delimiter=",", skiprows=1, unpack=True)
                for px, label in new:
                    self.assertLessEqual(label, y[np.argmin(abs(x - px))] - 4.9)
                alone = new[-1]   # no neighbour within 45 cm-1: exactly 5 below the trace
                self.assertAlmostEqual(alone[1], y[np.argmin(abs(x - alone[0]))] - 5, delta=.051)
                self.edit("unset", "process", file=file)
                self.assertEqual((self.dir / "manifest.json").read_bytes(), before)

    def test_unset_parts(self):
        self.edit("set", "process.baseline=asls", "process.baseline.lam=1e5", "process.smooth=9")
        self.edit("unset", "process.baseline.lam")
        self.assertEqual(self.manifest()[SPA]["process"]["baseline"]["lam"], processing.DEFAULT_LAM)
        self.edit("unset", "process.baseline")
        self.assertEqual(set(self.manifest()[SPA]["process"]), {"smooth", "depth_warn"})
        self.assertIn("needs a window", self.edit("unset", "process.smooth.window", code=2))
        self.edit("unset", "process.smooth")
        self.assertNotIn("process", self.manifest()[SPA])
        self.assertEqual(self.edit("unset", "process", "process.smooth")["changes"], [])

    def test_the_same_edit_twice_changes_nothing(self):
        args = ("set", "process.baseline=asls", "process.smooth=9")
        self.edit(*args)
        before = (self.dir / "manifest.json").read_bytes()
        self.assertEqual(self.edit(*args)["changes"], [])
        self.assertEqual((self.dir / "manifest.json").read_bytes(), before)

    def test_refused_edits_write_nothing(self):
        before = (self.dir / "manifest.json").read_bytes()
        for args, text in ((["process.baseline=anchors"], "at least two"),
                           (["process.baseline=anchors", "process.baseline.anchors=100,900"], "outside"),
                           (["process.baseline.lam=1e5"], "choose the method"),
                           (["process.baseline=poly"], "offset, anchors or asls"),
                           (["process.baseline=offset", "process.baseline.lam=1"], "unexpected setting"),
                           (["process.despike=off"], "only 'on'"),
                           (["process.smooth=9.5"], "whole number"),
                           (["process.smooth=99999"], "odd window"),
                           (["process.nope=1"], "unknown key"),
                           (["process=1"], "set the parts")):
            with self.subTest(args=args):
                self.assertIn(text, self.edit("set", *args, code=2))
                self.assertEqual((self.dir / "manifest.json").read_bytes(), before)

    def test_a_reference_is_not_corrected_twice(self):
        self.edit("set", "process.baseline=asls", "process.baseline.lam=1e5", file=JDX)
        first = self.session()[JDX]
        self.edit("peak", "auto", file=JDX)
        picked = self.manifest()[JDX]["peaks"]
        entries = self.read("manifest.json")
        next(e for e in entries if e["file"] == JDX).pop("peaks")
        (self.dir / "manifest.json").write_text(json.dumps(entries), encoding="utf-8")
        second = self.session()[JDX]
        self.assertEqual(second["peaks"], picked)
        self.assertEqual(second["process"]["corrected_max"], first["process"]["corrected_max"])

    def test_peak_auto_ends_the_note(self):
        self.assertIn("notes", self.edit("set", "process.baseline=asls", "process.smooth=9"))
        self.edit("peak", "auto")
        self.assertNotIn("IR_STORED_PEAKS",
                         [w["id"] for w in self.session()[SPA]["process"]["warnings"]])

    def test_no_correction_on_another_kind(self):
        entries = self.read("manifest.json") + [{"file": "uv/x.vspd", "kind": "uvvis"}]
        (self.dir / "manifest.json").write_text(json.dumps(entries), encoding="utf-8")
        self.assertIn("IR spectra only", self.edit("set", "process.smooth=9", file="uv/x.vspd", code=2))

    def test_peak_auto_takes_the_picker_settings(self):
        n = len(self.manifest()[SPA]["peaks"])
        obj = self.edit("peak", "auto", "--threshold", "40", "--prominence", "4", "--distance", "9.5")
        entry = self.manifest()[SPA]
        self.assertEqual((entry["threshold"], entry["prominence"], entry["distance"]), (40, 4, 9.5))
        self.assertEqual([c["key"] for c in obj["changes"][:3]], ["threshold", "prominence", "distance"])
        self.assertLess(len(entry["peaks"]), n)
        x, y = np.loadtxt(self.dir / f"plain/{STEM}_plain.csv", delimiter=",", skiprows=1, unpack=True)
        for px, _ in entry["peaks"]:
            self.assertGreaterEqual(y.max() - y[np.argmin(abs(x - px))], .4 * np.ptp(y) - .01)

    def test_picker_settings_go_with_peak_auto_only(self):
        before = (self.dir / "manifest.json").read_bytes()
        self.assertIn("peak auto", self.edit("peak", "clear", "--threshold", "4", code=2))
        self.assertIn("peak auto", self.edit("set", "ymin=1", "--distance", "4", code=2))
        self.assertIn("needs a number", self.edit("peak", "auto", "--distance", "x", code=2))
        self.assertEqual((self.dir / "manifest.json").read_bytes(), before)


class Preview(Base):
    def preview(self, *args, file=SPA):
        code, out, err = run("preview", self.dir / file, "--json", *args)
        self.assertEqual(code, 0, err)
        return json.loads(out)

    def test_points_are_the_plain_csvs(self):
        self.session()
        for file in (SPA, JDX):
            with self.subTest(file=file):
                plain = self.preview("--points", file=file)
                self.assertIsNone(plain["trace"]["corrected"])
                self.assertNotIn("process", plain)
                self.edit("set", "process.baseline=asls", "process.smooth=9", file=file)
                s = self.session()[file]
                got = self.preview("--points", file=file)
                self.assertEqual(got["peaks"], s["peaks"])
                self.assertEqual(got["process"], s["process"])
                self.assertEqual(got["points"], plain["points"])
                for key, name in (("raw", s["plain"]), ("corrected", s["corrected"])):
                    x, y = np.loadtxt(self.dir / name, delimiter=",", skiprows=1, unpack=True)
                    self.assertEqual(got["trace"]["x"], x.tolist())
                    self.assertEqual(got["trace"][key], y.tolist())
                self.assertAlmostEqual(got["range"]["y"][1], max(
                    v for a, v in zip(got["trace"]["x"], got["trace"]["corrected"]) if a <= 4000))

    def test_without_points_there_is_no_trace_and_points_needs_json(self):
        self.assertNotIn("trace", self.preview())
        code, out, err = run("preview", self.dir / SPA, "--points")
        self.assertEqual((code, out), (2, ""))
        self.assertIn("--json", err)

    def test_the_text_names_the_correction(self):
        self.session()
        self.edit("set", "process.smooth=9")
        _, out, _ = run("preview", self.dir / SPA, "--ascii")
        self.assertIn("process: Corrected trace: Savitzky-Golay smoothing (9 points, order 3)", out)


class Documented(unittest.TestCase):
    def test_every_new_key_is_in_the_schema(self):
        schema = (DATA.parent.parent / "docs" / "schema.md").read_text(encoding="utf-8")
        for key in ("process", "corrected", "trace", "notes", "IR_STORED_PEAKS", "despike", "baseline",
                    "smooth", "flat_windows", "anchors", "lam", "threshold", "order"):
            self.assertTrue(f"`{key}`" in schema, f"docs/schema.md lacks `{key}`")


if __name__ == "__main__":
    unittest.main()
