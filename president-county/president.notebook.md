+++
title = "US presidential elections by county"
run = "local"
+++

# Presidential results by county, 2000–2024

The counts come from [MIT Election Data and Science Lab](https://doi.org/10.7910/DVN/VOQCHQ), Harvard Dataverse V20, CC0, with corrections for New York. This notebook reads the [Election Data](https://electiondata.dev) copy, version `2026-10-26.a942e8daa5`.

```input id="sources" ref="local/sources.json"
```

```input id="units" ref="datasets/USCounty2024@1"
```

Download each file once and check that it still matches the version we reviewed.

```python id="files" src="./download.py" inputs=["sources"]
```

## Votes by reporting unit

The source has one row per party. Keep the Democratic and Republican votes and the reported total. Everyone else is **other**. IDs stay as text to preserve leading zeros.

```python id="counts" inputs=["files","units"]
import json
from pathlib import Path
import pandas as pd

paths = {f["name"]: Path.home() / ".cache/models/raw" / f["sha256"] / f["name"]
         for f in inputs["files"].to_pylist()}
rows = pd.read_csv(paths["county-president.csv"], dtype=str)
unit = ["year", "state_po", "unit_id"]

assert (rows.groupby(unit)["totalvotes"].nunique(dropna=False) == 1).all()
totals = rows.groupby(unit)["totalvotes"].first()

# pivot fails if a unit lists the same party twice.
major = rows[rows["party"].isin(["DEMOCRAT", "REPUBLICAN"])]
votes = major.pivot(index=unit, columns="party", values="candidatevotes")
votes = votes.rename(columns={"DEMOCRAT": "dem", "REPUBLICAN": "rep"})
votes = votes.join(totals.rename("total"), how="right")

assert votes.notna().all().all()
votes = votes.astype("int64")

# Replace New York for 2004 and 2012, as explained below.
new_york = {u["name"].removesuffix(" County"): u["id"] for u in inputs["units"].to_pylist() if u["parent"] == "36"}
certified = {2004: (4314280, 2962567, 7391954), 2012: (4485877, 2490496, 7081536)}
for year, expected in certified.items():
    table = json.loads(paths[f"ny{year}.html"].read_text())[2:]
    counts = {new_york[row[0]]: [int(row[i].replace(",", "")) for i in (1, 3, -1)] for row in table if row[0] in new_york}
    assert len(counts) == 62 and tuple(sum(c) for c in zip(*counts.values())) == expected
    for unit, (dem, rep, total) in counts.items():
        votes.loc[(str(year), "NY", unit), ["dem", "rep", "total"]] = dem, rep, total

output(votes.astype("int64").reset_index().rename(columns={"state_po": "state"}))
```

**New York in 2004 and 2012 comes from a different source.** New Yorkers can vote for a candidate on several party lines. For those two years, MEDSL counts the major candidates' votes on minor-party lines as **other**. In 2012 that takes about 162,000 votes from Barack Obama and 267,000 from Mitt Romney. The county tables on Wikipedia ([2004](https://en.wikipedia.org/w/index.php?oldid=1382517321), [2012](https://en.wikipedia.org/w/index.php?oldid=1388575822)) credit every line to the candidate and add up to the statewide results. Those rows are [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Everything else is CC0.

## Match the 2024 map

These changes line the counts up with the [2024 reporting units](https://votermodels.com/p/USCounty2024).

- Kansas City, Missouri reports separately from the rest of Jackson County. Add it to Jackson (`29095`).
- Shannon County, South Dakota is now Oglala Lakota (`46102`).
- Bedford, Virginia was an independent city until 2013. Add it to Bedford County (`51019`).
- Alaska reports by state House district. Only 2024 uses the districts on this map.
- Rows without a matching unit drop out. These include Connecticut's former counties, earlier Alaska districts and ballots reported statewide. **Don't sum these tables for national totals.** Use **states** below.

Broomfield, Colorado became a county in 2001, so 2000 has no row for it. Its land came from Adams, Boulder, Jefferson and Weld. Take care when comparing those four with later years.

Margin is Democratic minus Republican votes, divided by the total.

```python id="returns" inputs=["counts","units"] outputs=["y2000","y2004","y2008","y2012","y2016","y2020","y2024"]
counts = inputs["counts"].to_pandas()
units = inputs["units"].to_pandas()[["id"]]
expected = {"2000": 3103, "2024": 3144}

for year in ("2000", "2004", "2008", "2012", "2016", "2020", "2024"):
    votes = counts[counts["year"] == year].copy()
    votes["id"] = votes["unit_id"].replace({"MO-KANSAS-CITY": "29095", "46113": "46102", "51515": "51019"})
    if year == "2024":
        votes["id"] = votes["id"].str.replace("AK-DISTRICT-", "02-HD")
    votes = votes.groupby("id", as_index=False)[["dem", "rep", "total"]].sum()

    # Keep the map's order.
    table = units.merge(votes, on="id", validate="one_to_one")
    table["other"] = table["total"] - table["dem"] - table["rep"]
    table["margin"] = (table["dem"] - table["rep"]) / table["total"].where(table["total"] > 0)

    assert (table["other"] >= 0).all()
    assert len(table) == expected.get(year, 3104)
    output(table[["id", "dem", "rep", "other", "total", "margin"]], "y" + year)
```

## State totals

These include every reported vote, even those that don't fit the county map.

```python id="states" inputs=["counts"]
votes = inputs["counts"].to_pandas()
table = votes.groupby(["year", "state"], as_index=False)[["dem", "rep", "total"]].sum()
table["other"] = table["total"] - table["dem"] - table["rep"]
table["margin"] = (table["dem"] - table["rep"]) / table["total"]
assert (table.groupby("year").size() == 51).all()
output(table[["year", "state", "dem", "rep", "other", "total", "margin"]])
```
