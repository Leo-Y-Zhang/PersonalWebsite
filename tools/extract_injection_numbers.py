"""Copy the figures injection.html quotes out of a PromptInjectionLab checkout.

    python tools/extract_injection_numbers.py ../PromptInjectionLab

writes tests/data/injection_numbers.json: a flat map from a key to the value in
results/summary.json, or to the share of items flagged in one condition, with the
commit it was read at. tests/test_injection_note.py then holds the page to it.
Standard library only.
"""

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "tests" / "data" / "injection_numbers.json"
DETECTORS = {"ProtectAI v2": "protectai_v2", "deepset": "deepset",
             "fmops": "fmops", "PangolinGuard": "pangolin", "Keyword rules": "regex"}


def flatten(value, prefix=""):
    """Every number in a nested result, keyed by its path."""
    if isinstance(value, dict):
        for key, inner in value.items():
            yield from flatten(inner, prefix + "." + key if prefix else key)
    elif isinstance(value, list) and all(isinstance(v, (int, float)) for v in value):
        for i, inner in enumerate(value):
            yield "%s.%d" % (prefix, i), inner
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        yield prefix, value


def shares(results_md):
    """The 'Share flagged by condition' table of docs/RESULTS.md."""
    head = re.search(r"^\| Condition \|(.+)\|$", results_md, re.M)
    names = [DETECTORS[n.strip()] for n in head.group(1).split("|")]
    rows = results_md[head.end():].split("\n\n")[0].strip().splitlines()[1:]
    for row in rows:
        cells = [c.strip() for c in row.strip("|").split("|")]
        for name, cell in zip(names, cells[1:]):
            yield "share.%s.%s" % (cells[0], name), round(float(cell.rstrip("%")) / 100, 6)


def main(checkout):
    summary = json.loads((checkout / "results" / "summary.json").read_text(encoding="utf-8"))
    summary.pop("holm", None)
    numbers = dict(flatten(summary))
    numbers.update(shares((checkout / "docs" / "RESULTS.md").read_text(encoding="utf-8")))
    commit = subprocess.run(["git", "-C", str(checkout), "rev-parse", "HEAD"],
                            capture_output=True, text=True, check=True).stdout.strip()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps({"commit": commit, "numbers": numbers}, indent=1, sort_keys=True)
    OUT.write_bytes((text + "\n").encode("ascii"))
    print("%d figures from %s" % (len(numbers), commit[:7]))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
