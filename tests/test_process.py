"""End-to-end processing of synthetic IR spectra."""
import contextlib
import hashlib
import io
import importlib.util
import json
from pathlib import Path
import struct
import tempfile
import unittest
import xml.etree.ElementTree as ET

import numpy as np

from irspec import __version__, cli


class Process(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.path = self.folder / "test sample.csv"
        self.x = np.arange(4000., 649., -1)
        self.band = .2 * np.exp(-.5 * ((self.x - 1100) / 12)**2)

    def write(self, values, axis="intensity"):
        np.savetxt(self.path, np.column_stack((self.x, values)), delimiter=",",
                   header="wavenumber," + axis, comments="")

    def command(self, *args, error=False):
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            try:
                cli.main(["process", str(self.path), *map(str, args), "--json"])
            except SystemExit as exc:
                self.assertTrue(error, str(exc) + stderr.getvalue())
                self.assertTrue(exc.code)
                self.assertEqual(stdout.getvalue(), "")
                return stderr.getvalue()
        self.assertFalse(error)
        self.stderr = stderr.getvalue()
        obj = json.loads(stdout.getvalue())
        self.assertEqual(obj["kind"], "ir")
        for record in obj["spectra"]:
            path = Path(record["manifest"])
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), record)
        return obj["spectra"]

    def output(self, record):
        x, y = np.loadtxt(record["csv"], delimiter=",", skiprows=1, unpack=True)
        np.testing.assert_array_equal(x, self.x)
        return y

    def test_no_op_and_existing_file(self):
        self.write(95 - self.band)
        raw = self.path.read_bytes()
        record, = self.command()
        self.assertEqual(record["operations"], [])
        output = self.folder / "test sample_processed.csv"
        self.assertEqual(output.read_bytes(), raw)
        self.assertIn("exists", self.command("--baseline", "offset", error=True))
        self.assertEqual(output.read_bytes(), raw)
        self.assertEqual(self.path.read_bytes(), raw)

    def test_offset_record_and_unclipped_transmittance(self):
        self.write(100 * 10**(-.08 + self.band))
        raw = self.path.read_bytes()
        out = self.folder / "processed"
        record, = self.command("--baseline", "offset", "--flat-windows", "2600-2500",
                               "--out", out)
        self.assertEqual(Path(record["csv"]).parent, out)
        self.assertEqual(record["version"], __version__)
        self.assertEqual(record["sha256"], hashlib.sha256(raw).hexdigest())
        self.assertEqual(record["axis"], "Transmittance %")
        op, = record["operations"]
        self.assertEqual((op["operation"], op["method"]), ("baseline", "offset"))
        self.assertEqual(op["params"]["flat_windows"], [[2600, 2500]])
        self.assertAlmostEqual(op["offset"], .08)
        self.assertEqual(record["new_minima"], 0)
        np.testing.assert_allclose(self.output(record), 100 * 10**self.band)
        self.assertEqual(raw, self.path.read_bytes())

    def test_absorbance_window_warning(self):
        self.write(.06 + self.band, "Absorbance")
        record, = self.command("--baseline", "offset", "--flat-windows", "900-1300")
        np.testing.assert_allclose(self.output(record), self.band, atol=1e-12)
        self.assertEqual(record["warnings"][0]["id"], "IR_WINDOW_BAND")
        self.assertIn("IR_WINDOW_BAND", self.stderr)

    def test_new_minimum(self):
        # A monotone, concave trace lies above the line between its endpoints.
        self.write(.2 * np.sin(np.linspace(0, np.pi/2, self.x.size)))
        record, = self.command("--axis", "absorbance", "--baseline", "anchors",
                               "--anchors", "650,4000")
        self.assertEqual(record["operations"][0]["params"]["anchors"], [650, 4000])
        self.assertEqual(record["new_minima"], 1)
        self.assertGreater(record["max_depth_change"], .04)
        warning, = record["warnings"]
        self.assertEqual(warning["id"], "IR_NEW_MINIMA")
        self.assertIn(warning["text"], self.stderr)

    def lifted_fingerprint(self):
        """A flat trace, a band at 1000 and a lifted stretch (negative absorbance) near 1200."""
        a = .2 * np.exp(-.5 * ((self.x - 1000) / 4)**2)
        a -= .1 * np.exp(-.5 * ((self.x - 1200) / 40)**2)
        return a

    def test_anchors_that_raise_the_maximum_warn(self):
        self.write(100 * 10**(-self.lifted_fingerprint()))
        record, = self.command("--baseline", "anchors", "--anchors", "650,1000,4000")
        raw = 100 * 10**.1
        self.assertAlmostEqual(record["raw_max"], raw, places=6)
        self.assertGreater(record["corrected_max"], raw + 10)
        ids = [w["id"] for w in record["warnings"]]
        self.assertIn("IR_WORSE_OVERSHOOT", ids)
        text, = [w["text"] for w in record["warnings"] if w["id"] == "IR_WORSE_OVERSHOOT"]
        self.assertIn(f"{record['corrected_max']:.4g} %T", text)
        self.assertIn(f"{record['raw_max']:.4g} %T", text)
        self.assertIn("IR_WORSE_OVERSHOOT", self.stderr)
        self.assertEqual(record["corrected_max"], self.output(record).max())

    def test_lifting_towards_100_percent_is_not_an_overshoot(self):
        self.write(100 * 10**(-(.08 + self.band)))
        record, = self.command("--baseline", "offset", "--flat-windows", "2600-2500")
        self.assertLess(record["raw_max"], 100)
        self.assertAlmostEqual(record["corrected_max"], 100)
        self.assertNotIn("IR_WORSE_OVERSHOOT", [w["id"] for w in record["warnings"]])

    def test_absorbance_input_overshoot_is_judged_in_transmittance(self):
        # The same lifted trace as an absorbance file: a lower minimum is a higher %T.
        self.write(self.lifted_fingerprint(), "absorbance")
        record, = self.command("--baseline", "anchors", "--anchors", "650,1000,4000")
        self.assertAlmostEqual(record["raw_max"], 100 * 10**.1, places=6)
        self.assertGreater(record["corrected_max"], record["raw_max"] + 10)
        text, = [w["text"] for w in record["warnings"] if w["id"] == "IR_WORSE_OVERSHOOT"]
        self.assertIn(f"{record['corrected_max']:.4g} %T", text)
        self.assertIn(f"{record['raw_max']:.4g} %T", text)

    def test_negative_absorbance_baseline_corrected_to_zero_does_not_warn(self):
        # A flat baseline at -0.05 (112 %T) moved to 0 (100 %T) is the right correction.
        self.write(self.band - .05, "absorbance")
        record, = self.command("--baseline", "offset", "--flat-windows", "2600-2500")
        self.assertAlmostEqual(record["raw_max"], 100 * 10**.05)
        self.assertAlmostEqual(record["corrected_max"], 100)
        self.assertNotIn("IR_WORSE_OVERSHOOT", [w["id"] for w in record["warnings"]])

    def test_lowered_maximum_and_unchanged_copy_do_not_warn(self):
        self.write(100 * 10**(-(.06 + self.band)), "transmittance")
        record, = self.command("--baseline", "offset", "--flat-windows", "2600-2500")
        self.assertGreater(record["corrected_max"], record["raw_max"])
        self.assertAlmostEqual(record["corrected_max"], 100)
        self.assertNotIn("IR_WORSE_OVERSHOOT", [w["id"] for w in record["warnings"]])
        copy_record, = self.command("--out", self.folder / "copy")
        self.assertEqual(copy_record["raw_max"], copy_record["corrected_max"])
        self.assertEqual(copy_record["warnings"], [])

    def depth_spectrum(self, amplitude, anchors):
        """A broad band at 1100 and the anchors that cut into it: the band gets shallower."""
        self.write(amplitude * np.exp(-.5 * ((self.x - 1100) / 60)**2), "absorbance")
        return ("--baseline", "anchors", "--anchors", anchors)

    def depth_ids(self, record):
        return [w["id"] for w in record["warnings"] if w["id"] == "IR_BAND_DEPTH_CHANGE"]

    def test_depth_change_warns_above_the_default_threshold(self):
        args = self.depth_spectrum(.6, "650,1070,1130,4000")
        record, = self.command(*args)
        self.assertEqual(record["depth_warn"], .02)
        self.assertGreater(record["max_depth_change"], .06)
        self.assertEqual(self.depth_ids(record), ["IR_BAND_DEPTH_CHANGE"])
        warning, = [w for w in record["warnings"] if w["id"] == "IR_BAND_DEPTH_CHANGE"]
        self.assertEqual(warning["threshold"], .02)
        band, = warning["bands"]
        self.assertEqual(band["wavenumber"], 1100.)
        self.assertAlmostEqual(band["raw_depth"], .6)
        self.assertAlmostEqual(band["change"], -record["max_depth_change"])
        self.assertLess(band["change"], -.06)
        self.assertIn("1100.0 cm^-1", warning["text"])
        self.assertIn("0.02", warning["text"])
        self.assertIn(f"{self.path}: IR_BAND_DEPTH_CHANGE: {warning['text']}", self.stderr)

    def test_small_depth_changes_do_not_warn_by_default(self):
        # Measured on real spectra: 0.0135 (a lifted broad band) and 0.0083 (with anchors).
        def smoothed():
            self.write(.2 * np.exp(-.5 * ((self.x - 1100) / 4)**2), "absorbance")
            return ("--smooth", 15)

        cases = [(smoothed, .0132),
                 (lambda: self.depth_spectrum(.3, "650,1000,1200,4000"), .0082)]
        for n, (prepare, change) in enumerate(cases):
            with self.subTest(case=n):
                args = prepare()
                out = self.folder / f"small{n}"
                record, = self.command(*args, "--out", out)
                self.assertAlmostEqual(record["max_depth_change"], change, places=3)
                self.assertEqual(self.depth_ids(record), [])
                self.assertEqual(record["depth_warn"], .02)
                self.assertNotIn("IR_BAND_DEPTH_CHANGE", self.stderr)
                # A lower threshold, 0.005, catches both.
                low, = self.command(*args, "--depth-warn", .005, "--out", out / "low")
                self.assertEqual(low["depth_warn"], .005)
                self.assertEqual(self.depth_ids(low), ["IR_BAND_DEPTH_CHANGE"])
                self.assertEqual(low["warnings"][0]["threshold"], .005)
                self.assertEqual(low["max_depth_change"], record["max_depth_change"])
                self.assertIn("IR_BAND_DEPTH_CHANGE", self.stderr)

    def test_depth_warn_zero_is_silent_and_keeps_the_measurement(self):
        args = self.depth_spectrum(.6, "650,1070,1130,4000")
        loud, = self.command(*args)
        silent, = self.command(*args, "--depth-warn", 0, "--out", self.folder / "quiet")
        self.assertEqual(self.depth_ids(silent), [])
        self.assertNotIn("IR_BAND_DEPTH_CHANGE", self.stderr)
        self.assertEqual(silent["depth_warn"], 0)
        self.assertEqual(silent["max_depth_change"], loud["max_depth_change"])

    def test_depth_warn_must_be_zero_or_positive(self):
        self.depth_spectrum(.6, "650,1070,1130,4000")
        for value in ("-0.1", "nan", "inf", "x"):
            with self.subTest(value=value):
                self.command("--baseline", "offset", "--depth-warn", value, error=True)
        # An unchanged copy takes the option and records it without checking bands.
        record, = self.command("--depth-warn", .5, "--out", self.folder / "copy")
        self.assertEqual((record["depth_warn"], record["warnings"]), (.5, []))

    def test_anchor_outside_the_data_names_it_and_the_range(self):
        # The instrument's CSVs start at 650.858, so 650 is outside and 660 is not.
        self.x = np.linspace(3999.641, 650.858, 800)
        self.band = .2 * np.exp(-.5 * ((self.x - 1100) / 12)**2)
        self.write(self.band, "absorbance")
        message = self.command("--baseline", "anchors", "--anchors", "650,1850,4100",
                               error=True)
        for text in ("anchors", "650.858", "3999.64", "650", "4100", "outside"):
            self.assertIn(text, message)
        self.assertNotIn("1850 ", message)
        self.assertEqual(list(self.folder.iterdir()), [self.path])
        record, = self.command("--baseline", "anchors", "--anchors", "660,1850,3900")
        self.assertEqual(record["operations"][0]["params"]["anchors"], [660, 1850, 3900])

    def test_spa_and_csv(self):
        spa = self.folder / "run.SPA"
        header = bytearray(600)
        header[:20] = b"Spectral Data File\r\n"
        struct.pack_into("<HII", header, 304, 3, 600, 4 * len(self.x))
        struct.pack_into("<ff", header, 576, self.x[0], self.x[-1])
        raw = bytes(header) + (.1 + self.band).astype("<f4").tobytes()
        spa.write_bytes(raw)
        self.write(.1 + self.band, "absorbance")
        csv_record, spa_record = self.command(spa, "--baseline", "asls", "--lam", "1e7", "--p", ".001")
        self.assertEqual(spa_record["operations"][0]["params"], {"lam": 1e7, "p": .001})
        np.testing.assert_allclose(self.output(spa_record), self.output(csv_record), atol=1e-6)
        self.assertEqual(spa.read_bytes(), raw)

    def test_refuse_bad_inputs(self):
        self.write(self.band)
        for args in [("--baseline", "asls"), ("--anchors", "1000,2000"),
                     ("--baseline", "offset", "--lam", "10")]:
            self.assertIn("process", self.command(*args, error=True))
        self.assertEqual(list(self.folder.iterdir()), [self.path])

    def test_despike_only_flagged_points(self):
        y = self.band + .01
        y[500] += .5
        self.write(y, "absorbance")
        record, = self.command("--despike")
        op, = record["operations"]
        self.assertEqual(op["count"], 1)
        self.assertEqual(op["params"], {"window": 5, "threshold": 8})
        np.testing.assert_array_equal(self.output(record), self.band + .01)

    def test_despike_only_changes_flagged_transmittance(self):
        y = np.linspace(35, 105, len(self.x))
        y[100] = 20
        self.write(y)
        record, = self.command("--despike")
        output = self.output(record)
        self.assertEqual(record["operations"][0]["count"], 1)
        self.assertAlmostEqual(output[100], np.sqrt(y[99] * y[101]))
        np.testing.assert_array_equal(np.delete(output, 100), np.delete(y, 100))

    def test_smoothing_in_absorbance(self):
        from scipy.signal import savgol_filter
        y = self.band.copy()
        # The negative centre gives positive side lobes after smoothing.
        y[500] -= .5
        self.write(100 * 10**(-y))
        record, = self.command("--smooth", 9)
        op, = record["operations"]
        self.assertEqual(op["params"], {"window": 9, "order": 3})
        np.testing.assert_allclose(self.output(record), 100 * 10**(-savgol_filter(y, 9, 3)))
        self.assertGreater(record["new_minima"], 0)

    def test_order_and_threshold(self):
        y = .07 + self.band
        y[500] -= .5
        self.write(y, "absorbance")
        record, = self.command("--smooth", 5, "--baseline", "offset",
                               "--despike", "--spike-threshold", 10)
        ops = record["operations"]
        self.assertEqual([o["operation"] for o in ops], ["despike", "baseline", "smooth"])
        self.assertEqual(ops[0]["params"]["threshold"], 10)
        self.assertEqual(ops[0]["count"], 1)
        np.testing.assert_allclose(self.output(record), self.band, atol=1e-5)

    def test_invalid_filters(self):
        self.write(self.band, "absorbance")
        for args in [("--smooth", 6), ("--smooth", 3), ("--smooth", 5001),
                     ("--spike-threshold", 3), ("--despike", "--spike-threshold", -1)]:
            self.assertIn("process", self.command(*args, error=True))
        self.assertEqual(list(self.folder.iterdir()), [self.path])

    @unittest.skipUnless(importlib.util.find_spec("matplotlib"), "needs matplotlib")
    def test_plot_shows_baseline_and_caption(self):
        self.write(.1 - self.band, "absorbance")
        record, = self.command("--plot", "--baseline", "anchors", "--anchors", "900,1500")
        svg = ET.parse(record["plot"])
        text = " ".join(svg.getroot().itertext())
        for label in ("Original", "Baseline", "Processed", "Transmittance %",
                      "baseline-corrected: anchors", "900", "1500"):
            self.assertIn(label, text)
        self.assertIn(record["caption"], text)
        for curve in ("raw-trace", "fitted-baseline", "processed-trace"):
            self.assertIsNotNone(svg.find(f".//*[@id='{curve}']/{{*}}path"))

    @unittest.skipUnless(importlib.util.find_spec("matplotlib"), "needs matplotlib")
    def test_plot_filters(self):
        self.write(80 + self.band)
        record, = self.command("--plot", "--smooth", 7, "--despike")
        self.assertIn("despiked", record["caption"])
        self.assertIn("Savitzky-Golay", record["caption"])
        self.assertIn("7", record["caption"])
        self.assertNotIn("baseline", record["caption"])
