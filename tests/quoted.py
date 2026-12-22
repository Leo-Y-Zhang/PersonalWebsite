"""Holds the figures quoted on a page to the figures a study published.

A quoted result sits in <span data-n="KEY FORMAT">; KEY names a figure in a JSON
file under tests/data, copied out of the study's repository by a script in tools.
"""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPAN = re.compile(r'<span data-n="(\S+) (\w+)">([^<]*)</span>')
FORMATS = {
    "pct": lambda v: "%.0f%%" % (v * 100 + 1e-9),
    "pts": lambda v: "%.0f" % (abs(v) * 100 + 1e-9),
    "int": lambda v: "{:,}".format(int(v)),
    "mm": lambda v: ("%.2f" % v if round(v, 1) != round(v, 2) else "%.1f" % v),
    "num": lambda v: "%g" % v,
    "mins": lambda v: "%.0f" % (v / 60),
    "hours": lambda v: "%.0f" % (v / 3600),
}


def page(name):
    return (ROOT / name).read_text(encoding="utf-8")


def study(name):
    return json.loads((ROOT / "tests" / "data" / name).read_text(encoding="utf-8"))


def check_quotes(case, html, numbers, at_least):
    spans = SPAN.findall(html)
    case.assertGreaterEqual(len(spans), at_least)
    for key, form, text in spans:
        with case.subTest(figure=key):
            case.assertEqual(text, FORMATS[form](numbers[key]))


def typed(html, pattern):
    """What matches the pattern in the main text without being quoted."""
    body = html[html.index("<main"):html.index("</main>")]
    return re.findall(pattern, re.sub(r"<[^>]+>", "", SPAN.sub("", body)))
