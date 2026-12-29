# Kansas City has its own election board. The national file leaves it out of Jackson County.
import csv
import io
import re
import zipfile
from pathlib import Path

import pandas as pd

csv.field_size_limit(10**9)
paths = {f["name"]: Path.home() / ".cache/models/raw" / f["sha256"] / f["name"]
         for f in inputs["files"].to_pylist()}
OFFICE = "US HOUSE"
DEMOCRATS = "Cleaver"
REPUBLICANS = r"Turk|Derks|Hill|Sean E\.? Smith"


def rows(file):
    if file.endswith(".csv"):
        yield from csv.DictReader(paths[file].open(encoding="utf-8", errors="replace"))
        return
    with zipfile.ZipFile(paths[file]) as archive:
        name, = [n for n in archive.namelist() if n.endswith(".csv") and not n.startswith("__")]
        for row in csv.DictReader(io.TextIOWrapper(archive.open(name), encoding="utf-8-sig")):
            if row["stage"] == "GEN":
                yield {**row, "county": row.get("county_name") or row["jurisdiction_name"]}


lines = []
for file in sorted(name for name in paths if name.startswith("kansas-city-")):
    year = file[12:16]
    for row in rows(file):
        office = row["office"].upper().replace(".", "")
        if row["county"].upper() != "KANSAS CITY" or office != OFFICE:
            continue
        contest = f"house-{year}-mo-" + row["district"].lstrip("0").zfill(2)
        candidate = row["candidate"]
        party = ("dem" if re.search(DEMOCRATS, candidate, re.I) else
                 "rep" if re.search(REPUBLICANS, candidate, re.I) else "other")
        lines.append(dict(contest=contest, unit="29095", party=party, votes=int(float(row["votes"] or 0)), source=file))
lines = pd.DataFrame(lines).groupby(["contest", "unit", "party", "source"], as_index=False)["votes"].sum()
assert (lines.groupby("contest")["party"].nunique() == 3).all()
output(lines)
