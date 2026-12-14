r"""Panel layout of stacks and comparisons: layout=auto|stack|side|grid (0.7.12).

`auto` keeps stacking on a tall frame and goes side by side (2 or 3 panels) or 2 x 2 (4 panels)
on a wide one. The arrangement is read from the compiled PDF (where each trace lies), so these
tests skip without LuaLaTeX and pdfplumber.
"""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import irtex  # noqa: E402

LANDSCAPE = r'\usepackage[a4paper,landscape,margin=1.6cm]{geometry}'
PORTRAIT = r'\usepackage[a4paper,margin=1.6cm]{geometry}'
SQUARE = r'\usepackage[paperwidth=20cm,paperheight=20cm,margin=2cm]{geometry}'


def panels(n):
    return ''.join(r'\irpanel{trace.csv}{ylabel={A}}{1700/0.5}' for _ in range(n))


def stack(n, keys=''):
    return r'\irspectrumstack[' + keys + ']{' + panels(n) + '}{Cap}'


@unittest.skipUnless(shutil.which('lualatex'), 'needs LuaLaTeX')
class Layout(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            import pdfplumber  # noqa: F401
        except ImportError:
            raise unittest.SkipTest('needs pdfplumber')

    def arrangement(self, call, geometry):
        """('stack'|'side'|'grid'|other, traces) from where the traces lie on the first page."""
        with tempfile.TemporaryDirectory() as tmp:
            pdf = irtex.build(self, call, tmp, preamble=geometry)
            found = next((page for page in irtex.traces(pdf) if page), [])
        boxes = sorted((round(t[1]), round(t[3])) for t in found)    # (top, x0)
        tops = {top // 5 for top, _ in boxes}
        lefts = {left // 5 for _, left in boxes}
        n = len(boxes)
        if n == 1:
            return 'one', found
        if len(lefts) == 1:
            return 'stack', found
        if len(tops) == 1:
            return 'side', found
        if len(lefts) == 2 and len(tops) == (n + 1) // 2:
            return 'grid', found
        return 'other', found

    def kind(self, call, geometry):
        return self.arrangement(call, geometry)[0]

    def test_a_tall_frame_stacks_whatever_the_count(self):
        for n in (2, 3, 4):
            with self.subTest(n=n):
                self.assertEqual(self.kind(stack(n), PORTRAIT), 'stack')

    def test_a_wide_frame_goes_side_by_side_or_2x2(self):
        self.assertEqual(self.kind(stack(2), LANDSCAPE), 'side')
        self.assertEqual(self.kind(stack(3), LANDSCAPE), 'side')
        self.assertEqual(self.kind(stack(4), LANDSCAPE), 'grid')
        self.assertEqual(self.kind(stack(5), LANDSCAPE), 'stack')
        self.assertEqual(self.kind(stack(1), LANDSCAPE), 'one')

    def test_compare_follows_the_same_rule(self):
        call = (r'\irspectrumcompare{trace.csv}{trace.csv}{ylabel={A}}{ylabel={A}}'
                r'{1700/0.5}{1100/0.3}{Cap}')
        self.assertEqual(self.kind(call, PORTRAIT), 'stack')
        self.assertEqual(self.kind(call, LANDSCAPE), 'side')

    def test_a_square_frame_makes_a_grid_of_four_only(self):
        self.assertEqual(self.kind(stack(4), SQUARE), 'grid')
        self.assertEqual(self.kind(stack(2), SQUARE), 'stack')
        self.assertEqual(self.kind(stack(3), SQUARE), 'stack')

    def test_each_layout_can_be_forced(self):
        self.assertEqual(self.kind(stack(2, 'layout=side'), PORTRAIT), 'side')
        self.assertEqual(self.kind(stack(4, 'layout=grid'), PORTRAIT), 'grid')
        self.assertEqual(self.kind(stack(2, 'layout=stack'), LANDSCAPE), 'stack')
        self.assertEqual(self.kind(stack(4, 'layout=stack'), LANDSCAPE), 'stack')
        self.assertEqual(self.kind(stack(4, 'layout=side'), LANDSCAPE), 'side')

    def test_the_thresholds_are_keys(self):
        self.assertEqual(self.kind(stack(2, 'side ratio=3'), LANDSCAPE), 'stack')
        self.assertEqual(self.kind(stack(2, 'side ratio=0.5'), PORTRAIT), 'side')
        self.assertEqual(self.kind(stack(4, 'grid ratio=2,side ratio=3'), SQUARE), 'stack')

    def test_explicit_sizes_win_in_every_layout(self):
        _, found = self.arrangement(stack(2, 'layout=side,width=5cm,height=4cm'), PORTRAIT)
        widths = [t[4] - t[3] for t in found]
        heights = [t[2] - t[1] for t in found]
        for w in widths:
            self.assertLess(w, 5 * 28.35 + 1, 'a panel is at most the 5 cm asked for')
            self.assertGreater(w, 3 * 28.35)
        for h in heights:
            self.assertLess(h, 4 * 28.35 + 1)
        # the automatic panels of the same call fill the line instead
        _, auto = self.arrangement(stack(2, 'layout=side'), PORTRAIT)
        self.assertGreater(max(t[4] for t in auto) - min(t[3] for t in auto),
                           2 * 5 * 28.35)

    def test_side_panels_fit_the_line_and_keep_the_panel_ratio(self):
        _, found = self.arrangement(stack(2), LANDSCAPE)
        line = (29.7 - 3.2) * 28.3465
        self.assertLess(max(t[4] for t in found) - min(t[3] for t in found), line + 1)
        for _, top, bottom, x0, x1 in found:
            self.assertLessEqual(bottom - top, 0.65 * (x1 - x0) + 12,
                                 'no taller than panel ratio x the width (plus the tick labels)')

    def test_page_stacks_ignore_the_layout(self):
        # an irspectrumpage divides its panels over pages: it stays a stack on a wide page
        call = r'Text.\irspectrumpage[layout=side]{' + panels(2) + '}{Cap}'
        self.assertIn(self.kind(call, LANDSCAPE), ('stack', 'one'))

    def test_the_default_of_a_report_is_the_old_stack(self):
        # layout=auto on a tall page must draw what layout=stack draws: the same pixels
        if not shutil.which('pdftoppm'):
            self.skipTest('needs pdftoppm')
        compare = (r'\irspectrumcompare[%s]{trace.csv}{trace.csv}{ylabel={A}}{ylabel={B}}'
                   r'{1700/0.5}{1100/0.3}{Cap}')
        for call in (lambda k: stack(2, k), lambda k: stack(4, k), lambda k: compare % k):
            images = []
            for keys in ('', 'layout=stack'):
                with tempfile.TemporaryDirectory() as tmp:
                    pdf = irtex.build(self, call(keys), tmp, preamble=PORTRAIT)
                    subprocess.run(['pdftoppm', '-r', '60', '-png', str(pdf), str(Path(tmp) / 'p')],
                                   check=True, timeout=60)
                    images.append([p.read_bytes() for p in sorted(Path(tmp).glob('p-*.png'))])
            self.assertTrue(images[0])
            self.assertEqual(images[0], images[1])


if __name__ == '__main__':
    unittest.main()
