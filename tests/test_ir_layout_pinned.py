r"""A report page draws its stacks exactly as before layout=auto existed (0.7.12).

tests/data/layout_portrait_expected.json holds the boxes of the traces and of the axes of six
figures on a portrait page (stack of 2 and of 4, a comparison, a stack with explicit sizes, a page
stack, and a page stack on the default margins), recorded with irspec.sty 0.7.11, the style before the layout key (commit 5d338d7). The
default build must still give them to within 0.15 pt. To record again from another style file:
`IRSPEC_RECORD_LAYOUT=path/to/irspec.sty python3 tests/test_ir_layout_pinned.py record`.
"""
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import irtex  # noqa: E402

FIXTURE = Path(__file__).resolve().parent / 'data' / 'layout_portrait_expected.json'
PORTRAIT = r'\usepackage[a4paper,margin=1.6cm]{geometry}'
PANEL = r'\irpanel{trace.csv}{ylabel={A}}{1700/0.5}'
CASES = {
    'stack2': r'\irspectrumstack{' + PANEL * 2 + '}{Cap}',
    'stack4': r'\irspectrumstack{' + PANEL * 4 + '}{Cap}',
    'compare': (r'\irspectrumcompare{trace.csv}{trace.csv}{ylabel={A}}{ylabel={B}}'
                r'{1700/0.5}{1100/0.3}{Cap}'),
    'sized': r'\irspectrumstack[height=4cm,width=10cm]{' + PANEL * 2 + '}{Cap}',
    'page': r'Text.\irspectrumpage{' + PANEL * 2 + '}{Cap}',
    # the figure is wider than the text of the default margins: a stray space in the stack body
    # (a missing %) once moved it by half a space, which the 1.6 cm margins above do not show
    'page_wide': (r'Text.\irspectrumpage{' + PANEL * 2 + '}{Cap}', '', ''),
}


def boxes(case, name):
    import pdfplumber
    with tempfile.TemporaryDirectory() as tmp:
        call = CASES[name]
        call, geometry, style = call if isinstance(call, tuple) else (call, PORTRAIT, None)
        extra = {} if style is None else {'pagestyle': style}
        pdf = irtex.build(case, call, tmp, preamble=geometry, **extra)
        out = []
        with pdfplumber.open(pdf) as doc:
            for page in doc.pages:
                out.append({
                    'traces': sorted([round(v, 1) for v in (t[3], t[4], t[1], t[2])]
                                     for t in irtex.traces(pdf)[doc.pages.index(page)]),
                    'axes': sorted([round(r['x0'], 1), round(r['x1'], 1),
                                    round(r['top'], 1), round(r['bottom'], 1)]
                                   for r in page.rects if r['x1'] - r['x0'] > 100)})
        return out


@unittest.skipUnless(shutil.which('lualatex'), 'needs LuaLaTeX')
class PinnedPortrait(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            import pdfplumber  # noqa: F401
        except ImportError:
            raise unittest.SkipTest('needs pdfplumber')

    def test_the_default_build_of_a_report_page_is_unchanged(self):
        expected = json.loads(FIXTURE.read_text(encoding='utf-8'))
        for name in CASES:
            with self.subTest(figure=name):
                got = boxes(self, name)
                self.assertEqual(len(got), len(expected[name]), 'the same pages')
                for page, wanted in zip(got, expected[name]):
                    for kind in ('traces', 'axes'):
                        self.assertEqual(len(page[kind]), len(wanted[kind]), kind)
                        for a, b in zip(page[kind], wanted[kind]):
                            for x, y in zip(a, b):
                                self.assertAlmostEqual(x, y, delta=0.15, msg=f'{name} {kind}')


if __name__ == '__main__':
    if sys.argv[1:] == ['record']:
        style = os.environ['IRSPEC_RECORD_LAYOUT']
        irtex.STYLE = Path(style)

        class Recorder(unittest.TestCase):
            def runTest(self):
                pass
        recorder = Recorder()
        FIXTURE.write_text(json.dumps({n: boxes(recorder, n) for n in CASES}, indent=1) + '\n',
                           encoding='utf-8')
    else:
        unittest.main()
