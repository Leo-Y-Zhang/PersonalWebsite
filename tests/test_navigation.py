"""Every page must carry the home page's menu.

The menu is written out in each page, so a section added to one page can be
missed on the others, as Competitions was on four of the six pages. Links are
compared after resolving them against the site root, because the home page
links to its own anchors and 404.html uses absolute paths.

Standard library only:  python -m unittest discover -s tests -v
"""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "/PersonalWebsite/"


def menu(path):
    """[(target, label), ...] of a page's main menu, targets from the root."""
    page = path.read_text(encoding="utf-8")
    navs = re.findall(r'<nav aria-label="Main navigation">(.*?)</nav>', page, re.S)
    if len(navs) != 1:
        raise AssertionError("%s has %d main menus" % (path.name, len(navs)))
    links = re.findall(r'<a href="([^"]+)">([^<]+)</a>', navs[0])
    resolved = []
    for href, label in links:
        if href.startswith(BASE):
            href = href[len(BASE):]
        elif href.startswith("#"):
            href = "index.html" + href
        resolved.append((href, label))
    return resolved


class Navigation(unittest.TestCase):
    def test_every_page_has_the_home_page_menu(self):
        home = menu(ROOT / "index.html")
        self.assertGreater(len(home), 5)
        others = sorted(p for p in ROOT.glob("*.html") if p.name != "index.html")
        self.assertTrue(others)
        for path in others:
            with self.subTest(page=path.name):
                self.assertEqual(menu(path), home)

    def test_every_menu_link_leads_somewhere(self):
        for href, label in menu(ROOT / "index.html"):
            page, _, anchor = href.partition("#")
            with self.subTest(link=label):
                target = ROOT / page
                self.assertTrue(target.is_file(), href)
                if anchor:
                    self.assertIn('id="%s"' % anchor, target.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
