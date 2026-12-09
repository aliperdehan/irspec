"""Check the TDS archive and compile its extracted manual."""

import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from irspec import __version__

ROOT = Path(__file__).resolve().parents[1]
STYLE = Path("tex/latex/irspec/irspec.sty")
DOC = Path("doc/latex/irspec")
MANUAL_FILES = {"irspec.pdf", "irspec.tex", "README.md", "LICENSE-LPPL-1.3c.txt"}


def missing_package(output):
    return re.search(r"LaTeX Error: File `([^']+\.sty)' not found", output)


class CtanBundle(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not any(shutil.which(engine) for engine in ("lualatex", "pdflatex")):
            raise unittest.SkipTest("CTAN bundle needs lualatex or pdflatex to build the manual")
        scratch = tempfile.TemporaryDirectory()
        cls.addClassCleanup(scratch.cleanup)
        cls.folder = Path(scratch.name)
        result = subprocess.run(
            [sys.executable, str(ROOT / "scripts/build_ctan.py"), str(cls.folder)],
            capture_output=True, text=True, timeout=180,
        )
        missing = missing_package(result.stderr)
        if missing and missing[1] != STYLE.name:
            raise unittest.SkipTest(f"CTAN manual build cannot find {missing[1]}")
        if result.returncode:
            raise AssertionError(result.stdout + result.stderr)
        cls.archive = cls.folder / f"irspec-{__version__}.tds.zip"

    def test_contents(self):
        members = {STYLE.as_posix(), *((DOC / name).as_posix() for name in MANUAL_FILES)}
        with ZipFile(self.archive) as bundle:
            self.assertEqual(set(bundle.namelist()), members)
            self.assertEqual(bundle.read(STYLE.as_posix()), (ROOT / "tex/irspec.sty").read_bytes())
            self.assertEqual(bundle.read((DOC / "LICENSE-LPPL-1.3c.txt").as_posix()),
                             (ROOT / "LICENSE-LPPL-1.3c.txt").read_bytes())
            self.assertTrue(bundle.read((DOC / "irspec.pdf").as_posix()).startswith(b"%PDF-"))

    @unittest.skipUnless(shutil.which("pdftotext"), "needs pdftotext to check the manual figure")
    def test_calibration_example_is_drawn(self):
        with ZipFile(self.archive) as bundle:
            pdf = bundle.read((DOC / "irspec.pdf").as_posix())
        text = subprocess.check_output(["pdftotext", "-layout", "-", "-"], input=pdf).decode()
        self.assertRegex(text, r"Figure \d+\. Calibration of the standards\.")
        self.assertIn("0.9900", text)

    def test_extracted_manual_compiles(self):
        for name in ("lualatex", "pdflatex"):
            with self.subTest(engine=name):
                engine = shutil.which(name)
                if engine is None:
                    self.skipTest(f"{name} is absent")
                tree = self.folder / name
                with ZipFile(self.archive) as bundle:
                    bundle.extractall(tree)
                doc = tree / DOC
                env = {**os.environ, "TEXMFHOME": str(tree), "TEXINPUTS": os.pathsep}
                for variable, directory in (("TEXMFVAR", "var"), ("TEXMFCONFIG", "config"),
                                            ("TEXMFCACHE", "cache")):
                    path = Path("tex-state") / directory
                    (doc / path).mkdir(parents=True)
                    env[variable] = str(path)
                (doc / "irspec.pdf").unlink()
                result = subprocess.run(
                    [engine, "-recorder", "-no-shell-escape", "-interaction=nonstopmode",
                     "-halt-on-error", "irspec.tex"],
                    cwd=doc, env=env, capture_output=True, text=True, timeout=180,
                )
                missing = missing_package(result.stdout)
                if missing and missing[1] != STYLE.name:
                    self.skipTest(f"{name} cannot find {missing[1]}")
                self.assertEqual(result.returncode, 0, result.stdout[-6000:] + result.stderr)
                self.assertTrue((doc / "irspec.pdf").is_file())
                recorder = (doc / "irspec.fls").read_text(encoding="utf-8")
                styles = {(doc / line[6:]).resolve() for line in recorder.splitlines()
                          if line.startswith("INPUT ") and line.endswith("/irspec.sty")}
                self.assertEqual(styles, {(tree / STYLE).resolve()})
