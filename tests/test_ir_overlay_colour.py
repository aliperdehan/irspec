r"""The colour of an overlay trace: one panel is a single spectrum (0.7.9).

A one-panel \irspectrumoverlay used the overlay palette's first entry, black, so a lone
spectrum looked different from \irspectrum. The palette now starts with the second panel.
Colours are read from the compiled PDF, so these tests skip without LuaLaTeX or pdfplumber.
"""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import irtex  # noqa: E402

RED = (0.6902, 0.22745, 0.18039)         # irspecred, as written to the PDF
ONE = r'\irpanel{trace.csv}{ylabel={Absorbance}}{1700/0.5}'
TWO = ONE + r'\irpanel{trace.csv}{}{1100/0.3}'


def near(colour, expected):
    return len(colour) == len(expected) and all(abs(a - b) < 0.01 for a, b in zip(colour, expected))


@unittest.skipUnless(shutil.which('lualatex'), 'needs LuaLaTeX')
class OverlayColour(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            import pdfplumber  # noqa: F401
        except ImportError:
            raise unittest.SkipTest('needs pdfplumber')

    def colours(self, call):
        with tempfile.TemporaryDirectory() as tmp:
            pdf = irtex.build(self, call, tmp)
            return [t[0] for t in irtex.traces(pdf)[0]]

    def test_one_panel_is_irspec_red_like_a_single_spectrum(self):
        single = self.colours(r'\irspectrum[height=4cm]{trace.csv}{Absorbance}{1700/0.5}{c}')
        one = self.colours(r'\irspectrumoverlay[height=4cm]{' + ONE + '}{c}')
        self.assertEqual(len(single), 1)
        self.assertTrue(near(single[0], RED), single)
        self.assertEqual(one, single)

    def test_two_panels_are_black_then_red(self):
        colours = self.colours(r'\irspectrumoverlay[height=4cm]{' + TWO + '}{c}')
        self.assertEqual(len(colours), 2)
        self.assertTrue(near(colours[0], (0.0,)), colours)
        self.assertTrue(near(colours[1], RED), colours)

    def test_a_palette_or_trace_colour_in_the_call_wins_for_one_panel(self):
        palette = self.colours(r'\irspectrumoverlay[height=4cm,overlay colors={blue}]{'
                               + ONE + '}{c}')
        self.assertTrue(near(palette[0], (0, 0, 1)), palette)
        own = self.colours(r'\irspectrumoverlay[height=4cm,trace color=green]{' + ONE + '}{c}')
        self.assertTrue(near(own[0], (0, 1, 0)), own)

    def test_the_label_of_a_lone_trace_follows_its_colour(self):
        with tempfile.TemporaryDirectory() as tmp:
            pdf = irtex.build(self, r'\irspectrumoverlay[height=4cm]{' + ONE + '}{c}', tmp)
            import pdfplumber
            with pdfplumber.open(pdf) as doc:
                label = [c for c in doc.pages[0].chars if c['text'].isdigit() and not c['upright']
                         and c['size'] < 9]
        self.assertTrue(label)
        colour = label[0]['non_stroking_color']
        self.assertTrue(near(tuple(colour), RED), colour)


if __name__ == '__main__':
    unittest.main()
