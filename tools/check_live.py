"""Ask the OEIS's own export, GitHub and the servers behind the links whether the site is still true.

The tests hold the pages to each other and to copies of the studies. A number that was right on
the day it was typed can grow old in every place at once, and no test sees that. This does:

  the count      terms that the OEIS credits to the author in the sequences below, against the home page
  the table      every value in vdw.html against the entry, which also finds a term added since
  the merges     each merged pull request that the home page counts, against GitHub
  the links      every address outside the site; only "not found" and "gone" count as dead. A server
                 whose robots.txt asks programs to stay away, or to wait, is left alone

    python3 tools/check_live.py            exit 0 = true, 1 = something is not, 2 = could not look

The entries come from github.com/oeis/oeisdata, the export that the OEIS publishes itself (CC BY-SA 4.0).
It can be a day behind. oeis.org is not asked: its robots.txt closes the search to programs.
Standard library only.
"""

import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
import urllib.robotparser
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
AUTHOR = "Leo Y. Zhang"
NAME = "site-link-check"
AGENT = {"User-Agent": NAME + "/1.0"}
EXPORT = "https://raw.githubusercontent.com/oeis/oeisdata/main/seq/%s/%s.seq"
# The sequences behind the count. Two more, A006672 and A389334, hold terms copied from the literature: not
# counted. A term in a sequence that is not named here goes unnoticed.
OURS = ("A217005 A217007 A217058 A217059 A217236 A250026 A398541 "
        "A289145 A289169 A290719 A290769 A290783 A291595 A381795 "
        "A319381 A323586 A325555 A325556 A337114 A347414 A353403").split()


class CannotLook(Exception):
    """The other side did not answer: this is never read as "all is well"."""


def fetch(url, headers=None, tries=3):
    for left in reversed(range(tries)):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={**AGENT, **(headers or {})}), timeout=40) as r:
                body = r.read().decode("utf-8")
                return body if url.endswith(".seq") else json.loads(body)
        except (OSError, ValueError) as e:
            if not left:
                raise CannotLook("%s: %s" % (url, e)) from e
            time.sleep(10)


def entry(name, get=fetch):
    """(first index, values, EXTENSIONS lines) of a sequence."""
    lines = re.findall(r"^%%([STUOE]) %s (.*)$" % name, get(EXPORT % (name[:4], name)), re.M)
    values = [int(v) for wanted in "STU" for key, rest in lines if key == wanted for v in rest.split(",") if v.strip()]
    offset = [rest for key, rest in lines if key == "O"]
    if not values or not offset:
        raise CannotLook("the export has no entry for " + name)
    return int(offset[0].split(",")[0]), values, [rest for key, rest in lines if key == "E"]


def credited(extensions):
    """How many terms the EXTENSIONS lines credit to the author: "a(8)-a(10) from _Leo Y. Zhang_, ..."."""
    count = 0
    for line in extensions:
        for terms, name in re.findall(r"(.*?)\bfrom\s+_([^_]+)_", line):
            if name.strip() != AUTHOR:
                continue
            count += sum(int(b) - int(a) + 1 for a, b in re.findall(r"a\((\d+)\)\s*-\s*a\((\d+)\)", terms))
            count += len(re.findall(r"a\(\d+\)", re.sub(r"a\(\d+\)\s*-\s*a\(\d+\)", "", terms)))
    return count


def oeis_count(get=fetch):
    """(terms, sequences) that the OEIS credits to the author."""
    counts = [credited(entry(name, get)[2]) for name in OURS]
    return sum(counts), sum(1 for c in counts if c)


def tables(page):
    """{sequence: {index: value}} as vdw.html shows them."""
    out = {}
    for name, body in re.findall(r'<h3><a href="https://oeis\.org/(A\d{6})">[^\n]*</h3>(.*?)</table>', page, re.S):
        out[name] = {int(i): int(v) for i, v in re.findall(
            r'<th scope="row" class="m">a\((\d+)\)</th>\s*<td class="m">(?:<strong>)?(\d+)', body)}
    return out


def table_faults(page, get=fetch):
    faults, shown = [], tables(page)
    if len(shown) != 5 or not all(shown.values()):
        return ["vdw.html: five tables expected, read %s" % {k: len(v) for k, v in shown.items()}]
    for name, rows in shown.items():
        first, values, _ = entry(name, get)
        live = dict(enumerate(values, first))
        faults += ["vdw.html: %s(%d) is %s on the page, %s in the OEIS" % (name, k, rows.get(k), live.get(k))
                   for k in sorted(rows.keys() | live.keys()) if rows.get(k) != live.get(k)]
    return faults


def merges(home, get=fetch):
    """(count on the page, how many of the linked pull requests GitHub calls merged)."""
    token = os.environ.get("GH_TOKEN")
    headers = {"Authorization": "Bearer " + token} if token else {}
    count, links = re.search(r"<dt>(\d+) pull requests</dt><dd>merged into (.*?)</dd>", home, re.S).groups()
    merged = 0
    for link in map(html.unescape, re.findall(r'href="https://github\.com/([^"]+)"', links)):
        single = re.fullmatch(r"([^/]+/[^/]+)/pull/(\d+)", link)
        if single:
            merged += bool(get("https://api.github.com/repos/%s/pulls/%s" % single.groups(), headers).get("merged_at"))
        else:
            repo = "/".join(link.split("/")[:2])
            merged += get("https://api.github.com/search/issues?q=repo:%s+type:pr+is:merged+author:Leo-Y-Zhang" % repo,
                          headers)["total_count"]
    return int(count), merged


def welcome(host):
    """A function that says whether a program may ask for an address there, after the server's robots.txt."""
    rules = urllib.robotparser.RobotFileParser()
    try:
        with urllib.request.urlopen(urllib.request.Request("https://%s/robots.txt" % host, headers=AGENT), timeout=25) as r:
            rules.parse(r.read().decode("utf-8", "replace").splitlines())
    except urllib.error.HTTPError as e:
        rules.allow_all = e.code in (404, 410)          # it has no rules; any other answer is read as "no"
        rules.disallow_all = not rules.allow_all
    except (OSError, ValueError):
        rules.disallow_all = True
    return lambda url: not rules.disallow_all and (rules.allow_all or rules.can_fetch(NAME, url) and not rules.crawl_delay(NAME))


def status(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=25) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code
    except (OSError, ValueError):
        return None


def dead_links(pages, look=status, welcome=welcome):
    where, hosts = {}, {}
    for name, text in pages.items():
        for url in re.findall(r'<a [^>]*href="(https?://[^"]+)"', text):
            where.setdefault(html.unescape(url).split("#")[0], name)
    for url in where:
        hosts.setdefault(urlsplit(url).netloc, []).append(url)

    def visit(host):                                    # one address after the other on each server
        allowed = welcome(host)
        return {url: look(url) for url in hosts[host] if allowed(url)}

    codes = {}
    with ThreadPoolExecutor(8) as pool:
        for part in pool.map(visit, hosts):
            codes.update(part)
    if where and all(c is None for c in codes.values()):
        raise CannotLook("no server behind any link answered")
    print("links: %d of %d addresses asked, %d answered; left alone: %s" % (
        len(codes), len(where), sum(c is not None for c in codes.values()),
        ", ".join(sorted(h for h, urls in hosts.items() if not set(urls) & set(codes))) or "none"))
    return ["%s links to %s: %d" % (where[u], u, c) for u, c in codes.items() if c in (404, 410)]


def main():
    home = (ROOT / "index.html").read_text(encoding="utf-8")
    pages = {p.name: p.read_text(encoding="utf-8") for p in sorted(ROOT.glob("*.html"))}
    faults = []
    try:
        stated = re.search(r"<p>(\d+) terms across (\d+) OEIS sequences have been accepted", home)
        stated, live = (int(stated[1]), int(stated[2])), oeis_count()
        print("OEIS: the page says %d terms in %d sequences, the OEIS %d in %d" % (*stated, *live))
        if stated != live:
            faults.append("index.html: %d terms in %d sequences on the page, %d in %d in the OEIS" % (*stated, *live))
        faults += table_faults(pages["vdw.html"])
        print("vdw.html: %d values compared" % sum(map(len, tables(pages["vdw.html"]).values())))
        said, merged = merges(home)
        print("pull requests: %d on the page, %d merged" % (said, merged))
        if said != merged:
            faults.append("index.html: %d pull requests on the page, %d merged" % (said, merged))
        faults += dead_links(pages)
    except CannotLook as e:
        print("COULD NOT LOOK:", e)
        return 2
    print("\n".join("NOT TRUE ANY MORE: " + f for f in faults) or "Everything is still true.")
    return 1 if faults else 0


if __name__ == "__main__":
    sys.exit(main())
