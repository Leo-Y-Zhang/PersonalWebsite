"""Ask the OEIS's own export, GitHub and the servers behind the links whether the site is still true.

The tests hold the pages to each other and to copies of the studies. A number that was right on
the day it was typed can grow old in every place at once, and no test sees that. This does:

  the count      terms that the OEIS credits to the author in the sequences below, against the home page:
                 the total, and for each sequence that the page names the very terms it names
  the table      every value in vdw.html against the entry, which also finds a term added since
  the merges     each pull request that the home page counts, against GitHub: merged, and the author's
  the links      every address outside the site, and where it leads; "not found" and "gone" count as dead. An
                 address that a robots.txt closes to programs, or a server that asks them to wait, is left alone

    python3 tools/check_live.py            exit 0 = true, 1 = something is not, 2 = somebody did not answer

The entries come from github.com/oeis/oeisdata, the export that the OEIS publishes itself (CC BY-SA 4.0).
It can be a day behind. oeis.org is not asked: its robots.txt closes the search to programs.
Standard library only.
"""

import html
import http.client
import json
import os
import re
import string
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path
from urllib.parse import quote, unquote, urljoin, urlsplit

ROOT = Path(__file__).resolve().parent.parent
AUTHOR = "Leo Y. Zhang"
LOGIN = "Leo-Y-Zhang"
NAME = "site-link-check"
AGENT = {"User-Agent": NAME + "/1.0"}
MOVED = (301, 302, 303, 307, 308)
SILENT = "silent"
EXPORT = "https://raw.githubusercontent.com/oeis/oeisdata/main/seq/%s/%s.seq"
# The sequences behind the count. Two more, A006672 and A389334, hold terms copied from the literature: not
# counted. A term in a sequence that is not named here goes unnoticed. The home page gives the seven bishop
# sequences as one line, so for them only the number of terms can be compared.
BISHOPS = "A289145 A289169 A290719 A290769 A290783 A291595 A381795".split()
NAMED = ("A217005 A217007 A217058 A217059 A217236 A250026 A398541 "
         "A319381 A323586 A325555 A325556 A337114 A347414 A353403").split()


class CannotLook(Exception):
    """The other side did not answer: this is never read as "all is well"."""


def fetch(url, headers=None, tries=3):
    for left in reversed(range(tries)):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={**AGENT, **(headers or {})}), timeout=40) as r:
                body = r.read().decode("utf-8")
                return body if url.endswith(".seq") else json.loads(body)
        except (OSError, ValueError, http.client.HTTPException) as e:
            if not left:
                raise CannotLook("%s: %s" % (url, e)) from e
            time.sleep(10)


def entry(name, get):
    """(first index, values, EXTENSIONS lines) of a sequence."""
    lines = re.findall(r"^%%([STUOE]) %s (.*)$" % name, get(EXPORT % (name[:4], name)), re.M)
    values = [int(v) for wanted in "STU" for key, rest in lines if key == wanted for v in rest.split(",") if v.strip()]
    offset = [rest for key, rest in lines if key == "O"]
    if not values or not offset:
        raise CannotLook("the export has no entry for " + name)
    return int(offset[0].split(",")[0]), values, [rest for key, rest in lines if key == "E"]


def indices(text):
    """{8, 9, 10, 12} from "a(8)-a(10), a(12)" or "a(8) to a(10) and a(12)"."""
    out = set()
    for first, last in re.findall(r"a\((\d+)\)(?:\s*(?:-|to)\s*a\((\d+)\))?", text):
        out.update(range(int(first), int(last or first) + 1))
    return out


def credited(extensions):
    """The terms that the EXTENSIONS lines credit to the author: "a(8)-a(10) from _Leo Y. Zhang_, ..."."""
    return {k for line in extensions for terms, name in re.findall(r"(.*?)\bfrom\s+_([^_]+)_", line)
            if name.strip() == AUTHOR for k in indices(terms)}


def claimed(home):
    """{sequence: terms} as the home page names them: from the link to the next such link or the end of the row or line."""
    out = {}
    for name, rest in re.findall(r'<a href="https://oeis\.org/(A\d{6})">\1</a>(.*?)(?=<a href="https://oeis\.org/|</tr>|</li>)', home, re.S):
        out.setdefault(name, []).append(indices(re.sub(r"<[^>]+>", " ", rest)))
    return out


def count_faults(home, get):
    stated = re.search(r"<p>(\d+) terms across (\d+) OEIS sequences have been accepted", home)
    live = {name: credited(entry(name, get)[2]) for name in NAMED + BISHOPS}
    said, there = (int(stated[1]), int(stated[2])), (sum(map(len, live.values())), sum(map(bool, live.values())))
    print("OEIS: the page says %d terms in %d sequences, the OEIS %d in %d" % (*said, *there))
    faults = ["index.html: %d terms in %d sequences on the page, %d in %d in the OEIS" % (*said, *there)] if said != there else []
    named = claimed(home)
    for name in sorted(set(NAMED) | set(named)):
        places = named.get(name, [])
        if not any(places):
            faults.append("index.html: names no term of " + name)
        faults += ["index.html: %s, the page names a(n) for n = %s, the OEIS credits %s" % (name, sorted(p), sorted(live.get(name, ())))
                   for p in places if p and p != live.get(name)]
    return faults


def tables(page):
    """{sequence: {index: value}} as vdw.html shows them."""
    out = {}
    for name, body in re.findall(r'<h3><a href="https://oeis\.org/(A\d{6})">[^\n]*</h3>(.*?)</table>', page, re.S):
        out[name] = {int(i): int(v) for i, v in re.findall(
            r'<th scope="row" class="m">a\((\d+)\)</th>\s*<td class="m">(?:<strong>)?(\d+)', body)}
    return out


def table_faults(page, get):
    faults, shown = [], tables(page)
    if len(shown) != 5 or not all(shown.values()):
        return ["vdw.html: five tables expected, read %s" % {k: len(v) for k, v in shown.items()}]
    for name, rows in shown.items():
        first, values, _ = entry(name, get)
        live = dict(enumerate(values, first))
        faults += ["vdw.html: %s(%d) is %s on the page, %s in the OEIS" % (name, k, rows.get(k), live.get(k))
                   for k in sorted(rows.keys() | live.keys()) if rows.get(k) != live.get(k)]
    return faults


def merges(home, get):
    """(count on the page, how many of the linked pull requests GitHub calls merged and the author's)."""
    token = os.environ.get("GH_TOKEN")
    headers = {"Authorization": "Bearer " + token} if token else {}
    count, links = re.search(r"<dt>(\d+) pull requests</dt><dd>merged into (.*?)</dd>", home, re.S).groups()
    merged = 0
    for link in map(html.unescape, re.findall(r'href="https://github\.com/([^"]+)"', links)):
        single = re.fullmatch(r"([^/]+/[^/]+)/pull/(\d+)", link)
        if single:
            pull = get("https://api.github.com/repos/%s/pulls/%s" % single.groups(), headers)
            merged += bool(pull.get("merged_at")) and pull["user"]["login"] == LOGIN
        else:
            repo = "/".join(link.split("/")[:2])
            merged += get("https://api.github.com/search/issues?q=repo:%s+type:pr+is:merged+author:%s" % (repo, LOGIN),
                          headers)["total_count"]
    return int(count), merged


class Stay(urllib.request.HTTPRedirectHandler):
    """Where an answer leads is another address, perhaps on another server: its rules are read first."""

    def redirect_request(self, *_):
        return None


def ask(url, read=False, tries=3):
    """(status, where a redirect leads or, if asked to read, the text); (None, "") when nobody answers, three times."""
    for left in reversed(range(tries)):
        try:
            with urllib.request.build_opener(Stay).open(urllib.request.Request(url, headers=AGENT), timeout=25) as r:
                return r.status, r.read(512_000).decode("utf-8-sig", "replace") if read else ""
        except urllib.error.HTTPError as e:
            return e.code, e.headers.get("Location") or ""
        except (OSError, ValueError, http.client.HTTPException):
            if left:
                time.sleep(10)
    return None, ""


def follow(url, ask, may=lambda url: True, read=False):
    """(status, text) at the end of the way; (None, "") when `may` closes an address on it."""
    for _ in range(8):
        if not may(url):
            return None, ""
        code, text = ask(url, read)
        if code is None:
            raise CannotLook(url)
        if code not in MOVED or not text:
            return code, text
        try:                            # a header is read as Latin-1, so its signs are written as these bytes again
            url = quote(urljoin(url, text), safe=string.punctuation, encoding="latin-1").split("#")[0]
        except ValueError:
            url = ""
        if not url.startswith(("https://", "http://")):
            raise CannotLook("a redirect to " + text)
    return code, ""


def plain(text):
    """An address with every sign written in one way: "~" for "%7E", "%C3%A9" for "é" and "%c3%a9"."""
    text = quote(text, safe="%/:?#[]@!$&'()*+,;=~")
    return re.sub("%[0-9A-Fa-f]{2}", lambda m: unquote(m[0]) if re.fullmatch(r"[\w.~-]", unquote(m[0]), re.A) else m[0].upper(), text)


def rules_in(text):
    """[(open or closed, pattern)] that a robots.txt gives this program (RFC 9309), or None: it asks programs to wait.

    Python's own reader takes a "*" inside a rule for a letter in some versions, so it is not used."""
    groups, names, fresh = {}, [], False
    for line in text.splitlines():
        key, _, value = line.split("#")[0].partition(":")
        key, value = key.strip().lower(), value.strip()
        if key == "user-agent":
            name = value.split("/")[0].lower()
            names = names + [name] if fresh else [name]
            fresh = True
        elif key in ("allow", "disallow", "crawl-delay"):       # any other line, such as a sitemap, belongs to no group
            fresh = False
            for name in names:
                groups.setdefault(name, []).append((key, value))
    mine = groups.get(NAME, groups.get("*", []))
    if any(key == "crawl-delay" for key, _ in mine):
        return None
    return [(key == "allow", plain(value)) for key, value in mine if key != "crawl-delay" and value]


def may_ask(rules, url):
    """The longest rule that fits the address decides, and an open one wins a tie."""
    if rules is None:
        return False
    path = "/" + plain(url.split("/", 3)[3] if url.count("/") > 2 else "")
    fits = [(len(pattern), is_open) for is_open, pattern in rules
            if re.match(".*".join(map(re.escape, pattern.removesuffix("$").split("*"))) + ("$" if pattern[-1] == "$" else ""), path)]
    return max(fits)[1] if fits else True


def look_at_links(pages, ask):
    """(faults, addresses that nobody answered for). One address after the other, so that no server is hurried."""
    where, rules, codes, closed = {}, {}, {}, Counter()
    for name, text in pages.items():
        for url in re.findall(r'<a [^>]*href="(https?://[^"]+)"', text):
            where.setdefault(html.unescape(url).split("#")[0], name)

    def rules_of(host):
        try:
            code, text = follow("https://%s/robots.txt" % host, ask, read=True)
        except CannotLook:
            return SILENT
        return SILENT if code >= 500 else rules_in(text) if code == 200 else [] if code in (404, 410) else None    # else a "no"

    def may(url):
        host = urlsplit(url).netloc
        if host not in rules:
            rules[host] = rules_of(host)
        if rules[host] == SILENT:
            raise CannotLook("%s: no answer for its robots.txt" % host)
        is_open = may_ask(rules[host], url)
        closed[host] += not is_open
        return is_open

    silent = []
    for url in where:
        try:
            codes[url] = follow(url, ask, may)[0]
        except CannotLook as e:
            silent.append("%s links to %s (%s)" % (where[url], url, e))
    print("links: %d addresses, %d answered; closed to programs: %s" % (
        len(where), sum(c is not None for c in codes.values()), ", ".join("%s (%d)" % host for host in sorted((+closed).items())) or "none"))
    odd = sorted((c, u) for u, c in codes.items() if c not in (None, 200, 404, 410))
    print("links: neither yes nor no: %s" % (", ".join("%s (%d)" % (u, c) for c, u in odd) or "none"))
    return ["%s links to %s: %d" % (where[u], u, c) for u, c in codes.items() if c in (404, 410)], silent


def main(get=fetch, ask=ask):
    home = (ROOT / "index.html").read_text(encoding="utf-8")
    pages = {p.name: p.read_text(encoding="utf-8") for p in sorted(ROOT.glob("*.html"))}
    faults, silent = [], []

    def pull_requests():
        said, merged = merges(home, get)
        print("pull requests: %d on the page, %d merged" % (said, merged))
        return ["index.html: %d pull requests on the page, %d merged" % (said, merged)] if said != merged else []

    def table():
        found = table_faults(pages["vdw.html"], get)
        print("vdw.html: %d values compared" % sum(map(len, tables(pages["vdw.html"]).values())))
        return found

    for look in (lambda: count_faults(home, get), table, pull_requests):
        try:
            faults += look()
        except CannotLook as e:
            silent.append(str(e))
    dead, quiet = look_at_links(pages, ask)
    faults += dead
    silent += quiet
    for fault in faults:
        print("NOT TRUE ANY MORE:", fault)
    for who in silent:
        print("NO ANSWER:", who)
    if faults or silent:
        return 1 if faults else 2
    print("Everything is still true.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
