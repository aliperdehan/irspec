"""Check peer-share Markdown and compile the standalone TeX with LuaLaTeX."""
import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from irspec import ir_organize, session as session_cmd, texout  # noqa: E402
from irspec.figure import Figure  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "tests" / "data"
STYLE = ROOT / "src" / "irspec" / "data" / "irspec.sty"
HAVE_LUALATEX = shutil.which("lualatex") is not None
HAVE_STIX = shutil.which("fc-list") and "STIX Two Text" in subprocess.run(
    ["fc-list"], capture_output=True, text=True).stdout


def session(d):
    """A session folder with the author's SPA and the T .jdx, processed the way
    `ir_organize --no-pdf` does; returns (folder, results)."""
    folder = Path(d) / "session_29-09"
    folder.mkdir()
    shutil.copy(DATA / "PHENACETIN_CRUDE_LR1-2.SPA", folder)
    shutil.copy(DATA / "phenacetin_T.jdx", folder / "62-44-2-IR.jdx")
    ir_organize.organize(str(folder), False)
    entries = ir_organize.build_manifest(str(folder), {}, "name")
    csv_dir, plain_dir = folder / "csv", folder / "plain"
    csv_dir.mkdir(exist_ok=True)
    plain_dir.mkdir(exist_ok=True)
    results = []
    for e in entries:
        path = str(folder / e["file"])
        proc = ir_organize.process_spa if path.lower().endswith(ir_organize.SPA_EXT) \
            else ir_organize.process_jdx
        results.append(proc(path, e, str(csv_dir), str(plain_dir)))
    return folder, results


class RenderMd(unittest.TestCase):
    def test_equals_ir_organize_render_md(self):
        with tempfile.TemporaryDirectory() as d:
            folder, results = session(d)
            old = ir_organize.render_md(results, str(folder))
            figs = [Figure.from_organize_result(r, str(folder)) for r in results]
            self.assertEqual(texout.render_md(figs), old)

    def test_percent_in_csv_uses_a_scoped_other_catcode(self):
        for kind in ("ir", "uvvis"):
            fig = Figure(csv="plain/sample%1_plain.csv", title="100%", kind=kind)
            for render in (texout.render_md, texout.render_tex):
                with self.subTest(kind=kind, render=render.__name__):
                    output = render([fig])
                    start = output.index(r"\begingroup\catcode`\%=12")
                    name = output.index("{plain/sample%1_plain.csv}", start)
                    end = output.index(r"\endgroup", name)
                    self.assertLess(start, name)
                    self.assertLess(name, end)
                    self.assertIn(r"100\%", output[name:end])

    def test_entry_round_trip(self):
        f = Figure(csv="plain/x.csv", title="Methanol", axis="Absorbance",
                   peaks=[(3316.0, 76.3), (1022.1, 26.8)], ymin=20)
        self.assertEqual(Figure.from_entry(f.to_entry()), f)
        self.assertEqual(f.peaklist(), "3316.0/76.3,1022.1/26.8")


def build(tex_dir):
    r = subprocess.run(["lualatex", "-recorder", "-interaction=nonstopmode",
                        "-halt-on-error", "fig.tex"],
                       cwd=tex_dir, capture_output=True, text=True)
    log = (Path(tex_dir) / "fig.log").read_text(errors="replace")
    return r.returncode, log


def raster(pdf, out_prefix):
    subprocess.run(["pdftoppm", "-r", "100", "-png", str(pdf), str(out_prefix)], check=True)
    return Path(f"{out_prefix}-1.png")


class WriteStyle(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.folder = Path(scratch.name)
        self.style = self.folder / STYLE.name

    def write(self):
        stderr = io.StringIO()
        with redirect_stderr(stderr):
            texout.write_style(self.folder)
        return stderr.getvalue()

    def assert_note(self, note):
        self.assertEqual(len(note.splitlines()), 1)
        self.assertIn(str(self.style), note)
        self.assertIn("Delete it", note)
        self.assertIn("fresh copy", note)

    def test_writes_missing_style(self):
        self.assertEqual(self.write(), "")
        self.assertEqual(self.style.read_bytes(), STYLE.read_bytes())

    def test_leaves_identical_style_without_rewriting(self):
        shutil.copyfile(STYLE, self.style)
        os.utime(self.style, (1, 1))
        stamp = self.style.stat().st_mtime_ns
        self.assertEqual(self.write(), "")
        self.assertEqual(self.style.stat().st_mtime_ns, stamp)

    def test_keeps_a_different_style_and_prints_one_note(self):
        original = b"% Local style\n"
        self.style.write_bytes(original)
        note = self.write()
        self.assertEqual(self.style.read_bytes(), original)
        self.assert_note(note)

    def test_keeps_symlinks_without_writing_through_them(self):
        target = self.folder / "target.sty"
        self.style.symlink_to(target.name)
        original = b"% Local style\n"
        for contents in (None, original, STYLE.read_bytes()):
            with self.subTest(contents="missing" if contents is None else len(contents)):
                if contents is not None:
                    target.write_bytes(contents)
                note = self.write()
                self.assertEqual(os.readlink(self.style), target.name)
                self.assertEqual(target.read_bytes() if target.exists() else None, contents)
                self.assert_note(note)

    @unittest.skipUnless(HAVE_LUALATEX, "needs lualatex")
    def test_latex_build_uses_the_kept_style(self):
        custom = (
            b"\\AtBeginDocument{\\newwrite\\styleproof"
            b"\\immediate\\openout\\styleproof=loaded.txt "
            b"\\immediate\\write\\styleproof{Local style loaded}"
            b"\\immediate\\closeout\\styleproof}\n"
        ) + STYLE.read_bytes()
        self.style.write_bytes(custom)
        shutil.copyfile(DATA / "golden_plain.csv", self.folder / "trace.csv")
        fig = Figure(csv="trace.csv", title="Custom style", ymin=20)
        with redirect_stderr(io.StringIO()):
            pdf = session_cmd.build_latex(str(self.folder), "fig", [fig])
        self.assertTrue(Path(pdf).is_file())
        self.assertEqual(self.style.read_bytes(), custom)
        self.assertEqual((self.folder / "loaded.txt").read_text().strip(), "Local style loaded")


@unittest.skipUnless(HAVE_LUALATEX and HAVE_STIX, "needs lualatex and STIX Two Text")
class RenderTex(unittest.TestCase):
    def make(self, d, name):
        wd = Path(d) / name
        wd.mkdir()
        (wd / "plain").mkdir()
        shutil.copy(DATA / "golden_plain.csv", wd / "plain" / "p.csv")
        fig = Figure(csv="plain/p.csv", title="Phenacetin (crude)",
                     peaks=[(1241.9, 40.0), (1511.0, 55.0), (2980.0, 90.0)], ymin=20)
        (wd / "fig.tex").write_text(texout.render_tex([fig]), encoding="utf-8")
        texout.write_style(wd, with_fonts=True)
        return wd

    def test_loads_the_local_irspec_style(self):
        with tempfile.TemporaryDirectory() as d:
            wd = self.make(d, "build")
            (wd / "nulabreport.sty").write_text(r"\errmessage{Unexpected report style}",
                                               encoding="utf-8")
            rc, log = build(wd)
            self.assertEqual(rc, 0, log[-600:])
            inputs = (wd / "fig.fls").read_text(encoding="utf-8").splitlines()
            self.assertIn("INPUT ./irspec.sty", inputs)

    def test_bundled_fonts_draw_what_the_installed_ones_do(self):
        """On a machine without STIX Two the .tex loads irspec-fonts/ beside it.
        Simulated by skipping the installed fonts: the PDF must embed STIX Two
        (not TeX's default) and match the installed-font page to rasterisation noise."""
        from PIL import Image, ImageChops
        import numpy as np
        with tempfile.TemporaryDirectory() as d:
            a = self.make(d, "installed")
            rc, log = build(a)
            self.assertEqual(rc, 0, log[-600:])
            b = self.make(d, "bundled")
            (b / "fig.tex").write_text(texout.render_tex(
                [Figure(csv="plain/p.csv", title="Phenacetin (crude)",
                        peaks=[(1241.9, 40.0), (1511.0, 55.0), (2980.0, 90.0)], ymin=20)],
                bundled_fonts=True), encoding="utf-8")
            self.assertTrue((b / "irspec-fonts" / "OFL.txt").exists())
            rc, log = build(b)
            self.assertEqual(rc, 0, log[-600:])
            names = subprocess.run(["pdffonts", str(b / "fig.pdf")], capture_output=True,
                                   text=True).stdout
            self.assertIn("STIXTwoText", names)
            self.assertIn("STIXTwoMath", names)
            self.assertNotIn("LMRoman", names)
            pa = Image.open(raster(a / "fig.pdf", Path(d) / "a")).convert("L")
            pb = Image.open(raster(b / "fig.pdf", Path(d) / "b")).convert("L")
            # The system STIX Two Math is CFF (.otf), the bundled one TrueType: the
            # same design rasterised a little differently (measured: at most 26 of
            # 255 grey levels, on 0.3 % of the pixels).
            diff = np.array(ImageChops.difference(pa, pb))
            self.assertLessEqual(int(diff.max()), 48, "bundled fonts draw something else")
            self.assertLess(float((diff > 0).mean()), 0.005)


if __name__ == "__main__":
    unittest.main()
