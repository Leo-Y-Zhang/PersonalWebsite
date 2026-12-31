"""The counts on the home page agree with each other, with the project notes and with the articles.

The number of OEIS terms stands in three places and is the sum of a list; the
number of merged pull requests stands beside its links. A typed number that
drifts from the others turns these tests red. They do not ask the OEIS or GitHub:
the day beside the number says when somebody did.

Standard library only:  python -m unittest discover -s tests -v
"""

import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from check_live import BISHOPS, indices  # noqa: E402

HOME = (ROOT / "index.html").read_text(encoding="utf-8")
NOTES = (ROOT / "projects.html").read_text(encoding="utf-8")
NO_RULE = {"dark", "halves", "k1", "k2", "m", "math-lines", "same", "stays"}      # names without a style, on purpose
WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7}


def one(pattern, page):
    found = re.findall(pattern, page, re.S)
    if len(found) != 1:
        raise AssertionError("%d matches for %r" % (len(found), pattern))
    return found[0]


class OeisCount(unittest.TestCase):
    def setUp(self):
        self.stated = one(r"<p>(\d+) terms across (\d+) OEIS sequences have been accepted\. "
                          r"The figure was re-derived from the live OEIS on ([^.]+)\.</p>", HOME)

    def test_the_list_adds_up_to_the_count(self):
        lines = re.findall(r"<li>(.*?)</li>", one(r'<ul class="math-lines">(.*?)</ul>', HOME), re.S)
        self.assertEqual(len(lines), 5)
        terms = sum(int(one(r"\b(\d+) terms\b", line)) for line in lines)
        self.assertEqual(terms, int(self.stated[0]))

    def test_a_count_beside_terms_is_the_number_of_these_terms(self):
        """The live check compares the terms themselves and the total, so with this every count is held."""
        said, table = one(r"<caption>Seven extended sequences, (\d+) terms, .*?<tbody>(.*?)</tbody>", HOME)
        rows = re.findall(r"<td>(a\([^<]*)</td><td>(\d+)</td>", table)
        self.assertEqual([len(indices(terms)) for terms, _ in rows], [int(count) for _, count in rows])
        total = sum(int(count) for _, count in rows)
        vdw, rado, bishops, extended, erdos = re.findall(
            r"<li>(.*?)</li>", one(r'<ul class="math-lines">(.*?)</ul>', HOME), re.S)
        self.assertIn(": 5 terms", vdw)                     # FiveNumbers below counts the rows
        self.assertIn(", %d terms" % len(indices(rado)), rado)
        self.assertIn(" terms in %d sequences" % len(BISHOPS), bishops)
        self.assertIn(": %d terms in %d sequences" % (total, len(rows)), extended)
        self.assertIn(", %d terms" % len(indices(erdos)), erdos)
        self.assertEqual((int(said), len(rows)), (total, 7))
        self.assertEqual(int(one(r"(\d+) new terms across these seven sequences", HOME)), total)

    def test_the_top_of_the_page_and_the_notes_repeat_it(self):
        top = one(r"<dt>(\d+) terms</dt><dd>accepted into [^<]*"
                  r'<a href="#mathematics">across (\d+) sequences</a> \(([^)]+)\)</dd>', HOME)
        notes = one(r"<strong>(\d+) terms across (\d+) sequences</strong> have been accepted into the OEIS; "
                    r"the count was re-derived from the live OEIS on ([^.]+)\.", NOTES)
        self.assertEqual(top, self.stated)
        self.assertEqual(notes, self.stated)


class FiveNumbers(unittest.TestCase):
    def test_the_table_beside_mathrecords_is_the_contributions_table(self):
        """w(j+2; 2^j, s, t) = value stands beside OEIS a(j) = value."""
        table = one(r'<table class="sequence-list"><caption>The five numbers\..*?<tbody>(.*?)</tbody>', HOME)
        rows = re.findall(r'<span class="formula">w\((\d+); 2<sup>(\d+)</sup>, \d, \d\)</span></th><td>(\d+)</td>'
                          r'<td><a href="https://oeis\.org/(A\d+)">(A\d+)</a> a\((\d+)\)</td>', table)
        listed = re.findall(r'>(A\d+)</a></th>\s*<td class="m">a\((\d+)\)</td><td class="m">(\d+)</td>', HOME)
        self.assertEqual(len(rows), 5)
        for colours, twos, _, link, name, term in rows:
            self.assertEqual((int(colours), twos, link), (int(twos) + 2, term, name))
        self.assertEqual([(name, term, value) for _, _, value, _, name, term in rows], listed)


class Notes(unittest.TestCase):
    def test_the_line_about_the_bishops_quotes_their_note(self):
        """The note's own figure is held to the study by test_bishop_note.py."""
        note = (ROOT / "bishops.html").read_text(encoding="utf-8")
        quoted = set(re.findall(r'<span data-n="A291595\.11 int">([\d,]+)</span>', note))
        self.assertEqual({one(r'<a href="bishops\.html">Turn the board 45 degrees</a></dt><dd>[^<]*? ([\d,]{9,}) sets of squares', HOME)}, quoted)


    def test_the_count_of_the_three_methods_is_the_published_term(self):
        """The study's copy names it A290719 a(11): the black squares of the 11 by 11 board."""
        numbers = json.loads((ROOT / "tests" / "data" / "bishop_numbers.json").read_text(encoding="utf-8"))["numbers"]
        said = one(r"the black squares of an 11 by 11 board\. All three give ([\d,]+)\.", HOME)
        self.assertEqual(int(said.replace(",", "")), numbers["A290719.11"])


class Styles(unittest.TestCase):
    def test_every_class_a_page_names_has_a_rule(self):
        """hero-plate lost its rules while tilefish.html still used it, and every test stayed green."""
        css = (ROOT / "style.css").read_text(encoding="utf-8")
        for path in sorted(ROOT.glob("*.html")):
            named = {c for group in re.findall(r'class="([^"]+)"', path.read_text(encoding="utf-8")) for c in group.split()}
            with self.subTest(page=path.name):
                self.assertEqual({c for c in named if not re.search(r"\.%s(?![\w-])" % re.escape(c), css)} - NO_RULE, set())


class PullRequests(unittest.TestCase):
    def test_the_projects_add_up_to_the_count(self):
        count, links = one(r"<dt>(\d+) pull requests</dt><dd>merged into (.*?)</dd>", HOME)
        group = one(r'<div class="index-group" id="open-source">(.*?)</dl></div>', HOME)
        entries = re.findall(r'<dt><a href="([^"]+)">[^<]+</a></dt><dd>(.*?)</dd>', group, re.S)
        self.assertEqual(re.findall(r'href="([^"]+)"', links), [url for url, _ in entries])
        several = one(r"\b(\w+) pull requests merged\b", entries[0][1]).lower()
        self.assertEqual(int(count), WORDS[several] + len(entries) - 1)


if __name__ == "__main__":
    unittest.main()
