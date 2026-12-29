# Official county results for two contests that are incomplete in the other files.
import csv
import re
from pathlib import Path

import pandas as pd
import pypdf

paths = {f["name"]: Path.home() / ".cache/models/raw" / f["sha256"] / f["name"]
         for f in inputs["files"].to_pylist()}
washington = {u["name"].removesuffix(" County"): u["id"] for u in inputs["units"].to_pylist() if u["parent"] == "53"}
lines = []

# Washington's 4th district, 2022. The national file leaves out write-ins and late counts.
for row in csv.DictReader(paths["wa2022-official.csv"].open(encoding="utf-8-sig")):
    if row["Race"].lower() == "congressional district 4 u.s. representative" and row["County"] in washington:
        party = "dem" if "Democratic" in row["Party"] else "rep" if "Republican" in row["Party"] else "other"
        lines.append(("house-2022-wa-04", washington[row["County"]], party, int(row["Votes"]), "wa2022-official.csv"))

# Monroe County in New York's 25th district, 2024. The national file misses about 80,000 votes.
pages = [p.extract_text() for p in pypdf.PdfReader(paths["monroe2024-official.pdf"]).pages]
text = re.search(r"Representative in Congress 25th District.*?Total\s+368,341", "\n".join(pages), re.S)[0]
votes = {(name, party): int(n.replace(",", ""))
         for name, n, party in re.findall(r"^(.+?)\s+([\d,]+)(Democratic|Republican|Working Families) received", text, re.M)}
blank, void, scattering, total = 18461, 82, 255, 368341
assert sum(votes.values()) + blank + void + scattering == total
for (name, _), n in votes.items():
    party = {"Joseph D Morelle": "dem", "Gregg A Sadwick": "rep"}[name]
    lines.append(("house-2024-ny-25", "36055", party, n, "monroe2024-official.pdf"))
lines.append(("house-2024-ny-25", "36055", "other", scattering, "monroe2024-official.pdf"))

lines = pd.DataFrame(lines, columns=["contest", "unit", "party", "votes", "source"])
output(lines.groupby(["contest", "unit", "party", "source"], as_index=False)["votes"].sum())
