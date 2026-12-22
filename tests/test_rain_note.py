"""rain.html must say what the rain study's own results say.

The figures and the hours come from tests/data/rain_numbers.json, copied out of a
ClimateMesh checkout by tools/extract_rain_numbers.py.

Standard library only:  python -m unittest discover -s tests -v
"""

import re
import unittest

from quoted import check_quotes, page, study, typed

PAGE = page("rain.html")
STUDY = study("rain_numbers.json")
N, HOURS = STUDY["numbers"], STUDY["hours"]


class RainNote(unittest.TestCase):
    def test_every_quoted_figure_matches_the_study(self):
        check_quotes(self, PAGE, N, at_least=30)

    def test_no_percentage_is_typed_by_hand(self):
        self.assertEqual(typed(PAGE, r"\d+%"), ["95%"])  # the "95% interval"

    def test_every_hour_is_one_dot_in_its_place(self):
        dots = re.findall(r'<circle( class="intense")? cx="([\d.]+)" cy="([\d.]+)" r="5"/>', PAGE)
        self.assertEqual(len(dots), N["primary.ifs9.thresholds.10.0.n"])
        drawn = sorted([float(x) / 10, (360 - float(y)) / 10, bool(mark)] for mark, x, y in dots)
        for (x, y, intense), (gauge, grid) in zip(drawn, sorted(HOURS)):
            self.assertAlmostEqual(x, gauge, places=1)
            self.assertAlmostEqual(y, grid, places=1)
            self.assertEqual(intense, gauge >= 20)

    def test_the_hours_give_the_counts_the_page_quotes(self):
        for low in (10, 20, 30):
            grid = [g for gauge, g in HOURS if gauge >= low]
            key = "primary.ifs9.thresholds.%d.0." % low
            with self.subTest(gauge=low):
                self.assertEqual(len(grid), N[key + "n"])
                self.assertEqual(sum(g < 5 for g in grid), N[key + "grid_below_low.k"])
                self.assertEqual(sum(g >= low for g in grid), N[key + "grid_at_or_above_threshold.k"])

    def test_the_two_other_hours_showed_the_same(self):
        self.assertEqual([g for gauge, g in HOURS if gauge >= 20 and g >= 5], [6.8, 6.8])

    def test_the_chart_description_is_true(self):
        self.assertIn("run from 10 to 53 mm", PAGE)
        self.assertEqual((min(HOURS)[0], max(HOURS)[0]), (10.0, 53.0))
        self.assertIn("never shows more than 9.1 mm", PAGE)
        self.assertEqual(max(g for _, g in HOURS), 9.1)


if __name__ == "__main__":
    unittest.main()
