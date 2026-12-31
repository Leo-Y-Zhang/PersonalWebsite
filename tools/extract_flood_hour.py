"""Draw the flood hour on the home page from a ClimateMesh checkout.

    python tools/extract_flood_hour.py ../ClimateMesh

reads evidence/rain-gap/hourly.json.gz, writes tests/data/flood_hour.json (for the
hour from 4 to 5 pm on 12 July 2021: every gauge whose four readings passed the
Environment Agency's checks, its rain, and the rain of the weather grid's cell it
stands in) and redraws the map in index.html between its two marks.
tests/test_flood_hour.py holds the page to the file. Standard library only.
"""

import gzip
import json
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "tests" / "data" / "flood_hour.json"
PAGE = ROOT / "index.html"
MARKS = re.compile(r"(<!-- flood hour -->).*?(<!-- /flood hour -->)", re.S)
HOUR_END = "2021-07-12T16:00"                   # UTC; 5 pm in London
WEST, EAST, SOUTH, NORTH = -0.50, 0.27, 51.265, 51.765
WIDE, HIGH, MM = 420, 440, 5.2                  # units of the drawing; units to a millimetre
# The Thames, traced by hand from bridges in ClimateMesh's dashboard/offline_map.py: for orientation only.
THAMES = [(51.430, -0.500), (51.398, -0.435), (51.404, -0.405), (51.405, -0.372), (51.403, -0.343), (51.411, -0.311),
          (51.431, -0.322), (51.446, -0.323), (51.457, -0.308), (51.471, -0.320), (51.480, -0.305), (51.488, -0.287),
          (51.473, -0.270), (51.472, -0.252), (51.488, -0.230), (51.467, -0.213), (51.465, -0.188), (51.482, -0.172),
          (51.485, -0.150), (51.488, -0.127), (51.501, -0.122), (51.510, -0.104), (51.505, -0.075), (51.504, -0.060),
          (51.508, -0.040), (51.500, -0.029), (51.489, -0.021), (51.484, -0.009), (51.505, 0.004), (51.497, 0.015),
          (51.497, 0.037), (51.495, 0.068), (51.506, 0.115), (51.506, 0.140), (51.483, 0.180), (51.470, 0.205), (51.455, 0.270)]
NAMED = {"Putney Heath": ("start", 12, -138), "Cheam": ("end", -18, -14), "Hogsmill": ("end", -12, -30)}


def place(lat, lon):
    return (lon - WEST) / (EAST - WEST) * WIDE, (NORTH - lat) / (NORTH - SOUTH) * HIGH


def read(checkout):
    study = json.loads(gzip.decompress((checkout / "evidence" / "rain-gap" / "hourly.json.gz").read_bytes()))
    first = datetime.fromisoformat(study["axis"]["first_hour_end"].replace("Z", ""))
    i = int((datetime.fromisoformat(HOUR_END) - first).total_seconds() // 3600)
    gauges = []
    for g in study["gauges"]:
        cell = study["grids"]["ifs9"][g["cells"]["ifs9"]]["mm"]
        ahead = (len(cell) - study["axis"]["hours"]) // 2       # the grid's list begins an hour earlier
        if g["status"][i] == "G":
            gauges.append([g["label"], g["lat"], g["lon"], g["mm"][i], cell[i + ahead]])
    return sorted(gauges, key=lambda g: (-g[1], g[0]))


def spike(kind, x, y, mm):
    return '<path class="%s" d="M%.1f %.1fl4 -%.1fl4 %.1fz"/>' % (kind, x, y, mm * MM, mm * MM) if mm else ""


def draw(gauges):
    """North first, so that a spike stands in front of what lies behind it; the short spikes of the grid stand in front of all."""
    out = ['<path class="river" d="M%s"/>' % " ".join("%.1f %.1f" % place(*p) for p in THAMES)]
    low = []
    for name, lat, lon, gauge, grid in gauges:
        x, y = place(lat, lon)
        out.append('<circle cx="%.1f" cy="%.1f" r="1.8"/>' % (x, y))
        out.append(spike("gauge", x - 8, y, gauge))
        low.append(spike("grid", x, y, grid))
        if name in NAMED:
            anchor, dx, dy = NAMED[name]
            out.append('<text x="%.1f" y="%.1f" text-anchor="%s">%s</text><text class="mm" x="%.1f" y="%.1f" text-anchor="%s">%.1f mm</text>'
                       % (x + dx, y + dy, anchor, name, x + dx, y + dy + 18, anchor, gauge))
            if gauge == max(g[3] for g in gauges):
                out.append('<text class="low" x="%.1f" y="%.1f">grid: %.1f mm</text>' % (x + dx, y + dy + 37, grid))
    return "".join(out + low)


def main(checkout):
    commit = subprocess.run(["git", "-C", str(checkout), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    gauges = read(checkout)
    text = json.dumps({"commit": commit, "hour_end_utc": HOUR_END, "gauges": gauges})
    OUT.write_bytes((text + "\n").encode("ascii"))
    html = PAGE.read_bytes().decode("utf-8")
    PAGE.write_bytes(MARKS.sub(lambda m: m[1] + draw(gauges) + m[2], html).encode("utf-8"))
    print("%d gauges from %s" % (len(gauges), commit[:7]))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
