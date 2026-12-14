"""Synthetic spectra in absorbance, with wavenumbers in cm^-1."""
import json
import unittest

import numpy as np

from irspec import processing as ir


class BandGuard(unittest.TestCase):
    def test_shifted_pair_in_both_directions(self):
        # Both bands move two samples. Taking the nearest raw peak for the
        # first minimum would leave the second one without a match.
        raw = np.zeros(10)
        raw[[2, 5]] = [.2, .1]
        corrected = np.zeros_like(raw)
        corrected[[4, 7]] = [.19, .1]
        x = np.arange(1000., 1010.)
        for step in (1, -1):
            with self.subTest(step=step):
                result = ir.check_bands(raw[::step], corrected[::step], x[::step])
                self.assertEqual(result["new_minima"], 0)
                self.assertEqual(result["warnings"], [])
                self.assertAlmostEqual(result["max_depth_change"], .01)

    def test_split_band_keeps_the_exact_match(self):
        raw = np.zeros(10)
        raw[5] = .2
        corrected = raw.copy()
        corrected[3] = .03
        result = ir.check_bands(raw, corrected, np.arange(1000., 1010.))
        self.assertEqual(result["new_minima"], 1)
        self.assertEqual([w["id"] for w in result["warnings"]], ["IR_NEW_MINIMA"])
        self.assertAlmostEqual(result["max_depth_change"], .03)
        # The new band is deeper than the threshold, but it is not an existing band.
        self.assertEqual(result["depth_warn"], ir.DEFAULT_DEPTH_WARN)
        self.assertGreater(.03, ir.DEFAULT_DEPTH_WARN)


class BandDepthChange(unittest.TestCase):
    x = np.arange(1000., 1020.)

    def bands(self, raw, corrected, **options):
        result = ir.check_bands(raw, corrected, self.x, **options)
        return result, [w for w in result["warnings"] if w["id"] == "IR_BAND_DEPTH_CHANGE"]

    def test_threshold_is_strict_and_default_is_documented(self):
        self.assertEqual(ir.DEFAULT_DEPTH_WARN, .02)
        raw = np.zeros(20)
        raw[10] = .2
        for cut, fires in ((.015, False), (.019, False), (.025, True)):
            corrected = raw.copy()
            corrected[10] -= cut
            with self.subTest(cut=cut):
                result, found = self.bands(raw, corrected)
                self.assertEqual(len(found), int(fires))
                self.assertAlmostEqual(result["max_depth_change"], cut)
                self.assertEqual(result["new_minima"], 0)

    def test_a_change_equal_to_the_threshold_is_silent(self):
        # 0.5 and 0.25 are exact in binary, so the change is exactly the threshold.
        raw = np.zeros(20)
        raw[10] = .5
        corrected = raw.copy()
        corrected[10] = .25
        self.assertEqual(self.bands(raw, corrected, depth_warn=.25)[1], [])
        self.assertEqual(len(self.bands(raw, corrected, depth_warn=.2499)[1]), 1)

    def test_band_data_threshold_and_text(self):
        raw = np.zeros(20)
        raw[[4, 12]] = [.3, .2]
        corrected = raw.copy()
        corrected[4] = .24          # 0.06 shallower
        corrected[12] = .235        # 0.035 deeper
        result, (warning,) = self.bands(raw, corrected, depth_warn=.03)
        self.assertEqual(result["depth_warn"], .03)
        self.assertEqual(warning["threshold"], .03)
        first, second = warning["bands"]      # largest change first
        self.assertEqual((first["wavenumber"], second["wavenumber"]), (1004., 1012.))
        self.assertAlmostEqual(first["change"], -.06)
        self.assertAlmostEqual(first["raw_depth"], .3)
        self.assertAlmostEqual(first["processed_depth"], .24)
        self.assertAlmostEqual(second["change"], .035)
        self.assertIn("1004.0 cm^-1 by -0.0600", warning["text"])
        self.assertIn("1012.0 cm^-1 by +0.0350", warning["text"])
        self.assertIn("0.03 absorbance", warning["text"])
        # A threshold between the two changes keeps only the larger one.
        _, (warning,) = self.bands(raw, corrected, depth_warn=.04)
        self.assertEqual([b["wavenumber"] for b in warning["bands"]], [1004.])

    def test_zero_turns_it_off(self):
        raw = np.zeros(20)
        raw[10] = .2
        corrected = raw.copy()
        corrected[10] = .05
        result, found = self.bands(raw, corrected, depth_warn=0)
        self.assertEqual(found, [])
        self.assertEqual(result["depth_warn"], 0)
        self.assertAlmostEqual(result["max_depth_change"], .15)

    def test_a_band_that_vanishes_is_an_existing_band(self):
        raw = np.zeros(20)
        raw[10] = .05
        result, (warning,) = self.bands(raw, np.zeros(20))
        band, = warning["bands"]
        self.assertEqual((band["wavenumber"], band["processed_depth"]), (1010., 0.))
        self.assertAlmostEqual(band["change"], -.05)

    def test_long_list_is_cut_in_the_text_but_not_in_the_data(self):
        raw = np.zeros(20)
        raw[1:19:2] = .2
        _, (warning,) = self.bands(raw, raw * .5)
        self.assertEqual(len(warning["bands"]), 9)
        self.assertIn("and 4 more", warning["text"])


class Baselines(unittest.TestCase):
    def setUp(self):
        self.x = np.arange(4000., 649., -1)
        self.band = .35 * np.exp(-.5 * ((self.x - 1200) / 15)**2)

    def correct(self, y, method, **params):
        settings = ir.baseline_settings(method, **params)
        saved = json.dumps(settings, allow_nan=False)
        original = y.copy()
        base = ir.estimate_baseline(self.x, y, method, settings)
        result = ir.apply_baseline(y, base)
        np.testing.assert_array_equal(y, original)
        self.assertEqual(json.loads(saved), settings)
        return result

    def test_offset(self):
        np.testing.assert_allclose(self.correct(.07 + self.band, 'offset'), self.band, atol=1e-12)

    def test_hump_and_band_depth(self):
        hump = .1 * np.exp(-.5 * ((self.x - 1200) / 270)**2)
        anchors = [650, 800, 950, 1130, 1270, 1450, 1650, 1950, 2500, 3900]
        result = self.correct(hump + self.band, 'anchors', anchors=anchors)
        np.testing.assert_allclose(result, self.band, atol=.004)
        self.assertAlmostEqual(result.max(), .35, delta=.004)

    def test_inverted_and_ascending(self):
        self.x = self.x[::-1]
        y = .1 - self.band[::-1]
        result = self.correct(y, 'anchors', anchors=[3900, 1500, 850])
        np.testing.assert_allclose(result, -self.band[::-1], atol=1e-12)

    def test_between_samples_and_outside_anchors(self):
        result = self.correct(self.x / 1000, 'anchors', anchors=[1000.5, 3100.5])
        np.testing.assert_allclose(result[[0, 2000, -1]], [.8995, 0, -.3505], atol=1e-12)

    def test_asls(self):
        y = .02 + self.x / 50000 + self.band
        result = self.correct(y, 'asls', lam=1e7, p=.001)
        np.testing.assert_allclose(result, self.band, atol=.004)
        self.assertLess(self.correct(y, 'asls', lam=10, p=.4).max(), .05)

    def test_bad_settings(self):
        for method, params in [('anchors', {}), ('anchors', dict(anchors=[1000, 1000])),
                               ('anchors', dict(anchors=[600, 2500])),
                               ('asls', dict(lam=-1)), ('asls', dict(p=1)),
                               ('offset', dict(flat_windows=[[100, 200]]))]:
            with self.subTest(method=method, params=params), self.assertRaises(ValueError):
                self.correct(self.band, method, **params)


class AnchorRange(unittest.TestCase):
    def test_single_anchor_below_the_data(self):
        x = np.linspace(3999.641, 650.858, 50)
        with self.assertRaises(ValueError) as caught:
            ir.estimate_baseline(x, np.zeros(50), "anchors", {"anchors": [650, 2000]})
        text = str(caught.exception)
        self.assertIn("650.858 to 3999.64 cm^-1", text)
        self.assertIn("anchor 650 is outside it", text)

    def test_two_anchors_outside_are_both_named(self):
        x = np.linspace(650.858, 3999.641, 50)
        with self.assertRaises(ValueError) as caught:
            ir.estimate_baseline(x, np.zeros(50), "anchors", {"anchors": [600, 2000, 4100]})
        self.assertIn("anchors 600, 4100 are outside it", str(caught.exception))
