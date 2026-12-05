"""Session exports quantitation as an editable, report-ready calibration."""

import csv
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "tests" / "data"


class SessionCalibration(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.folder = Path(scratch.name)
        shutil.copyfile(DATA / "quant_510nm.vqud", self.folder / "run.VQUD")
        self.manifest = self.folder / "manifest.json"
        self.snippet = self.folder / "calibration_run.tex"

    def session(self, *args):
        env = {**os.environ, "PYTHONPATH": str(ROOT / "src")}
        run = subprocess.run([sys.executable, "-m", "irspec", "session", str(self.folder),
                              "--json", *args], cwd=ROOT, env=env, capture_output=True,
                             text=True, timeout=30)
        self.assertEqual(run.returncode, 0, run.stderr)
        return json.loads(run.stdout)

    def test_default_session_and_preview(self):
        preview = self.session("--preview")
        self.assertEqual(preview["calibrations"], ["uv/run.VQUD"])
        self.assertFalse(self.manifest.exists())
        self.assertTrue((self.folder / "run.VQUD").is_file())
        report = self.session()
        self.assertEqual(report["outputs"]["calibrations"], ["calibration_run.tex"])
        self.assertEqual(report["build"]["mode"], "none")
        self.assertEqual(json.loads(self.manifest.read_text()), [{
            "file": "uv/run.VQUD", "title": "run", "kind": "calibration",
            "model": "file", "equation": True,
        }])
        self.assertTrue((self.folder / "uv/run.VQUD").is_file())
        fit = self.folder / "csv/calibration/run_fit.csv"
        with fit.open(newline="") as handle:
            self.assertEqual(next(csv.DictReader(handle))["model"], "file")
        snippet = self.snippet.read_text()
        self.assertIn(r"\irspeccalibration[slope=0.193613", snippet)
        self.assertIn("unknowns={csv/calibration/run_unknowns.csv}", snippet)
        self.assertNotIn("equation=false", snippet)
        self.assertTrue((self.folder / "csv/calibration/run_standard_summary.csv").is_file())

    def test_weighted_block_and_mixed_session(self):
        from irspec import session

        shutil.copyfile(DATA / "uvvis.vspd", self.folder / "run.vspd")
        self.session("--build", "none")
        entries = json.loads(self.manifest.read_text())
        cal = next(e for e in entries if e["file"].endswith(".VQUD"))
        cal.update(model="wls", weights="1/x^2", block=1, equation=False)
        self.manifest.write_text(json.dumps(entries))

        # The real fixtures begin at zero, where reciprocal weights are undefined.
        def export(module, argv, what):
            self.assertEqual(module, "vqud_tool")
            Path(str(argv[1]) + "_standard_summary.csv").write_text(
                "Block,Conc (mg/L),Absorbance (510nm)\n"
                "1,1,2\n1,2,5\n1,3,6\n2,1,5\n2,2,6\n")

        with patch.object(session, "must", side_effect=export):
            figures = session.run(self.folder, build="none")
        self.assertEqual([fig.kind for fig in figures], ["uvvis"])
        self.assertEqual(json.loads(self.manifest.read_text()), entries)
        self.assertIn("equation=false", self.snippet.read_text())
        self.assertNotIn("unknowns=", self.snippet.read_text())  # no stale samples from first run
        with (self.folder / "csv/calibration/run_fit.csv").open(newline="") as handle:
            row = next(csv.DictReader(handle))
        self.assertEqual((row["model"], row["weights"], row["block"]), ("wls", "1/x^2", "1"))

    @unittest.skipUnless(shutil.which("lualatex") and shutil.which("pdftotext"),
                         "needs LuaLaTeX and pdftotext to check the session snippet")
    def test_rerun_keeps_edited_model_and_draws_caption_without_equation(self):
        self.session("--build", "none")
        entry, = json.loads(self.manifest.read_text())
        entry.update(model="zero", equation=False, title="Through the origin")
        self.manifest.write_text(json.dumps([entry]))
        self.session("--build", "none")
        self.assertEqual(json.loads(self.manifest.read_text()), [entry])
        self.assertIn("intercept=0,", self.snippet.read_text())

        (self.folder / "report.tex").write_text(
            r"\documentclass{article}\usepackage{irspec}\begin{document}"
            r"\input{calibration_run.tex}\end{document}")
        env = {**os.environ, "TEXINPUTS": str(ROOT / "tex") + os.pathsep}
        run = subprocess.run(["lualatex", "-interaction=nonstopmode", "-halt-on-error",
                              "report.tex"], cwd=self.folder, env=env, capture_output=True,
                             text=True, timeout=60)
        missing = re.search(r"File `([^']+\.sty)' not found", run.stdout)
        if missing and missing[1] != "irspec.sty":
            self.skipTest(f"LuaLaTeX cannot find {missing[1]}")
        self.assertEqual(run.returncode, 0, run.stdout[-3500:])
        pdf = subprocess.check_output(["pdftotext", "-layout", "report.pdf", "-"],
                                      cwd=self.folder, text=True)
        self.assertIn("Figure 1. Through the origin", pdf)
        self.assertIn("Conc (mg/L)", pdf)
        self.assertNotRegex(pdf, r"A\s*=")
