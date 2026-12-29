# Nebraska's official canvass for 2020. The national file leaves out write-ins, including 58,411 for Preston Love Jr.
import re
from pathlib import Path

import pandas as pd
import pypdf

path, = (Path.home() / ".cache/models/raw" / f["sha256"] / f["name"]
         for f in inputs["files"].to_pylist() if f["name"] == "ne2020-official.pdf")
nebraska = {u["name"].removesuffix(" County").lower(): u["id"] for u in inputs["units"].to_pylist() if u["parent"] == "31"}
pages = [p.extract_text() for p in pypdf.PdfReader(path).pages]
text = "\n".join(p for p in pages if "Preston Love" in p)
rows = re.findall(r"^([A-Z][A-Za-z ]+?) ([\d,]+) ([\d,]+) ([\d,]+) ([\d,]+) ([\d,]+) *$", text, re.M)
counts = {name: [int(n.replace(",", "")) for n in values] for name, *values in rows}
total = counts.pop("Total")
assert len(counts) == 93 and [sum(c) for c in zip(*counts.values())] == total

lines = []
for name, (rep, dem, *other) in counts.items():
    for party, votes in (("dem", dem), ("rep", rep), ("other", sum(other))):
        lines.append(dict(contest="senate-2020-ne", unit=nebraska[name.lower()], party=party, votes=votes,
                          source="ne2020-official.pdf"))
output(pd.DataFrame(lines))
