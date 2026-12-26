"""irspec plot --only: one spectrum's figure is the session's, made without a session in the folder."""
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
sys.path.insert(0, str(ROOT / "tests"))
from irspec import cli, single, texout  # noqa: E402
from irspec.figure import read_figures  # noqa: E402
from test_backends import r_ready  # noqa: E402

DATA = ROOT / "tests" / "data"
LOOSE = {"PHENACETIN_CRUDE_LR1-2.SPA": "PHENACETIN_CRUDE_LR1-2.SPA", "phenacetin_T.jdx": "62-44-2-IR.jdx",
         "uvvis.vspd": "uvvis.vspd", "gc_lab4.RAW": "gc_lab4.RAW"}
TEX = shutil.which("lualatex") and shutil.which("pdftoppm")
try:
    import matplotlib  # noqa: F401
    MPL = True
except ImportError:
    MPL = False


def run(*argv):
    """(exit code or message, stdout) of `irspec <argv>`."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        try:
            cli.main([str(a) for a in argv])
        except SystemExit as err:
            return err.code or 0, out.getvalue()
    return 0, out.getvalue()


def tree(folder):
    return {p.relative_to(folder).as_posix(): p.read_bytes() for p in Path(folder).rglob("*") if p.is_file()}


class Only(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name) / "my lab"
        self.dir.mkdir()
        for name, loose in LOOSE.items():
            shutil.copy(DATA / name, self.dir / loose)
        (self.dir / "cas_names.json").write_text('{"62-44-2": "PHENACETIN"}', encoding="utf-8")

    def session(self, *options):
        self.assertEqual(run("session", self.dir, *options)[0], 0)
        return {f.csv: f for f in read_figures(self.dir / "figures.json")[0]}

    def files(self):
        return [e["file"] for e in json.loads((self.dir / "manifest.json").read_text(encoding="utf-8"))]

    def assert_same_as_session(self, names):
        """What --only works out for each file, against a session's figures.json and CSVs."""
        alone = {}
        for name in names:
            with single.worked_out(self.dir, name) as (work, stem, figures):
                for f in figures:
                    alone[f.csv] = f, (Path(work) / f.csv).read_bytes(), stem
        whole = self.session("--build", "none")
        self.assertEqual({k: v[0].to_entry() for k, v in alone.items()}, {k: f.to_entry() for k, f in whole.items()})
        for csv, (_, data, stem) in alone.items():
            self.assertEqual(data, (self.dir / csv).read_bytes(), csv)
            self.assertTrue(Path(csv).name.startswith(stem))

    def test_loose_files_give_the_sessions_figures(self):
        before = tree(self.dir)
        names = ["SPA/PHENACETIN_CRUDE_LR1-2.SPA", "62-44-2-IR.jdx", "uvvis", "gc_lab4"]
        with single.worked_out(self.dir, names[1]) as (_, stem, _):
            self.assertEqual(stem, "PHENACETIN")
        self.assertEqual(tree(self.dir), before)
        self.assert_same_as_session(names)

    def test_an_edited_manifest_counts_without_a_session(self):
        self.session("--build", "none")
        spa = self.files()[[f[:3] for f in self.files()].index("SPA")]
        for words in (["set", "title=100 % & more", "xmax=3000", "process.smooth=9"], ["peak", "auto", "--count", "4"]):
            self.assertEqual(run("edit", self.dir, spa, *words)[0], 0)
        with single.worked_out(self.dir, spa) as (_, _, (figure,)):
            self.assertEqual((len(figure.peaks), figure.xmax, figure.corrected), (4, 3000, True))
            self.assertTrue(figure.title.startswith("100 % & more"))
        self.assert_same_as_session(self.files())

    def test_a_neighbour_that_cannot_be_drawn_is_no_hindrance(self):
        shutil.copy(DATA / "phenacetin_quantir.jdx", self.dir)
        self.assertIn("peak_a", str(run("session", self.dir, "--build", "none")[0]))
        with single.worked_out(self.dir, "uvvis") as (_, _, figures):
            self.assertEqual(len(figures), 1)
        code, _ = run("plot", self.dir, "--only", "phenacetin_quantir", "--out", self.dir / "x")
        self.assertIn("peak_a", str(code))
        self.assertNotIn("irspec-", str(code))                 # the temporary folder

    def test_two_files_with_one_name_keep_the_names_a_session_gives(self):
        shutil.copy(DATA / "phenacetin_T.jdx", self.dir / "uvvis.jdx")
        self.assert_same_as_session(["jdx/uvvis.jdx", "uv/uvvis.vspd", "gc_lab4", "PHENACETIN_CRUDE_LR1-2", "62-44-2-IR"])

    def test_the_source_folder_is_complete_and_needs_no_tex(self):
        code, said = run("plot", self.dir, "--only", "uvvis", "--backend", "tex", "--formats", "source")
        folder = self.dir / "figures" / "uvvis_source"
        self.assertEqual((code, said), (0, f"wrote {folder}\n"))
        figure = self.session("--build", "none")["plain/uvvis.csv"]
        self.assertEqual((folder / "uvvis.tex").read_text(encoding="utf-8"), texout.render_tex([figure]))
        self.assertEqual((folder / "uvvis.md").read_text(encoding="utf-8"), texout.render_md([figure]))
        self.assertEqual((folder / "plain/uvvis.csv").read_bytes(), (self.dir / "plain/uvvis.csv").read_bytes())
        self.assertEqual((folder / "irspec.sty").read_bytes(), (ROOT / "tex/irspec.sty").read_bytes())
        self.assertTrue((folder / "irspec-fonts/STIXTwoText-Regular.ttf").is_file())

    def test_the_call_is_the_one_in_the_sessions_markdown(self):
        code, call = run("plot", self.dir, "--only", "gc_lab4", "--tex-call")
        self.assertEqual(code, 0)
        self.assertFalse((self.dir / "figures").exists())
        self.assertNotIn("clearpage", call)
        self.session("--build", "none", "--md-name", "all")
        self.assertIn(call, (self.dir / "all.md").read_text(encoding="utf-8"))

    @unittest.skipUnless(MPL, "matplotlib not installed")
    def test_matplotlib_draws_the_same_pixels(self):
        code, said = run("plot", self.dir, "--only", "gc_lab4", "--formats", "png", "--dpi", "50", "--size", "6x4")
        path = self.dir / "figures/matplotlib/gc_lab4.png"
        self.assertEqual((code, said.splitlines()[-1]), (0, f"wrote {path}"))
        alone = path.read_bytes()
        self.session("--build", "none")
        self.assertEqual(run("plot", self.dir, "--formats", "png", "--dpi", "50", "--size", "6x4")[0], 0)
        self.assertEqual(alone, path.read_bytes())
        self.assertEqual(run("plot", self.dir, "--only", "gc_lab4", "--dpi", "50", "--size", "6x4", "--no-caption")[0], 0)
        self.assertNotEqual(alone, path.read_bytes())

    @unittest.skipUnless(TEX, "lualatex or poppler not installed")
    def test_tex_draws_the_same_pixels(self):
        code, said = run("plot", self.dir, "--only", "gc_lab4", "--backend", "tex", "--formats", "pdf,png", "--dpi", "50")
        path = self.dir / "figures/gc_lab4.png"
        self.assertEqual((code, said), (0, f"wrote {path.with_suffix('.pdf')}\nwrote {path}\n"))
        self.assertEqual(path.with_suffix(".pdf").read_bytes()[:5], b"%PDF-")
        alone = path.read_bytes()
        path.unlink()
        for name in LOOSE.values():               # a page of several has its number at the foot
            if name != "gc_lab4.RAW":
                (self.dir / name).unlink()
        self.session("--build", "latex", "--formats", "png", "--dpi", "50")
        self.assertEqual(alone, path.read_bytes())

    @unittest.skipUnless(r_ready(), "R with ggplot2 and jsonlite not installed")
    def test_r_draws_one(self):
        self.assertEqual(run("plot", self.dir, "--only=gc_lab4", "--backend", "r", "--dpi", "40", "--no-caption")[0], 0)
        self.assertEqual([p.name for p in (self.dir / "figures/r").iterdir()], ["gc_lab4.png"])

    def test_what_cannot_be_asked(self):
        shutil.copy(DATA / "quant_510nm.vqud", self.dir)
        for words, said in ((["--only", "nope"], "no manifest entry"), (["--only", "quant_510nm"], "is a calibration"),
                            (["--only", "uvvis", "--formats", "source"], "unknown format")):
            self.assertIn(said, str(run("plot", self.dir, *words)[0]))
        for words in (["--backend", "tex"], ["--tex-call"], ["--only", "uvvis", "--backend", "tex", "--no-caption"]):
            self.assertEqual(run("plot", self.dir, *words)[0], 2)
        self.assertFalse((self.dir / "figures").exists())


if __name__ == "__main__":
    unittest.main()
