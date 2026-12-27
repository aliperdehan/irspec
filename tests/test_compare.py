"""irspec plot --compare, and what the Compare tab of the window asks for."""
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))
from irspec import compare, gui_api, layout, single  # noqa: E402
from test_single import DATA, TEX, run, tree  # noqa: E402

SPA, JDX = "PHENACETIN_CRUDE_LR1-2.SPA", "phenacetin_T.jdx"
GUI = ROOT / "src" / "irspec" / "data" / "gui"


class Folder(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name) / "my lab"
        self.dir.mkdir()
        for name in (SPA, JDX, "uvvis.vspd"):
            shutil.copy(DATA / name, self.dir)
        shutil.copy(DATA / "uvvis.vspd", self.dir / "uvvis_b.vspd")

    def call(self, *options, files=(SPA, JDX)):
        code, said = run("plot", self.dir, "--compare", *files, *options, "--tex-call")
        self.assertEqual(code, 0)
        return said


class Call(Folder):
    def panels(self, call):
        return [(csv, keys, [tuple(map(float, p.split("/")[:2])) for p in peaks.split(",") if p])
                for csv, keys, peaks in re.findall(r"\\labpanel\{(.*?)\}\{(.*)\}\{([\d./,-]*)\}%", call)]

    def test_together_all_labels_keep_clear_in_one_frame(self):
        before = tree(self.dir)
        call = self.call()
        self.assertEqual(tree(self.dir), before)
        self.assertIn("overlay colors={irspecred,irspecblue}", call)
        self.assertIn(r"legend entries={{PHENACETIN\_CRUDE\_LR1-2},", call)
        low, high = (float(re.search(key + r"=([-\d.]+)", call).group(1)) for key in ("ymin", "ymax"))
        low, high = layout.ylimits((low, high), low, high)
        panels = self.panels(call)
        self.assertEqual([csv for csv, _, _ in panels], ["plain/PHENACETIN_CRUDE_LR1-2.csv", "plain/phenacetin_T.csv"])
        self.assertTrue(all(len(peaks) > 20 for _, _, peaks in panels))
        unit = (high - low) / layout.HANG_FRAME_PT[1]
        near = layout.HANG_WIDE_PT * 3350 / layout.HANG_FRAME_PT[0]
        labels = [(x, ly, ly - 20 * unit) for _, _, peaks in panels for x, ly in peaks]
        for i, (x, top, bottom) in enumerate(labels):
            self.assertLessEqual(top, high)
            self.assertGreaterEqual(bottom, low)
            for x2, top2, bottom2 in labels[i + 1:]:
                if abs(x - x2) < near:
                    self.assertTrue(bottom >= top2 or bottom2 >= top, (x, x2))

    def test_stacked_each_has_its_own_axis_and_colour(self):
        call = self.call("--layout", "stacked")
        self.assertIn("layout=stack", call)
        for (_, keys, peaks), color, title in zip(self.panels(call), compare.COLORS, (r"PHENACETIN\_CRUDE\_LR1-2", "Phenacetin crude (test fixture)")):
            self.assertIn(f"trace color={color},", keys)
            self.assertIn("title={" + title + "}", keys)
            self.assertGreater(len(peaks), 20)
        self.assertEqual([p for _, _, p in self.panels(self.call("--layout", "stacked", "--no-labels"))], [[], []])

    def test_what_cannot_be_compared(self):
        for files, said in (((SPA,), "at least two"), ((SPA, SPA), "once"), ((SPA, "uvvis.vspd"), "different kinds"), ((SPA, "nope"), "no manifest entry")):
            code, _ = run("plot", self.dir, "--compare", *files)
            self.assertIn(said, str(code))
        with self.assertRaisesRegex(SystemExit, "at most 6"):
            compare.common_kind([{"file": f"{i}.SPA"} for i in range(7)])
        self.assertEqual(run("plot", self.dir, "--compare", SPA, JDX, "--backend", "r")[0], 2)
        self.assertFalse((self.dir / "figures").exists())

    def test_different_y_axes_only_one_above_another(self):
        run("session", self.dir, "--setup")
        run("edit", self.dir, "uvvis_b", "set", "axis=Epsilon")
        both = ("uvvis.vspd", "uvvis_b.vspd")
        code, _ = run("plot", self.dir, "--compare", *both, "--tex-call")
        self.assertIn("no y axis in common", str(code))
        self.assertIn("ylabel={Epsilon}", self.call("--layout", "stacked", files=both))

    def test_two_files_of_one_name_and_the_name_of_many(self):
        shutil.copy(DATA / JDX, self.dir / "PHENACETIN_CRUDE_LR1-2.jdx")
        self.assertEqual(len({csv for csv, _, _ in self.panels(self.call(files=(SPA, "PHENACETIN_CRUDE_LR1-2.jdx")))}), 2)
        self.assertEqual(compare.file_stem(["a", "b"]), "a_with_b")
        self.assertEqual(compare.file_stem(["a" * 60, "b" * 60, "c"]), "a" * 60 + "_with_2_others")

    def test_the_colours_are_the_same_everywhere(self):
        style = (ROOT / "tex" / "irspec.sty").read_text(encoding="utf-8")
        light = (GUI / "app.css").read_text(encoding="utf-8").split("prefers-color-scheme: dark")[0]
        for n, (name, value) in enumerate(compare.COLORS.items(), 1):
            self.assertIn(r"\providecolor{%s}{HTML}{%s}" % (name, value[1:].upper()), style)
            self.assertRegex(light, rf"--c{n}: {value};")
        self.assertIn(f"const COMPARED = {len(compare.COLORS)};", (GUI / "app.js").read_text(encoding="utf-8"))


@unittest.skipUnless(TEX, "needs lualatex and poppler")
class Drawn(Folder):
    def test_one_page_each_and_the_source_builds(self):
        for arrange in compare.LAYOUTS:
            with self.subTest(arrange=arrange):
                out = self.dir / arrange
                code, said = run("plot", self.dir, "--compare", SPA, JDX, "--layout", arrange, "--formats", "pdf,png,source", "--dpi", "40", "--out", out)
                self.assertEqual(code, 0, said)
                name = "PHENACETIN_CRUDE_LR1-2_with_phenacetin_T"
                self.assertEqual(sorted(p.name for p in out.iterdir()), [f"{name}.pdf", f"{name}.png", f"{name}_source"])
                self.assertEqual(len(list((out / f"{name}_source" / "plain").iterdir())), 2)

    def test_the_space_between_panels(self):
        """`stack sep` is the space between the two frames."""
        try:
            import pdfplumber
        except ImportError:
            self.skipTest("needs pdfplumber")
        run("plot", self.dir, "--compare", SPA, JDX, "--layout", "stacked", "--no-labels")
        with pdfplumber.open(next((self.dir / "figures").glob("*.pdf"))) as pdf:
            self.assertEqual(len(pdf.pages), 1)
            frames = sorted((r for r in pdf.pages[0].rects if r["width"] > 400 and r["height"] > 50), key=lambda r: r["top"])
        self.assertEqual(len(frames), 2)
        self.assertAlmostEqual(frames[1]["top"] - frames[0]["bottom"], compare.BETWEEN_PT * 72 / 72.27, delta=0.6)


class Window(Folder):
    def setUp(self):
        super().setUp()
        self.api = gui_api.Api(self.dir)
        self.addCleanup(self.api.close)
        self.files = ["SPA/" + SPA, "jdx/" + JDX]

    def post(self, path, status=200, **asked):
        got, answer = self.api.change(path, asked)
        self.assertEqual(got, status, answer)
        return answer

    def test_r_is_that_of_irspec_corr(self):
        run("session", self.dir, "--build", "none")
        code = subprocess.run([sys.executable, "-m", "irspec", "corr", "plain/PHENACETIN_CRUDE_LR1-2_plain.csv", "plain/phenacetin_T.csv"],
                              cwd=self.dir, env={**__import__("os").environ, "PYTHONPATH": str(ROOT / "src")}, capture_output=True, text=True)
        answer = self.post("/api/compare", files=self.files, layout="stacked", labels=False)
        self.assertIsNone(answer["r"][0])
        self.assertAlmostEqual(answer["r"][1], float(code.stdout.split()[0]), 3)
        self.assertRegex(answer["command"], r"--compare SPA/\S+ jdx/\S+ --layout stacked --no-labels$")
        self.assertEqual(self.post("/api/compare", files=["uv/uvvis.vspd", "uv/uvvis_b.vspd"])["r"], [None, None])

    def test_the_command_and_the_call(self):
        wish = {"files": self.files, "layout": "together", "labels": True}
        said = self.post("/api/export", by="tex", formats=["pdf"], compare=wish, only_say=True) if TEX else None
        if said:
            self.assertRegex(said["commands"][0], r"^irspec plot \S.* --compare SPA/\S+ jdx/\S+ --backend tex --formats pdf$")
        self.assertEqual(self.post("/api/call", compare=wish)["call"], single.compare_call(self.dir, self.files))
        self.assertFalse((self.dir / "manifest.json").exists())

    def test_a_picture_of_it(self):
        data = b"\x89PNG\r\n\x1a\n"
        status, answer = self.api.picture({"compare": json.dumps(self.files), "as": "png", "part": "1000-1800"}, io.BytesIO(data), len(data))
        self.assertEqual((status, answer["files"][0]["name"]), (200, "figures/window/PHENACETIN_CRUDE_LR1-2_with_phenacetin_T_1000-1800.png"))

    def test_wrong_wishes(self):
        for asked in ({}, {"files": "x"}, {"files": self.files, "layout": "pile"}):
            self.post("/api/compare", 400, **asked)
        self.post("/api/compare", 404, files=[self.files[0], "../secret.SPA"])
        self.post("/api/compare", 422, files=[self.files[0], "uv/uvvis.vspd"])
        self.assertEqual(self.api.picture({"compare": "[", "as": "png"}, io.BytesIO(b""), 0)[0], 400)


if __name__ == "__main__":
    unittest.main()
