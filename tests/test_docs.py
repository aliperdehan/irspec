"""The README and CHANGELOG must keep up with the code they describe."""
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from irspec import __version__, cli, export, figure  # noqa: E402


class Docs(unittest.TestCase):
    def setUp(self):
        self.readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")

    def test_every_command_is_documented(self):
        for cmd in cli.COMMANDS:
            self.assertIn(f"`irspec {cmd}", self.readme, f"README does not mention `irspec {cmd}`")

    def test_calibration_workflow_is_in_readme_and_help(self):
        self.assertIn("## Calibration curves", self.readme)
        self.assertIn(r"\input{calibration_run.tex}", self.readme)
        help_text = subprocess.check_output([sys.executable, "-m", "irspec", "calibrate", "--help"],
                                            text=True)
        for detail in ("irspec calibrate standards.csv --model ols", "_fit.csv", "_points.csv",
                       "_unknowns.csv", r"\irspeccalibration"):
            with self.subTest(detail=detail):
                self.assertIn(detail, help_text)

    def test_every_export_format_is_documented(self):
        for fmt in export.FORMATS:
            self.assertIn(f"| `{fmt}` |", self.readme, f"README table lacks format {fmt}")

    def test_backends_and_spec_file_are_documented(self):
        from irspec import mpl
        for word in ("figures.json", "irspec plot", "--backend r", "irspec.R", "figures/matplotlib/",
                     "figures/r/"):
            self.assertIn(word, self.readme)
        for fmt in mpl.FORMATS:
            self.assertIn(fmt, self.readme)

    def test_bundled_fonts_have_their_license_documented(self):
        from irspec import fonts
        for name in (*fonts.TEXT, fonts.MATH, fonts.LICENSE):
            self.assertTrue(Path(fonts.path(name)).exists(), name)
        self.assertIn("SIL Open Font License", self.readme)
        self.assertIn("OFL.txt", self.readme)

    def test_spec_version_quoted_correctly(self):
        self.assertRegex(self.readme, rf"now {figure.SPEC_VERSION}\)")

    def test_version_is_semver_and_in_changelog(self):
        self.assertRegex(__version__, r"^\d+\.\d+\.\d+$")
        # An unreleased snapshot is listed in the development-history table;
        # a release has its own heading.
        self.assertTrue(re.search(rf"^\| {re.escape(__version__)} \|", self.changelog, re.M)
                        or re.search(rf"^## v{re.escape(__version__)}\b", self.changelog, re.M),
                        f"CHANGELOG has no entry for {__version__}")


if __name__ == "__main__":
    unittest.main()
