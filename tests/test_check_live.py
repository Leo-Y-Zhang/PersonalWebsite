"""tools/check_live.py has to see an old number, a new term, a pull request that was not merged and a dead link.

No network: the answers of the OEIS and GitHub are made up here, in the form they have.

Standard library only:  python -m unittest discover -s tests -v
"""

import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import check_live  # noqa: E402

VDW = (ROOT / "vdw.html").read_text(encoding="utf-8")
HOME = (ROOT / "index.html").read_text(encoding="utf-8")


def oeis(change=None):
    """Answers for the five entries that say what the page says, after one change."""
    data = {name: [rows[k] for k in sorted(rows)] for name, rows in check_live.tables(VDW).items()}
    if change:
        change(data)
    return lambda url: {"results": [{"offset": "0,1", "data": ",".join(map(str, data[url.split("id:")[1][:7]]))}]}


@mock.patch.object(check_live.time, "sleep", lambda s: None)
class Live(unittest.TestCase):
    def test_terms_are_counted_as_the_oeis_credits_them(self):
        for line, terms in [("a(8)-a(10) from _Leo Y. Zhang_, Aug 15 2026", 3),
                            ("a(12) and a(13) from _Leo Y. Zhang_, Aug 20 2026", 2),
                            ("a(5)-a(7) from _Someone Else_, Jan 01 2020; a(8) from _Leo Y. Zhang_, Aug 20 2026", 1),
                            ("a(4) from _Someone Else_, Jan 01 2020, corrected by _Leo Y. Zhang_, Sep 01 2026", 0),
                            ("More terms from _Someone Else_, Jan 01 2020", 0)]:
            self.assertEqual(check_live.credited({"ext": [line]}), terms, line)

    def test_all_pages_of_the_search_are_read_and_copied_terms_left_out(self):
        ours = {"ext": ["a(1)-a(2) from _Leo Y. Zhang_, Aug 15 2026"]}
        entries = [dict(ours, number=n) for n in range(1, 13)] + [dict(ours, number=6672), {"number": 99}]
        self.assertEqual(check_live.oeis_count(
            lambda url: {"results": entries[int(url.rsplit("=", 1)[1]):][:10]}), (24, 12))

    def test_the_table_is_compared_value_by_value(self):
        self.assertEqual(check_live.table_faults(VDW, oeis()), [])
        wrong = check_live.table_faults(VDW, oeis(lambda d: d["A217058"].__setitem__(12, 58)))
        self.assertEqual(wrong, ["vdw.html: A217058(12) is 57 on the page, 58 in the OEIS"])
        newer = check_live.table_faults(VDW, oeis(lambda d: d["A217236"].append(99)))
        self.assertEqual(len(newer), 1)
        self.assertEqual(len(check_live.table_faults(VDW.replace("A217059</a></h3>", "A217059</a></h4>"), oeis())), 1)

    def test_a_pull_request_that_is_not_merged_is_not_counted(self):
        def github(url, headers, merged="2026-12-26"):
            return {"total_count": 3} if "/search/" in url else {"merged_at": merged}
        said, merged = check_live.merges(HOME, github)
        self.assertEqual(said, merged)
        self.assertLess(check_live.merges(HOME, lambda u, h: github(u, h, None))[1], said)

    def test_a_dead_link_is_named_and_a_silent_server_is_not(self):
        pages = {"a.html": '<a href="https://x.org/1#part">1</a> <a class="c" href="https://x.org/2">2</a> '
                           '<a href="https://x.org/3">3</a>'}
        codes = {"https://x.org/1": 404, "https://x.org/2": None, "https://x.org/3": 403}
        self.assertEqual(check_live.dead_links(pages, codes.get), ["a.html links to https://x.org/1: 404"])

    def test_no_answer_is_never_good_news(self):
        with self.assertRaises(check_live.CannotLook):
            check_live.dead_links({"a.html": '<a href="https://x.org/1">1</a>'}, lambda url: None)
        with self.assertRaises(check_live.CannotLook):
            check_live.table_faults(VDW, lambda url: None)
        with mock.patch.object(check_live.urllib.request, "urlopen", side_effect=OSError("down")):
            with self.assertRaises(check_live.CannotLook):
                check_live.fetch("https://oeis.org/")
            with mock.patch("builtins.print"):
                self.assertEqual(check_live.main(), 2)


if __name__ == "__main__":
    unittest.main()
