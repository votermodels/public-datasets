# Public datasets

The notebooks behind [Voter Models datasets](https://votermodels.com/datasets).
Each one reads original source files and cleans them in Python.

| Notebook | Coverage | Main sources | Can the tables be public? |
| --- | --- | --- | --- |
| [President](president-county/president.notebook.md) | 2000–2024 by county and state | MIT Election Data and Science Lab | Yes. CC0, except New York in 2004 and 2012 (CC BY-SA 4.0). |
| [US House](house-county/house.notebook.md) | 2016–2024, 2,175 contests | Paul Heideman, MEDSL, OpenElections, state files | Mostly CC0 sources. See below. |
| [US Senate](senate-county/senate.notebook.md) | 2016–2024, 176 contests | Paul Heideman, MEDSL, OpenElections, state files, Wikipedia | Mostly CC0 sources. See below. |
| [Governor](governor-county/governor.notebook.md) | 2016–2025, 118 contests | Algara and Amlani, MEDSL, state files, Wikipedia | Not yet reviewed |
| [2026 general election](general-2026/general.notebook.md) | House, Senate and governor, 506 contests | Call the Map, civicAPI, state files | Provisional and not yet reviewed |
| [Minnesota](minnesota/minnesota.notebook.md) | 2016–2026, 59 contests | Minnesota Secretary of State | Not yet reviewed. 2026 is unofficial. |

This repository has code and links to sources, not the vote counts. The code is
under the [MIT license](LICENSE). The data keeps its sources' terms. Publish
tables privately until their sources are cleared.

**House and Senate rights.** Most counts come from Paul Heideman's compilation
(CC BY 4.0). Its [source list](https://zenodo.org/records/22976553) records MEDSL
as CC0 and notes that Florida, Indiana, Colorado and Wisconsin publish some results
under restrictive terms. Many state files, and the OpenElections files used
here, state no terms.

## Accuracy

House and Senate counts are compared with MIT Election Lab's district and state
totals. Each notebook's `coverage` table lists every difference and explains
those over 1%. The notebooks correct these problems in the national file.

- Votes on a second party line, common in New York and Connecticut, were counted as other.
- Kansas City was missing from Jackson County, Missouri.
- Some contests missed counties, precincts or write-ins.

Known gaps are Texas's 11th and 14th districts in 2022, Maine's 2nd in 2016 and
Wisconsin's 2nd in 2018 (write-ins). There is no nationwide check for governors.

## Run one

```sh
brew install votermodels/tap/votermodels uv
votermodels open president-county/president.notebook.md
```

Choose **Run all**, then **Publish** to share a table. Notebooks run on your
computer with your access to files and the network. Downloads are kept in
`~/.cache/models/raw`.

Two notebooks need files that can no longer be downloaded automatically.

- **Governor** needs one file from Harvard Dataverse, which refuses automated requests.
- **2026** needs Call the Map's December 21 snapshot, plus two Connecticut and
  three Electoral Meridian files that have changed or gone offline.

The error gives the path where an original copy belongs. A changed file is
never used in its place.

## Add one

Give each dataset its own directory.

- `<name>.notebook.md` has the notes and Python.
- `sources.json` lists each download with its URL and SHA-256. `download.py` fetches
  and checks them.
- `requirements.txt` is only for packages beyond pandas, PyArrow, DuckDB and scikit-learn.

Notebooks don't import code from each other, so copy `download.py` if you need it.
To reuse a table, publish it and read it as a `datasets/` input. Explain
corrections and dropped rows beside the code that makes them. Check that the
source allows redistribution before publishing its data.
