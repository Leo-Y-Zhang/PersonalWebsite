"""The counts on the home page agree with each other and with the project notes.

The number of OEIS terms stands in three places and is the sum of a list; the
number of merged pull requests stands beside its links. A typed number that
drifts from the others turns these tests red. They do not ask the OEIS or GitHub:
the day beside the number says when somebody did.

Standard library only:  python -m unittest discover -s tests -v
"""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOME = (ROOT / "index.html").read_text(encoding="utf-8")
NOTES = (ROOT / "projects.html").read_text(encoding="utf-8")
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
