"""Find a driving route inside San Diego County and the incidents that affect it.

Everything runs on local files, so nobody's home or work address is sent to a
mapping service. ``scripts/build_route_map.py`` builds the data file.
"""

import heapq
import math
import os
import re
import sqlite3
from array import array
from bisect import bisect_left
from contextlib import closing
from functools import cached_property, lru_cache

from .street_index import StreetIndex, meters, street_key

ROUTES_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "routes.db")

MAX_ROUTES = 3
SEARCHES = 5
TOP_SPEED = 30  # Meters per second, above every road's: keeps the search exact.
SNAP_METERS = 1500
# An alternative must be a real choice: not much slower, and mostly other roads.
SLOWER_LIMIT = 1.3
SHARED_LIMIT = 0.75
REUSE_PENALTY = 1.7

# Freeway reports name a ramp or crossing, and the pin can sit well along the road.
FREEWAY_METERS = 800
# The same street by name counts this far from the route, any other street only if
# the report is practically on it.
STREET_METERS = 250
CROSSING_METERS = 40

_INTERSTATES = {"5", "8", "15", "805"}
_ROAD_EVENT = re.compile(
    r"accident|collision|crash|traffic|hazard|signal|hit.?(?:and|&)?.?run|sig ?alert|wrong way"
    r"|(?:car|vehicle|structure|vegetation|pole) (?:fire|rescue|vs)|^structure|vegetation|fuel|spill"
    r"|wires? down|flood|^tree$|disabled motorist|clos(?:ure|ed)|hydrant|leak broken|explosion|throwing object",
    re.IGNORECASE,
)
# Written up afterwards or handled at the curb: nothing is in the road.
_AFTERWARDS = re.compile(r"\breport\b|\bR\d+ -|traffic stop|pursuit|information", re.IGNORECASE)
_OFF_ROAD_CHP = re.compile(r"missing|abducted|aircraft", re.IGNORECASE)


def plain(text):
    """Lower-case words only, so "Scripps - La Jolla" and "scripps la jolla" agree."""
    return " ".join(re.findall(r"[a-z0-9]+", re.sub(r"['’.]", "", (text or "").lower())))


@lru_cache(maxsize=2048)
def is_road_event(source, kind):
    """Say whether this type of report can slow a driver down."""
    if source == "CHP":
        return not _OFF_ROAD_CHP.search(kind or "")
    return bool(_ROAD_EVENT.search(kind or "")) and not _AFTERWARDS.search(kind or "")


def freeway_of(key):
    """Return (number, direction letter or "") for a freeway key, else None."""
    match = re.fullmatch(r"FWY (\d+)(?: LOCAL BYPASS)?(?: ([NSEW])B?)?", key)
    return (match[1], match[2] or "") if match else None


def road_label(key):
    """Turn a street key into the name drivers use: "FWY 805 NB" is "I-805 N"."""
    freeway = freeway_of(key)
    if freeway:
        return " ".join(filter(None, (f"{'I' if freeway[0] in _INTERSTATES else 'SR'}-{freeway[0]}", freeway[1])))
    key = re.sub(r"^FWY (\d+)", lambda m: f"{'I' if m[1] in _INTERSTATES else 'SR'}-{m[1]}", key).replace("PKY", "PKWY")
    return " ".join(
        word.lower() if re.fullmatch(r"\d+(ST|ND|RD|TH)", word) else word if "-" in word else word.capitalize()
        for word in key.split()
    )


class _Near:
    """Answer "is this point within so many meters of any of these?" quickly."""

    def __init__(self, reach):
        self.reach = reach
        self.lat_step = reach / 111_200
        self.lon_step = reach / 93_000
        self.cells = {}

    def _cell(self, point):
        return int(point[0] // self.lat_step), int(point[1] // self.lon_step)

    def add(self, point):
        self.cells.setdefault(self._cell(point), []).append(point)

    def covers(self, point):
        row, column = self._cell(point)
        return any(
            meters(point, other) <= self.reach
            for i in (row - 1, row, row + 1) for j in (column - 1, column, column + 1)
            for other in self.cells.get((i, j), ())
        )


def _walk(line, step):
    """Yield points along a line no further apart than ``step`` meters."""
    for a, b in zip(line, line[1:]):
        count = max(1, math.ceil(meters(a, b) / step))
        for i in range(count):
            yield a[0] + (b[0] - a[0]) * i / count, a[1] + (b[1] - a[1]) * i / count
    yield line[-1]


class Route:
    """One way to drive, as ``legs`` of (street key, meters, [(lat, lon), ...])."""

    def __init__(self, legs, seconds):
        self.legs = legs
        self.seconds = seconds
        self.meters = sum(length for _, length, _ in legs)

    @cached_property
    def line(self):
        points = [point for _, _, path in self.legs for point in path]
        return [point for i, point in enumerate(points) if i == 0 or point != points[i - 1]]

    @cached_property
    def main_roads(self):
        """The few roads that tell this route from another, in driving order."""
        freeways, streets = {}, {}
        for key, length, _ in self.legs:
            if key:
                roads = freeways if freeway_of(key) else streets
                roads[road_label(key)] = roads.get(road_label(key), 0) + length
        # "SR-76" turns into "SR-76 W" where the road divides; naming it once will do.
        chosen = [
            name for name, length in freeways.items()
            if length >= 1200 and not any(other.startswith(f"{name} ") for other in freeways)
        ]
        return chosen[:5] or [name for name in streets if name in sorted(streets, key=streets.get)[-2:]]

    @cached_property
    def _freeways(self):
        found = {}
        for key, _, path in self.legs:
            freeway = freeway_of(key)
            if freeway:
                near = found.setdefault(freeway, _Near(FREEWAY_METERS))
                for point in _walk(path, 200):
                    near.add(point)
        return found

    @cached_property
    def _streets(self):
        named, touching = {}, _Near(CROSSING_METERS)
        for key, _, path in self.legs:
            if freeway_of(key) or not key:
                continue
            near = named.setdefault(_bare(key), _Near(STREET_METERS))
            for point in _walk(path, 25):
                near.add(point)
                touching.add(point)
        return named, touching

    def affected_by(self, source, kind, location, lat, lon):
        """Say whether a report is about this route, in this direction of travel."""
        if lat is None or lon is None or not is_road_event(source, kind):
            return False
        spot = (lat, lon)
        freeway, keys = _read_location(location or "")
        if freeway:
            return any(
                number == freeway[0] and (not way or not freeway[1] or way == freeway[1]) and near.covers(spot)
                for (number, way), near in self._freeways.items()
            )
        named, touching = self._streets
        return touching.covers(spot) or any(key in named and named[key].covers(spot) for key in keys)


def _bare(key):
    """Drop the side of town: feeds leave the "W" off "W BROADWAY"."""
    return re.sub(r"^[NSEW] (?=\S+ \S)|(?<=\S) [NSEW]$", "", key)


_ON_FREEWAY = re.compile(
    r"(?:0 )?(?:(?:I|SR|HWY|INTERSTATE|STATE ROUTE)[- ]?(\d+)(?: ([NSEW])B?)?|([NSEW])B (?:I-?|SR-?)?(\d+))\b", re.IGNORECASE
)
_BLOCK = re.compile(r"^\d+\s+(?:block\s+(?:of\s+)?)?(?=\S+ \S)", re.IGNORECASE)


@lru_cache(maxsize=4096)
def _read_location(location):
    """Return (freeway or None, street keys) for a report's location.

    The road comes first and what it meets second: "I805 N / Governor No" is on
    the freeway, while "Mira Mesa Blvd & I-15" is on the street above it.
    """
    freeway = _ON_FREEWAY.match(location.strip())
    if freeway:
        return (freeway[1] or freeway[4], (freeway[2] or freeway[3] or "").upper()), ()
    parts = re.split(r"\s+and\s+|\s*[&/@]\s*", _BLOCK.sub("", location), flags=re.IGNORECASE)
    return None, tuple(_bare(street_key(part)) for part in parts if part.strip())


class RouteMap:
    def __init__(self, path=ROUTES_FILE, streets=None):
        self.path = path
        self.streets = streets or StreetIndex()

    def _read(self, query, params=()):
        with closing(sqlite3.connect(f"file:{self.path}?mode=ro&immutable=1", uri=True)) as conn:
            return conn.execute(query, params).fetchall()

    # ── Places ──────────────────────────────────────────────────────────────

    @cached_property
    def _zips(self):
        return dict(self._read("SELECT zip, name FROM zip"))

    def suggest(self, text, limit=6):
        """Return up to ``limit`` places as {name, area, lat, lon}, best first."""
        text = re.sub(r",?\s*\b(?:CA|California|USA)\b\.?(?=\s*,?\s*(?:\d{5})?\s*$)", "", text.strip(), flags=re.IGNORECASE)
        if len(plain(text)) < 2:
            return []
        address = re.match(r"(\d{1,5})\s+(\S.*)", text)
        corner = re.split(r"\s*[&/@]\s*|\s+(?:and|at)\s+", text, maxsplit=1, flags=re.IGNORECASE)
        found = []
        if address:
            found += self._addresses(int(address[1]), address[2], limit)
        elif len(corner) == 2 and all(corner):
            found += self._corners(*corner, limit)
        found += self._places(text, limit)
        if not address and len(corner) == 1 and len(found) < limit:
            found += self._whole_streets(text, limit)
        kept = []
        for place in found:
            # The same spot under two names is one choice.
            if all(
                (place["name"], place["area"]) != (other["name"], other["area"])
                and meters((place["lat"], place["lon"]), (other["lat"], other["lon"])) > 60
                for other in kept
            ):
                kept.append(place)
        return kept[:limit]

    def _town(self, text):
        """Split "123 Main St, Vista" into the street and the ZIP codes of the town."""
        zipped = re.search(r"[\s,]+(\d{5})$", text)
        if zipped and int(zipped[1]) in self._zips:
            return text[:zipped.start()].split(",")[0], {int(zipped[1])}
        for area in sorted(set(self._zips.values()), key=len, reverse=True):
            match = re.search(rf"[\s,]+{re.escape(area)}$", text, re.IGNORECASE)
            if match:
                return text[:match.start()], {code for code, name in self._zips.items() if name == area}
        return text.split(",")[0], None

    def _readings(self, text):
        """Try the whole text as a street first: "Vista" also ends street names."""
        street, zips = self._town(text)
        return [(text, None)] * ("," not in text) + [(street, zips)]

    def _place(self, name, area, point):
        return {"name": name, "area": area, "lat": round(point[0], 5), "lon": round(point[1], 5)}

    def _on_streets(self, spots, zips, name_of):
        """List {ZIP: point} answers, once per town and street."""
        places = []
        for key, found in spots:
            for code in sorted(found):
                if zips is None or code in zips:
                    town = self._zips.get(code, "")
                    places.append(self._place(name_of(key), f"{town} {code}".strip(), found[code]))
        return places

    def _addresses(self, number, text, limit):
        for street, zips in self._readings(text):
            spots = [(key, self.streets.addresses(number, key)) for key in self.streets.streets_like(street)]
            places = self._on_streets(spots, zips, lambda key: f"{number} {road_label(key)}")
            if places:
                return places[:limit]
        return []

    def _corners(self, first, second, limit):
        for street, zips in self._readings(second):
            pairs = [
                ((a, b), self.streets.corners(a, b))
                for a in self.streets.streets_like(first, 5) for b in self.streets.streets_like(street, 5) if a != b
            ]
            places = self._on_streets(pairs, zips, lambda keys: " & ".join(map(road_label, keys)))
            if places:
                return places[:limit]
        return []

    def _whole_streets(self, text, limit):
        for street, zips in self._readings(text):
            keys = [key for key in self.streets.streets_like(street, 4) if not key.startswith("FWY")]
            places = self._on_streets([(key, self.streets.stretches(key)) for key in keys], zips, road_label)
            if places:
                return places[:limit]
        return []

    def _places(self, text, limit):
        query = plain(text)
        words = query.split()[:8]
        where = " AND ".join(["(' ' || search || ' ' || lower(area)) LIKE ?"] * len(words))
        rows = self._read(
            f"SELECT search, name, area, lat, lon, rank FROM place WHERE {where}", [f"% {word}%" for word in words]
        )
        rows.sort(key=lambda row: (
            row[0] != query, row[5] + (0 if row[0].startswith(query) else 1.5), len(row[0]), row[0]
        ))
        return [self._place(name, area, (lat, lon)) for _, name, area, lat, lon, _ in rows[:limit]]

    # ── Routes ──────────────────────────────────────────────────────────────

    @cached_property
    def _graph(self):
        types = {"local": "b", "seconds": "f"}
        graph = {}
        for part, data in self._read("SELECT part, data FROM graph"):
            graph[part] = array(types.get(part, "i"))
            graph[part].frombytes(data)
        return graph

    def _nearest(self, point, count=4):
        """Return {junction: seconds} for the surface roads closest to a point."""
        graph = self._graph
        lat, lon, local = graph["lat"], graph["lon"], graph["local"]
        for reach in (300, SNAP_METERS):
            spread = round(reach / 0.1112)
            found = []
            for node in range(bisect_left(lat, round(point[0] * 1e6) - spread), len(lat)):
                if lat[node] > point[0] * 1e6 + spread:
                    break
                if local[node] and abs(lon[node] - point[1] * 1e6) < spread * 1.2:
                    gap = meters(point, (lat[node] / 1e6, lon[node] / 1e6))
                    if gap <= reach:
                        found.append((gap, node))
            if found:
                return {node: gap / 5 for gap, node in heapq.nsmallest(count, found)}
        return {}

    def _search(self, starts, ends, used):
        """Run A* and return (seconds, [edge, ...]); ``used`` edges cost extra."""
        graph = self._graph
        lat, lon = graph["lat"], graph["lon"]
        first, target, seconds = graph["first"], graph["target"], graph["seconds"]
        goal = next(iter(ends))
        goal_lat, goal_lon = lat[goal], lon[goal]
        north = 0.1112 / TOP_SPEED
        east = north * math.cos(math.radians(goal_lat / 1e6 + 0.5))
        # The goals lie this close together, so aiming at one stays exact for all.
        slack = 2 * SNAP_METERS / TOP_SPEED

        def ahead(node):
            return max(0, math.hypot((lat[node] - goal_lat) * north, (lon[node] - goal_lon) * east) - slack)

        best = dict(starts)
        came = {}
        queue = [(cost + ahead(node), node) for node, cost in starts.items()]
        heapq.heapify(queue)
        done = set()
        finish, finish_cost = None, math.inf
        while queue:
            guess, node = heapq.heappop(queue)
            if guess >= finish_cost:
                break
            if node in done:
                continue
            done.add(node)
            cost = best[node]
            if node in ends and cost + ends[node] < finish_cost:
                finish, finish_cost = node, cost + ends[node]
            for edge in range(first[node], first[node + 1]):
                step = cost + seconds[edge] * (REUSE_PENALTY if edge in used else 1)
                other = target[edge]
                if step < best.get(other, math.inf):
                    best[other] = step
                    came[other] = (node, edge)
                    heapq.heappush(queue, (step + ahead(other), other))
        if finish is None:
            return None
        path, node = [], finish
        while node in came:
            node, edge = came[node]
            path.append(edge)
        return path[::-1]

    def plan(self, start, end):
        """Return up to three routes between two (lat, lon) points, fastest first.

        Each search makes the roads already offered dearer, so the next differs.
        """
        starts, ends = self._nearest(start), self._nearest(end)
        if not starts or not ends or meters(start, end) < 100:
            return ()
        seconds = self._graph["seconds"]
        paths, routes = [], []
        for _ in range(SEARCHES):
            path = self._search(starts, ends, set().union(*paths))
            if not path:
                break
            time = sum(seconds[edge] for edge in path)
            if routes and time > routes[0].seconds * SLOWER_LIMIT:
                break
            shared = max((sum(seconds[e] for e in path if e in other) / time for other in paths), default=0)
            paths.append(set(path))
            if shared <= SHARED_LIMIT:
                route = Route(self._legs(path), time)
                # Two ways that read the same are no choice at all.
                if all(route.main_roads != other.main_roads for other in routes):
                    routes.append(route)
            if len(routes) == MAX_ROUTES:
                break
        return tuple(routes)

    def _legs(self, path):
        ways = [self._graph["road"][edge] for edge in path]
        ids = {way if way >= 0 else ~way for way in ways}
        roads = {}
        for chunk in _chunks(sorted(ids), 500):
            for number, key, length, data in self._read(
                "SELECT road.id, name.key, road.meters, road.path FROM road JOIN name ON name.id = road.name"
                f" WHERE road.id IN ({','.join('?' * len(chunk))})", chunk,
            ):
                flat = array("i")
                flat.frombytes(data)
                roads[number] = (key, length, [(a / 1e6, b / 1e6) for a, b in zip(flat[::2], flat[1::2])])
        legs = []
        for way in ways:
            key, length, line = roads[way if way >= 0 else ~way]
            line = line if way >= 0 else line[::-1]
            if legs and legs[-1][0] == key:
                legs[-1][1] += length
                legs[-1][2].extend(line[1:])
            else:
                legs.append([key, length, list(line)])
        return [tuple(leg) for leg in legs]


def _chunks(items, size):
    return [items[i:i + size] for i in range(0, len(items), size)]


route_map = RouteMap()
