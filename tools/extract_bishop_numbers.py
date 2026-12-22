"""Copy the figures bishops.html quotes out of a GraphRecords checkout, and draw its two pictures.

    python tools/extract_bishop_numbers.py ../GraphRecords

writes tests/data/bishop_numbers.json: the terms the OEIS serves for the seven
sequences, how far each was published before, and the measured size and time of the
sweep, with the commit they were read at. It also redraws the turned board and the
32 choices in bishops.html. tests/test_bishop_note.py holds the page to the file and
to the definitions. Standard library only.
"""

import json
import re
import subprocess
import sys
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "tests" / "data" / "bishop_numbers.json"
PAGE = ROOT / "bishops.html"
SEQUENCES = ("A290719", "A290769", "A291595", "A289145", "A289169", "A290783", "A381795")
BISHOP = "M-.27 .33h.54v.07h-.54zM-.17 .28C-.1 .1-.2 0 0-.27.2 0 .1 .1 .17 .28zM.055-.33a.055.055 0 1 1-.11 0 .055.055 0 1 1 .11 0"
ROOK = "M-.27 .33h.54v.07h-.54zM-.16 .28l.03-.38h.26l.03 .38zM-.2-.14v-.2h.1v.07h.05v-.07h.1v.07h.05v-.07h.1v.2z"


def turn(r, c, n):
    """The reduction of GraphRecords: a square's column and row on the turned board."""
    return (r + c) // 2, (r - c + n) // 2


def black(n):
    return [(r, c) for r, c in product(range(n), repeat=2) if (r + c) % 2 == 0]


def board(spots, piece, home, lines, light=()):
    """An SVG board: spots maps a square's number to its (column, row)."""
    out = ['<rect class="light" x="%d" y="%d" width="1" height="1"/>' % xy for xy in light]
    for k, (x, y) in spots.items():
        kind = "home" if k == home else "one" if k in lines[0] else "two" if k in lines[1] else "dark"
        out.append('<rect class="%s" x="%d" y="%d" width="1" height="1"/>' % (kind, x, y))
        if k == home:
            out.append('<path transform="translate(%s %s)" d="%s"/>' % (x + .5, y + .5, piece))
        else:
            out.append('<text x="%s" y="%s">%d</text>' % (x + .5, y + .63, k))
    return "".join(out)


def picture(n=5, home=5):
    """The black squares of an n by n board before and after the turn, numbered row by row."""
    cells = dict(enumerate(black(n), 1))
    r0, c0 = cells[home]
    up = [k for k, (r, c) in cells.items() if r + c == r0 + c0]
    down = [k for k, (r, c) in cells.items() if r - c == r0 - c0]
    before = {k: (c, r) for k, (r, c) in cells.items()}
    after = {k: turn(r, c, n) for k, (r, c) in cells.items()}
    light = [(c, r) for r, c in product(range(n), repeat=2) if (r + c) % 2]
    return "".join(
        '<svg viewBox="-.02 -.02 %s %s" role="img" aria-label="%s">%s</svg>' % (n + .04, n + .04, label, body)
        for label, body in (
            ("A bishop on square %d of a %d by %d board. One diagonal through it holds squares %s, the other %s."
             % (home, n, n, words(up), words(down)), board(before, BISHOP, home, (up, down), light)),
            ("The same squares turned. A rook on square %d: squares %s are now its column, and %s its row."
             % (home, words(up), words(down)), board(after, ROOK, home, (up, down)))))


def words(numbers):
    *first, last = map(str, numbers)
    return ", ".join(first) + " and " + last


def choices():
    """All 32 choices on the turned 3 by 3 board, in three groups, as small plus signs."""
    plus = [turn(r, c, 3) for r, c in black(3)]
    centre, across, down = (1, 1), {(0, 1), (2, 1)}, {(1, 0), (1, 2)}
    groups = {"with": [], "line": [], "none": []}
    for bits in product((1, 0), repeat=5):
        chosen = {p for p, b in zip(plus, bits) if b}
        name = "with" if centre in chosen else "line" if chosen and (chosen <= across or chosen <= down) else "none"
        groups[name].append(chosen)
    out = {}
    for name, sets in groups.items():
        sets.sort(key=lambda s: (len(s), sorted(s)))
        out[name] = "".join(
            '<svg viewBox="0 0 3 3" aria-hidden="true">%s</svg>' % "".join(
                '<rect%s x="%s" y="%s" width=".84" height=".84"/>' % (' class="in"' if p in s else "", p[0] + .08, p[1] + .08)
                for p in sorted(plus)) for s in sets)
    return out


def main(checkout):
    data = checkout / "data"
    served = json.loads((data / "upstream_bfiles.json").read_text(encoding="utf-8"))
    before = json.loads((data / "targets.json").read_text(encoding="utf-8"))
    numbers = {}
    for name in SEQUENCES:
        first = int(before[name]["offset"].split(",")[0])
        numbers["before.%s" % name] = first + len(before[name]["terms"]) - 1
        for n, value in served[name]["values"].items():
            numbers["%s.%s" % (name, n)] = value
    for n, colour, states, secs, _ in re.findall(
            r"^ *(\d+) +(black|white) +([\d,]+) +([\d.]+) +(\d+) ",
            (checkout / "bench" / "state_growth_n1_n11.txt").read_text(encoding="utf-8"), re.M):
        numbers["states.%s.%s" % (colour, n)] = int(states.replace(",", ""))
        numbers["secs.%s.%s" % (colour, n)] = float(secs)
    paper = (checkout / "PAPER.md").read_text(encoding="utf-8")
    numbers["second.black.11"] = float(re.search(r"n=11 black\n.*\n +peeling +: \d+ +\[([\d.]+)s\]", paper).group(1))
    for n in range(1, 12):
        numbers["squares.%d" % n] = len(black(n))
        numbers["choices.%d" % n] = 2 ** len(black(n))
    commit = subprocess.run(["git", "-C", str(checkout), "rev-parse", "HEAD"],
                            capture_output=True, text=True, check=True).stdout.strip()
    text = json.dumps({"commit": commit, "numbers": numbers}, indent=1, sort_keys=True)
    OUT.write_bytes((text + "\n").encode("ascii"))
    if PAGE.exists():
        html = PAGE.read_bytes().decode("utf-8").replace("\r\n", "\n")
        for name, drawing in dict(choices(), boards=picture()).items():
            html, n = re.subn(r"(<!-- %s -->).*?(<!-- /%s -->)" % (name, name), lambda m: m[1] + drawing + m[2], html, flags=re.S)
            assert n == 1, name
        PAGE.write_bytes(html.encode("utf-8"))
    print("%d figures from %s" % (len(numbers), commit[:7]))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
