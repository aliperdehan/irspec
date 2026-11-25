import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from irspec import ir_organize, session


ROOT = Path(__file__).resolve().parents[1]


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
