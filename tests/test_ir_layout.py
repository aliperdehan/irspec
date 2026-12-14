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

    def beamer(self, call, ratio):
        with tempfile.TemporaryDirectory() as tmp:
            pdf = irtex.build(self, r'\begin{frame}' + call + r'\end{frame}', tmp,
                              documentclass=r'\documentclass[aspectratio=%s]{beamer}' % ratio)
            import pdfplumber
            with pdfplumber.open(pdf) as doc:
                page = doc.pages[0]
                words = page.extract_words()
                scale = 28.3465
                found = irtex.traces(pdf)[0]
                frames = [r for r in page.rects if r['x1'] - r['x0'] > 2 * scale]
        return found, words, frames, scale

    def test_a_slide_gets_readable_panels_side_by_side(self):
        # beamer 4:3 has a line of 10.8 cm over a text height of 9.5 cm: a ratio of 1.14, so
        # auto goes side by side; the panels are then wider and taller than a stack's 1.2 cm
        compare = (r'\irspectrumcompare[][none]{trace.csv}{trace.csv}{ylabel={A}}{ylabel={B}}'
                   r'{1700/0.5}{1100/0.3}{Cap}')
        for ratio in ('43', '169'):
            with self.subTest(aspectratio=ratio):
                found, words, frames, cm = self.beamer(compare, ratio)
                self.assertEqual(len(found), 2)
                a, b = sorted(found, key=lambda t: t[3])
                self.assertLess(abs(a[1] - b[1]), 2, 'same top: side by side')
                for _, top, bottom, x0, x1 in found:
                    self.assertGreater(bottom - top, 1.8 * cm, 'taller than a stacked 1.2 cm panel')
                    self.assertGreater(x1 - x0, 3 * cm)
                # no two tick labels of the bottom axis overlap
                low = max(w['bottom'] for w in words if w['text'] in ('4,000', '1,000'))
                row = sorted((w for w in words if abs(w['bottom'] - low) < 3
                              and w['text'][0].isdigit() and ',' in w['text']),
                             key=lambda w: w['x0'])
                self.assertGreaterEqual(len(row), 4)
                for left, right in zip(row, row[1:]):
                    self.assertGreaterEqual(right['x0'], left['x1'] - 0.01, (left['text'], right['text']))

    def test_the_setup_sets_the_default_layout_and_a_call_wins(self):
        setup = {'setup': r'\irspecsetup{furniture=false,captions=bare,captionskip=4pt,layout=side}'}
        with tempfile.TemporaryDirectory() as tmp:
            pdf = irtex.build(self, stack(2), tmp, preamble=PORTRAIT, **setup)
            self.assertEqual(len({round(t[1]) // 5 for t in irtex.traces(pdf)[0]}), 1)
        with tempfile.TemporaryDirectory() as tmp:
            pdf = irtex.build(self, stack(2, 'layout=stack'), tmp, preamble=PORTRAIT, **setup)
            self.assertEqual(len({round(t[3]) // 5 for t in irtex.traces(pdf)[0]}), 1)
        with tempfile.TemporaryDirectory() as tmp:
            setup = {'setup': r'\irspecsetup{furniture=false,captions=bare,side ratio=3}'}
            pdf = irtex.build(self, stack(2), tmp, preamble=LANDSCAPE, **setup)
            self.assertEqual(len({round(t[3]) // 5 for t in irtex.traces(pdf)[0]}), 1)

    def test_other_kinds_follow_auto_too(self):
        # \chromatogramstack goes through the same code: a wide page puts its panels in a row
        call = (r'\chromatogramstack{\chrompanel{trace.csv}{}{}\chrompanel{trace.csv}{}{}}{Cap}')
        self.assertEqual(self.kind(call, LANDSCAPE), 'side')
        self.assertEqual(self.kind(call, PORTRAIT), 'stack')


if __name__ == '__main__':
    unittest.main()
