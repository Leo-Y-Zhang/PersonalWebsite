"""A picture holds only the picture, and a link inside the site leads to a page and to a place on it.

A camera or an editor can write the place, the time, the name of the author or of the device into a file. Only the parts of
a file that are needed to draw it are allowed here, so a new kind of note is refused as well as the known ones.

Standard library only:  python -m unittest discover -s tests -v
"""

import re
import struct
import subprocess
import unittest
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parent.parent
BASE = "/PersonalWebsite/"
LIVE = "https://leo-y-zhang.github.io" + BASE
PICTURE = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg", ".ico", ".avif", ".bmp", ".tif", ".tiff", ".heic", ".heif", ".jxl"}
PNG = {"IHDR", "PLTE", "IDAT", "IEND", "tRNS", "gAMA", "sRGB", "cHRM", "pHYs", "bKGD", "sBIT"}
WEBP = {"VP8 ", "VP8L", "VP8X", "ALPH", "ANIM", "ANMF"}
# For a drawing: the elements, what each attribute may say, and the words of a style sheet. A drawing that needs more adds it here.
SVG = {"svg", "style", "path", "rect", "circle"}
NUMBERS, COLOUR = r"[-\d., ]*", r"#[0-9A-Fa-f]{6}"
SAYS = {**dict.fromkeys(["viewBox", "width", "height", "x", "y", "rx", "ry", "cx", "cy", "r"], NUMBERS),
        "d": r"[-\d., MLHVCSQTAZmlhvcsqtaz]*", "class": r"c\d", "fill": COLOUR}
STYLE = r"media|prefers|color|scheme|dark|light|fill|c\d|" + COLOUR


def notes_in_svg(text):
    out = re.findall(r"<[!?]|xmlns:", text)             # comments, other kinds of data and foreign names never reach the parser's tree
    for e in ET.fromstring(text).iter():
        tag = e.tag.removeprefix("{http://www.w3.org/2000/svg}")
        out += [tag] if tag not in SVG else []
        out += [k for k, v in e.attrib.items() if not re.fullmatch(SAYS.get(k, "(?!)"), v)]
        styles = re.findall(r"[^\s.:;(){}@-]+", e.text or "") if tag == "style" else []
        out += [w for w in styles if not re.fullmatch(STYLE, w)]
        out += ((e.tail or "") + ("" if tag == "style" else e.text or "")).split()
    return out


def notes_in(name, data):
    """The parts of a picture file that are not needed to draw it."""
    kind = Path(name).suffix.lower()
    if kind == ".png" and data[:8] == b"\x89PNG\r\n\x1a\n":
        at, parts = 8, []
        while at + 8 <= len(data):
            size, part = struct.unpack(">I4s", data[at:at + 8])
            parts.append(part.decode("latin-1"))
            at += size + 12
            if parts[-1] == "IEND":
                break
        return [p for p in parts if p not in PNG] + (["data after the end"] if at != len(data) else [])
    if kind == ".webp" and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        end = 8 + struct.unpack("<I", data[4:8])[0]
        at, parts = 12, []
        while at + 8 <= min(end, len(data)):
            part, size = struct.unpack("<4sI", data[at:at + 8])
            parts.append(part.decode("latin-1"))
            at += 8 + size + size % 2
        return [p for p in parts if p not in WEBP] + (["data after the end"] if at != len(data) else [])
    if kind == ".svg":
        return notes_in_svg(data.decode("utf-8"))
    return ["a kind of picture this test cannot read"]


class Page(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.links, self.places = [], set()
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self.places.update(a[k] for k in ("id", "name") if a.get(k))
        if tag == "a" and a.get("href"):
            self.links.append(a["href"])


def broken(page, links, read):
    """The links of a page that lead nowhere inside the site. `read` gives a file's Page, or None."""
    wrong = []
    for link in links:
        parts = urlsplit(link[len(LIVE) - len(BASE):] if link.startswith(LIVE) else link)
        if parts.scheme or parts.netloc:
            continue
        path = unquote(parts.path)
        target = ROOT / path[len(BASE):] if path.startswith(BASE) else page.parent / path if path else page
        target = (target / "index.html" if target.is_dir() else target).resolve()
        there = read(target)
        if there is None:
            wrong.append("%s: no page %s" % (page.name, link))
        elif parts.fragment and target.suffix == ".html" and unquote(parts.fragment) not in there.places | {"top"}:
            wrong.append("%s: no place %s" % (page.name, link))
    return wrong


def png(*parts):
    return b"\x89PNG\r\n\x1a\n" + b"".join(struct.pack(">I", len(d)) + n + d + b"\0\0\0\0" for n, d in parts)


class Pictures(unittest.TestCase):
    def test_no_picture_carries_a_note(self):
        files = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True).stdout.decode().split("\0")
        pictures = [f for f in files if Path(f).suffix.lower() in PICTURE]
        self.assertGreater(len(pictures), 8)
        for name in pictures:
            self.assertEqual(notes_in(name, (ROOT / name).read_bytes()), [], name)

    def test_a_note_is_seen_in_every_kind_of_picture(self):
        clean = png((b"IHDR", b"x" * 13), (b"IDAT", b"abc"), (b"IEND", b""))
        self.assertEqual(notes_in("a.png", clean), [])
        self.assertEqual(notes_in("a.png", png((b"IHDR", b"x" * 13), (b"eXIf", b"51.5N"), (b"IEND", b""))), ["eXIf"])
        self.assertEqual(notes_in("a.png", clean + b"51.5N"), ["data after the end"])
        webp = lambda *p: b"RIFF" + struct.pack("<I", 4 + sum(8 + len(d) for _, d in p)) + b"WEBP" + b"".join(
            n + struct.pack("<I", len(d)) + d for n, d in p)
        self.assertEqual(notes_in("a.webp", webp((b"VP8 ", b"abcd"))), [])
        self.assertEqual(notes_in("a.webp", webp((b"VP8 ", b"abcd"), (b"EXIF", b"51.5"))), ["EXIF"])
        self.assertEqual(notes_in("a.webp", webp((b"VP8 ", b"abcd"), (b"XMP ", b"51.5"))), ["XMP "])
        self.assertTrue(notes_in("a.png", b"not a picture"))
        self.assertTrue(notes_in("a.jpg", b"\xff\xd8\xff\xda\0\0\xff\xd9"))

    def test_a_drawing_may_only_draw(self):
        svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">%s</svg>'
        for part in ('<rect class="c1" x="2" y="-1.5" width="12"/>\n', '<path d="M1 2l3,4z" fill="#1D4E89"/>',
                     "<style>.c1 { fill: #1D4E89; } @media (prefers-color-scheme: dark) { .c1 { fill: #8AB4F0; } }</style>"):
            self.assertEqual(notes_in("a.svg", (svg % part).encode()), [], part)
        for part in ("<metadata>me</metadata>", "<title>me at 51.5N</title>", "<desc/>", "<!-- me -->", "me", "<rect/>me", "<style/>fill", "<rect>me</rect>",
                     '<rect data-author="me"/>', '<rect id="me"/>', '<rect class="me"/>', '<rect fill="me"/>', '<path d="M1 me"/>',
                     '<image href="data:image/jpeg;base64,AAAA"/>', '<g xmlns:me="urn:me"/>', "<?me at home?>", "<![CDATA[me]]>",
                     "<style>/* me */</style>", "<style>.me { fill: #1D4E89; }</style>", "<style>@import 'me';</style>",
                     '<rect xmlns="urn:me"/>', '<rect style="fill: me"/>'):
            self.assertTrue(notes_in("a.svg", (svg % part).encode()), part)


class Links(unittest.TestCase):
    def test_every_link_inside_the_site_leads_somewhere(self):
        pages = {p.resolve(): Page(p.read_text(encoding="utf-8")) for p in ROOT.rglob("*.html")}
        read = lambda path: pages.get(path) or (Page("") if path.is_file() else None)
        wrong = [w for path, page in sorted(pages.items()) for w in broken(path, page.links, read)]
        self.assertEqual(wrong, [])
        self.assertGreater(sum(len(p.links) for p in pages.values()), 300)

    def test_a_link_to_nowhere_is_named(self):
        home = (ROOT / "index.html").resolve()
        pages = {home: Page('<h2 id="work">'), (ROOT / "vdw.html").resolve(): Page('<h2 id="tables">')}
        for link, good in [("vdw.html", True), ("vdw.html#tables", True), ("#work", True), ("./", True), ("#", True),
                           (LIVE + "vdw.html#tables", True), (BASE + "vdw.html", True), ("https://oeis.org/x", True),
                           ("mailto:a@example.org", True), ("vdv.html", False), ("vdw.html#table", False),
                           ("#wrok", False), (LIVE + "vdv.html", False)]:
            self.assertEqual(broken(home, [link], pages.get) == [], good, link)


if __name__ == "__main__":
    unittest.main()
