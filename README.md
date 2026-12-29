# Public datasets

The notebooks behind [Voter Models datasets](https://votermodels.com/datasets).
Each one reads original source files and cleans them in Python.

| Notebook | Tables | Source |
| --- | --- | --- |
| [Presidential results by county](president-county/president.notebook.md) | 2016, 2020 and 2024 | MIT Election Data and Science Lab, CC0 |

## Run one

```sh
brew install votermodels/tap/votermodels uv
votermodels open president-county/president.notebook.md
```

Choose **Run all**, then **Publish** to share a table. Notebooks run on your
computer with your access to files and the network.

## Add one

Give each dataset its own directory.

- `<name>.notebook.md` has the notes and Python.
- `raw.json` lists each download with its URL, size, SHA-256 and license.
- `requirements.txt` is only for packages beyond pandas, PyArrow, DuckDB and scikit-learn.

Notebooks don't import code from each other. To reuse a table, publish it and
read it as a `datasets/` input. Explain corrections and dropped rows beside
the code that makes them. Check that the source allows redistribution before
publishing its data.
