"""Measure the calibration macro's supplied models, captions and plot marks."""
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parents[1]
TEX = r"""
\documentclass{article}
\usepackage{irspec}
\irspecsetup{furniture=false}
\newcounter{calhooks}
\renewcommand\irspecbeforefloat{\par\stepcounter{calhooks}}
\newdimen\calwidth
\newdimen\calheight
\newcommand\measureaxis{%
  \coordinate (callower) at (rel axis cs:0,0);
  \coordinate (calupper) at (rel axis cs:1,1);
  \pgfpointdiff{\pgfpointanchor{callower}{center}}%
               {\pgfpointanchor{calupper}{center}}%
  \pgfgetlastxy\calx\caly
  \calwidth=\calx\relax \calheight=\caly\relax
  \showthe\calwidth \showthe\calheight
}
\begin{document}
\irspeccalibration[width=8cm,height=5cm,scale only axis,
  enlarge x limits=false,enlarge y limits=false,
  xmin=0,xmax=4,ymin=0,ymax=2.5,slope=.5,intercept=.15,r2=.9876,
  digits=3,eqpos=north west,errorbars=true,unknowns={unknown.csv},
  execute at end axis={\pgfplotsextra{\measureaxis}}][H]{points.csv}{Stored line}
\clearpage
\irspeccalibration[width=8cm,height=5cm,scale only axis,
  enlarge x limits=false,enlarge y limits=false,
  xmin=0,xmax=4,ymin=0,ymax=2.5,slope=.5,intercept=.15,equation=false]
  [H]{points.csv}{Unannotated line}
\clearpage
\irspeccalibration[width=8cm,height=5cm,scale only axis,
  enlarge x limits=false,enlarge y limits=false,
  xmin=0,xmax=4,ymin=0,ymax=2.5,coeffs={.15,-.2,.2},r2=.9,
  xlabel={Amount},eqpos=south east][H]{points.csv}{Polynomial line}
\clearpage
\labplot[kind=calibration,width=8cm,height=5cm,
  slope=.5,intercept=.15,equation=false,errorbars=true][none]{nospread.csv}{}{Inline line}
\typeout{CAL-SHARED-HOOKS: \arabic{calhooks}; FIGURES: \thefigure}
\end{document}
"""


@unittest.skipUnless(shutil.which("lualatex"), "needs LuaLaTeX for calibration figures")
class CalibrationTeX(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.folder = Path(tmp.name)
        (cls.folder / "calibration.tex").write_text(TEX, encoding="utf-8")
        (cls.folder / "points.csv").write_text(
            "Concentration (mg/L),Absorbance (510 nm),spread\n"
            "0,.25,.04\n1,.72,.28\n2,1.2,\n4,2.2,.05\n")
        (cls.folder / "nospread.csv").write_text("Concentration,Absorbance\n0,.25\n4,2.2\n")
        # TeX gets the second coordinate from the line at x=3, not from the CSV's y.
        (cls.folder / "unknown.csv").write_text(
            'concentration,absorbance,name\n3,9,"Unknown, one"\n,8,no root\n')
        env = {**os.environ, "TEXINPUTS": str(ROOT / "tex") + os.pathsep}
        run = subprocess.run(["lualatex", "-interaction=nonstopmode", "calibration.tex"],
                             cwd=cls.folder, env=env, capture_output=True, text=True, timeout=60)
        cls.log = (cls.folder / "calibration.log").read_text(encoding="utf-8")
        missing = re.search(r"File `([^']+\.sty)' not found", cls.log)
        if missing and missing[1] != "irspec.sty":
            raise unittest.SkipTest(f"LuaLaTeX cannot find {missing[1]}")
        if not (cls.folder / "calibration.pdf").is_file() or "\n!" in cls.log:
            errors = "\n".join(line for line in cls.log.splitlines() if line.startswith("!"))
            raise AssertionError(errors or run.stdout[-3000:])

    def test_shared_placement_and_dimensions(self):
        self.assertIn("CAL-SHARED-HOOKS: 3; FIGURES: 4", self.log)
        dimensions = re.findall(r"^> ([0-9.]+)pt\.", self.log, re.M)
        self.assertEqual(len(dimensions), 2)
        for actual, cm in zip(dimensions, (8, 5)):
            self.assertAlmostEqual(float(actual), cm * 72.27 / 2.54, delta=.1)

    @unittest.skipUnless(shutil.which("pdftotext"), "needs pdftotext to check calibration labels")
    def test_equations_and_labels(self):
        output = subprocess.check_output(["pdftotext", "-layout", "calibration.pdf", "-"],
                                         cwd=self.folder, text=True)
        linear, hidden, poly, inline = output.split("\f")[:4]
        for word in ("Concentration (mg/L)", "Absorbance (510 nm)", "Figure 1. Stored line",
                     "0.500", "0.150", "0.988"):
            with self.subTest(text=word):
                self.assertIn(word, linear.replace("\n", ""))
        self.assertIn("Figure 2. Unannotated line", hidden)
        self.assertNotIn("0.500", hidden)
        for word in ("Amount", "0.2000", "0.1500", "0.9000", "Figure 3. Polynomial line"):
            self.assertIn(word, poly)
        self.assertIn("Figure 4. Inline line", inline)

    @unittest.skipUnless(shutil.which("pdftoppm"), "needs pdftoppm to measure calibration ink")
    def test_guides_replicates_and_model_ink(self):
        rasters = self.folder / "raster"
        subprocess.run(["pdftoppm", "-r", "144", "-f", "1", "-l", "3", "-png",
                        "calibration.pdf", str(rasters)], cwd=self.folder, check=True,
                       capture_output=True)
        marked, plain, poly = [Image.open(f"{rasters}-{i}.png").convert("RGB") for i in (1, 2, 3)]
        # Fit-colour extrema give the data-to-page transform without depending on the margins.
        rgb = plain.load()
        red = [(x, y) for y in range(plain.height) for x in range(plain.width)
               if (p := rgb[x, y])[0] > 130 and p[1] < 100 and p[2] < 100]
        x0, x1 = min(x for x, _ in red), max(x for x, _ in red)
        y0, y1 = max(y for _, y in red), min(y for _, y in red)
        self.assertAlmostEqual(x1 - x0, 8 / 2.54 * 144, delta=3)
        self.assertAlmostEqual(y0 - y1, 5 / 2.54 * 144 * 2 / 2.5, delta=3)

        def pixel(c, a):
            return round(x0 + (x1 - x0) * c / 4), round(y0 - (y0 - y1) * (a - .15) / 2)

        diff = ImageChops.difference(marked, plain)
        for point in ((1, .95), (3, .7), (2.5, 1.65), (3, 1.65)):
            x, y = pixel(*point)
            self.assertIsNotNone(diff.crop((x - 5, y - 5, x + 6, y + 6)).getbbox(), point)
        x, y = pixel(2, .55)
        poly_red = [(p[0] > 130 and p[1] < 100 and p[2] < 100)
                    for p in (poly.getpixel((i, j)) for i in range(x - 4, x + 5)
                              for j in range(y - 4, y + 5))]
        self.assertTrue(any(poly_red), "the supplied quadratic passes through (2, .55)")
