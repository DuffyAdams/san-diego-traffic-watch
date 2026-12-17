"""Build backend/data/streets.db from the SanGIS road centerlines.

Source: https://data.sandiego.gov/datasets/gis-roads-all/ (public domain, PDDL).
The map is updated weekly; rebuild a few times a year to pick up new streets:

    python -m scripts.build_street_index            # downloads about 480 MB
    python -m scripts.build_street_index roads.geojson
"""

import json
import os
import re
import shutil
import sqlite3
import sys
import tempfile
import urllib.request
from contextlib import closing

from backend.street_index import INDEX_FILE, street_key

SOURCE_URL = "https://geo.sandag.org/server/rest/directories/downloads/Roads_All.geojson"
MIN_SEGMENTS = 100_000  # A truncated download must not replace a good index.


def halfway(line):
    """Return the point half way along a polyline."""
    lengths = [((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2) ** 0.5 for a, b in zip(line, line[1:])]
    left = sum(lengths) / 2
    for (a, b), length in zip(zip(line, line[1:]), lengths):
        if length and left <= length:
            return [a[0] + (b[0] - a[0]) * left / length, a[1] + (b[1] - a[1]) * left / length]
        left -= length
    return line[-1]


def keys(properties):
    """Every name the segment answers to, including a freeway without its direction."""
    names = {street_key(properties[field]) for field in ("RD30FULL", "RD20FULL")}
    names |= {re.sub(r" [NSEW]B$", "", name) for name in names if name.startswith("FWY")}
    return names - {""}


def number_range(road):
    """Return the segment's lowest and highest number; a side without any says 0."""
    numbers = [road[field] for field in ("LLOWADDR", "LHIGHADDR", "RLOWADDR", "RHIGHADDR") if road[field]]
    if not numbers:
        return 0, 0
    low, high = min(numbers), max(numbers)
    # A typo such as "7301-9892" on one short block would claim a whole street.
    if high - low > 300 and high - low > road["Shape_Length"]:
        return 0, 0
    return low, high


def build(geojson_path, index_path=INDEX_FILE):
    with open(geojson_path, encoding="utf-8") as source:
        features = json.load(source)["features"]
    if len(features) < MIN_SEGMENTS:
        raise SystemExit(f"Only {len(features)} road segments; keeping the existing index.")
    streets, rows = {}, []
    for feature in features:
        road, line = feature["properties"], (feature["geometry"] or {}).get("coordinates")
        if not line:
            continue
        path = [round(axis * 1e6) for lon, lat, *_ in (line[0], halfway(line), line[-1]) for axis in (lat, lon)]
        for key in sorted(keys(road)):
            rows.append((
                streets.setdefault(key, len(streets) + 1), *number_range(road),
                road["LJURISDIC"], road["RJURISDIC"], road["L_ZIP"], road["R_ZIP"],
                road["FNODE"], road["TNODE"], *path,
            ))
    os.makedirs(os.path.dirname(index_path), exist_ok=True)
    partial = f"{index_path}.partial"
    if os.path.exists(partial):
        os.remove(partial)
    with closing(sqlite3.connect(partial)) as conn:
        conn.executescript("""
            CREATE TABLE street (id INTEGER PRIMARY KEY, key TEXT UNIQUE NOT NULL);
            CREATE TABLE segment (
                street INTEGER, low INTEGER, high INTEGER, left TEXT, right TEXT,
                left_zip INTEGER, right_zip INTEGER, start_node INTEGER, end_node INTEGER,
                lat1 INTEGER, lon1 INTEGER, lat2 INTEGER, lon2 INTEGER, lat3 INTEGER, lon3 INTEGER
            );
        """)
        conn.executemany("INSERT INTO street (key, id) VALUES (?, ?)", streets.items())
        conn.executemany(f"INSERT INTO segment VALUES ({','.join('?' * 15)})", sorted(rows, key=lambda r: r[0]))
        conn.execute("CREATE INDEX segment_street ON segment (street)")
        conn.commit()
        conn.execute("VACUUM")
    os.replace(partial, index_path)
    print(f"{len(streets)} streets, {len(rows)} segments, {os.path.getsize(index_path) / 1e6:.1f} MB: {index_path}")


def main():
    if len(sys.argv) > 1:
        build(sys.argv[1])
        return
    with tempfile.NamedTemporaryFile(suffix=".geojson") as download:
        with urllib.request.urlopen(SOURCE_URL, timeout=120) as response:
            shutil.copyfileobj(response, download)
        download.flush()
        build(download.name)


if __name__ == "__main__":
    main()
