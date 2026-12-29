# Download each source once and check that it hasn't changed since it was reviewed.
import hashlib
import json
import ssl
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import Request, urlopen

import certifi
import pyarrow as pa

CACHE = Path.home() / ".cache/models/raw"
TLS = ssl.create_default_context(cafile=certifi.where())  # Alaska's site needs a current list


def wikipedia_table(page):
    """Keep only the county table. The navigation around it changes."""
    from bs4 import BeautifulSoup

    for table in BeautifulSoup(page, "html.parser").select("table"):
        rows = [[cell.get_text(" ", strip=True) for cell in row.select("th,td")]
                for row in table.select("tr")]
        if len(rows) > 15 and rows[0] and rows[0][0].startswith(("County", "Locality")):
            return json.dumps(rows).encode()
    raise ValueError("No county table")


def download(source):
    path = CACHE / source["sha256"] / source["name"]
    if path.exists():
        data = path.read_bytes()
    else:
        try:
            request = Request(source["url"], headers={"User-Agent": "models-notebook/1"})
            with urlopen(request, timeout=120, context=TLS) as response:
                data = response.read()
        except OSError as error:
            raise RuntimeError(f"{source['url']} failed ({error}). Save the original file as {path}") from error
        if source["kind"] == "table":
            data = wikipedia_table(data)
            time.sleep(2)
    if hashlib.sha256(data).hexdigest() != source["sha256"]:
        raise ValueError(f"{source['url']} has changed. Review it, or save the original file as {path}")
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


sources = inputs["sources"].to_pylist()
with ThreadPoolExecutor(6) as pool:
    list(pool.map(download, [s for s in sources if s["kind"] == "file"]))
for source in sources:
    if source["kind"] == "table":
        download(source)
output(pa.Table.from_pylist([{"name": s["name"], "url": s["url"], "sha256": s["sha256"]} for s in sources]))
