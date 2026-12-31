"""tools/check_live.py has to see an old number, a new term, a term in the wrong sequence, a pull request that is not
merged or not the author's, a dead link, and a server that does not answer.

No network: the answers of the OEIS export, GitHub and the servers are made up here, in the form they have. Most tests
run the whole program, because a fault that is found and then dropped on the way to the exit code is not found.

Standard library only:  python -m unittest discover -s tests -v
"""

import io
import sys
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import check_live  # noqa: E402

VDW = (ROOT / "vdw.html").read_text(encoding="utf-8")
HOME = (ROOT / "index.html").read_text(encoding="utf-8")
US, THEM = "from _Leo Y. Zhang_, Aug 15 2026", "from _Someone Else_, Jan 01 2020"


def seq(name, first, values, *extensions):
    """An entry as github.com/oeis/oeisdata holds it, with the values on two lines."""
    half = len(values) // 2
    return "\n".join(["%I " + name + " #9 Aug 13 2026", "%S " + name + " " + "".join("%d," % v for v in values[:half]),
                      "%T " + name + " " + ",".join(map(str, values[half:])), "%N " + name + " Like A000001.",
                      "%O " + name + " " + str(first) + ",1"] + ["%E " + name + " " + e for e in extensions])


class World:
    """Everything outside, saying what the pages say. A test changes one thing in it."""

    def __init__(self):
        self.values = {name: [rows[k] for k in sorted(rows)] for name, rows in check_live.tables(VDW).items()}
        self.terms = {name: places[0] for name, places in check_live.claimed(HOME).items()}
        self.terms.update({name: {8, 9} for name in check_live.BISHOPS})
        self.merged, self.author, self.found = "2026-12-26T10:00:00Z", "Leo-Y-Zhang", 3
        self.codes, self.down = {}, set()

    def get(self, url, headers=None):
        for name in self.down:
            if name in url:
                raise check_live.CannotLook(url)
        if url.endswith(".seq"):
            name = url[-11:-4]
            return seq(name, 0, self.values.get(name, [1, 2]), *("a(%d) %s" % (k, US) for k in sorted(self.terms[name])))
        if "/search/" in url:
            return {"total_count": self.found}
        return {"merged_at": self.merged, "user": {"login": self.author}}

    def ask(self, url):
        return (None, "") if any(name in url for name in self.down) else (self.codes.get(url, 200), "")

    def verdict(self):
        """(exit code, what was printed)"""
        with mock.patch("sys.stdout", io.StringIO()) as out:
            return check_live.main(self.get, self.ask), out.getvalue()


class WholeProgram(unittest.TestCase):
    def setUp(self):
        self.world = World()

    def expect(self, code, *words):
        got, text = self.world.verdict()
        self.assertEqual(got, code, text)
        self.assertEqual("Everything is still true." in text, code == 0, text)
        for word in words:
            self.assertIn(word, text)

    def test_a_world_that_agrees_is_true(self):
        self.expect(0, "174 terms in 21 sequences, the OEIS 174 in 21", "93 values", "5 on the page, 5 merged")

    def test_one_term_more_or_fewer(self):
        self.world.terms["A290719"].add(12)
        self.expect(1, "174 terms in 21 sequences on the page, 175 in 21")

    def test_a_term_in_the_wrong_sequence_although_the_total_is_right(self):
        self.world.terms["A319381"] = self.world.terms["A319381"] - {50}
        self.world.terms["A323586"] = self.world.terms["A323586"] | {41}
        self.expect(1, "174 terms in 21 sequences, the OEIS 174 in 21", "A319381, the page names", "A323586, the page names")

    def test_another_value_and_a_new_one_in_the_vdw_table(self):
        self.world.values["A217058"][12] = 58
        self.world.values["A217236"].append(99)
        self.expect(1, "A217058(12) is 57 on the page, 58 in the OEIS", "A217236(7) is None on the page, 99 in the OEIS")

    def test_a_pull_request_that_is_open_or_somebody_elses(self):
        self.world.merged = None
        self.expect(1, "5 pull requests on the page, 3 merged")
        self.world = World()
        self.world.author = "somebody"
        self.expect(1, "5 pull requests on the page, 3 merged")

    def test_a_dead_link(self):
        for gone in (404, 410):
            self.world.codes = {"https://aixiv.online/abs/2610.03288": gone}
            self.expect(1, "links to https://aixiv.online/abs/2610.03288: %d" % gone)
        self.world.codes = {"https://aixiv.online/abs/2610.03288": 503}
        self.expect(0, "neither yes nor no: https://aixiv.online/abs/2610.03288 (503)")

    def test_nobody_answers(self):
        for who in ("A290719", "A217058.seq", "api.github.com", "aixiv.online"):
            with self.subTest(who=who):
                self.world = World()
                self.world.down = {who}
                self.expect(2, "NO ANSWER:")

    def test_silence_does_not_hide_a_fault(self):
        self.world.down = {"aixiv.online", "api.github.com"}
        self.world.values["A217058"][12] = 58
        self.expect(1, "NOT TRUE ANY MORE:", "NO ANSWER:")


class Parts(unittest.TestCase):
    def test_terms_are_counted_as_the_oeis_credits_them(self):
        for line, terms in [("a(8)-a(10) " + US, {8, 9, 10}), ("a(12) and a(13) " + US, {12, 13}),
                            ("a(5)-a(7) %s; a(8) %s" % (THEM, US), {8}), ("a(5)-a(7) %s; a(8) %s" % (US, THEM), {5, 6, 7}),
                            ("a(4) %s, corrected by _Leo Y. Zhang_, Sep 01 2026" % THEM, set()), ("More terms " + THEM, set())]:
            self.assertEqual(check_live.credited([line]), terms, line)

    def test_every_row_of_the_home_page_is_read(self):
        self.assertEqual(set(check_live.claimed(HOME)), set(check_live.NAMED))
        self.assertEqual(len(set(check_live.NAMED + check_live.BISHOPS)), 21)
        named = check_live.claimed(HOME)
        self.assertEqual([len(p) for p in named["A319381"]], [28])
        self.assertEqual(named["A398541"], [{16, 17}])
        with mock.patch("sys.stdout", io.StringIO()):
            found = check_live.count_faults(HOME.replace("a(23) to a(50)", "a(23) to a(47)"), World().get)
            gone = check_live.count_faults(HOME.replace('A337114">A337114<', 'A337114">the last<'), World().get)
        self.assertEqual(len(found), 1)
        self.assertEqual(gone, ["index.html: names no term of A337114"])

    def test_a_page_whose_tables_cannot_be_read_is_a_fault(self):
        self.assertEqual(len(check_live.table_faults(VDW.replace("A217059</a></h3>", "A217059</a></h4>"), World().get)), 1)
        with self.assertRaises(check_live.CannotLook):
            check_live.table_faults(VDW, lambda url: "%I A217058")

    def test_robots_txt(self):
        some = "User-agent: *\nDisallow: /search\nDisallow: /*/tree/\nAllow: /search/about\nDisallow: /*.gif$ # pictures"
        for text, path, may in [("", "/a", True), (some, "/a", True), (some, "/search?q=1", False), (some, "/search/about", True),
                                (some, "/me/repo/tree/main", False), (some, "/me/tree.html", True), (some, "/x.gif", False),
                                (some, "/x.gif?y", True), (some, "", True), ("User-agent: *\nDisallow: /", "", False),
                                ("User-agent: *\nDisallow:", "/a", True), ("User-agent: *\nCrawl-delay: 10", "/a", False),
                                ("User-agent: Other\nDisallow: /", "/a", True),
                                ("User-agent: Other\nUser-agent: *\nDisallow: /", "/a", False),
                                ("User-agent: *\nDisallow: /\n\nUser-agent: Site-Link-Check\nAllow: /", "/a", True)]:
            self.assertEqual(check_live.may_ask(check_live.rules_in(text), "https://x.org" + path), may, (text, path))

    def test_what_is_closed_is_not_asked(self):
        page = {"a.html": " ".join('<a href="https://%s/%s">.</a>' % (h, p) for h in ("none.org", "shut.org", "some.org") for p in ("1", "2#x"))}
        asked = []

        def ask(url):
            asked.append(url)
            return {"none.org": (404, ""), "shut.org": (403, ""), "some.org": (200, "User-agent: *\nDisallow: /1")}[
                url.split("/")[2]] if url.endswith("robots.txt") else (200, "")

        with mock.patch("sys.stdout", io.StringIO()) as out:
            self.assertEqual(check_live.look_at_links(page, ask), ([], []))
        self.assertEqual(sorted(u for u in asked if "robots" not in u), ["https://none.org/1", "https://none.org/2", "https://some.org/2"])
        self.assertIn("closed to programs: shut.org (2), some.org (1)", out.getvalue())

    def test_three_tries_under_its_own_name(self):
        seen = []

        def answer(request, timeout):
            self.assertEqual(request.get_header("User-agent"), "site-link-check/1.0")
            seen.append(request.full_url)
            if request.full_url.endswith("/gone"):
                raise urllib.error.HTTPError(request.full_url, 410, "", {}, None)
            raise OSError("down")

        with mock.patch.object(check_live.urllib.request, "urlopen", answer), mock.patch.object(check_live.time, "sleep"):
            self.assertEqual(check_live.ask("https://x.org/"), (None, ""))
            self.assertEqual(len(seen), 3)
            self.assertEqual(check_live.ask("https://x.org/gone"), (410, ""))
            with self.assertRaises(check_live.CannotLook):
                check_live.fetch("https://x.org/")
            self.assertEqual(len(seen), 7)


if __name__ == "__main__":
    unittest.main()
