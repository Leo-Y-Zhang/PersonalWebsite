"""The map of the flood hour on the home page is drawn from the study's readings.

Standard library only:  python -m unittest discover -s tests -v
"""

import re
import sys
import unittest
from pathlib import Path

from quoted import page, study

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import extract_flood_hour as flood  # noqa: E402

DATA = study("flood_hour.json")
HOME = page("index.html")
NUMBERS = study("rain_numbers.json")["numbers"]


class FloodHour(unittest.TestCase):
    def test_the_map_is_what_the_program_draws(self):
        self.assertEqual(flood.MARKS.findall(HOME), [("<!-- flood hour -->", "<!-- /flood hour -->")])
        drawn = re.search(r"<!-- flood hour -->(.*?)<!-- /flood hour -->", HOME, re.S).group(1)
        self.assertEqual(drawn, flood.draw(DATA["gauges"]))

    def test_every_gauge_has_a_spike_as_high_as_its_rain(self):
        for kind, column in (("gauge", 3), ("grid", 4)):
            high = [float(h) for h in re.findall(r'<path class="%s" d="M[\d.]+ [\d.]+l4 -([\d.]+)l4 [\d.]+z"/>' % kind, HOME)]
            rain = [g[column] for g in DATA["gauges"] if g[column]]
            self.assertEqual(len(high), len(rain))
            for drawn, mm in zip(high, rain):
                self.assertAlmostEqual(drawn, mm * flood.MM, delta=0.051)

    def test_putney_is_the_hour_the_study_and_the_text_name(self):
        putney = [g for g in DATA["gauges"] if g[0] == "Putney Heath"]
        self.assertEqual(putney[0][3:], [NUMBERS["putney.gauge_mm"], NUMBERS["putney.grid_mm"]])
        self.assertEqual(max(DATA["gauges"], key=lambda g: g[3])[0], "Putney Heath")
        self.assertIn("recorded %.2f mm between 4 and 5 pm. The public weather grid showed %.1f mm" % tuple(putney[0][3:]), HOME)

    def test_the_caption_counts_the_gauges_and_the_highest_grid_value(self):
        count, most = re.search(r"the (\d+) rain gauges.*?never more than ([\d.]+) mm", HOME, re.S).groups()
        self.assertEqual(int(count), len(DATA["gauges"]))
        self.assertEqual(float(most), max(g[4] for g in DATA["gauges"]))


if __name__ == "__main__":
    unittest.main()
