+++
title = "2026 House, Senate and governor elections by county"
run = "local"
+++

# 2026 general election by county

All 435 House seats, 35 Senate seats and 36 governorships. The national counts are adapted from [Call the Map](https://www.callthemap.com/results/data), in part from [civicAPI](https://civicapi.org/), under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). This notebook groups votes by party and fills gaps from other returns. **Results are provisional, and the other returns haven't been cleared for redistribution. Keep the results private for now.**

This is the December 21, 2026 snapshot. Call the Map has since updated its files, and several other downloads have changed or gone offline. If **files** stops, save the original file at the path in the error.

```input id="sources" ref="local/sources.json"
```

```input id="units" ref="datasets/USCounty2024@1"
```

```python id="files" src="./download.py" inputs=["sources"]
```

## National file

One table has each candidate's total. The other has county counts for the top two candidates, with everyone else combined.

```python id="national" inputs=["files"] outputs=["races","counties"]
import json
from pathlib import Path
import pandas as pd

paths = {f["name"]: Path.home() / ".cache/models/raw" / f["sha256"] / f["name"]
         for f in inputs["files"].to_pylist()}


def read(name):
    data = json.loads(paths[name].read_text())
    assert data["schema_version"] == "ctm-results-open-data-v2" and data["license"]["name"] == "CC BY 4.0"
    rows = pd.DataFrame(data["rows"], columns=[c["name"] for c in data["columns"]])
    return rows[rows["office"].isin(["House", "Senate", "Governor"])]


def group(party):
    assert party.isin(["D", "R", "I", "L", "G", "O", ""]).all()
    return party.map({"D": "dem", "R": "rep"}).fillna("other")


rows = read("races.json")
votes = rows.assign(party=group(rows["party"])).pivot_table(
    index="race_id", columns="party", values="votes", aggfunc="sum", fill_value=0)
races = rows.groupby("race_id")[["state", "office", "status", "total_votes", "source_url"]].first().join(votes)
output(races.reset_index(), "races")

rows = read("counties.json")
parts = [pd.DataFrame({"race": rows["race_id"], "unit": rows["fips"], "party": party, "votes": votes})
         for party, votes in [(group(rows["party_a"]), rows["votes_a"]), (group(rows["party_b"]), rows["votes_b"]),
                              ("other", rows["votes_other"])]]
counties = pd.concat(parts).pivot_table(
    index=["race", "unit"], columns="party", values="votes", aggfunc="sum", fill_value=0).reset_index()
counties = counties.merge(rows[["race_id", "fips", "total_votes", "finished"]],
                          left_on=["race", "unit"], right_on=["race_id", "fips"], validate="one_to_one")
assert (counties["dem"] + counties["rep"] + counties["other"] == counties["total_votes"]).all()
output(counties[["race", "unit", "dem", "rep", "other", "finished"]], "counties")
```

## Fill the gaps

In 24 contests, the county file omits places or hides major-party votes under other. Read those from state and county returns. The exceptions are [Pushbuild](https://github.com/pushbuild/us-2026-election-results) and [Electoral Meridian](https://electoralmeridian.org/), used for single missing counties.

```python id="supplements" src="./supplements.py" inputs=["files","units"]
```

## Combine and check

A supplement may replace a county's party split, but its total must match the national file. Then every contest's rows must add up to its candidate totals by party.

- **mapped** rows match the [2024 reporting units](https://votermodels.com/p/USCounty2024).
- **separate** rows are Alaska's overseas ballots and Rhode Island's federal ballots.
- **unopposed** rows are Florida's 10th district, where Maxwell Frost won without a counted vote. [Florida's candidate list](https://dos.elections.myflorida.com/candidates/CanList.asp?OfficeGroup=ALL&StatusCode=ALL&cboSortBy=Name&elecID=20261103-GEN) shows no opponent.

```python id="returns" inputs=["national.races","national.counties","supplements","units"]
import pandas as pd

PARTIES = ["dem", "rep", "other"]
races = inputs["races"].to_pandas().set_index("race_id")
counties = inputs["counties"].to_pandas()
extra = inputs["supplements"].to_pandas()
units = inputs["units"].to_pandas()
names = dict(zip(units["id"], units["name"]))

# The national file numbers Alaska's House districts 02901 to 02940.
alaska = counties["race"].map(races["state"]) == "AK"
counties["unit"] = counties["unit"].mask(alaska, counties["unit"].str.replace(r"^029(\d\d)$", r"02-HD\1", regex=True))

both = counties.merge(extra, on=["race", "unit"], how="outer", suffixes=("", "_new"))
old, new = both[PARTIES].sum(axis=1), both[[p + "_new" for p in PARTIES]].sum(axis=1)
overlap = both["dem"].notna() & both["dem_new"].notna()
assert (old == new)[overlap].all()
for party in PARTIES:
    both[party] = both[party + "_new"].fillna(both[party]).astype("int64")
both["total"] = both[PARTIES].sum(axis=1)

unopposed = both["race"] == "FL-10"
assert (both.loc[unopposed, "total"] == 0).all()
sums = both[~unopposed].groupby("race")[PARTIES + ["total"]].sum()
official = races.drop("FL-10")
assert len(races) == 506
assert (sums[PARTIES] == official[PARTIES]).all(axis=None) and (sums["total"] == official["total_votes"]).all()

both["kind"] = "mapped"
both.loc[both["unit"].isin(["HD99", "Federal"]), "kind"] = "separate"
both.loc[unopposed, "kind"] = "unopposed"
both["name"] = both["unit"].map(names).fillna(both["unit"].where(both["kind"] == "separate"))
assert both["name"].notna().all()

both["state"] = both["race"].map(races["state"])
both["office"] = both["race"].map(races["office"]).str.lower()
both["seat"] = both["race"].str[3:].str.lower().where(both["office"] == "house", "")
both.loc[both["race"].isin(["SEN-OH", "SEN-FL"]), "seat"] = "special"
both["year"] = 2026
both["contest"] = both["office"] + "-2026-" + both["state"].str.lower() + ("-" + both["seat"]).where(both["seat"] != "", "")

# Every statewide contest covers the whole state.
size = units.groupby("parent").size()
mapped = both[(both["kind"] == "mapped") & (both["office"] != "house")]
assert (mapped.groupby("contest").size() == mapped.groupby("contest")["unit"].first().str[:2].map(size)).all()

unfinished = (both["finished"] == "no").groupby(both["contest"]).transform("any")
both["status"] = both["race"].map(races["status"]).mask(unfinished, "unfinished").mask(unopposed, "unopposed")
both["winner"] = pd.Series("Maxwell Frost", both.index).where(unopposed)
both["margin"] = (both["dem"] - both["rep"]) / both["total"].where(both["total"] > 0)
counts = PARTIES + ["total"]
both[counts] = both[counts].astype("Int64").mask(unopposed)
output(both[["contest", "office", "year", "state", "seat", "unit", "name", "kind", *counts, "margin", "status", "winner"]])
```

## Sources by contest

```python id="coverage" inputs=["returns","national.races","supplements"]
import pandas as pd

votes = inputs["returns"].to_pandas()
races = inputs["races"].to_pandas().set_index("race_id")
extra = inputs["supplements"].to_pandas().groupby("race")["sources"].first()
table = pd.DataFrame({"race": races.index, "state": races["state"], "office": races["office"].str.lower(),
                      "reported": races["total_votes"].astype("Int64"),
                      "sources": races["source_url"] + (" " + extra).reindex(races.index).fillna("")})
special = table["race"].isin(["SEN-OH", "SEN-FL"])
seat = ("-" + table["race"].str[3:].str.lower()).where(table["office"] == "house", "").mask(special, "-special")
table.insert(0, "contest", table["office"] + "-2026-" + table["state"].str.lower() + seat)
status = votes.groupby("contest")["status"].first()
table["status"] = table["contest"].map(status)
assert table["status"].notna().all()
output(table.drop(columns="race"))
```
