"""Summarize public NAPL snapshots without fetching any listed downloads."""
from collections import Counter
import json
import re
import sys

with open(sys.argv[1]) as source:
    games = json.load(source)["games"]
with open(sys.argv[2]) as source:
    summary = json.load(source)["compatibility"]
ports = {p["portId"]: p for g in games for p in g["ports"]}
print(len(games), len(ports), len({p["developer"] for p in ports.values()}))
reports = [r for key, value in summary.items()
           if key in ports and not re.search("zwaetschge|noita", str(ports[key]), re.I)
           for r in value["reports"]]
for field, matches in [("deviceName", ["Redmi 10C"]), ("deviceSoc", ["Snapdragon 680"]),
                       ("deviceSoc", ["Snapdragon 662", "Snapdragon 665"]), ("ram", ["4", "4GB"])]:
    print(matches, Counter(r["status"] for r in reports if str(r[field]) in matches))
