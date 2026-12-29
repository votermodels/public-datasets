+++
title = "US House elections by county, 2016–2024"
run = "local"
+++

# House results by county and district

All 435 seats in each general election from 2016 to 2024. Most counts come from [Paul Heideman's county results](https://doi.org/10.5281/zenodo.22976553) (CC BY 4.0). State files fill the gaps. **Some sources haven't been cleared for redistribution, so keep the results private for now.**

```input id="sources" ref="local/sources.json"
```

```input id="units" ref="datasets/USCounty2024@1"
```

Download each file once and check that it still matches the version we reviewed.

```python id="files" src="./download.py" inputs=["sources"]
```

## National file

The source has one row per candidate and county. Lines without a usable district go to **unassigned** instead of being guessed.

```python id="bulk" inputs=["files"] outputs=["lines","unopposed","unassigned"]
import pandas as pd
from pathlib import Path

paths = {f["name"]: Path.home() / ".cache/models/raw" / f["sha256"] / f["name"]
         for f in inputs["files"].to_pylist()}

def house(file):
    rows = pd.read_csv(paths[file], dtype=str, keep_default_na=False)
    rows = rows[(rows["office"] == "house") & (rows["year"] >= "2016")]
    if "stage" in rows:
        rows = rows[rows["stage"] != "runoff"]
    # These two are incomplete here. The state files below replace them.
    where = rows["year"] + rows["state_po"]
    return rows[~where.isin(["2016NH", "2018DE"])].copy()


def contest(rows):
    return "house-" + rows["year"] + "-" + rows["state_po"].str.lower() + "-" + rows["district"].replace("00", "al")


rows = house("us_county_results_long.csv")
# Some lines lack a district number. In these states the ticket identifies the seat.
blank = rows["district"] == ""
seats = (rows["year"] + rows["state_po"]).map({"2022AZ": "07", "2022WA": "08", "2016DE": "00"})
rows["district"] = rows["district"].mask(blank, seats).fillna("")
lost = (rows["district"] == "") | ((rows["state_po"] == "RI") & (rows["district"] == "00"))
unassigned = rows[lost]
output(pd.DataFrame({"year": unassigned["year"].astype(int), "state": unassigned["state_po"],
                     "unit": unassigned["county_fips"], "name": unassigned["county_name"],
                     "votes": unassigned["votes"].astype("int64")}), "unassigned")

rows = rows[~lost]
output(pd.DataFrame({"contest": contest(rows), "unit": rows["county_fips"],
                     "party": rows["party_group"].map({"DEM": "dem", "REP": "rep"}).fillna("other"),
                     "votes": rows["votes"].astype("int64"), "source": "us_county_results_long.csv"}), "lines")

seats = house("us_county_results_no_ballot.csv")
output(pd.DataFrame({"contest": contest(seats), "unit": seats["county_fips"],
                     "winner": seats["candidate"]}).drop_duplicates(), "unopposed")
```

## State files

Alaska, Hawaii, Delaware, New Hampshire, Maryland's 7th district and one Arkansas county need their own sources.

```python id="states" inputs=["files","units"]
import csv
import json
import re
from bs4 import BeautifulSoup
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
for year in (2016, 2018, 2020):
    file = f"ak{year % 100}.txt"
    for row in csv.reader(paths[file].open(encoding="latin1")):
        if not row:
            continue
        office = row[1].strip(' "').replace(".", "").upper()
        if office != "US REPRESENTATIVE" or row[-5].startswith(("Number of Precincts", "Registered Voters", "Times Counted")):
            continue
        district = int(re.match(r"(?:District |HD)?(\d+)", row[0])[1])
        add(f"house-{year}-ak-al", f"HD{district:02}", row[-4].strip(' "'), int(row[-2]), file)

# Hawaii reports by state House district, which nest in counties. Kalawao is included with Maui.
for year in (2016, 2020):
    file = f"hi{year}.txt"
    for row in csv.DictReader(paths[file].open()):
        seat = {"U.S. Representative, Dist I": "01", "U.S. Representative, Dist II": "02"}.get(row["Contest_title"])
        if seat:
            district = int(row["Precinct_Name"].split("-")[0])
            unit = next(c for end, c in [(7, "15001"), (13, "15009"), (16, "15007"), (51, "15003")] if district <= end)
            party = row["Candidate_name"].split()[0].strip("()")
            votes = sum(int(row[k]) for k in ("Absentee_votes", "Early_votes", "Election_Votes"))
            add(f"house-{year}-hi-{seat}", unit, party, votes, file)

# Maryland's 7th district special election filled the seat with its own county report.
places = {"Baltimore City": "24510", "Baltimore": "24005", "Howard": "24027"}
for row in BeautifulSoup(paths["md7.html"].read_bytes(), "html.parser").select("tr"):
    cells = [c.get_text(strip=True) for c in row.select("th,td")]
    if cells and cells[0] in places:
        rep, dem, rep_write, dem_write, other = (int(v.replace(",", "")) for v in cells[1:])
        for party, votes in (("DEM", dem + dem_write), ("REP", rep + rep_write), ("OTHER", other)):
            add("house-2020-md-07", places[cells[0]], party, votes, "md7.html")

for row in csv.DictReader(paths["de.csv"].open()):
    if row["office"] == "U.S. House" and row["election_district"] != "Total":
        add("house-2018-de-al", county("10", row["county"]), row["party"][:3], int(row["votes"]), "de.csv")


def town(name):
    return re.sub(r" (town|city|township)$", "", name.lower().replace("'s ", "s "))


# New Hampshire reports by town. The Census list gives each town's county.
towns = {town(r["NAME"]): r["GEOID"][:5]
         for r in csv.DictReader(paths["nh-towns.txt"].open(encoding="latin1"), delimiter="\t")}
for row in csv.DictReader(paths["nh.csv"].open()):
    if row["office"].startswith("Congressional District ") and row["town"].lower() != "totals" and row["votes"]:
        name = row["town"].split(" - Ward")[0].replace("Wentworth's Location", "Wentworth Location")
        add("house-2016-nh-0" + row["office"][-1], towns[town(name)], row["party"], int(row["votes"]), "nh.csv")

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


# The national file omits Phillips County.
grid("house-2022-ar-01", "houseAR2022.html", "05", dem=3, rep=1, only="Phillips")

output(pd.DataFrame(lines))
```

## Precinct files

[MEDSL](https://github.com/MEDSL) precinct returns cover the remaining Alaska and Hawaii contests, plus Texas's 18th district in 2024.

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
        kept = io.StringIO(header + "".join(line for line in text if "US HOUSE" in line))
    return pd.read_csv(kept, dtype=str, keep_default_na=False, usecols=columns)


tables = []
for file in sorted(name for name in paths if name.endswith(".zip")):
    state, year = file[:2].upper(), file[2:6]
    rows = read(file)
    rows = rows[(rows["stage"] == "GEN") & (rows["office"] == "US HOUSE")]
    if state == "TX":
        # MEDSL labels the full term in the 18th as special. Leave out the short-term contest.
        rows = rows[rows["district"] == "018"]
        assert set(rows["candidate"]) == {"TURNER", "CENTONZE", "DUNCAN", "DURAL"}
    seat = "al" if state == "AK" else rows["district"].astype(int).astype(str).str.zfill(2)
    rows["contest"] = f"house-{year}-{state.lower()}-" + seat
    rows = rows[~rows["candidate"].str.replace(" ", "").str.upper().isin(NOT_VOTES)]
    if state == "AK":
        district = rows["jurisdiction_name"].str.split().str[-1].str.zfill(2)
        rows["unit"] = ("02-HD" + district).mask(rows["jurisdiction_name"].str.contains("OVERSEAS"), "HD99")
    else:
        rows["unit"] = rows["county_fips"].str.split(".").str[0].str.zfill(5)
        rows["unit"] = rows["unit"].mask(rows["county_name"] == "STATE FLOATING", "STATE FLOATING")
    rows["party"] = rows["party_simplified"].map({"DEMOCRAT": "dem", "REPUBLICAN": "rep"}).fillna("other")
    rows["votes"] = rows["votes"].astype(float)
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

## Results

Each row is the part of a county inside one district. Add a contest's rows for its total.

- **mapped** rows match the [2024 reporting units](https://votermodels.com/p/USCounty2024).
- **historical** rows use Connecticut's former counties or Alaska's earlier House districts.
- **separate** rows aren't tied to a place on the map, such as Alaska's overseas ballots.
- **unopposed** rows name the winner of a seat with no reported count. Don't treat it as zero.

```python id="returns" inputs=["units","bulk.lines","bulk.unopposed","states","precincts"]
import pandas as pd

names = {u["id"]: u["name"] for u in inputs["units"].to_pylist()}
old_counties = ["Fairfield", "Hartford", "Litchfield", "Middlesex", "New Haven", "New London", "Tolland", "Windham"]
names |= {f"09{2 * i + 1:03}": name + " County" for i, name in enumerate(old_counties)}
names |= {f"HD{i:02}": f"House district {i}" for i in range(1, 41)}
modern = set(inputs["units"]["id"].to_pylist())
SEPARATE = {"HD99"}

lines = pd.concat([inputs[name].to_pandas() for name in ["lines", "states", "precincts"]])
lines["unit"] = lines["unit"].replace("46113", "46102")  # Shannon County became Oglala Lakota
votes = lines.pivot_table(index=["contest", "unit"], columns="party", values="votes", aggfunc="sum", fill_value=0)
votes = votes.astype("int64").reset_index()
votes["kind"] = ["mapped" if u in modern else "separate" if u in SEPARATE else "historical" for u in votes["unit"]]

# An unopposed seat has a winner but no count.
unopposed = inputs["unopposed"].to_pandas()
assert not set(unopposed["contest"]) & set(votes["contest"])
votes = pd.concat([votes, unopposed.assign(kind="unopposed")], ignore_index=True)
votes = votes.astype({"dem": "Int64", "rep": "Int64", "other": "Int64"})

# Fails on an unknown unit.
votes["name"] = [u if u in SEPARATE else names[u] for u in votes["unit"]]
old_alaska = votes["unit"].str.fullmatch(r"HD\d\d") & (votes["kind"] == "historical")
votes["unit"] = votes["unit"].mask(old_alaska, "02-old-" + votes["unit"])

parts = votes["contest"].str.split("-", n=3, expand=True)
votes["office"], votes["year"], votes["state"] = "house", parts[1].astype(int), parts[2].str.upper()
votes["seat"] = parts[3].fillna("")
votes["total"] = votes["dem"] + votes["rep"] + votes["other"]
votes["margin"] = ((votes["dem"] - votes["rep"]) / votes["total"].where(votes["total"] > 0)).astype(float)

# Every seat appears once per election, and every county belongs to at least one district.
assert (votes.groupby("year")["contest"].nunique() == 435).all()

columns = ["contest", "office", "year", "state", "seat", "unit", "name", "kind",
           "dem", "rep", "other", "total", "margin", "winner"]
output(votes[columns].sort_values(["year", "contest", "unit"]))
```

## Check the totals

Compare each contest with [MIT Election Lab's district totals](https://electiondata.dev/datasets/house-results/). A difference means the contest needs review. It can come from write-ins, invalid ballots or missing reporting areas. A match doesn't prove that each county is right.

```python id="coverage" inputs=["files","returns","bulk.lines","states","precincts"]
import pandas as pd
from pathlib import Path

paths = {f["name"]: Path.home() / ".cache/models/raw" / f["sha256"] / f["name"]
         for f in inputs["files"].to_pylist()}

votes = inputs["returns"].to_pandas()
lines = pd.concat([inputs[name].to_pandas() for name in ["lines", "states", "precincts"]])
table = votes.groupby("contest").agg(year=("year", "first"), state=("state", "first"),
                                     units=("unit", "size"), counted=("total", lambda n: n.sum(min_count=1)),
                                     winner=("winner", "first"))
urls = {f["name"]: f["url"] for f in inputs["files"].to_pylist()}
table["sources"] = lines.groupby("contest")["source"].agg(lambda s: " ".join(urls[n] for n in sorted(set(s))))
table["sources"] = table["sources"].fillna(urls["us_county_results_no_ballot.csv"])  # unopposed seats

reference = pd.read_csv(paths["house-ref.csv"], dtype=str, keep_default_na=False)
reference = reference[(reference["year"] >= "2016") & (reference["stage"] == "GEN") & (reference["state_po"] != "DC")]
invalid = reference["candidate"].str.fullmatch(r"(?:UNDER|OVER|BLANK|VOID|EXHAUSTED) *(?:VOTE|BALLOT)?S?")
reference = reference[~invalid]
contest = "house-" + reference["year"] + "-" + reference["state_po"].str.lower()
seat = reference["district"].astype(int)
contest += "-" + seat.astype(str).str.zfill(2).mask(seat == 0, "al")
totals = pd.to_numeric(reference["candidatevotes"]).fillna(0).astype("int64").groupby(contest).sum()

table["reference"] = totals.reindex(table.index).astype("Int64")
table["difference"] = table["counted"].astype("Int64") - table["reference"]
output(table.reset_index())
```
