"""Peak labels on an absorbance IR axis (bands point up) and its default ticks (0.7.5).

The labels were drawn for %T: a leader three data units tall (the whole axis, on an
absorbance scale) and the label on the band. The geometry is read from the compiled PDF
with pdfplumber, so these tests skip without LuaLaTeX or pdfplumber.
"""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import irtex  # noqa: E402


@unittest.skipUnless(shutil.which('lualatex'), 'needs LuaLaTeX')
class AbsorbanceLabels(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            import pdfplumber  # noqa: F401
        except ImportError:
            raise unittest.SkipTest('needs pdfplumber')

    def build(self, call, folder):
        return irtex.build(self, call, folder)

    @staticmethod
    def measure(pdf_path):
        """(leaders [(x, top, bottom)], apex tops {x: top}, label chars, frame top, text)."""
        import pdfplumber
        with pdfplumber.open(pdf_path) as pdf:
            page = pdf.pages[0]
            leaders, trace, vertical = [], [], []
            for obj in page.lines + page.curves:
                pts = obj.get('pts') or []
                colour = obj.get('stroking_color')
                colour = tuple(colour) if isinstance(colour, (list, tuple)) else (colour,)
                if len(pts) == 2 and abs(pts[0][0] - pts[1][0]) < 0.01:
                    vertical.append((pts[0][0], min(p[1] for p in pts), max(p[1] for p in pts)))
                elif len(pts) > 100:
                    trace = pts
            chars = [c for c in page.chars if not c['upright'] and c['size'] < 9]
            frame = max(page.rects, key=lambda r: (r['x1'] - r['x0']) * (r['bottom'] - r['top']))
            # a leader is a vertical line at a label, longer than 3.5 pt and not touching the
            # frame (axis ticks are at most 4.2 pt and stand on it); a label has digits
            labelx = {round((c['x0'] + c['x1']) / 2) for c in chars if c['text'].isdigit()}
            leaders = [v for v in vertical if v[2] - v[1] > 3.5
                       and abs(v[2] - frame['top']) > 0.6 and abs(v[1] - frame['bottom']) > 0.6
                       and any(abs(v[0] - x) < 3 for x in labelx)]
            frame_top = frame['top']
            return leaders, trace, chars, frame_top, page.extract_text()

    def apex_top(self, trace, x):
        near = [p[1] for p in trace if abs(p[0] - x) < 3]
        self.assertTrue(near, f'no trace points near x={x}')
        return min(near)

    def test_labels_stand_on_a_short_tick_above_each_band(self):
        with tempfile.TemporaryDirectory() as tmp:
            pdf = self.build(r'\irspectrum[width=10cm,height=5cm][H]{trace.csv}{Absorbance}'
                             r'{1700/0.5,1100/0.3}{Cap}', tmp)
            leaders, trace, chars, frame_top, _ = self.measure(pdf)
        self.assertEqual(len(leaders), 2, leaders)
        for x, top, bottom in leaders:
            with self.subTest(x=round(x)):
                self.assertLess(bottom - top, 10, 'the tick is a few points, not the axis')
                apex = self.apex_top(trace, x)
                self.assertLess(apex - bottom, 4, 'the tick starts just above the band')
                self.assertGreater(apex - bottom, 0.5)
                label = [c for c in chars if abs((c['x0'] + c['x1']) / 2 - x) < 3]
                self.assertEqual(len(label), 4, 'the four digits of the label')
                self.assertLessEqual(max(c['bottom'] for c in label), top + 2,
                                     'the label is above the tick')
                self.assertGreater(min(c['top'] for c in label), frame_top,
                                   'the label fits inside the axis')

    def test_overlay_and_stack_panels_label_upwards_too(self):
        panels = r'\irpanel{trace.csv}{ylabel={Absorbance}}{1700/0.5}'
        for name, call in (
                ('overlay', r'\irspectrumoverlay[height=5cm]{' + panels + r'}{Cap}'),
                ('stack', r'\irspectrumstack[height=5cm][H]{' + panels + panels + r'}{Cap}')):
            with self.subTest(name), tempfile.TemporaryDirectory() as tmp:
                leaders, trace, chars, frame_top, _ = self.measure(self.build(call, tmp))
                self.assertTrue(leaders)
                for x, top, bottom in leaders:
                    self.assertLess(bottom - top, 10)

    def test_down_keeps_the_trough_style_on_an_absorbance_axis(self):
        with tempfile.TemporaryDirectory() as tmp:
            pdf = self.build(r'\irspectrum[width=10cm,height=5cm,ymin=-0.1,band direction=down]'
                             r'{trace.csv}{Absorbance}{1700/0.0}{Cap}', tmp)
            leaders, *_ = self.measure(pdf)
        self.assertEqual(len(leaders), 1)
        self.assertGreater(leaders[0][2] - leaders[0][1], 40, 'three data units: the old leader')

    def test_transmittance_labels_are_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp:
            pdf = self.build(r'\irspectrum[width=10cm,height=5cm,ymin=-20]{trace.csv}'
                             r'{Transmittance \%}{1700/-5}{Cap}', tmp)
            leaders, trace, chars, _, _ = self.measure(pdf)
        self.assertEqual(len(leaders), 1)
        x, top, bottom = leaders[0]
        label = [c for c in chars if abs((c['x0'] + c['x1']) / 2 - x) < 3]
        self.assertGreaterEqual(min(c['top'] for c in label), bottom - 0.5,
                                'the label hangs below the tick, as before')

    def test_explicit_ymax_wins_over_the_label_room(self):
        with tempfile.TemporaryDirectory() as tmp:
            pdf = self.build(r'\irspectrum[width=10cm,height=5cm,ymax=0.5]{trace.csv}'
                             r'{Absorbance}{1700/0.5}{Cap}', tmp)
            leaders, trace, chars, frame_top, _ = self.measure(pdf)
        apex = self.apex_top(trace, leaders[0][0])
        self.assertLess(apex - frame_top, 1, 'the band reaches the explicit top of the axis')

    def test_label_room_is_a_key(self):
        heads = []
        for room in ('10pt', '40pt'):
            with self.subTest(room=room), tempfile.TemporaryDirectory() as tmp:
                pdf = self.build(r'\irspectrum[width=10cm,height=5cm,up room=' + room +
                                 r']{trace.csv}{Absorbance}{1700/0.5}{Cap}', tmp)
                leaders, trace, _, frame_top, _ = self.measure(pdf)
                heads.append(self.apex_top(trace, leaders[0][0]) - frame_top)
        self.assertAlmostEqual(heads[0], 10, delta=1.5)
        self.assertAlmostEqual(heads[1], 40, delta=1.5)

    def test_absorbance_ticks_are_plain_decimals(self):
        with tempfile.TemporaryDirectory() as tmp:
            pdf = self.build(r'\irspectrum[width=10cm,height=5cm,ymin=-0.03,ymax=0.12]'
                             r'{trace.csv}{Absorbance}{}{Cap}', tmp)
            text = self.measure(pdf)[4]
        self.assertIn('0.05', text)
        self.assertNotIn('10', text.replace('1,000', '').replace('100', ''), text)
        self.assertNotIn('\u00b7', text)

    def test_small_range_has_no_scale_factor(self):
        with tempfile.TemporaryDirectory() as tmp:
            pdf = self.build(r'\irspectrum[width=10cm,height=5cm,ymin=-0.03,ymax=0.06]'
                             r'{trace.csv}{Absorbance}{}{Cap}', tmp)
            text = self.measure(pdf)[4]
        self.assertIn('0.04', text)
        self.assertNotIn('\u00b7', text)

    def test_transmittance_ticks_keep_their_format(self):
        with tempfile.TemporaryDirectory() as tmp:
            pdf = self.build(r'\irspectrum[width=10cm,height=5cm,ymin=0,ymax=100]{trace.csv}'
                             r'{Transmittance \%}{}{Cap}', tmp)
            text = self.measure(pdf)[4]
        self.assertIn('50', text)
        self.assertNotIn('\u00b7', text)

    def gap_below_trace(self, call):
        with tempfile.TemporaryDirectory() as tmp:
            pdf = self.build(call, tmp)
            trace, = irtex.traces(pdf)[0]
            return irtex.frames(pdf)[0][1] - trace[2]

    def test_a_gap_stays_below_the_trace_when_no_ymin_is_given(self):
        # 0.7.5 enlarged only the top, so the trace sat on the frame bottom (0.7.11)
        call = r'\irspectrum[width=10cm,height=5cm]{trace.csv}{Absorbance}{1700/0.5}{Cap}'
        gap = self.gap_below_trace(call)
        self.assertGreater(gap, 4, 'about a tenth of the data range, a few points')
        self.assertLess(gap, 25)
        flat = self.gap_below_trace(call.replace('[width', '[up pad=0,width'))
        self.assertLess(flat, 1.5, 'up pad=0 keeps the trace on the frame')
        wide = self.gap_below_trace(call.replace('[width', '[up pad=0.3,width'))
        self.assertGreater(wide, gap + 5)

    def test_the_gap_survives_a_zoom_that_leaves_out_the_lowest_sample(self):
        # the padding point sits at a label's x, so a window without the global minimum keeps it
        call = (r'\irspectrum[width=10cm,height=5cm,xmin=650,xmax=1800]{trace.csv}'
                r'{Absorbance}{1100/0.3}{Cap}')
        self.assertGreater(self.gap_below_trace(call), 3)

    def test_an_explicit_ymin_or_ymax_is_left_alone(self):
        low = self.gap_below_trace(r'\irspectrum[width=10cm,height=5cm,ymin=-0.2]{trace.csv}'
                                   r'{Absorbance}{1700/0.5}{Cap}')
        default = self.gap_below_trace(r'\irspectrum[width=10cm,height=5cm]{trace.csv}'
                                       r'{Absorbance}{1700/0.5}{Cap}')
        self.assertGreater(low, default + 8, 'ymin=-0.2 is further below the zero line')
        with_ymin = self.gap_below_trace(r'\irspectrum[width=10cm,height=5cm,ymin=0]{trace.csv}'
                                         r'{Absorbance}{1700/0.5}{Cap}')
        self.assertLess(with_ymin, 1.5, 'an explicit ymin=0 puts the line on the frame, as asked')

    def test_transmittance_axes_keep_their_own_lower_padding(self):
        before = self.gap_below_trace(r'\irspectrum[width=10cm,height=5cm,ymax=100]{trace.csv}'
                                      r'{Transmittance \%}{}{Cap}')
        self.assertGreater(before, 5, 'the %T default enlarges the lower side by a tenth')


if __name__ == '__main__':
    unittest.main()
