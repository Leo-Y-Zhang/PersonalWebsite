"""bishops.html must say what GraphRecords, the OEIS and the definitions say.

The figures come from tests/data/bishop_numbers.json, copied out of a GraphRecords
checkout by tools/extract_bishop_numbers.py. The two drawings and the small boards are
worked out again here.

Standard library only:  python -m unittest discover -s tests -v
"""

import contextlib
import html
import io
import re
import unittest
from itertools import product

from quoted import check_quotes, page, study, typed

PAGE = page("bishops.html")
N = study("bishop_numbers.json")["numbers"]
SEQUENCES = ("A290719", "A290769", "A291595", "A290783", "A289145", "A289169", "A381795")


def drawing(name):
    return re.search(r"<!-- %s -->(.*?)<!-- /%s -->" % (name, name), PAGE, re.S).group(1)


def count(lines, reach):
    """Connected choices of squares, each given as the two lines it lies on, by trying all."""
    total = 0
    for chosen in product((False, True), repeat=len(lines)):
        links = [pair for pair, c in zip(lines, chosen) if c]
        if not links:
            continue
        joined = set(links[0])
        for _ in links:
            joined.update(*[pair for pair in links if joined & set(pair)])
        used = {line for pair in links for line in pair}
        total += joined == used and (not reach or all(used & set(pair) for pair in lines))
    return total


class BishopNote(unittest.TestCase):
    def test_every_quoted_figure_matches_the_data(self):
        check_quotes(self, PAGE, N, at_least=40)

    def test_no_large_number_is_typed_by_hand(self):
        self.assertEqual(typed(PAGE, r"\d,\d{3}"), [])

    def test_the_sizes_put_in_words_are_right(self):
        def growth(a, b):
            return round(N["states.black.%d" % b] / N["states.black.%d" % a])
        self.assertIn("a number of %d digits" % len(str(2 ** 121)), PAGE)
        self.assertIn("would take %d years" % (N["choices.11"] / 1e9 / (365.25 * 86400)), PAGE)
        self.assertIn("about tenfold from side 3 to 5, and about %d-fold from 9 to 11" % growth(9, 11), PAGE)
        self.assertEqual(growth(3, 5), 10)

    def test_the_table_lists_every_term_beyond_the_old_end(self):
        rows = re.findall(r'<tr><th scope="row"><a href="https://oeis\.org/(A\d+)">\1</a></th>'
                          r'<td>[^<]*</td><td>(.*?)</td>', PAGE)
        listed = {seq: [int(n) for n in re.findall(r"a\((\d+)\) =", cell)] for seq, cell in rows}
        for seq in SEQUENCES:
            last = max(int(k.split(".")[1]) for k in N if k.startswith(seq + "."))
            self.assertEqual(listed[seq], list(range(N["before." + seq] + 1, last + 1)))
            self.assertIn(len(listed[seq]), (1, 2, 3))
        self.assertEqual((len(listed), sum(map(len, listed.values()))), (7, 14))

    def test_the_three_terms_that_follow_from_the_others(self):
        for n in (10, 11):
            self.assertEqual(N["A290719.%d" % n] + N["A290769.%d" % n], N["A291595.%d" % n])
        self.assertEqual(N["A290719.10"], N["A290769.10"])

    def test_small_boards_counted_from_the_definitions(self):
        for n in range(1, 5):
            black, white = ([(("up", r + c), ("down", r - c)) for r, c in product(range(n), repeat=2)
                             if (r + c) % 2 == odd] for odd in (0, 1))
            hexagons = [(("x", x), ("y", y)) for x, y in product(range(n), repeat=2) if x + y < n]
            with self.subTest(side=n):
                self.assertEqual(count(black, False), N["A290719.%d" % n])
                self.assertEqual(count(black, True), N["A289145.%d" % n])
                self.assertEqual(count(hexagons, False), N["A290783.%d" % n])
                self.assertEqual(count(hexagons, True), N["A381795.%d" % n])
                if n > 1:  # a 1 by 1 board has no white square
                    self.assertEqual(count(white, False), N["A290769.%d" % n])
                    self.assertEqual(count(white, True), N["A289169.%d" % n])

    def test_the_boards_show_the_same_squares_before_and_after_the_turn(self):
        dark = [(c, r) for r, c in product(range(5), repeat=2) if (r + c) % 2 == 0]  # row by row
        boards = []
        for svg in re.findall(r"<svg .*?</svg>", drawing("boards")):
            squares = {}
            for kind, x, y, k in re.findall(
                    r'<rect class="(home|one|two|dark)" x="(\d)" y="(\d)" width="1" height="1"/>'
                    r'(?:<path [^>]*/>|<text [^>]*>(\d+)</text>)', svg):
                squares[k and int(k)] = (kind, int(x), int(y))
            boards.append(squares)
        before, after = boards
        _, bx, by = before[""]
        _, rx, ry = after[""]
        self.assertEqual(sorted(before, key=str), sorted(after, key=str))
        self.assertEqual({k or dark.index((bx, by)) + 1: (x, y) for k, (_, x, y) in before.items()},
                         dict(enumerate(dark, 1)))
        for k, (kind, x, y) in before.items():
            with self.subTest(square=k or "the piece"):
                self.assertEqual(after[k], (kind, (x + y) // 2, (y - x + 5) // 2))
                up, down = x + y == bx + by, y - x == by - bx
                self.assertEqual(kind, "home" if up and down else "one" if up else "two" if down else "dark")
                self.assertEqual((up, down), (after[k][1] == rx, after[k][2] == ry))

    def test_the_32_choices_are_all_there_and_sorted_right(self):
        seen = {}
        for name in ("with", "line", "none"):
            for svg in re.findall(r"<svg .*?</svg>", drawing(name)):
                squares = re.findall(r'<rect( class="in")? x="(\d)\.08" y="(\d)\.08"', svg)
                self.assertEqual(sorted((int(x), int(y)) for _, x, y in squares),
                                 [(0, 1), (1, 0), (1, 1), (1, 2), (2, 1)])
                chosen = frozenset((int(x), int(y)) for mark, x, y in squares if mark)
                self.assertNotIn(chosen, seen)
                seen[chosen] = name
        self.assertEqual(len(seen), N["choices.3"])
        for chosen, name in seen.items():
            joined = set(list(chosen)[:1])
            for _ in chosen:
                joined |= {p for p in chosen for q in joined if p[0] == q[0] or p[1] == q[1]}
            connected = bool(chosen) and joined == chosen
            self.assertEqual(name, "with" if (1, 1) in chosen else "line" if connected else "none")
            self.assertEqual(connected, name != "none")
        sizes = [list(seen.values()).count(name) for name in ("with", "line", "none")]
        self.assertEqual([int(n) for n in re.findall(r"<h3>[^<]*: (\d+), (?:all|not) connected</h3>", PAGE)], sizes)
        self.assertEqual(sizes[0] + sizes[1], N["A290719.3"])

    def test_the_program_on_the_page_prints_the_first_terms(self):
        code = html.unescape(re.search(r'<pre class="run" tabindex="0"><code>(.*?)</code>', PAGE, re.S).group(1))
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            exec(code, {})
        self.assertEqual([int(v) for v in printed.getvalue().split()], [N["A290719.%d" % n] for n in range(1, 6)])


if __name__ == "__main__":
    unittest.main()
