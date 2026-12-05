"""Calibration uses the exported standard averages and draws the model it reports."""
import contextlib
import csv
import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]


class Calibrate(unittest.TestCase):
    def setUp(self):
        from irspec import calibrate
        self.cal = calibrate
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.x = np.array([1., 2., 3., 4., 5.])
        self.y = np.array([2., 5., 7., 12., 18.])

    def test_models(self):
        fit = self.cal.fit
        ols = fit(self.x, self.y, "ols")
        np.testing.assert_allclose(ols.coeffs, np.polyfit(self.x, self.y, 1)[::-1])
        residuals = self.y - np.polynomial.polynomial.polyval(self.x, ols.coeffs)
        self.assertAlmostEqual(ols.r2, 1 - np.dot(residuals, residuals) /
                               np.sum((self.y - self.y.mean()) ** 2))
        self.assertAlmostEqual(ols.rse, np.sqrt(np.dot(residuals, residuals) / 3))
        zero = fit(self.x, self.y, "zero")
        np.testing.assert_allclose(zero.coeffs, [0, 171 / 55])
        for weighting, weights in (("1/x", 1 / self.x), ("1/x^2", 1 / self.x**2),
                                   ("1/y", 1 / self.y), ("1/y^2", 1 / self.y**2)):
            with self.subTest(weighting=weighting):
                expected = np.polyfit(self.x, self.y, 1, w=np.sqrt(weights))[::-1]
                np.testing.assert_allclose(fit(self.x, self.y, "wls", weighting).coeffs,
                                           expected)
        poly = fit(self.x, self.y, "poly", degree=2)
        np.testing.assert_allclose(poly.coeffs, np.polyfit(self.x, self.y, 2)[::-1])
        self.assertAlmostEqual(poly.inverse(poly.curve(3.5))[0], 3.5)
        self.assertEqual(poly.inverse(30), (None, "no root in the standards' range"))
        ambiguous = fit(np.arange(5), (np.arange(5) - 2)**2, "poly")
        self.assertEqual(ambiguous.inverse(1)[1], "multiple roots in the standards' range")

    def test_degenerate_inputs(self):
        for x, y in (([1], [2]), ([1, 1, 1], [2, 4, 6])):
            with self.assertRaisesRegex(ValueError, "distinct concentrations"):
                self.cal.fit(x, y, "ols")
        with self.assertRaisesRegex(ValueError, "zero.*weight"):
            self.cal.fit([0, 1, 2], [1, 2, 3], "wls", "1/x")
        flat = self.cal.fit([1, 2, 3], [2, 2, 2], "ols")
        self.assertIsNone(flat.r2)
        self.assertEqual(flat.inverse(2)[1], "no unique concentration for a constant model")

    def test_blocks_and_replicates(self):
        p = self.folder / "run_standard_full.csv"
        p.write_text("Group,Replicate,Conc (mg/L),Absorbance (540nm)\n"
                     "1,Avg,0,0\n2,Avg,1,1\n3,Rep 1,0,1\n3,Rep 2,0,3\n"
                     "3,Avg,0,1.9\n4,Avg,1,6\n")
        summary = self.folder / "run_standard_summary.csv"
        summary.write_text("Block,Group,Conc (mg/L),Absorbance (540nm)\n"
                           "1,1,0,0\n1,2,1,1\n2,3,0,1.9\n2,4,1,6\n")
        for source in (p, summary):
            with self.subTest(source=source.name):
                first = self.cal.read_standards(source, block="1")
                last = self.cal.read_standards(source)
                self.assertEqual((first.block, last.block), ("1", "2"))
                self.assertEqual(last.y, (1.9, 6.0))
                self.assertAlmostEqual(last.spread[0], np.sqrt(2))
                self.assertIsNone(last.spread[1])

    def test_committed_quantitation_exports(self):
        from irspec import vqud_tool
        for name, wavelength, direction in (("quant_510nm", 510, "concentration"),
                                             ("quant_540nm_blocks", 540, "absorbance")):
            with self.subTest(name=name), contextlib.redirect_stdout(io.StringIO()):
                p = self.folder / name
                vqud_tool.main([str(ROOT / "tests/data" / (name + ".vqud")), str(p)])
                standards = self.cal.read_standards(p.with_name(name + "_standard_summary.csv"))
                result = self.cal.fit_export(standards, p.with_name(name + "_calibration.csv"))
                self.assertEqual(result.file_direction, direction)
                self.assertEqual(standards.y_label, f"Absorbance ({wavelength}nm)")
                self.assertTrue(any(s is not None for s in standards.spread))
                samples = self.cal.read_unknowns(p.with_name(name + "_sample_summary.csv"),
                                                 standards.y_label)
                expected = {"quant_510nm": .874, "quant_540nm_blocks": 3.791}[name]
                self.assertAlmostEqual(result.inverse(samples[0][1])[0], expected, delta=.01)

    def test_cli(self):
        (self.folder / "standards.csv").write_text("c,A\n1,3\n2,5\n3,7\n")
        (self.folder / "samples.csv").write_text("Name,A\nUnk 1,4\n")
        run = subprocess.run([sys.executable, "-m", "irspec", "calibrate", "standards.csv",
                              "--x", "c", "--y", "A", "--model", "ols", "--unknowns",
                              "samples.csv", "--output", "run"], cwd=self.folder,
                             env={**os.environ, "PYTHONPATH": str(ROOT / "src")},
                             capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn(r"\irspeccalibration[slope=2,intercept=1,r2=1,xlabel={c},ylabel={A},"
                      r"unknowns={run_unknowns.csv}][H]{run_points.csv}{Calibration curve}",
                      run.stdout)
        self.assertIn("Unk 1: concentration 1.5 (ols)", run.stdout)
        with (self.folder / "run_fit.csv").open(newline="") as f:
            row, = csv.DictReader(f)
            self.assertEqual((row["model"], row["n"]), ("ols", "3"))
            self.assertEqual([float(x) for x in row["coefficients"].split(",")], [1, 2])
        with (self.folder / "run_unknowns.csv").open(newline="") as f:
            row, = csv.DictReader(f)
            self.assertEqual((row["concentration"], row["absorbance"]), ("1.5", "4"))
