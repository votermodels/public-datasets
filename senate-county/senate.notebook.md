+++
title = "US Senate elections by county, 2016–2024"
run = "local"
+++

# Senate results by county

All 176 regular and special general elections from 2016 to 2024. Most counts come from [Paul Heideman's county results](https://doi.org/10.5281/zenodo.22976553) (CC BY 4.0). State files, MEDSL and Wikipedia ([CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)) fill the gaps. **Some sources haven't been cleared for redistribution, so keep the results private for now.**

```input id="sources" ref="local/sources.json"
```

```input id="units" ref="datasets/USCounty2024@1"
```

Download each file once and check that it still matches the version we reviewed.

```python id="files" src="./download.py" inputs=["sources"]
```

## National file

```python id="bulk" inputs=["files"]
import pandas as pd
from pathlib import Path

paths = {f["name"]: Path.home() / ".cache/models/raw" / f["sha256"] / f["name"]
         for f in inputs["files"].to_pylist()}

rows = pd.read_csv(paths["us_county_results_long.csv"], dtype=str, keep_default_na=False)
rows = rows[(rows["office"] == "senate") & (rows["year"] >= "2016") & (rows["stage"] != "runoff")]
# These are incomplete here. The files below replace them.
rows = rows[~(rows["year"] + rows["state_po"]).isin(["2016NH", "2018DE", "2022AR", "2022ID"])]
def nominees(rows):
    """Credit every ballot line to the candidate's major party. New York lists the same
    person under several parties, and some counties label the parties differently."""
    named = ~rows["candidate"].str.contains("write|scatter|other|blank", case=False)
    major = rows[named & rows["party"].isin(["dem", "rep"])]
    major = major.groupby(["contest", "candidate", "party"])["votes"].sum().sort_values().reset_index()
    major = major.drop_duplicates(["contest", "candidate"], keep="last").set_index(["contest", "candidate"])["party"]
    found = major.reindex(pd.MultiIndex.from_frame(rows[["contest", "candidate"]])).to_numpy()
    return pd.Series(found, rows.index).fillna(rows["party"])


lines = pd.DataFrame({"contest": "senate-" + rows["year"] + "-" + rows["state_po"].str.lower(),
                      "unit": rows["county_fips"], "candidate": rows["candidate"],
                      "party": rows["party_group"].map({"DEM": "dem", "REP": "rep"}).fillna("other"),
                      "votes": rows["votes"].astype("int64"), "source": "us_county_results_long.csv"})
lines["party"] = nominees(lines)
output(lines.drop(columns="candidate"))
```

## State files and county tables

```python id="states" inputs=["files","units"]
import csv
import json
import re
import openpyxl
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
for year in (2016, 2020):
    file = f"ak{year % 100}.txt"
    for row in csv.reader(paths[file].open(encoding="latin1")):
        if not row:
            continue
        office = row[1].strip(' "').replace(".", "").upper()
        if office != "US SENATOR" or row[-5].startswith(("Number of Precincts", "Registered Voters", "Times Counted")):
            continue
        district = int(re.match(r"(?:District |HD)?(\d+)", row[0])[1])
        add(f"senate-{year}-ak", f"HD{district:02}", row[-4].strip(' "'), int(row[-2]), file)

# Hawaii reports by state House district, which nest in counties. Kalawao is included with Maui.
for row in csv.DictReader(paths["hi2016.txt"].open()):
    if row["Contest_title"] == "U.S. Senator":
        district = int(row["Precinct_Name"].split("-")[0])
        unit = next(c for end, c in [(7, "15001"), (13, "15009"), (16, "15007"), (51, "15003")] if district <= end)
        votes = sum(int(row[k]) for k in ("Absentee_votes", "Early_votes", "Election_Votes"))
        add("senate-2016-hi", unit, row["Candidate_name"].split()[0].strip("()"), votes, "hi2016.txt")

for row in csv.DictReader(paths["de.csv"].open()):
    if row["office"] == "U.S. Senate" and row["election_district"] != "Total":
        add("senate-2018-de", county("10", row["county"]), row["party"][:3], int(row["votes"]), "de.csv")

# New Hampshire's file starts with a county summary, then repeats the votes by town.
for row in csv.DictReader(paths["nh.csv"].open()):
    if row["office"] == "USS":
        if row["town"] == "TOTALS":
            break
        if row["votes"] and row["town"].lower() != "totals":
            add("senate-2016-nh", county("33", row["town"]), row["party"], int(row["votes"]), "nh.csv")

for row in csv.DictReader(paths["ga20.csv"].open()):
    if row["office"] == "U.S. Senate (Special)":
        votes = sum(int(v) for k, v in row.items() if k.endswith("_votes"))
        add("senate-2020-ga-special", county("13", row["county"]), row["party"][:3].upper(), votes, "ga20.csv")

for year in (2022, 2024):
    file = f"ca{year % 100}.xlsx"
    sheet = openpyxl.load_workbook(paths[file], data_only=True).active
    for name, dem, rep in list(sheet.values)[2:2 + 58 * 3:3]:  # skip the percentage rows
        add(f"senate-{year}-ca-special", county("06", name), "DEM", dem, file)
        add(f"senate-{year}-ca-special", county("06", name), "REP", rep, file)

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


grid("senate-2017-al-special", "Alabama2017.html", "01", dem=3, rep=1)
grid("senate-2020-az-special", "Arizona2020special_.html", "04", dem=3, rep=1)
grid("senate-2022-ar", "senateArkansas2022.html", "05", dem=3, rep=1)
grid("senate-2022-id", "senateIdaho2022.html", "16", dem=3, rep=1)
# The national file omits Chemung County.
grid("senate-2022-ny", "senateNew_York2022.html", "36", dem=1, rep=3, only="Chemung")

output(pd.DataFrame(lines))
```

## Precinct files

[MEDSL](https://github.com/MEDSL) precinct returns cover Alaska, Hawaii and Georgia in 2022, Hawaii in 2018 and 2024, and special elections in Minnesota, Mississippi, Nebraska and Oklahoma.

```python id="precincts" inputs=["files"]
import csv
import io
import re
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
        kept = io.StringIO(header + "".join(line for line in text if "US SENATE" in line))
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
for file in sorted(name for name in paths if re.fullmatch(r"[a-z]{2}\d{4}\.zip", name)):
    state, year = file[:2].upper(), file[2:6]
    rows = read(file)
    rows = rows[(rows["stage"] == "GEN") & rows["office"].str.startswith("US SENATE")]
    # Only these states need the regular contest. The others need a special election.
    special = state not in ("AK", "GA", "HI")
    rows = rows[(rows["special"].str.upper() == "TRUE") == special]
    rows["contest"] = f"senate-{year}-{state.lower()}" + ("-special" if special else "")
    rows = rows[~rows["candidate"].str.replace(" ", "").str.upper().isin(NOT_VOTES)]
    if state == "AK":
        district = rows["jurisdiction_name"].str.split().str[-1].str.zfill(2)
        rows["unit"] = ("02-HD" + district).mask(rows["jurisdiction_name"].str.contains("OVERSEAS"), "HD99")
    else:
        rows["unit"] = rows["county_fips"].str.split(".").str[0].str.zfill(5)
        rows["unit"] = rows["unit"].mask(rows["county_name"] == "STATE FLOATING", "STATE FLOATING")
    rows["party"] = rows["party_simplified"].map({"DEMOCRAT": "dem", "REPUBLICAN": "rep"}).fillna("other")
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

Kansas City, Missouri counts its own votes, separately from the rest of Jackson County. The national file omits them, so add them back.

```python id="kansas_city" src="./kansas_city.py" inputs=["files"]
```

## Better county files

Some contests in the national file miss a county, precincts or write-ins. [OpenElections](https://openelections.net) has county votes that add up to the independent totals for the contests in `replacements.json`. Use those instead. The block stops if Democratic, Republican and other votes don't all match.

```input id="replacements" ref="local/replacements.json"
```

```python id="better" src="./replacements.py" inputs=["files","units","replacements"]
```

## Official counts

Use Nebraska's official 2020 canvass, which includes write-ins.

```python id="official" src="./official.py" inputs=["files","units"]
```

## Results

- **mapped** rows match the [2024 reporting units](https://votermodels.com/p/USCounty2024).
- **historical** rows use Connecticut's former counties or Alaska's earlier House districts.
- **separate** rows aren't tied to a place on the map, such as Alaska's overseas ballots.

Special elections have **special** in the seat column.

```python id="returns" inputs=["units","bulk","states","precincts","better","kansas_city","official"]
import pandas as pd

names = {u["id"]: u["name"] for u in inputs["units"].to_pylist()}
old_counties = ["Fairfield", "Hartford", "Litchfield", "Middlesex", "New Haven", "New London", "Tolland", "Windham"]
names |= {f"09{2 * i + 1:03}": name + " County" for i, name in enumerate(old_counties)}
names |= {f"HD{i:02}": f"House district {i}" for i in range(1, 41)}
modern = set(inputs["units"]["id"].to_pylist())
SEPARATE = {"HD99", "Federal"}

lines = pd.concat([inputs[name].to_pandas() for name in ["bulk", "states", "precincts"]])
better = inputs["better"].to_pandas()
lines = pd.concat([lines[~lines["contest"].isin(better["contest"])], better, inputs["kansas_city"].to_pandas()])
official = inputs["official"].to_pandas()
replaced = pd.MultiIndex.from_frame(lines[["contest", "unit"]]).isin(pd.MultiIndex.from_frame(official[["contest", "unit"]]))
lines = pd.concat([lines[~replaced], official])
lines["unit"] = lines["unit"].replace("46113", "46102")  # Shannon County became Oglala Lakota
votes = lines.pivot_table(index=["contest", "unit"], columns="party", values="votes", aggfunc="sum", fill_value=0)
votes = votes.astype("int64").reset_index()
votes["kind"] = ["mapped" if u in modern else "separate" if u in SEPARATE else "historical" for u in votes["unit"]]

# Fails on an unknown unit.
votes["name"] = [u if u in SEPARATE else names[u] for u in votes["unit"]]
old_alaska = votes["unit"].str.fullmatch(r"HD\d\d") & (votes["kind"] == "historical")
votes["unit"] = votes["unit"].mask(old_alaska, "02-old-" + votes["unit"])

parts = votes["contest"].str.split("-", n=3, expand=True)
votes["office"], votes["year"], votes["state"] = "senate", parts[1].astype(int), parts[2].str.upper()
votes["seat"] = parts[3].fillna("")
votes["total"] = votes["dem"] + votes["rep"] + votes["other"]
votes["margin"] = ((votes["dem"] - votes["rep"]) / votes["total"].where(votes["total"] > 0)).astype(float)

assert votes["contest"].nunique() == 176

columns = ["contest", "office", "year", "state", "seat", "unit", "name", "kind",
           "dem", "rep", "other", "total", "margin"]
output(votes[columns].sort_values(["year", "contest", "unit"]))
```

## Check the totals

Compare each contest with [MIT Election Lab's state totals](https://electiondata.dev/datasets/senate-results/). Two contests have no comparison. A difference means the contest needs review.

```python id="coverage" inputs=["files","returns","bulk","states","precincts","better","kansas_city","official"]
import pandas as pd
from pathlib import Path

paths = {f["name"]: Path.home() / ".cache/models/raw" / f["sha256"] / f["name"]
         for f in inputs["files"].to_pylist()}

votes = inputs["returns"].to_pandas()
lines = pd.concat([inputs[name].to_pandas() for name in ["bulk", "states", "precincts"]])
better = inputs["better"].to_pandas()
lines = pd.concat([lines[~lines["contest"].isin(better["contest"])], better, inputs["kansas_city"].to_pandas()])
official = inputs["official"].to_pandas()
replaced = pd.MultiIndex.from_frame(lines[["contest", "unit"]]).isin(pd.MultiIndex.from_frame(official[["contest", "unit"]]))
lines = pd.concat([lines[~replaced], official])
table = votes.groupby("contest").agg(year=("year", "first"), state=("state", "first"),
                                     units=("unit", "size"), counted=("total", "sum"))
urls = {f["name"]: f["url"] for f in inputs["files"].to_pylist()}
table["sources"] = lines.groupby("contest")["source"].agg(lambda s: " ".join(urls[n] for n in sorted(set(s))))

reference = pd.read_csv(paths["senate-ref.csv"], dtype=str, keep_default_na=False)
reference = reference[(reference["year"] >= "2016") & (reference["stage"] == "GEN") & (reference["state_po"] != "DC")]
invalid = reference["candidate"].str.fullmatch(r"(?:UNDER|OVER|BLANK|VOID|EXHAUSTED) *(?:VOTE|BALLOT)?S?")
reference = reference[~invalid]
contest = "senate-" + reference["year"] + "-" + reference["state_po"].str.lower()
contest += reference["special"].map({"true": "-special"}).fillna("")
totals = pd.to_numeric(reference["candidatevotes"]).fillna(0).astype("int64").groupby(contest).sum()

table["reference"] = totals.reindex(table.index).astype("Int64")
table["difference"] = table["counted"].astype("Int64") - table["reference"]

# Why the count differs from the reference by more than 1%.
notes = {
    "reference adds runoff votes": ["senate-2016-la"],
    "reference is the runoff": ["senate-2018-ms-special"],
    "reference looks too low": ["senate-2022-mo"],
}
table["note"] = pd.Series({contest: note for note, contests in notes.items() for contest in contests})
large = table["difference"].abs() / table["reference"] > 0.01
assert table.loc[large.fillna(False), "note"].notna().all()
output(table.reset_index())
```
