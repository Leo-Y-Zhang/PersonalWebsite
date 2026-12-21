"""Copy the figures rain.html quotes out of a ClimateMesh checkout.

    python tools/extract_rain_numbers.py ../ClimateMesh

writes tests/data/rain_numbers.json: the figures of evidence/rain-gap/summary.json
under their paths, and the gauge and grid reading of each hour in which a gauge
measured 10 mm or more, with the commit they were read at. It also redraws the
scatter in rain.html from those hours. tests/test_rain_note.py holds the page to
the file. Standard library only.
"""

import csv
import json
import re
import subprocess
import sys
from pathlib import Path

from extract_injection_numbers import flatten

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "tests" / "data" / "rain_numbers.json"
PAGE = ROOT / "rain.html"
SPREAD = re.compile(r"distributions\.(?!grid_mm\.(max|p50))")  # quantiles the page does not use
DOTS = re.compile(r"(<!-- hours -->).*?(<!-- /hours -->)", re.S)


def hours(table):
    """[[gauge mm, grid mm], ...] for the hours the study's result rests on."""
    with table.open(encoding="utf-8", newline="") as f:
        return sorted([float(r["gauge_mm"]), float(r["ifs9_mm"])]
                      for r in csv.DictReader(f)
                      if r["primary_sample"] == "1" and float(r["gauge_mm"]) >= 10)


def draw(points):
    """Ten units to a millimetre, the origin at the bottom left of a 36 mm plot."""
    return "".join('<circle%s cx="%.1f" cy="%.1f" r="5"/>'
                   % (' class="intense"' if gauge >= 20 else "", gauge * 10, 360 - grid * 10)
                   for gauge, grid in points)


def main(checkout):
    study = checkout / "evidence" / "rain-gap"
    summary = json.loads((study / "summary.json").read_text(encoding="utf-8"))
    points = hours(study / "event_hours.csv")
    commit = subprocess.run(["git", "-C", str(checkout), "rev-parse", "HEAD"],
                            capture_output=True, text=True, check=True).stdout.strip()
    keep = {k: summary[k] for k in ("headline", "primary", "sensitivity")}
    keep["putney"] = summary["putney"]["hours"][0]
    keep["gauges"], keep["hours"] = summary["data"]["gauges"], summary["data"]["hours"]
    numbers = {k: v for k, v in flatten(keep) if not SPREAD.search(k)}
    text = json.dumps({"commit": commit, "numbers": numbers, "hours": points}, sort_keys=True)
    OUT.write_bytes((text + "\n").encode("ascii"))
    if PAGE.exists():
        html = PAGE.read_bytes().decode("utf-8")
        PAGE.write_bytes(DOTS.sub(lambda m: m[1] + draw(points) + m[2], html).encode("utf-8"))
    print("%d hours from %s" % (len(points), commit[:7]))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
