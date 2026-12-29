+++
title = "Governor elections by county, 2016–2025"
run = "local"
+++

# Governor results by county

All 118 general elections from 2016 to 2025, including odd years. Counts through 2020 come mostly from [Algara and Amlani](https://doi.org/10.7910/DVN/DGUMFI). Later years combine MEDSL precinct returns, state files and Wikipedia ([CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)). **Some sources haven't been cleared for redistribution, so keep the results private for now.**

The Algara and Amlani download refuses automated requests. If **files** stops, download it in a browser and save it at the path in the error.

```input id="sources" ref="local/sources.json"
```

```input id="units" ref="datasets/USCounty2024@1"
```

Download each file once and check that it still matches the version we reviewed.

```python id="files" src="./download.py" inputs=["sources"]
```

## 2016–2020

```python id="bulk" inputs=["files"]
import pandas as pd
import pyreadr
from pathlib import Path

paths = {f["name"]: Path.home() / ".cache/models/raw" / f["sha256"] / f["name"]
         for f in inputs["files"].to_pylist()}

rows = pyreadr.read_r(str(paths["gov.Rdata"]))["gov_elections_release"]
rows = rows[rows["election_year"] >= 2016]
# South Dakota and Alaska use other files. Kalawao is included with Maui.
rows = rows[~rows["election_id"].isin(["2018 SD", "2018 AK"]) & (rows["fips"].astype(str) != "15005")]
contest = "governor-" + rows["election_year"].astype(int).astype(str) + "-" + rows["state"].astype(str).str.lower()
dem, rep = rows["democratic_raw_votes"], rows["republican_raw_votes"]
counts = {"dem": dem, "rep": rep, "other": rows["raw_county_vote_totals"] - dem - rep}
lines = pd.concat(pd.DataFrame({"contest": contest, "unit": rows["fips"].astype(str).str.zfill(5), "party": party,
                                "votes": votes, "source": "gov.Rdata"}) for party, votes in counts.items())
assert lines["votes"].notna().all() and (lines["votes"] >= 0).all() and (lines["votes"] % 1 == 0).all()
output(lines.astype({"votes": "int64"}))
```

## State files and county tables

```python id="states" inputs=["files","units"]
import csv
import json
import re
import pandas as pd
from pathlib import Path

paths = {f["name"]: Path.home() / ".cache/models/raw" / f["sha256"] / f["name"]
         for f in inputs["files"].to_pylist()}

def key(name):
    return re.sub("[^a-z]", "", re.sub(r" (county|parish)$", "", name.lower()))


units = inputs["units"].to_pylist()


def county(state, name):
    """Find a county ID by name. Virginia's cities may omit the word city."""
    ids = {key(u["name"]): u["id"] for u in units if u["parent"] == state}
    return ids.get(key(name)) or ids[key(name + " city")]


lines = []


def add(contest, unit, party, votes, source):
    group = {"DEM": "dem", "D": "dem", "REP": "rep", "R": "rep"}.get(party, "other")
    assert unit and int(votes) == votes and votes >= 0
    lines.append(dict(contest=contest, unit=unit, party=group, votes=int(votes), source=source))


# Alaska reports by state House district. The 2016–2020 districts differ from today's.
for year in (2018,):
    file = f"ak{year % 100}.txt"
    for row in csv.reader(paths[file].open(encoding="latin1")):
        if not row:
            continue
        office = row[1].strip(' "').replace(".", "").upper()
        if office != "GOVERNOR/LT GOVERNOR" or row[-5].startswith(("Number of Precincts", "Registered Voters", "Times Counted")):
            continue
        district = int(re.match(r"(?:District |HD)?(\d+)", row[0])[1])
        add(f"governor-{year}-ak", f"HD{district:02}", row[-4].strip(' "'), int(row[-2]), file)

for row in csv.DictReader(paths["tn22.csv"].open()):
    if row["office"] == "Governor":
        add("governor-2022-tn", county("47", row["county"]), row["party"][:3].upper(), int(row["votes"]), "tn22.csv")

rows = csv.reader(paths["la23.csv"].open(encoding="latin1"))
parties = [re.search(r"\((\w+)\)$", name)[1] for name in next(rows)[2:]]
for row in rows:
    for party, votes in zip(parties, row[2:], strict=True):
        add("governor-2023-la", county("22", row[1]), party, int(votes), "la23.csv")

def number(cell):
    return int(cell.split()[0].replace(",", ""))


def grid(contest, file, state, dem, rep, only=None, header=2):
    """Read a county table. dem and rep are column positions and the total is last."""
    for row in json.loads(paths[file].read_text())[header:]:
        if row[0].lower().startswith("total") or (only and row[0] != only):
            continue
        d, r, total = number(row[dem]), number(row[rep]), number(row[-1])
        other = sum(number(row[i]) for i in range(max(dem, rep) + 2, len(row) - 3, 2))
        assert d + r + other == total, (contest, row)
        unit = county(state, row[0])
        for party, votes in (("DEM", d), ("REP", r), ("OTHER", other)):
            add(contest, unit, party, votes, file)


for contest, file, state, dem, rep in [
    ("governor-2021-nj", "New_Jersey2021", "34", 1, 3),
    ("governor-2021-va", "Virginia2021", "51", 1, 3),
    ("governor-2022-ar", "governorArkansas2022", "05", 3, 1),
    ("governor-2022-az", "governorArizona2022", "04", 3, 1),
    ("governor-2022-ca", "governorCalifornia2022", "06", 1, 3),
    ("governor-2022-id", "governorIdaho2022", "16", 3, 1),
    ("governor-2022-mi", "governorMichigan2022", "26", 2, 4),
    ("governor-2022-nv", "governorNevada2022", "32", 1, 3),
    ("governor-2023-ky", "Kentucky2023", "21", 2, 4),
    ("governor-2023-ms", "Mississippi2023", "28", 3, 1),
    ("governor-2024-mo", "governorMissouri2024", "29", 3, 1),
    ("governor-2024-nd", "governorNorth_Dakota2024", "38", 3, 1),
    ("governor-2025-nj", "New_Jersey2025", "34", 1, 3),
    ("governor-2025-va", "Virginia2025", "51", 3, 1),
]:
    grid(contest, file + ".html", state, dem, rep)
# These columns are each nominee's total across party lines.
grid("governor-2022-ny", "governorNew_York2022.html", "36", dem=5, rep=11, header=3)

output(pd.DataFrame(lines))
```

## Precinct files

```python id="precincts" inputs=["files"]
import csv
import io
import zipfile
import pandas as pd
from pathlib import Path

paths = {f["name"]: Path.home() / ".cache/models/raw" / f["sha256"] / f["name"]
         for f in inputs["files"].to_pylist()}

NOT_VOTES = {"UNDERVOTES", "OVERVOTES", "BLANKS", "UNDERVOTE", "OVERVOTE", "BLANK", "BLANKVOTES",
             "BLANKBALLOTS", "SPOILED", "TOTALVOTESCAST"}
columns = ["precinct", "office", "party_detailed", "party_simplified", "mode", "votes", "county_name",
           "county_fips", "jurisdiction_name", "candidate", "district", "stage", "special"]


def read(file):
    with zipfile.ZipFile(paths[file]) as archive:
        name, = [n for n in archive.namelist() if n.endswith(".csv") and not n.startswith("__")]
        text = io.TextIOWrapper(archive.open(name), encoding="utf-8-sig")
        # State files include every local contest. Keep only lines that mention this office.
        header = next(text)
        kept = io.StringIO(header + "".join(line for line in text if "GOVERNOR" in line))
    return pd.read_csv(kept, dtype=str, keep_default_na=False, usecols=columns)


def nominees(rows):
    """Credit every ballot line to the candidate's major party. New York lists the same
    person under several parties, and some counties label the parties differently."""
    named = ~rows["candidate"].str.contains("write|scatter|other|blank", case=False)
    major = rows[named & rows["party"].isin(["dem", "rep"])]
    major = major.groupby(["contest", "candidate", "party"])["votes"].sum().sort_values().reset_index()
    major = major.drop_duplicates(["contest", "candidate"], keep="last").set_index(["contest", "candidate"])["party"]
    found = major.reindex(pd.MultiIndex.from_frame(rows[["contest", "candidate"]])).to_numpy()
    return pd.Series(found, rows.index).fillna(rows["party"])


tables = []
for file in sorted(name for name in paths if name.endswith(".zip")):
    state, year = file[:2].upper(), file[2:6]
    rows = read(file)
    rows = rows[(rows["stage"] == "GEN") & rows["office"].isin(["GOVERNOR", "GOVERNOR AND LIEUTENANT GOVERNOR"])]
    rows["contest"] = f"governor-{year}-{state.lower()}"
    rows = rows[~rows["candidate"].str.replace(" ", "").str.upper().isin(NOT_VOTES)]
    if state == "AK":
        district = rows["jurisdiction_name"].str.split().str[-1].str.zfill(2)
        rows["unit"] = ("02-HD" + district).mask(rows["jurisdiction_name"].str.contains("OVERSEAS"), "HD99")
    else:
        rows["unit"] = rows["county_fips"].str.split(".").str[0].str.zfill(5)
        rows["unit"] = rows["unit"].mask(rows["county_name"] == "STATE FLOATING", "STATE FLOATING")
    rows["party"] = rows["party_simplified"].map({"DEMOCRAT": "dem", "REPUBLICAN": "rep"}).fillna("other")
    # Correct missing or minor-party labels for major-party nominees.
    rows["party"] = rows["candidate"].map({
        "TIM WALZ": "dem", "THERESA A LIVINGSTON": "dem", "BRENDA SIEGEL": "dem", "ESTHER CHARLESTIN": "dem",
        "MICHELLE LUJAN GRISHAM": "dem", "MARK V RONCHETTI": "rep",
    }).fillna(rows["party"])
    rows["votes"] = rows["votes"].astype(float)
    rows["party"] = nominees(rows)
    assert len(rows) and (rows["votes"] >= 0).all() and (rows["votes"] % 1 == 0).all()

    # Some precincts list both a total and its parts, such as early and mail votes. Use the total.
    line = ["contest", "unit", "party", "precinct", "candidate", "party_detailed"]
    is_total = rows["mode"] == "TOTAL"
    has_total = is_total.groupby([rows[c] for c in line]).transform("any")
    rows = rows[is_total | ~has_total]
    tables.append(rows.groupby(["contest", "unit", "party"], as_index=False)["votes"].sum().assign(source=file))

result = pd.concat(tables)
output(result.astype({"votes": "int64"}))
```

## Kansas City

Kansas City, Missouri counts its own votes, separately from the rest of Jackson County. The 2016 file omits them, so add them back.

```python id="kansas_city" src="./kansas_city.py" inputs=["files"]
```

## Results

- **mapped** rows match the [2024 reporting units](https://votermodels.com/p/USCounty2024).
- **historical** rows use Connecticut's former counties or Alaska's earlier House districts.
- **separate** rows aren't tied to a place on the map, such as Alaska's overseas ballots.

```python id="returns" inputs=["units","bulk","states","precincts","kansas_city"]
import pandas as pd

names = {u["id"]: u["name"] for u in inputs["units"].to_pylist()}
old_counties = ["Fairfield", "Hartford", "Litchfield", "Middlesex", "New Haven", "New London", "Tolland", "Windham"]
names |= {f"09{2 * i + 1:03}": name + " County" for i, name in enumerate(old_counties)}
names |= {f"HD{i:02}": f"House district {i}" for i in range(1, 41)}
modern = set(inputs["units"]["id"].to_pylist())
SEPARATE = {"HD99", "STATE FLOATING"}

lines = pd.concat([inputs[name].to_pandas() for name in ["bulk", "states", "precincts", "kansas_city"]])
lines["unit"] = lines["unit"].replace("46113", "46102")  # Shannon County became Oglala Lakota
votes = lines.pivot_table(index=["contest", "unit"], columns="party", values="votes", aggfunc="sum", fill_value=0)
votes = votes.astype("int64").reset_index()
votes["kind"] = ["mapped" if u in modern else "separate" if u in SEPARATE else "historical" for u in votes["unit"]]

# Fails on an unknown unit.
votes["name"] = [u if u in SEPARATE else names[u] for u in votes["unit"]]
old_alaska = votes["unit"].str.fullmatch(r"HD\d\d") & (votes["kind"] == "historical")
votes["unit"] = votes["unit"].mask(old_alaska, "02-old-" + votes["unit"])

parts = votes["contest"].str.split("-", n=3, expand=True)
votes["office"], votes["year"], votes["state"] = "governor", parts[1].astype(int), parts[2].str.upper()
votes["seat"] = ""
votes["total"] = votes["dem"] + votes["rep"] + votes["other"]
votes["margin"] = ((votes["dem"] - votes["rep"]) / votes["total"].where(votes["total"] > 0)).astype(float)

assert votes["contest"].nunique() == 118

columns = ["contest", "office", "year", "state", "seat", "unit", "name", "kind",
           "dem", "rep", "other", "total", "margin"]
output(votes[columns].sort_values(["year", "contest", "unit"]))
```

## Sources by contest

There is no nationwide file to check governor totals against yet.

```python id="coverage" inputs=["files","returns","bulk","states","precincts","kansas_city"]
import pandas as pd

votes = inputs["returns"].to_pandas()
lines = pd.concat([inputs[name].to_pandas() for name in ["bulk", "states", "precincts", "kansas_city"]])
table = votes.groupby("contest").agg(year=("year", "first"), state=("state", "first"),
                                     units=("unit", "size"), counted=("total", "sum"))
urls = {f["name"]: f["url"] for f in inputs["files"].to_pylist()}
table["sources"] = lines.groupby("contest")["source"].agg(lambda s: " ".join(urls[n] for n in sorted(set(s))))
output(table.reset_index())
```
