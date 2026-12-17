"""Build backend/data/routes.db: the road network and place names behind commutes.

Sources, both published by SanGIS/SANDAG:
  roads   https://data.sandiego.gov/datasets/gis-roads-all/ (public domain, PDDL)
  places  the Places, Community_Points and Zipcodes layers at geo.sandag.org
Rebuild together with the street index, from the same download:

    python -m scripts.build_route_map                # downloads about 500 MB
    python -m scripts.build_route_map roads.geojson  # places are still downloaded
"""

import json
import os
import re
import shutil
import sqlite3
import sys
import tempfile
import urllib.parse
import urllib.request
from array import array
from collections import Counter, defaultdict
from contextlib import closing

from backend.commute import ROUTES_FILE, plain
from backend.street_index import meters, street_key
from scripts.build_street_index import MIN_SEGMENTS, SOURCE_URL

LAYERS_URL = "https://geo.sandag.org/server/rest/services/Hosted/{}/FeatureServer/0/query?"
MPH = 0.44704
FREEWAY, RAMP = {"1"}, {"8", "9"}
# Not drivable by the public: paper streets, walkways, pedestrian ways and trails.
CLOSED = {"P", "W", "H"}
BASE = "M"  # Roads on military bases: usable, but nobody is routed through them.
SIGNAL_SECONDS = 3  # Average cost of one surface junction.
MERGE_SECONDS = 25  # Keeps routes from hopping between parallel freeways to save a moment.

# Kinds of places people travel to, best first; other kinds are left out.
PLACE_KINDS = (
    ("PopulatedPlace",),
    ("Airport", "HigherEducationFacility", "Hospital", "MajorEmployer", "AmusementPark", "Zoo",
     "MilitaryBase", "ShoppingCenter", "ICE", "CorrectionalInstitution", "Courthouse"),
    ("TransitCenter", "RecreationalFacility", "EntertainmentFacility", "Casino", "School", "Park",
     "Beach", "Museum", "Library", "GovernmentFacility", "GolfCourse", "CommunityCenter", "Pier"),
    ("BusinessCenter", "OfficeBuilding", "IndustrialStructure", "Building", "Medical", "PostOffice",
     "Motel", "PoliceStation", "FireStation", "Undetermined"),
    ("ResidentialStructure", "ReligiousStructure", "ReligiousStructure_C", "ReligiousStructure_J",
     "ReligiousStructure_B", "ReligiousStructure_M", "ReligiousStructure_H"),
)
PLACE_RANK = {kind: rank for rank, kinds in enumerate(PLACE_KINDS) for kind in kinds}
# Names people use that the county's list lacks, spells differently or has out of date.
EXTRA_PLACES = (
    ("Downtown San Diego", "San Diego", 32.7157, -117.1611),
    ("San Diego International Airport", "San Diego", 32.7320, -117.1975),
    ("Snapdragon Stadium", "San Diego", 32.7844, -117.1229),
    ("UTC, Westfield", "San Diego", 32.8706, -117.2106),
    ("San Diego State University (SDSU)", "San Diego", 32.7757, -117.0719),
    ("UC San Diego (UCSD)", "San Diego", 32.8801, -117.2340),
    ("Cal State San Marcos (CSUSM)", "San Marcos", 33.1284, -117.1592),
    ("University of San Diego (USD)", "San Diego", 32.7719, -117.1881),
    ("San Ysidro Port of Entry", "San Diego", 32.5430, -117.0295),
    ("Naval Air Station North Island", "Coronado", 32.7010, -117.1930),
    ("MCAS Miramar", "San Diego", 32.8830, -117.1390),
)
OUTSIDE = {"Riverside County", "Imperial County", "Orange County", "Baja California"}
ACRONYMS = {"UCSD", "SDSU", "USD", "UTC", "AMC", "YMCA", "YWCA", "US", "VA", "HQ", "IB", "SD", "SDSD", "MCAS", "MCB", "USA", "IKEA"}


def speed(road):
    """Typical driving speed in meters per second, in ordinary traffic."""
    kind = road["SEGCLASS"]
    if kind in FREEWAY:
        return 64 * MPH
    if kind in RAMP:
        return max(road["SPEED"] or 0, 30) * MPH
    drive = max(road["SPEED"] or 0, 8) * 0.85 * MPH
    return drive / 4 if kind == BASE else drive


def simplify(line, tolerance=6):
    """Drop points that lie within ``tolerance`` meters of the simplified line."""
    keep, stack = {0, len(line) - 1}, [(0, len(line) - 1)]
    while stack:
        first, last = stack.pop()
        worst, at = 0, None
        for i in range(first + 1, last):
            gap = _from_line(line[i], line[first], line[last])
            if gap > worst:
                worst, at = gap, i
        if worst > tolerance:
            keep.add(at)
            stack += [(first, at), (at, last)]
    return [line[i] for i in sorted(keep)]


def _from_line(p, a, b):
    scale = 0.84  # A degree of longitude is this much shorter than one of latitude here.
    ax, ay, bx, by, px, py = a[1] * scale, a[0], b[1] * scale, b[0], p[1] * scale, p[0]
    length = (bx - ax) ** 2 + (by - ay) ** 2
    share = max(0, min(1, ((px - ax) * (bx - ax) + (py - ay) * (by - ay)) / length)) if length else 0
    return meters(p, (ay + share * (by - ay), (ax + share * (bx - ax)) / scale))


def junctions(roads):
    """Return a function giving the junctions at both ends of a road.

    Roads meet where they share a position and a level, so a bridge does not join
    the road below. The source's own node numbers repeat in different places.
    Level 9 means "not recorded": it joins level 1 except where a freeway passes.
    """
    def ends(road, line):
        return [
            (tuple(round(axis, 5) for axis in point), level)
            for point, level in ((line[0], road["F_LEVEL"]), (line[-1], road["T_LEVEL"]))
        ]

    fast = defaultdict(set)
    for road, line in roads:
        for end in ends(road, line):
            fast[end].add(road["SEGCLASS"] in FREEWAY | RAMP)

    def joined(road, line):
        return [
            (spot, 1) if level not in (1, 2, 3, 4) and fast[spot, level] == fast.get((spot, 1), fast[spot, level])
            else (spot, level)
            for spot, level in ends(road, line)
        ]
    return joined


def main_network(edges):
    """Return the junctions that can reach, and be reached from, the county's roads."""
    ahead, behind = defaultdict(list), defaultdict(list)
    for a, b, *_ in edges:
        ahead[a].append(b)
        behind[b].append(a)

    def reach(start, links):
        seen, stack = {start}, [start]
        while stack:
            for node in links[stack.pop()]:
                if node not in seen:
                    seen.add(node)
                    stack.append(node)
        return seen
    start = Counter(a for a, _, _, _, road in edges if road["SEGCLASS"] in FREEWAY).most_common(1)[0][0]
    return reach(start, ahead) & reach(start, behind)


def build_roads(conn, features):
    roads = []
    for feature in features:
        road, line = feature["properties"], (feature["geometry"] or {}).get("coordinates")
        if not line or road["SEGCLASS"] in CLOSED or "HOV" in (road["RD30FULL"] or ""):
            continue
        roads.append((road, simplify([(lat, lon) for lon, lat, *_ in line])))
    junction = junctions(roads)
    degree = Counter(end for road, line in roads for end in junction(road, line))
    merges = {junction(road, line)[0] for road, line in roads if road["SEGCLASS"] in FREEWAY}

    edges, names, rows, position = [], {}, [], {}
    for number, (road, line) in enumerate(roads):
        a, b = junction(road, line)
        position[a], position[b] = line[0], line[-1]
        length = sum(map(meters, line, line[1:]))
        surface = road["SEGCLASS"] not in FREEWAY | RAMP
        for start, end, way, against in ((a, b, number, "T"), (b, a, ~number, "F")):
            if road["ONEWAY"] != against:
                wait = SIGNAL_SECONDS if surface and degree[end] > 2 else 0
                if road["SEGCLASS"] in RAMP and end in merges:
                    wait = MERGE_SECONDS
                edges.append((start, end, length / speed(road) + wait, way, road))
        key = "" if road["SEGCLASS"] in RAMP or "RAMP" in (road["RD30FULL"] or "") else street_key(road["RD30FULL"])
        path = array("i", [round(axis * 1e6) for point in line for axis in point])
        rows.append((number, names.setdefault(key, len(names)), round(length), path.tobytes()))

    network = main_network(edges)
    edges = [edge for edge in edges if edge[0] in network and edge[1] in network]
    used = {edge[3] if edge[3] >= 0 else ~edge[3] for edge in edges}
    # Junctions in latitude order make "nearest road" a short search.
    order = {node: i for i, node in enumerate(sorted(network, key=lambda node: position[node]))}
    edges.sort(key=lambda edge: order[edge[0]])
    local = {node for a, b, _, _, road in edges if road["SEGCLASS"] not in FREEWAY | RAMP for node in (a, b)}

    first = array("i", [0] * (len(order) + 1))
    for edge in edges:
        first[order[edge[0]] + 1] += 1
    for i in range(len(order)):
        first[i + 1] += first[i]
    graph = {
        "lat": array("i", [round(position[node][0] * 1e6) for node in order]),
        "lon": array("i", [round(position[node][1] * 1e6) for node in order]),
        "local": array("b", [node in local for node in order]),
        "first": first,
        "target": array("i", [order[edge[1]] for edge in edges]),
        "seconds": array("f", [edge[2] for edge in edges]),
        "road": array("i", [edge[3] for edge in edges]),
    }
    conn.executemany("INSERT INTO graph VALUES (?, ?)", ((k, v.tobytes()) for k, v in graph.items()))
    conn.executemany("INSERT INTO road VALUES (?, ?, ?, ?)", (row for row in rows if row[0] in used))
    conn.executemany("INSERT INTO name VALUES (?, ?)", ((i, key) for key, i in names.items()))
    print(f"{len(order)} junctions, {len(edges)} directed roads")


def layer(name):
    """Download every feature of one SanGIS layer as (attributes, geometry)."""
    found, more = [], True
    while more:
        query = urllib.parse.urlencode({
            "where": "1=1", "outFields": "*", "outSR": 4326, "geometryPrecision": 6, "f": "json",
            "orderByFields": "objectid", "resultOffset": len(found), "resultRecordCount": 2000,
        })
        with urllib.request.urlopen(LAYERS_URL.format(name) + query, timeout=120) as response:
            page = json.load(response)
        found += [(feature["attributes"], feature.get("geometry") or {}) for feature in page["features"]]
        more = page.get("exceededTransferLimit") and page["features"]
    return found


def tidy(name):
    """Names come in every case; show "SHARP MEMORIAL HOSPITAL" as a title."""
    name = re.sub(r"\s+", " ", name or "").strip()
    if name != name.upper() or len(name) < 5:
        return name
    return re.sub(r"[A-Z][A-Z']*", lambda word: word[0] if word[0] in ACRONYMS else word[0].capitalize(), name)


# The county's list shortens what a place is: "Pacific Beach CP", "Hoover HS".
SHORT_FORMS = {
    "Park": {"CP": "Community Park", "NP": "Neighborhood Park", "MP": "Mini Park"},
    "School": {"Elem": "Elementary School", "Mid": "Middle School", "Jr HS": "Junior High School", "HS": "High School"},
}


def spelled_out(name, kind):
    for short, full in SHORT_FORMS.get(kind, {}).items():
        name = re.sub(rf" {short}$", f" {full}", name)
    return name


def center(rings):
    """Return the area centroid (lat, lon) of a polygon's largest ring."""
    def twice_area(ring):
        return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, ring[1:]))
    ring = max(rings, key=lambda ring: abs(twice_area(ring)))
    x0, y0 = ring[0]
    ring = [(x - x0, y - y0) for x, y in ring]
    area = twice_area(ring) * 3
    x = sum((a[0] + b[0]) * (a[0] * b[1] - b[0] * a[1]) for a, b in zip(ring, ring[1:])) / area
    y = sum((a[1] + b[1]) * (a[0] * b[1] - b[0] * a[1]) for a, b in zip(ring, ring[1:])) / area
    return y + y0, x + x0


def build_places(conn, places, communities, zips):
    zip_names = {area["zip"]: area["community"] for area, _ in zips if area["zip"]}
    conn.executemany("INSERT INTO zip VALUES (?, ?)", zip_names.items())

    rows = [(name, area, lat, lon, 0) for name, area, lat, lon in EXTRA_PLACES]
    for area, shape in communities:
        spots = [(lat, lon) for lon, lat in shape.get("points", ())]
        if spots and area["community"]:
            rows += [(area["community"], "", *spot, 0) for spot in spots]
    for area, shape in zips:
        if shape.get("rings") and area["zip"]:
            rows.append((f"{area['zip']} {area['community']}", "", *center(shape["rings"]), 0))
    for place, spot in places:
        rank, name = PLACE_RANK.get(place["type"]), spelled_out(tidy(place["name"]), place["type"])
        # Canyons and other open space have no address to drive to.
        if place["type"] == "Park" and name.endswith(" OS"):
            continue
        if rank is None or len(name) < 3 or not spot or place["citynm"] in OUTSIDE or re.search(r"historical|^over ", name, re.IGNORECASE):
            continue
        # "8464 Miramar Rd" is an address, which the street index answers better.
        if re.match(r"\d[\d-]* +\S+", name) and rank > 2:
            continue
        city = zip_names.get(place["zipcode"]) or tidy(place["citynm"])
        rows.append((name, "" if city == name or rank == 0 else city, spot["y"], spot["x"], rank))

    # The list repeats places within and across layers; keep the best of each.
    rows.sort(key=lambda row: (row[4], row[0] != row[0].title(), row[0]))
    kept = defaultdict(list)
    for name, area, lat, lon, rank in rows:
        twins = kept[plain(name)]
        # A landmark often repeats next door, and a town's name at several points in it.
        limit = 15_000 if rank == 0 else 2_500
        if rank and any(twin[4] == 0 for twin in twins):
            continue
        if all(meters((lat, lon), (twin[2], twin[3])) > limit for twin in twins):
            twins.append((name, area, lat, lon, rank))
    final = [row for twins in kept.values() for row in twins]
    conn.executemany("INSERT INTO place VALUES (?, ?, ?, ?, ?, ?)", (
        (plain(name), name, area, round(lat, 6), round(lon, 6), rank) for name, area, lat, lon, rank in final
    ))
    print(f"{len(final)} places, {len(zip_names)} ZIP codes")


def build(geojson_path, layers, path=ROUTES_FILE):
    with open(geojson_path, encoding="utf-8") as source:
        features = json.load(source)["features"]
    if len(features) < MIN_SEGMENTS:
        raise SystemExit(f"Only {len(features)} road segments; keeping the existing map.")
    partial = f"{path}.partial"
    if os.path.exists(partial):
        os.remove(partial)
    with closing(sqlite3.connect(partial)) as conn:
        conn.executescript("""
            CREATE TABLE graph (part TEXT PRIMARY KEY, data BLOB);
            CREATE TABLE name (id INTEGER PRIMARY KEY, key TEXT);
            CREATE TABLE road (id INTEGER PRIMARY KEY, name INTEGER, meters INTEGER, path BLOB);
            CREATE TABLE place (search TEXT, name TEXT, area TEXT, lat REAL, lon REAL, rank INTEGER);
            CREATE TABLE zip (zip INTEGER PRIMARY KEY, name TEXT);
        """)
        build_roads(conn, features)
        build_places(conn, *layers)
        conn.commit()
        conn.execute("VACUUM")
    os.replace(partial, path)
    print(f"{os.path.getsize(path) / 1e6:.1f} MB: {path}")


def main():
    layers = [layer(name) for name in ("Places", "Community_Points", "Zipcodes")]
    if len(sys.argv) > 1:
        build(sys.argv[1], layers)
        return
    with tempfile.NamedTemporaryFile(suffix=".geojson") as download:
        with urllib.request.urlopen(SOURCE_URL, timeout=120) as response:
            shutil.copyfileobj(response, download)
        download.flush()
        build(download.name, layers)


if __name__ == "__main__":
    main()
