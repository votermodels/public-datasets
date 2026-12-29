# Read county votes for contests that the national file leaves incomplete.
import csv
import io
import json
import re
import zipfile
from collections import defaultdict
from pathlib import Path

import pyarrow as pa

files = {f["name"]: f for f in inputs["files"].to_pylist()}
counties = {(u["parent"], u["name"].lower()): u["id"] for u in inputs["units"].to_pylist()}
votes = defaultdict(lambda: [0, 0, 0])
sources = {}


def data(name):
    file = files[name]
    return (Path.home() / ".cache/models/raw" / file["sha256"] / name).read_bytes()


def county(state, name):
    return counties[state, name.lower()]


def add(race, unit, party, count):
    assert re.fullmatch(r"\d+", str(count)), (race, unit, count)
    votes[race, unit][{"D": 0, "DEM": 0, "R": 1, "REP": 1}.get(party, 2)] += int(count)


def cite(race, *names):
    sources[race] = " ".join(files[name]["url"] for name in names)


def towns(state):
    """Census county subdivisions give the county, or Connecticut planning region, of each town."""
    rows = csv.DictReader(io.StringIO(data("gaz" + state).decode()), delimiter="\t")
    return {re.sub(" (city|town)$", "", r["NAME"]): r["GEOID"][:5] for r in rows}


def options(race, unit, choices, total):
    assert sum(c["voteCount"] for c in choices) == total
    for c in choices:
        add(race, unit, c["party"]["abbreviation"], c["voteCount"])


# Arizona, Virginia and Rhode Island publish results in the same format.
rhode_island = towns("44")
for race, state in [("GOV-AZ", "04"), ("VA-07", "51"), ("RI-01", "44"), ("RI-02", "44"), ("SEN-RI", "44"), ("GOV-RI", "44")]:
    for item in json.loads(data(race))["ballotItemWithBreakdown"]["breakdownResults"]:
        name = item["locality"]["name"][0]["text"]
        if state == "44":
            unit = "Federal" if name == "Federal" else rhode_island[name]
        else:
            unit = county(state, name)
        options(race, unit, item["ballotOptions"], item["voteTotal"])
    cite(race, race, *(["gaz44"] if state == "44" else []))

# Monroe County, Michigan
item, = [x for x in json.loads(data("monroe"))["ballotItems"]
         if x["name"][0]["text"] == "Representative in Congress 6th District"]
options("MI-06", "26115", item["summaryResults"]["ballotOptions"], item["voteTotal"])
cite("MI-06", "monroe")

# Alaska's absentee, early and question ballots use "District N" instead of a precinct number.
contests = {"U.S. Senator": "SEN-AK", "U.S. Representative": "AK-AL", "Governor / Lieutenant Governor": "GOV-AK"}
for row in csv.DictReader(io.StringIO(data("ak").decode("latin1"))):
    race = contests.get(row["Contest_title"])
    if race:
        district = int(re.match(r"(?:District |HD)?(\d+)(?:-| )", row["Precinct_name"])[1])
        unit = "HD99" if district == 99 else f"02-HD{district:02}"
        add(race, unit, row["Party_Code"].split("/")[0], row["total_votes"])
        cite(race, "ak")

# Connecticut. George Patrick Austin appears on two ballot lines, 43574 and 44397.
regions, town_names = towns("09"), json.loads(data("ct-names"))["townIds"]
for race, contest, parties in [
    ("CT-02", "19667", {"43495": "D", "43574": "R", "44397": "R", "44490": "O"}),
    ("CT-03", "19668", {"43514": "D", "43575": "R", "44255": "O", "44491": "O"}),
]:
    for town, results in json.loads(data("ct-votes")).items():
        for line in results.get(contest, []):
            (candidate, record), = line.items()
            add(race, regions[town_names[town]], parties[candidate], record["V"])
    cite(race, "ct-names", "ct-votes", "gaz09")

for row in json.loads(data("SEN-MT"))["d"]:
    add("SEN-MT", county("30", row["CountyName"] + " County"), row["PartyCode"], row["calcCandidateVotes"])
cite("SEN-MT", "SEN-MT")

districts = json.loads(data("IN-04"))["Root"]["OfficeCategory"]["Regions"]["Region"]
district, = [d for d in districts if d["MAP_JURISDICTION_NAME"] == "4"]
for row in district["Races"]["Race"]:
    for candidate in row["Candidates"]["Candidate"]:
        add("IN-04", row["Jurisdiction"]["FIPS"], candidate["PARTY_ABBREV"], candidate["TOTAL_VOTES"])
cite("IN-04", "IN-04")

with zipfile.ZipFile(io.BytesIO(data("NC-01"))) as archive:
    text = archive.read("results_pct_20261103.txt").decode("latin1")
for row in csv.DictReader(io.StringIO(text), delimiter="\t"):
    if row["Contest Name"] == "US HOUSE OF REPRESENTATIVES DISTRICT 01":
        add("NC-01", county("37", row["County"] + " County"), row["Choice Party"], row["Total Votes"])
cite("NC-01", "NC-01")

for race in ("LA-01", "LA-03", "LA-04"):
    rows = csv.reader(io.StringIO(data(race).decode("latin1")))
    parties = [re.search(r"\((\w+)\)$", name)[1] for name in next(rows)[4:]]
    for row in rows:
        for party, count in zip(parties, row[4:], strict=True):
            add(race, county("22", row[1] + " Parish"), party, count)
    cite(race, race)

# One missing county each, from Pushbuild.
for race, name, unit, contest in [
    ("CO-07", "Weld", "08123", "Representative to the 120th United States Congress - District 7"),
    ("FL-02", "Lafayette", "12067", "Representative in Congress, District 2 District 002"),
    ("TX-10", "Bastrop", "48021", "U. S. REPRESENTATIVE DISTRICT 10"),
]:
    for row in csv.DictReader(io.StringIO(data(race).decode())):
        if row["level"] == "county" and row["county"] == name and row["contest"] == contest:
            add(race, unit, row["party"], row["votes"])
    cite(race, race)

# One missing county each, from Electoral Meridian.
for race, unit in [("MI-02", "26139"), ("NV-04", "32001"), ("TN-06", "47143")]:
    block = data(race).decode().split(f'href="/races/{race.lower()}/">U.S. House:')[1].split("</article>")[0]
    people = re.findall(r'contest-name"><span class="mark mark-(\w)".*?<span class="sub">([\d,]+)</span>', block, re.S)
    assert len(people) == 4 and "more candidates" not in block
    for party, count in people:
        add(race, unit, party.upper(), count.replace(",", ""))
    cite(race, race)

assert len(sources) == 24 and sources.keys() == {race for race, _ in votes}
output(pa.Table.from_pylist([
    dict(race=race, unit=unit, dem=d, rep=r, other=o, sources=sources[race])
    for (race, unit), (d, r, o) in sorted(votes.items())
]))
