r"""The pdfmd picture-cache key changes with the irspec style's version (0.7.10).

A cached figure was keyed on the call and its context only, so an updated irspec.sty reused a
figure drawn by the old one. The key (the first field of the .plotreq line) now also holds the
style's version string. These tests compile with LuaLaTeX and skip without it.
"""
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import irtex  # noqa: E402

CALL = r'\irspectrum[ymin=-0.1]{trace.csv}{Absorbance}{1700/0.5}{Cap}'


@unittest.skipUnless(shutil.which('lualatex'), 'needs LuaLaTeX')
class CacheKey(unittest.TestCase):
    def key(self, style_edit=None, call=CALL):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            irtex.build(self, call, folder, preamble=r'\def\LabPlotCacheDir{cache/}')
            if style_edit:
                style = folder / irtex.STYLE.name
                text = style.read_text(encoding='utf-8')
                edited = style_edit(text)
                self.assertNotEqual(text, edited)
                style.write_text(edited, encoding='utf-8')
                irtex.build(self, call, folder, preamble=r'\def\LabPlotCacheDir{cache/}',
                            keep_style=True)
            request = (folder / 'figure.plotreq').read_text(encoding='utf-8')
        key = request.strip().split('@@|@@')[0]
        self.assertRegex(key, r'^[0-9a-f]{32}$')
        return key

    def test_same_style_same_key(self):
        self.assertEqual(self.key(), self.key())

    def test_a_new_style_version_changes_the_key(self):
        def bump(text):
            return re.sub(r'(\\ProvidesPackage\{irspec\}\[[^\]]*? v)[0-9.]+', r'\g<1>99.0.0', text, count=1)
        self.assertNotEqual(self.key(), self.key(bump))

    def test_a_changed_call_still_changes_the_key(self):
        self.assertNotEqual(self.key(), self.key(call=CALL.replace('0.5', '0.4')))


if __name__ == '__main__':
    unittest.main()
