"""Copy the figures checker.html quotes out of the Refute and Ratified checkouts.

    python tools/extract_checker_numbers.py ../Refute ../Ratified

writes tests/data/checker_numbers.json from the two READMEs, where each figure sits in
the table or sentence that reports the run, with the commits they were read at.
tests/test_checker_note.py holds the page to the file. Standard library only.
"""

import json
import re
import subprocess
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "tests" / "data" / "checker_numbers.json"
REFUTE = {
    "fuzz.cases": r"\| cases \| ([\d,]+) — ",
    "fuzz.comparisons": r"\| comparisons \| ([\d,]+) \|",
    "fuzz.still_valid": r"\| mutants that are still valid proofs \| ([\d,]+) \(",
    "fuzz.false_accepts": r"\| \*\*false accepts\*\* \| \*\*(\d+)\*\* \|",
    "largest.megabytes": r"\| a\(7\) rung, raw `\.drat`, ([\d.]+) MB \|",
    "largest.memory_mb": r"\| a\(7\) rung, raw `\.drat`, [\d.]+ MB \| \d+ MB \| \*\*([\d.]+) MB\*\*, \d+ s \|",
    "largest.seconds": r"\| a\(7\) rung, raw `\.drat`, [\d.]+ MB \| \d+ MB \| \*\*[\d.]+ MB\*\*, (\d+) s \|",
    "largest.additions": r"\| \*\*a\(7\), n=42\*\* \| .*? \| .*? \| \*\*([\d,]+)\*\* \|",
}
RATIFIED = {
    "vdw.variables": r"published: ([\d,]+) variables",
    "fixtures.agreed": r"\*\*(\d+) agreed, 0 disagreed\*\*",
}


def read(checkout, patterns):
    text = (checkout / "README.md").read_text(encoding="utf-8")
    for key, pattern in patterns.items():
        found = re.findall(pattern, text)
        if len(found) != 1:
            sys.exit("%s: %d matches in %s" % (key, len(found), checkout))
        yield key, float(found[0].replace(",", "")) if "." in found[0] else int(found[0].replace(",", ""))


def commit(checkout):
    return subprocess.run(["git", "-C", str(checkout), "rev-parse", "HEAD"],
                          capture_output=True, text=True, check=True).stdout.strip()


def main(refute, ratified):
    numbers = dict(read(refute, REFUTE), **dict(read(ratified, RATIFIED)))
    text = json.dumps({"commits": {"Refute": commit(refute), "Ratified": commit(ratified)}, "numbers": numbers},
                      indent=1, sort_keys=True)
    OUT.write_bytes((text + "\n").encode("ascii"))
    print("%d figures" % len(numbers))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
