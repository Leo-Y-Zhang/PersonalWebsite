"""tools/check_live.py has to see an old number, a new term, a pull request that was not merged and a dead link.

No network: the answers of the OEIS export, GitHub and the servers are made up here, in the form they have.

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
ANYWHERE = lambda host: lambda url: True  # noqa: E731


def seq(name, values, *extensions):
    """An entry as github.com/oeis/oeisdata holds it, with the values on two lines."""
    half = len(values) // 2
    return "\n".join(["%I " + name + " #9 Aug 13 2026", "%S " + name + " " + "".join("%d," % v for v in values[:half]),
                      "%T " + name + " " + ",".join(map(str, values[half:])), "%N " + name + " Like A000001.",
                      "%O " + name + " 0,1"] + ["%E " + name + " " + e for e in extensions])


def oeis(change=None):
    """Answers for the five entries that say what the page says, after one change."""
    data = {name: [rows[k] for k in sorted(rows)] for name, rows in check_live.tables(VDW).items()}
    if change:
        change(data)
    return lambda url: seq(url[-11:-4], data[url[-11:-4]])


@mock.patch("builtins.print")
@mock.patch.object(check_live.time, "sleep", lambda s: None)
class Live(unittest.TestCase):
    def test_terms_are_counted_as_the_oeis_credits_them(self, _):
        for line, terms in [("a(8)-a(10) from _Leo Y. Zhang_, Aug 15 2026", 3),
                            ("a(12) and a(13) from _Leo Y. Zhang_, Aug 20 2026", 2),
                            ("a(5)-a(7) from _Someone Else_, Jan 01 2020; a(8) from _Leo Y. Zhang_, Aug 20 2026", 1),
                            ("a(4) from _Someone Else_, Jan 01 2020, corrected by _Leo Y. Zhang_, Sep 01 2026", 0),
                            ("More terms from _Someone Else_, Jan 01 2020", 0)]:
            self.assertEqual(check_live.credited([line]), terms, line)

    def test_every_sequence_behind_the_count_is_read(self, _):
        self.assertEqual(len(set(check_live.OURS)), 21)
        line = "a(1)-a(2) from _Leo Y. Zhang_, Aug 15 2026"
        lost = lambda url: seq(url[-11:-4], [1, 2, 3, 4], *([] if "A250026" in url else [line]))  # noqa: E731
        self.assertEqual(check_live.oeis_count(lost), (40, 20))

    def test_the_table_is_compared_value_by_value(self, _):
        self.assertEqual(check_live.table_faults(VDW, oeis()), [])
        wrong = check_live.table_faults(VDW, oeis(lambda d: d["A217058"].__setitem__(12, 58)))
        self.assertEqual(wrong, ["vdw.html: A217058(12) is 57 on the page, 58 in the OEIS"])
        newer = check_live.table_faults(VDW, oeis(lambda d: d["A217236"].append(99)))
        self.assertEqual(len(newer), 1)
        self.assertEqual(len(check_live.table_faults(VDW.replace("A217059</a></h3>", "A217059</a></h4>"), oeis())), 1)

    def test_a_pull_request_that_is_not_merged_is_not_counted(self, _):
        def github(url, headers, merged="2026-12-26"):
            return {"total_count": 3} if "/search/" in url else {"merged_at": merged}
        said, merged = check_live.merges(HOME, github)
        self.assertEqual(said, merged)
        self.assertLess(check_live.merges(HOME, lambda u, h: github(u, h, None))[1], said)

    def test_a_dead_link_is_named_and_a_silent_server_is_not(self, _):
        pages = {"a.html": '<a href="https://x.org/1#part">1</a> <a class="c" href="https://x.org/2">2</a> '
                           '<a href="https://x.org/3">3</a>'}
        codes = {"https://x.org/1": 404, "https://x.org/2": None, "https://x.org/3": 403}
        self.assertEqual(check_live.dead_links(pages, codes.get, ANYWHERE), ["a.html links to https://x.org/1: 404"])

    def test_a_server_that_wants_no_programs_is_not_asked(self, _):
        rules = {"some.org": b"User-agent: *\nDisallow: /search", "slow.org": b"User-agent: *\nCrawl-delay: 10",
                 "none.org": 404, "shut.org": 403}

        def answer(request, timeout):
            self.assertEqual(request.get_header("User-agent"), "site-link-check/1.0")
            said = rules[request.full_url.split("/")[2]]
            if isinstance(said, int):
                raise urllib.error.HTTPError(request.full_url, said, "", {}, None)
            return io.BytesIO(said)

        with mock.patch.object(check_live.urllib.request, "urlopen", answer):
            for url, may in [("https://none.org/a", True), ("https://some.org/a", True), ("https://shut.org/a", False),
                             ("https://some.org/search?q=1", False), ("https://slow.org/a", False)]:
                self.assertEqual(bool(check_live.welcome(url.split("/")[2])(url)), may, url)
        asked = []
        check_live.dead_links({"a.html": '<a href="https://x.org/1">1</a> <a href="https://x.org/2">2</a>'},
                              lambda url: asked.append(url) or 200, lambda host: lambda url: url.endswith("1"))
        self.assertEqual(asked, ["https://x.org/1"])

    def test_no_answer_is_never_good_news(self, _):
        with self.assertRaises(check_live.CannotLook):
            check_live.dead_links({"a.html": '<a href="https://x.org/1">1</a>'}, lambda url: None, ANYWHERE)
        with self.assertRaises(check_live.CannotLook):
            check_live.table_faults(VDW, lambda url: "%I A217058")
        with mock.patch.object(check_live.urllib.request, "urlopen", side_effect=OSError("down")):
            with self.assertRaises(check_live.CannotLook):
                check_live.fetch("https://github.com/")
            self.assertEqual(check_live.main(), 2)


if __name__ == "__main__":
    unittest.main()
