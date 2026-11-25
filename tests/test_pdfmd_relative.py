import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from irspec import ir_organize, session


ROOT = Path(__file__).resolve().parents[1]
PDFMD = ir_organize.find_pdfmd()
LUALATEX = shutil.which("lualatex")

# Pandoc builds in a disposable output directory. Keep the recorder before
# Pandoc cleans up, while running the real LuaLaTeX with its original arguments.
RECORD_LATEX = """#!/bin/sh
outdir=.
next_is_outdir=
for arg do
    if [ -n "$next_is_outdir" ]; then
        outdir=$arg
        next_is_outdir=
        continue
    fi
    case "$arg" in
        -output-directory) next_is_outdir=yes ;;
        -output-directory=*) outdir=${arg#*=} ;;
    esac
done
"$IRSPEC_TEST_LUALATEX" -recorder "$@" || exit "$?"
for record in "$outdir"/*.fls; do
    if [ -f "$record" ]; then cat "$record" >> "$IRSPEC_TEST_RECORDER"; fi
done
"""


class PdfmdRelative(unittest.TestCase):
    def test_relative_override_survives_session_cwd(self):
        with tempfile.TemporaryDirectory(dir=".") as d:
            root = Path(d).resolve()
            tool = root / "pdfmd.py"
            tool.write_text("import pathlib, sys\npathlib.Path(sys.argv[1]).with_suffix('.pdf').touch()\n")
            folder = root / "session"
            folder.mkdir()
            md = folder / "ir.md"
            md.touch()
            rel = os.path.relpath(tool)
            with patch.dict(os.environ, {"PDFMD": rel}):
                for override in (rel, None):
                    self.assertEqual(Path(ir_organize.build_pdf(str(md), override)), folder / "ir.pdf")
                    (folder / "ir.pdf").unlink()

    def test_auto_builds_markdown_with_the_bundled_style(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            tool = root / "pdfmd.py"
            tool.write_text(
                "from pathlib import Path\n"
                "import sys\n"
                "assert Path('irspec.sty').read_bytes() == Path(sys.argv[0]).with_suffix('.sty').read_bytes()\n"
                "Path(sys.argv[1]).with_suffix('.pdf').touch()\n",
                encoding="utf-8",
            )
            shutil.copyfile(ROOT / "src" / "irspec" / "data" / "irspec.sty", root / "pdfmd.sty")
            folder = root / "session"
            folder.mkdir()
            shutil.copy(ROOT / "tests" / "data" / "PHENACETIN_CRUDE_LR1-2.SPA", folder)
            with patch.dict(os.environ, {"PATH": ""}):
                session.run(str(folder), build="auto", pdfmd=str(tool), md_name="ir")
            self.assertTrue((folder / "ir.pdf").is_file())

    @unittest.skipUnless(PDFMD, "needs pdfmd")
    @unittest.skipUnless(LUALATEX and shutil.which("pandoc"), "needs LuaLaTeX and Pandoc")
    def test_real_markdown_build_loads_the_local_style(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            folder = root / "session"
            folder.mkdir()
            shutil.copy(ROOT / "tests" / "data" / "PHENACETIN_CRUDE_LR1-2.SPA", folder)
            bin_dir = root / "bin"
            bin_dir.mkdir()
            engine = bin_dir / "lualatex"
            engine.write_text(RECORD_LATEX, encoding="utf-8")
            engine.chmod(0o755)
            recorder = root / "record.fls"
            env = {
                "PATH": str(bin_dir) + os.pathsep + os.environ["PATH"],
                "IRSPEC_TEST_LUALATEX": LUALATEX,
                "IRSPEC_TEST_RECORDER": str(recorder),
                "PDFMD_CONFIG": "off",
                "XDG_CACHE_HOME": str(root / "cache"),
                "XDG_CONFIG_HOME": str(root / "config"),
                "XDG_DATA_HOME": str(root / "data"),
            }
            with patch.dict(os.environ, env):
                session.run(str(folder), build="pdfmd", pdfmd=PDFMD, md_name="ir")
            self.assertGreater((folder / "ir.pdf").stat().st_size, 0)
            self.assertTrue(recorder.is_file(), "LuaLaTeX did not leave a recorder file")
            cwd = folder
            styles = {}
            for line in recorder.read_text(encoding="utf-8").splitlines():
                if line.startswith("PWD "):
                    cwd = Path(line[4:])
                elif line.startswith("INPUT ") and line.endswith(".sty"):
                    path = (cwd / line[6:]).resolve()
                    styles.setdefault(path.name, set()).add(path)
            self.assertEqual(styles.get("irspec.sty"), {folder / "irspec.sty"})
            self.assertNotIn("irspec-ir.sty", styles)
            self.assertNotIn("nulabreport.sty", styles)
