"""A page may load only files of this site, and each of them must exist.

Whoever serves a letter, a picture or a script learns the address of every
visitor, and the site says that nobody watches. A link that a visitor clicks is
free to lead anywhere.

What a script loads is not seen here. The pages of the menu have no script.

Standard library only:  python -m unittest discover -s tests -v
"""

import re
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "/PersonalWebsite/"
LOADED_LINKS = {"stylesheet", "icon", "shortcut icon", "apple-touch-icon", "preload", "modulepreload",
                "manifest", "preconnect", "dns-prefetch", "prefetch"}


class Loads(HTMLParser):
    """Collects every address that a browser asks for without a click."""

    def __init__(self):
        super().__init__()
        self.found = []
        self.in_style = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self.in_style = tag == "style"
        if tag == "link" and (a.get("rel") or "").lower() in LOADED_LINKS:
            self.found.append(a.get("href") or "")
        elif tag != "a":
            self.found += [a[k] for k in ("src", "data", "poster") if a.get(k)]
            self.found += [part.split()[0] for part in (a.get("srcset") or "").split(",") if part.strip()]
        self.css(a.get("style") or "")

    def handle_data(self, data):
        if self.in_style:
            self.css(data)

    def css(self, text):
        self.found += [u.strip("\"' ") for u in re.findall(r"url\(([^)]*)\)", text)]
        self.found += re.findall(r"""@import\s+["']([^"']+)""", text)


def loaded(path):
    reader = Loads()
    text = path.read_text(encoding="utf-8")
    reader.css(text) if path.suffix == ".css" else reader.feed(text)
    return [u for u in reader.found if u and not u.startswith("data:")]


class OnlyOwnFiles(unittest.TestCase):
    def test_every_file_a_page_loads_is_in_this_repository(self):
        pages = sorted(ROOT.rglob("*.html")) + sorted(ROOT.rglob("*.css"))
        self.assertGreater(len(pages), 9)
        wrong, seen = [], 0
        for page in pages:
            for address in loaded(page):
                seen += 1
                plain = address.split("?")[0].split("#")[0]
                own = ROOT / plain[len(BASE):] if plain.startswith(BASE) else page.parent / plain
                if re.match(r"(?:[a-z]+:)?//", address) or not own.is_file():
                    wrong.append("%s loads %s" % (page.name, address))
        self.assertEqual(wrong, [])
        self.assertGreater(seen, 20)


if __name__ == "__main__":
    unittest.main()
