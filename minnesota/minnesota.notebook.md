+++
title = "Minnesota general elections by county, 2016–2026"
run = "local"
+++

# Minnesota county returns

President, governor, US Senate and US House results from the [Minnesota Secretary of State](https://electionresults.sos.mn.gov/) for six general elections. **The 2026 files are unofficial, and redistribution hasn't been reviewed. Keep the results private for now.**

```input id="sources" ref="local/sources.json"
```

```input id="units" ref="datasets/USCounty2024@1"
```

```python id="files" src="./download.py" inputs=["sources"]
```

## Read the state files

Each election has one file with every contest by county, plus files with the contest totals. Both use the same [16-column layout](https://electionresults.sos.mn.gov/Results/MediaFileLayout/Index?erselectionId=201), with one row per candidate.

```python id="candidates" inputs=["files"] outputs=["county","totals","places"]
from pathlib import Path
import pandas as pd

paths = {f["name"]: Path.home() / ".cache/models/raw" / f["sha256"] / f["name"]
         for f in inputs["files"].to_pylist()}
columns = ["state", "county", "precinct", "contest_id", "label", "district", "order", "candidate", "suffix",
           "incumbent", "party", "reporting", "precincts", "votes", "percent", "total"]


def read(name, columns):
    data = paths[name].read_bytes()
    text = data.decode("utf-8-sig" if data.startswith(b"\xef\xbb\xbf") else "windows-1252")
    rows = [line.split(";") for line in text.splitlines() if line]
    return pd.DataFrame([row[:len(columns)] for row in rows], columns=columns).assign(date=name[:8])


county, totals, places = [], [], []
for name in paths:
    if name.endswith("Cntytbl.txt"):
        places.append(read(name, ["county", "name"]))
    elif name.endswith("allracesbycounty.txt"):
        county.append(read(name, columns))
    else:
        totals.append(read(name, columns))

county, totals = pd.concat(county), pd.concat(totals)
county = county.merge(totals[["date", "contest_id"]].drop_duplicates())
for rows in (county, totals):
    assert (rows["reporting"].astype(int) == rows["precincts"].astype(int)).all()
output(county, "county")
output(totals, "totals")
output(pd.concat(places), "places")
```

## Results

Minnesota numbers its counties differently from the Census, so match them by name. DFL counts as Democratic. Every candidate's county votes must add up to the contest total.

House rows cover the part of a county inside one district.

```python id="returns" inputs=["candidates.county","candidates.totals","candidates.places","units"]
import pandas as pd

rows = inputs["county"].to_pandas()
totals = inputs["totals"].to_pandas()

same = ["date", "contest_id", "order", "candidate", "party"]
summed = rows.assign(votes=rows["votes"].astype(int)).groupby(same)["votes"].sum()
expected = totals.assign(votes=totals["votes"].astype(int)).set_index(same)["votes"]
assert summed.sort_index().equals(expected.sort_index())

units = inputs["units"].to_pandas().query("parent == '27'")
ids = dict(zip(units["name"].str.removesuffix(" County").str.lower(), units["id"]))
names = dict(zip(units["id"], units["name"]))
places = inputs["places"].to_pandas()
places["unit"] = places["name"].str.lower().map(ids)
assert places["unit"].notna().all() and (places.groupby("date")["unit"].nunique() == 87).all()
rows = rows.merge(places[["date", "county", "unit"]], on=["date", "county"], validate="many_to_one")

offices = {"U.S. President & Vice President": "president", "Governor & Lt Governor": "governor",
           "U.S. Senator": "senate", "U.S. Senator Special Election": "senate"}
house = rows["label"].str.startswith("U.S. Representative District ")
rows["office"] = rows["label"].map(offices).mask(house, "house")
assert rows["office"].notna().all()
rows["seat"] = ("0" + rows["district"]).where(house, "").mask(rows["label"].str.endswith("Special Election"), "special")
rows["year"] = rows["date"].str[:4]
rows["contest"] = rows["office"] + "-" + rows["year"] + "-mn" + ("-" + rows["seat"]).where(rows["seat"] != "", "")

rows["votes"] = rows["votes"].astype(int)
rows["group"] = rows["party"].map({"DFL": "dem", "R": "rep"}).fillna("other")
table = rows.pivot_table(index=["contest", "office", "year", "seat", "unit"], columns="group",
                         values="votes", aggfunc="sum", fill_value=0).astype("int64").reset_index()
table["name"] = table["unit"].map(names)
table["year"] = table["year"].astype(int)
table["total"] = table["dem"] + table["rep"] + table["other"]
table["margin"] = (table["dem"] - table["rep"]) / table["total"].where(table["total"] > 0)
statewide = table[table["office"] != "house"]
assert (statewide.groupby("contest").size() == 87).all()
output(table[["contest", "office", "year", "seat", "unit", "name", "dem", "rep", "other", "total", "margin"]])
```
