"""The labels of an IR figure that shows a part of the y axis, and those under a deep band."""
import json
import math
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import irtex  # noqa: E402
from irspec import cli, layout, spa_peaks, spa_tool  # noqa: E402

SPA = "PHENACETIN_CRUDE_LR1-2.SPA"


def quiet(*argv):
    import contextlib
    import io
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        cli.main([str(a) for a in argv])


def hung(peaks, xlim, ylim, whole=104.0, stored=None):
    own = [ly for _, _, ly in spa_peaks.assign_label_y(peaks)]
    return layout.hang_labels([(x, y, ly) for (x, y), ly in zip(peaks, stored or own)], own, xlim, ylim, whole)


class Hanging(unittest.TestCase):
    row = [(1000 + 30 * i, 60 + i % 3) for i in range(9)]      # a staircase of 5 %T a step in the whole figure

    def test_a_figure_whose_labels_fit_is_left_alone(self):
        self.assertIsNone(hung(self.row, (4000, 650), (-10, 100)))

    def test_every_label_is_in_the_frame_and_none_on_another(self):
        for xlim, ylim in (((4000, 650), (40, 90)), ((1300, 900), (40, 90)), ((4000, 650), (57, 66))):
            labels, leader = hung(self.row, xlim, ylim)
            unit = (ylim[1] - ylim[0]) / layout.HANG_FRAME_PT[1]
            self.assertEqual([x for x, _, _ in labels], [x for x, _ in self.row])
            self.assertAlmostEqual(leader, layout.LEADER_UNITS * (ylim[1] - ylim[0]) / 104)
            for x, _, ly in labels:
                self.assertGreaterEqual(ly - 21 * unit, ylim[0] - 1e-9)
                self.assertLessEqual(ly, ylim[1])
        labels, _ = hung(self.row, (4000, 650), (40, 90))
        near = layout.HANG_WIDE_PT * 3350 / layout.HANG_FRAME_PT[0]
        for i, (x, _, a) in enumerate(labels):
            for x2, _, b in labels[i + 1:]:
                if x2 - x < near:
                    self.assertGreater(abs(a - b), 21 * 50 / layout.HANG_FRAME_PT[1])

    def test_a_band_outside_the_frame_has_no_label(self):
        labels, _ = hung([(1000, 60), (1700, 95), (2500, 20)], (4000, 650), (40, 90))
        self.assertEqual([x for x, _, _ in labels], [1000])

    def test_a_label_placed_by_hand_stays_while_it_fits(self):
        labels, _ = hung([(1000, 60), (1700, 70)], (4000, 650), (45, 90), stored=[52.0, 30.0])
        self.assertEqual(labels[0], (1000, 60, 52.0))
        self.assertGreater(labels[1][2], 45)


class Crop(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        shutil.copy(ROOT / "tests" / "data" / SPA, self.tmp)
        quiet("session", self.tmp, "--build", "none")

    def read(self, name):
        return json.loads((self.tmp / name).read_text(encoding="utf-8"))[0]

    def test_the_figure_gets_new_heights_and_the_manifest_keeps_its_own(self):
        whole, stored = self.read("figures.json"), self.read("manifest.json")["peaks"]
        self.assertNotIn("leader", whole)
        quiet("edit", self.tmp, SPA, "set", "xmin=1138", "xmax=2144", "ymin=28.1", "ymax=88.1")
        quiet("session", self.tmp, "--build", "none")
        crop = self.read("figures.json")
        inside = [x for x, _ in stored if 1138 <= x <= 2000]      # the band at 2018.1 is above the frame
        self.assertEqual(sorted(x for x, _ in crop["peaks"]), sorted(inside))
        self.assertTrue(all(28 < ly < 88 for _, ly in crop["peaks"]))
        self.assertLess(crop["leader"], 3)
        self.assertEqual(self.read("manifest.json")["peaks"], stored)
        quiet("edit", self.tmp, SPA, "unset", "xmin", "xmax", "ymin", "ymax")
        quiet("session", self.tmp, "--build", "none")
        self.assertEqual(self.read("figures.json"), whole)

    def test_y_fits_what_x_shows(self):
        """TeX's frame of this crop, read from its PDF on 2026-12-27: 12.66 to 94.59."""
        x, y = spa_tool.read_spa(str(ROOT / "tests" / "data" / SPA))
        _, (bottom, top), _, _ = layout.frame(x, y, xmin=700, xmax=1500, ymin=20)
        self.assertAlmostEqual(bottom, 12.66, delta=0.05)
        self.assertAlmostEqual(top, 94.59, delta=0.05)


@unittest.skipUnless(shutil.which("lualatex"), "needs LuaLaTeX")
class DeepBand(unittest.TestCase):
    """The style makes room under the axis for the label of a deep band, unless ymin is set."""

    def frames(self, *options):
        try:
            import pdfplumber
        except ImportError:
            self.skipTest("needs pdfplumber")
        rows = ["wavenumber,intensity"] + [
            f"{x},{98 - 80 * math.exp(-((x - 1668) / 18) ** 2) - 40 * math.exp(-((x - 1100) / 20) ** 2):.4f}"
            for x in range(4000, 649, -2)]
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "deep.csv").write_text("\n".join(rows) + "\n", encoding="utf-8")
            pdf = irtex.build(self, "\\clearpage ".join(
                r"\irspectrum[%s]{deep.csv}{T}{1668.1/13.0,1100.0/53.0}{c}" % o for o in options), tmp)
            out = []
            with pdfplumber.open(pdf) as doc:
                for page, o in zip(doc.pages, options):
                    left, right = (1800, 1500) if "xmin" in o else (4000, 650)
                    box = max(page.rects, key=lambda r: r["width"] * r["height"])
                    label = [c for c in page.chars if not c["upright"] and c["size"] < 9
                             and abs((c["x0"] + c["x1"]) / 2 - (box["x0"] + (left - 1668.1) / (left - right) * box["width"])) < 6]
                    self.assertEqual(sorted(c["text"] for c in label), sorted("1668.1"))
                    out.append((max(c["bottom"] for c in label), box["bottom"]))
        return out

    def test_the_label_is_whole_unless_the_call_says_ymin(self):
        short, crop, tall, own = self.frames("height=1.5in", "height=1.5in,xmin=1500,xmax=1800", "height=7in",
                                             "height=1.5in,ymin=10")
        for label, frame in (short, crop, tall):
            self.assertLessEqual(label, frame)
        self.assertGreater(*own)                              # an explicit ymin wins


if __name__ == "__main__":
    unittest.main()
