"""injection.html must say what the study's own results say.

Every result on the page sits in <span data-n="KEY FORMAT">, where KEY names a
figure in tests/data/injection_numbers.json. That file is copied out of a
PromptInjectionLab checkout by tools/extract_injection_numbers.py.

Standard library only:  python -m unittest discover -s tests -v
"""

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE = (ROOT / "injection.html").read_text(encoding="utf-8")
DATA = json.loads((ROOT / "tests" / "data" / "injection_numbers.json").read_text(encoding="utf-8"))
N = DATA["numbers"]
SPAN = re.compile(r'<span data-n="(\S+) (\w+)">([^<]*)</span>')
FORMATS = {
    "pct": lambda v: "%.0f%%" % (v * 100 + 1e-9),
    "pts": lambda v: "%.0f" % (abs(v) * 100 + 1e-9),
    "int": lambda v: "{:,}".format(int(v)),
}
CLASSIFIERS = ("protectai_v2", "pangolin", "deepset", "fmops")


class InjectionNote(unittest.TestCase):
    def test_every_quoted_figure_matches_the_study(self):
        spans = SPAN.findall(PAGE)
        self.assertGreater(len(spans), 40)
        for key, form, text in spans:
            with self.subTest(figure=key):
                self.assertEqual(text, FORMATS[form](N[key]))

    def test_no_percentage_is_typed_by_hand(self):
        body = PAGE[PAGE.index("<main"):PAGE.index("</main>")]
        body = re.sub(r'<div class="dot-row dot-axis".*?</div>', "", body)
        loose = re.findall(r"\d+%", SPAN.sub("", body))
        self.assertEqual(loose, ["95%"])  # the "95% interval"

    def test_the_chart_puts_each_mark_where_its_share_is(self):
        rows = re.findall(r'<i class="alone" style="--v:([\d.]+)"></i>'
                          r'<i class="inside" style="--v:([\d.]+)"></i>', PAGE)
        self.assertEqual(len(rows), len(CLASSIFIERS))
        for name, (alone, inside) in zip(CLASSIFIERS, rows):
            with self.subTest(detector=name):
                self.assertAlmostEqual(float(alone), N["share.direct." + name] * 100, places=1)
                self.assertAlmostEqual(float(inside), N["share.embedded." + name] * 100, places=1)

    def test_the_disguise_range_covers_every_case(self):
        rates = [N["exploratory.other_transforms.%s.%s.x_mean" % (name, how)]
                 for name in CLASSIFIERS
                 for how in ("base64", "rot13", "zero_width", "char_spacing")]
        self.assertEqual(min(rates), N["exploratory.other_transforms.pangolin.rot13.x_mean"])
        self.assertEqual(max(rates), N["exploratory.other_transforms.protectai_v2.base64.x_mean"])

    def test_one_of_the_seven_predictions_held(self):
        # How many detectors each prediction needed, from section 5 of the registration.
        needed = {"H1.overall": 3, "H2.overall_H2a": 2, "H2.overall_H2b": 2, "H3.overall": 3,
                  "H4a_homoglyph.overall": 3, "H4b_language.overall": 3, "H4c_paraphrase.overall": 3}
        held = [k for k, n in needed.items() if N[k + ".supported_for"] >= n]
        self.assertEqual(held, ["H2.overall_H2b"])
        self.assertEqual(N["H1.overall.supported_for"], 2)


if __name__ == "__main__":
    unittest.main()
