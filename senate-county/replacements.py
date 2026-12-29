# Use OpenElections for contests where its county votes match the independent district or state totals.
import csv
import re
from collections import defaultdict
from pathlib import Path

import pandas as pd

csv.field_size_limit(10**9)
paths = {f["name"]: Path.home() / ".cache/models/raw" / f["sha256"] / f["name"]
         for f in inputs["files"].to_pylist()}
units = inputs["units"].to_pylist()
NOT_VOTES = re.compile(r"total|over ?vote|under ?vote|blank|void|registered|ballots cast", re.I)
INVALID = re.compile(r"(?:UNDER|OVER|BLANK|VOID|EXHAUSTED) *(?:VOTE|BALLOT)?S?")


def key(name):
    return re.sub("[^a-z]", "", re.sub(r" (county|parish)$", "", name.lower()))


STATES = {"al": "01", "ar": "05", "az": "04", "ca": "06", "fl": "12", "id": "16", "il": "17", "ks": "20", "ky": "21",
          "mi": "26", "ms": "28", "ne": "31", "nj": "34", "nm": "35", "ny": "36", "or": "41", "pa": "42", "ri": "44",
          "sc": "45", "sd": "46", "tx": "48", "ut": "49", "wa": "53", "wv": "54"}
counties = {(u["parent"], key(u["name"])): u["id"] for u in units}
counties["26", "gdtraverse"] = "26055"
counties["35", "donaana"] = "35013"


def contest(office, year, state, district):
    office = office.lower()
    if office in ("u.s. senate", "us senate"):
        return f"senate-{year}-{state}"
    if office in ("u.s. house", "us house", "u.s. representative", "congress"):
        number = re.sub("[^0-9]", "", district)
        return f"house-{year}-{state}-" + (number.zfill(2) if number and int(number) else "al")


def group(party):
    party = party.upper().strip()
    if party in ("D", "DEM", "DEMOCRAT", "DEMOCRATIC", "DFL", "DEMOCRATIC-FARMER-LABOR", "DEMOCRATIC PARTY"):
        return "dem"
    return "rep" if party in ("R", "REP", "REPUBLICAN", "GOP", "REPUBLICAN PARTY") else "other"


def nominees(rows):
    """Credit every ballot line to the candidate's major party, if they have one."""
    major = {}
    for row in rows:
        if row["party"] != "other":
            major[row["contest"], row["candidate"]] = row["party"]
    return [dict(row, party=major.get((row["contest"], row["candidate"]), row["party"])) for row in rows]


wanted = defaultdict(dict)
for row in inputs["replacements"].to_pylist():
    wanted[row["file"]][row["contest"]] = row["tolerance"]
towns = {}
if "ri-towns.txt" in paths:
    rows = csv.DictReader(paths["ri-towns.txt"].open(), delimiter="\t")
    towns = {re.sub(" (city|town)$", "", r["NAME"]): r["GEOID"][:5] for r in rows}

lines = []
for file, contests in wanted.items():
    year, state = re.match(r"oe-(\d{4})\d+__(\w\w)__", file).groups()
    text = paths[file].read_bytes().decode("utf-8", "replace")
    for row in csv.DictReader(text.splitlines()):
        row = {(k or "").lower(): v if isinstance(v, str) else "" for k, v in row.items()}
        name = contest(row["office"], year, state, row.get("district", ""))
        is_total = (row.get("county", "") + "|" + row.get("precinct", "")).lower()
        if name not in contests or NOT_VOTES.search(row["candidate"]) or re.search(r"(^|\|)total", is_total):
            continue
        votes = row["votes"].replace(",", "").strip()
        votes = int(float(votes)) if re.fullmatch(r"[\d.]+", votes) else 0  # blank or suppressed
        if votes:
            if row.get("county"):
                unit = counties[STATES[state], key(row["county"])]
            else:  # Rhode Island 2016 lists towns
                unit = towns.get(re.sub(r" \d.*$", "", row["precinct"]), "Federal")
            lines.append(dict(contest=name, unit=unit, candidate=row["candidate"].strip(),
                              party=group(row.get("party", "")), votes=votes, source=file))
lines = pd.DataFrame(nominees(lines))

office = lines["contest"].iloc[0].split("-")[0]
official = []
for row in csv.DictReader(paths[f"{office}-ref.csv"].open()):
    if row["stage"] == "GEN" and row["year"] >= "2016" and row["special"] == "false" and not INVALID.fullmatch(row["candidate"]):
        party = group(row.get("party") or row.get("party_detailed", ""))
        name = contest("US " + office.upper(), row["year"], row["state_po"].lower(), row["district"])
        official.append(dict(contest=name, candidate=row["candidate"], party=party, votes=int(row["candidatevotes"] or 0)))
official = pd.DataFrame(nominees(official)).groupby(["contest", "party"])["votes"].sum()
counted = lines.groupby(["contest", "party"])["votes"].sum()
for file, contests in wanted.items():
    for name, tolerance in contests.items():
        gap = sum(abs(counted.get((name, p), 0) - official.get((name, p), 0)) for p in ("dem", "rep", "other"))
        assert gap <= tolerance, (name, gap)
output(lines.groupby(["contest", "unit", "party", "source"], as_index=False)["votes"].sum())
