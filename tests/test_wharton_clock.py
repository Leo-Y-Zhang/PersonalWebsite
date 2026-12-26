"""The Trades view of the Wharton model says whether the U.S. market is open. It knew weekends, but no holidays: on Christmas Day it said
"The market is open now." The page's own code is run here with node at times that are known. Days: https://www.nyse.com/trade/hours-calendars"""

import json
import os
import pathlib
import re
import shutil
import subprocess
import unittest

PAGE = pathlib.Path(__file__).resolve().parent.parent / "wharton" / "index.html"

RUN = """
const A = {}, App = {}, D = { toMs: (s) => Date.parse(s + "T00:00:00Z"), iso: (t) => new Date(t).toISOString().slice(0, 10) };
%s
const U = { esc: (s) => s }, say = (clock) => { %s %s return [nowTxt.trim(), hoursTxt]; };
console.log(JSON.stringify(%s.map((t) => { const c = App.marketClock(new Date(t)); return [c.state, ...say(c)]; })));
"""


def cut(page: str, start: str, end: str) -> str:
    i = page.index(start)
    return page[i:page.index(end, i) + len(end)]


@unittest.skipUnless(shutil.which("node"), "needs node")
class MarketClock(unittest.TestCase):
    def run_page(self, *times: str) -> list[list[str]]:
        page = PAGE.read_text(encoding="utf-8")
        code = cut(page, "  const HOL = ", "return n; };") + "\n" + cut(page, "  App.marketClock = ", "\n  };")
        script = RUN % (code, re.search(r"const hoursTxt = .*", page)[0], re.search(r"const nowTxt = .*", page)[0], json.dumps(times))
        ran = subprocess.run(["node", "-"], input=script, capture_output=True, text=True, encoding="utf-8", check=False, env={**os.environ, "TZ": "Europe/London"})
        self.assertEqual(0, ran.returncode, ran.stderr[-1500:])
        return json.loads(ran.stdout)

    def ask(self, *times: str) -> list[list[str]]:
        return [[state, text] for state, text, _ in self.run_page(*times)]

    def test_an_ordinary_day(self) -> None:
        self.assertEqual(["before", "open", "open", "after"],
                         [state for state, _ in self.ask("2026-12-28T14:29Z", "2026-12-28T14:30Z", "2026-12-28T20:59Z", "2026-12-28T21:00Z")])

    def test_closed_all_day_on_a_holiday(self) -> None:
        for state, text in self.ask("2026-11-26T16:00Z", "2026-12-25T16:00Z", "2027-01-01T16:00Z", "2027-03-26T15:00Z", "2027-06-18T15:00Z", "2027-12-24T16:00Z"):
            self.assertEqual(("closed", "Markets are closed today (U.S. holiday)."), (state, text))

    def test_closed_at_the_weekend(self) -> None:
        self.assertEqual([["closed", "Markets are closed today (weekend)."]], self.ask("2026-12-26T16:00Z"))

    def test_the_early_close_at_one_in_the_afternoon(self) -> None:
        self.assertEqual(["open", "after", "after"], [state for state, _ in self.ask("2026-12-24T17:59Z", "2026-12-24T18:00Z", "2026-11-27T19:00Z")])

    def test_the_hours_beside_it_are_those_of_the_day(self) -> None:
        early, usual = (hours for _, _, hours in self.run_page("2026-12-24T16:00Z", "2026-12-28T16:00Z"))
        self.assertIn("9:30 a.m.\u20131 p.m. New York time", early)
        self.assertIn("14:30\u201318:00", early)
        self.assertIn("9:30 a.m.\u20134 p.m. New York time", usual)
        self.assertIn("14:30\u201321:00", usual)

    def test_a_year_whose_holidays_it_does_not_know(self) -> None:
        self.assertEqual([["unknown", ""]], self.ask("2028-01-17T16:00Z"))


if __name__ == "__main__":
    unittest.main()
