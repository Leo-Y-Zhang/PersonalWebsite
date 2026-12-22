"""checker.html must be right about its two parties, and quote Refute and Ratified correctly.

Each rule carries its clause ("-A C": Ann stays at home or Cy comes), so the table and
both chains of forced steps can be worked out again here. The other figures come from
tests/data/checker_numbers.json, copied by tools/extract_checker_numbers.py.

Standard library only:  python -m unittest discover -s tests -v
"""

import re
import unittest
from itertools import product

from quoted import check_quotes, page, study, typed

PAGE = page("checker.html")
N = study("checker_numbers.json")["numbers"]
NAMES = {"Ann": "A", "Bo": "B", "Cy": "C"}


def clauses(name):
    block = re.search(r'<ol class="rules" id="%s">(.*?)</ol>' % name, PAGE, re.S).group(1)
    return [(c.split(), text) for c, text in re.findall(r'<li data-clause="([^"]+)">(.*?)</li>', block)]


def holds(clause, coming):
    return any((x[-1] in coming) != x.startswith("-") for x in clause)


def negate(x):
    return x[1:] if x.startswith("-") else "-" + x


def forced(rules, known):
    """Follow single forced steps; the steps with the rule behind each, and the rule that clashes."""
    known, steps = list(known), []
    while True:
        for i, clause in enumerate(rules, 1):
            if any(x in known for x in clause):
                continue
            open_ = [x for x in clause if negate(x) not in known]
            if not open_:
                return steps, i
            if len(open_) == 1:
                known.append(open_[0])
                steps.append((open_[0], i))
                break
        else:
            return steps, None


class CheckerNote(unittest.TestCase):
    def test_every_quoted_figure_matches_the_projects(self):
        check_quotes(self, PAGE, N, at_least=8)
        self.assertEqual(typed(PAGE, r"\d,\d{3}|\d\.\d"), [])

    def test_refute_accepted_nothing_wrong(self):
        self.assertIn("Refute never accepted a proof that was wrong.", PAGE)
        self.assertEqual(N["fuzz.false_accepts"], 0)

    def test_the_rules_in_words_say_what_their_clauses_say(self):
        meaning = {"A B": "Ann or Bo comes.", "-A C": "If Ann comes, so does Cy.", "-B C": "If Bo comes, so does Cy.",
                   "-A -C": "Ann and Cy do not come together.", "-B -C": "Bo and Cy do not come together.",
                   "-C A B": "If Cy comes, so does Ann or Bo."}
        listed = clauses("party") + clauses("second")
        self.assertEqual(len(listed), 7)
        for clause, text in listed:
            self.assertEqual(text, meaning[" ".join(clause)])

    def test_the_table_lists_all_eight_guest_lists_and_the_rules_each_breaks(self):
        rules = [c for c, _ in clauses("party")]
        rows = re.findall(r"<tr>((?:<td><span[^>]*></span></td>){3})<td>([^<]*)</td></tr>", PAGE)
        seen = set()
        for cells, breaks in rows:
            marks = re.findall(r'<span class="(\w+)" role="img" aria-label="([^"]+)">', cells)
            self.assertLessEqual(set(marks), {("comes", "comes"), ("stays", "stays at home")})
            coming = {who for who, (mark, _) in zip("ABC", marks) if mark == "comes"}
            seen.add(frozenset(coming))
            broken = [i for i, c in enumerate(rules, 1) if not holds(c, coming)]
            self.assertTrue(broken)
            self.assertEqual([int(i) for i in re.findall(r"\d", breaks)], broken)
        self.assertEqual((len(rows), len(seen)), (8, 8))

    def test_both_chains_are_the_forced_steps(self):
        rules = [c for c, _ in clauses("party")]
        first, second = re.findall(r'<ol class="chain" data-assume="([^"]*)">(.*?)</ol>', PAGE, re.S)
        steps, clash = forced(rules, [first[0]])
        self.assertEqual((first[0], steps, clash), ("A", [("C", 2)], 4))
        self.assertEqual(re.findall(r"rule (\d)", first[1]), ["2", "4"])
        self.assertIn("<em>Ann stays at home</em>", PAGE)
        steps, clash = forced(rules + [["-A"]], ["-A"])
        self.assertEqual((steps, clash), ([("B", 1), ("C", 3)], 5))
        self.assertEqual(re.findall(r"rule (\d)", second[1]), ["1", "3", "5"])

    def test_the_strange_line_does_not_follow_but_loses_nothing(self):
        rules = [c for c, _ in clauses("second")]
        line = re.search(r'<em data-clause="([^"]+)">Cy comes</em>', PAGE).group(1)
        good = [set(g) for g in ({w for w, c in zip("ABC", bits) if c} for bits in product((0, 1), repeat=3))
                if all(holds(c, g) for c in rules)]
        self.assertIn({"A"}, good)
        self.assertFalse(holds([line], {"A"}))  # Ann alone is a good list, so the line does not follow
        for g in good:
            self.assertTrue(all(holds(c, g | {line}) for c in rules + [[line]]))
        objecting = [i for i, c in enumerate(rules, 1) if negate(line) in c]
        self.assertEqual(objecting, [2])  # "the only rule that could object is the second"
        rest = [x for x in rules[1] if x != negate(line)]
        self.assertEqual(sorted(rest), sorted(rules[0]))  # "and the first already keeps it satisfied"


if __name__ == "__main__":
    unittest.main()
