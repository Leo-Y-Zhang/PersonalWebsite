"""tools/check_live.py has to see an old number, a new term, a term in the wrong sequence, a pull request that is not
merged or not the author's, a dead link, and a server that does not answer.

No network: the answers of the OEIS export, GitHub and the servers are made up here, in the form they have. Most tests
run the whole program, because a fault that is found and then dropped on the way to the exit code is not found.

Standard library only:  python -m unittest discover -s tests -v
"""

import http.client
import http.server
import io
import sys
import threading
import unittest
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
        self.terms.update({name: set(range(10, 16)) for name in check_live.BISHOPS})
        self.terms.update(A289145=set(range(9, 16)), A289169=set(range(9, 17)), A381795=set(range(8, 16)))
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

    def ask(self, url, read=False):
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
        self.expect(0, "207 terms in 21 sequences, the OEIS 207 in 21", "93 values", "5 on the page, 5 merged")

    def test_one_term_more_or_fewer(self):
        self.world.terms["A290719"].add(16)
        self.expect(1, "207 terms in 21 sequences on the page, 208 in 21")

    def test_a_term_in_the_wrong_sequence_although_the_total_is_right(self):
        self.world.terms["A319381"] = self.world.terms["A319381"] - {50}
        self.world.terms["A323586"] = self.world.terms["A323586"] | {41}
        self.expect(1, "207 terms in 21 sequences, the OEIS 207 in 21", "A319381, the page names", "A323586, the page names")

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

    def test_a_link_is_followed_to_its_end_and_the_rules_on_the_way_are_read(self):
        doi, there = "https://doi.org/10.5281/zenodo.25287935", "https://zenodo.org/records/25287935"
        self.assertIn(doi, HOME + "".join(p.read_text(encoding="utf-8") for p in ROOT.glob("*.html")))
        asked = []

        def ask(url, read=False):
            asked.append(url)
            return {doi: (302, there), "https://zenodo.org/robots.txt": (200, self.rules), there: (404, "")}.get(url, (200, ""))

        for self.rules, code in [("", 1), ("User-agent: *\nCrawl-delay: 10", 0), ("User-agent: *\nDisallow: /records", 0)]:
            asked.clear()
            with mock.patch("sys.stdout", io.StringIO()) as out:
                self.assertEqual(check_live.main(self.world.get, ask), code, out.getvalue())
            self.assertEqual(there in asked, code == 1)
            self.assertIn("%s: 404" % doi if code else "zenodo.org (1)", out.getvalue())

    def test_a_robots_file_that_is_broken_is_silence_and_is_asked_for_once(self):
        self.world.codes = {"https://github.com/robots.txt": 503}
        asked, real = [], self.world.ask
        self.world.ask = lambda url, read=False: asked.append(url) or real(url)
        self.expect(2, "NO ANSWER:", "github.com: no answer for its robots.txt")
        self.assertEqual([u for u in asked if "//github.com" in u], ["https://github.com/robots.txt"])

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
                                ("User-agent: *\nDisallow: /\n\nUser-agent: Site-Link-Check/2\nAllow: /", "/a", True),
                                ("User-agent: *\nSitemap: https://x.org/s\nUser-agent: Other\nDisallow: /", "/a", False),
                                ("User-agent: *\nDisallow: /b%61%7a", "/baz", False), ("User-agent: *\nDisallow: /~me", "/%7Eme", False),
                                ("User-agent: *\nDisallow: /\u00e9", "/%c3%a9", False), ("User-agent: *\nDisallow: /a%2Fb", "/a/b", True),
                                ("User-agent: *\nAllow: /a\nDisallow: /a", "/a", True), ("User-agent: *\nDisallow: /a", "/a", False)]:
            self.assertEqual(check_live.may_ask(check_live.rules_in(text), "https://x.org" + path), may, (text, path))

    def test_what_is_closed_is_not_asked(self):
        page = {"a.html": " ".join('<a href="https://%s/%s">.</a>' % (h, p) for h in ("none.org", "shut.org", "some.org") for p in ("1", "2#x"))}
        asked = []

        def ask(url, read=False):
            asked.append(url)
            return {"none.org": (404, ""), "shut.org": (403, ""), "some.org": (200, "User-agent: *\nDisallow: /1")}[
                url.split("/")[2]] if url.endswith("robots.txt") else (200, "")

        with mock.patch("sys.stdout", io.StringIO()) as out:
            self.assertEqual(check_live.look_at_links(page, ask), ([], []))
        self.assertEqual(sorted(u for u in asked if "robots" not in u), ["https://none.org/1", "https://none.org/2", "https://some.org/2"])
        self.assertIn("closed to programs: shut.org (2), some.org (1)", out.getvalue())

    def test_the_way_of_a_link(self):
        """One page links to https://a.org/x; `web` is what the servers say, and all else is a plain 200."""
        x, robots = "https://a.org/x", "https://a.org/robots.txt"
        shut = (200, "User-agent: *\nDisallow: /x")
        for web, dead, silent, shown in [
                ({x: (308, "y z"), "https://a.org/y%20z": (404, "")}, 1, 0, "1 answered"),
                ({x: (307, "//b.org/\u00c3\u00a9#here"), "https://b.org/%C3%A9": (410, "")}, 1, 0, "1 answered"),
                ({x: (301, "/y"), "https://a.org/y": (303, "http://b.org/z"), "http://b.org/z": (404, "")}, 1, 0, "1 answered"),
                ({x: (302, "https://[bad/z")}, 0, 1, "a redirect to https://[bad/z"), ({x: (302, "file:///etc/passwd")}, 0, 1, "file:"),
                ({x: (None, "")}, 0, 1, x), ({x: (302, "")}, 0, 0, x + " (302)"), ({x: (301, x)}, 0, 0, x + " (301)"),
                ({robots: shut}, 0, 0, "programs: a.org (1)"), ({robots: (None, "")}, 0, 1, "robots.txt"),
                ({robots: (301, "https://b.org/rules"), "https://b.org/rules": (308, "r2"), "https://b.org/r2": shut}, 0, 0, "programs: a.org (1)"),
                ({robots: (302, "https://[bad/z")}, 0, 1, "robots.txt"), ({robots: (301, robots)}, 0, 0, "programs: a.org (1)")]:
            asked = []

            def ask(url, read=False):
                asked.append(url)
                return web.get(url, (200, "" if not read else "User-agent: *\nDisallow:"))

            with self.subTest(web=web), mock.patch("sys.stdout", io.StringIO()) as out:
                faults, quiet = check_live.look_at_links({"a.html": '<a href="%s">.</a>' % x}, ask)
                self.assertEqual((len(faults), len(quiet)), (dead, silent))
                self.assertIn(shown, out.getvalue() + "".join(quiet))
                self.assertEqual(x in asked, "robots.txt" not in shown and "a.org (1)" not in shown)

    def test_three_tries_under_its_own_name(self):
        seen = []

        def answer(_, request, *args, **kwargs):
            self.assertEqual(request.get_header("User-agent"), "site-link-check/1.0")
            seen.append(request.full_url)
            raise self.down

        with mock.patch.object(check_live.urllib.request.OpenerDirector, "open", answer), mock.patch.object(check_live.time, "sleep"):
            for self.down in (OSError("down"), http.client.IncompleteRead(b"cut"), http.client.BadStatusLine("?")):
                seen.clear()
                self.assertEqual(check_live.ask("https://x.org/"), (None, ""))
                self.assertEqual(len(seen), 3)
                with self.assertRaises(check_live.CannotLook):
                    check_live.fetch("https://x.org/")
                self.assertEqual(len(seen), 6)

    def test_what_a_server_says_over_the_wire(self):
        class Server(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                code, headers, body = {"/robots.txt": (200, {}, b"\xef\xbb\xbfUser-agent: *\nDisallow: /"), "/gone": (410, {}, b""),
                                       "/old": (301, {"Location": "/new"}, b"")}.get(self.path, (200, {}, b"page"))
                self.send_response(code)
                for header in headers.items():
                    self.send_header(*header)
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *_):
                pass

        with http.server.ThreadingHTTPServer(("127.0.0.1", 0), Server) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            here = "http://127.0.0.1:%d" % server.server_port
            self.assertEqual([check_live.ask(here + path) for path in ("/gone", "/old", "/new")], [(410, ""), (301, "/new"), (200, "")])
            self.assertFalse(check_live.may_ask(check_live.rules_in(check_live.ask(here + "/robots.txt", read=True)[1]), here + "/a"))
            server.shutdown()


if __name__ == "__main__":
    unittest.main()
