"""Place San Diego County addresses and corners from the official road map.

Dispatch feeds name streets exactly as SanGIS does, so a local index answers
without a network call and never confuses same-named streets in other cities.
``scripts/build_street_index.py`` builds the index from public-domain data.
"""

import itertools
import math
import os
import re
import sqlite3
from contextlib import closing
from functools import lru_cache

INDEX_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "streets.db")

# Matches further apart than this are different places, not one.
SAME_PLACE_METERS = 400
# A street and the freeway above it share no junction; this close counts as crossing.
CROSSING_METERS = 120
# Longest believable stretch between the two cross streets of one dispatch.
BETWEEN_METERS = 3000
# A street this short, or a loop road's two corners this close, still makes a
# useful pin, but only an approximate one.
ROUGH_METERS = 1500
# Missing house numbers leave gaps in the map's ranges; look this far past them.
NUMBER_GAP = 200
# San Diego repeats street names south of here. Dispatch marks that copy "(SB)".
SOUTH_BAY_LATITUDE = 32.62

_COORDINATES = re.compile(r"(3[23]\.\d+)\s*,\s*(-11[67]\.\d+)")
_SOUTH_BAY = re.compile(r"\(SB\)|(?<=\w) SB(?= (?:ST|AVE|WAY|DR|RD|PL|CT)\b)", re.IGNORECASE)
_UNMAPPED = {"PRIVATE RD", "PRIVATE DRWY", "ALLEY", "DEAD END"}

_WORDS = {
    "STREET": "ST", "AVENUE": "AVE", "AV": "AVE", "BOULEVARD": "BLVD", "PARKWAY": "PKY",
    "PKWY": "PKY", "DRIVE": "DR", "ROAD": "RD", "LANE": "LN", "COURT": "CT", "PLACE": "PL",
    "CIRCLE": "CIR", "TERRACE": "TER", "TERR": "TER", "WY": "WAY", "HIGHWAY": "HWY",
    "TRAIL": "TRL", "POINT": "PT", "PLAZA": "PLZ", "DRIVEWAY": "DRWY", "COVE": "CV",
    "NORTH": "N", "SOUTH": "S", "EAST": "E", "WEST": "W",
}
_FREEWAY = re.compile(r"(?:I|INTERSTATE|SR|STATE ROUTE|HWY|STATE HWY)[ -]?(\d+)\b(.*)")
_DIRECTION_FIRST = re.compile(r"([NSEW]B) (?:I-?|SR-?)?\s?(\d+)")

# Sheriff communities: the road map's jurisdiction code for a city, or ZIP codes
# for unincorporated places, which the map files under the county as a whole.
COMMUNITIES = {
    "SAN DIEGO": "SD", "VISTA": "VS", "SAN MARCOS": "SM", "ENCINITAS": "EN", "SANTEE": "ST",
    "LEMON GROVE": "LG", "POWAY": "PW", "IMPERIAL BEACH": "IB", "SOLANA BEACH": "SO",
    "DEL MAR": "DM", "EL CAJON": "EC", "OCEANSIDE": "OC", "ESCONDIDO": "ES",
    "CHULA VISTA": "CV", "LA MESA": "LM", "CARLSBAD": "CB", "NATIONAL CITY": "NC",
    "CORONADO": "CO",
    "SPRING VALLEY": (91977, 91978), "FALLBROOK": (92028,), "LAKESIDE": (92040,),
    "EL CAJON UNINC": (92019, 92020, 92021), "RAMONA": (92065,),
    "ESCONDIDO UNINC": (92025, 92026, 92027, 92029), "VISTA UNINC": (92081, 92083, 92084),
    "VALLEY CENTER": (92082,), "RANCHO SANTA FE": (92067, 92091), "ALPINE": (91901,),
    "BONITA": (91902,), "LA MESA UNINC": (91941, 91942), "4S RANCH": (92127,),
    "SAN MARCOS UNINC": (92069, 92078), "BONSALL": (92003,), "JAMUL": (91935,),
    "BORREGO SPRINGS": (92004,), "JULIAN": (92036,), "PAUMA VALLEY": (92061,),
    "CAMPO": (91906,), "PALA": (92059,), "BOULEVARD": (91905,), "LINCOLN ACRES": (91950,),
    "DESCANSO": (91916,), "WARNER SPRINGS": (92086,), "PINE VALLEY": (91962,),
    "DULZURA": (91917,), "OTAY": (92154,), "TECATE": (91980,), "RANCHITA": (92066,),
    "POWAY UNINC": (92064,), "JACUMBA": (91934,), "PALOMAR MOUNTAIN": (92060,),
    "SANTA YSABEL": (92070,), "CAMP PENDLETON": (92055,),
}


def street_key(name):
    """Return one spelling for the ways feeds and the road map write a street."""
    name = re.sub(r"\([^)]*\)", " ", _SOUTH_BAY.sub("", name or "").upper()).replace(".", "")
    name = re.sub(r"\s+", " ", name).strip()
    flipped = _DIRECTION_FIRST.fullmatch(name)
    if flipped:
        return f"FWY {flipped[2]} {flipped[1]}"
    freeway = _FREEWAY.fullmatch(name)
    if freeway:
        return re.sub(r"\s+", " ", f"FWY {freeway[1]} {freeway[2].replace(' HOV', '')}").strip()
    words = [_WORDS.get(word, word) for word in re.sub(r"\b0+(?=\d)", "", name).split()]
    # SDPD repeats the direction: "W ASH ST W".
    if len(words) > 2 and words[0] == words[-1] and words[0] in "NSEW":
        words.pop()
    return " ".join(words)


def meters(a, b):
    """Distance between two (lat, lon) points; flat-earth is exact enough in one county."""
    north = (a[0] - b[0]) * 111_200
    east = (a[1] - b[1]) * 111_200 * math.cos(math.radians((a[0] + b[0]) / 2))
    return math.hypot(north, east)


def _middle(points):
    return tuple(sum(axis) / len(points) for axis in zip(*points))


def _one_place(points, limit=SAME_PLACE_METERS):
    """Return the central point, or None when the points are different places."""
    if not points:
        return None
    middle = _middle(points)
    if max(meters(point, middle) for point in points) > limit:
        return None
    return min(points, key=lambda point: meters(point, middle))


class _Segment:
    def __init__(self, row):
        (self.low, self.high, self.left, self.right, self.left_zip, self.right_zip,
         self.start_node, self.end_node, *path) = row
        self.start, self.middle, self.end = [
            (path[i] / 1e6, path[i + 1] / 1e6) for i in (0, 2, 4)
        ]

    def within(self, area):
        if area is None:
            return True
        if area in ("SD", "SB"):
            south = self.middle[0] < SOUTH_BAY_LATITUDE
            return "SD" in (self.left, self.right) and south == (area == "SB")
        if isinstance(area, str):
            return area in (self.left, self.right)
        return self.left_zip in area or self.right_zip in area

    def at(self, number):
        return self._along((number - self.low) / (self.high - self.low) if self.high > self.low else 0.5)

    def trace(self):
        return [self._along(step / 8) for step in range(9)]

    def _along(self, share):
        a, b = (self.start, self.middle) if share < 0.5 else (self.middle, self.end)
        share = share * 2 % 1 if share < 1 else 1
        return tuple(x + (y - x) * share for x, y in zip(a, b))


class StreetIndex:
    def __init__(self, path=INDEX_FILE):
        self.path = path
        self._street = lru_cache(maxsize=2048)(self._load)

    def _load(self, key):
        with closing(sqlite3.connect(f"file:{self.path}?mode=ro&immutable=1", uri=True)) as conn:
            rows = conn.execute(
                "SELECT low, high, left, right, left_zip, right_zip, start_node, end_node,"
                " lat1, lon1, lat2, lon2, lat3, lon3 FROM segment"
                " WHERE street = (SELECT id FROM street WHERE key = ?)", (key,),
            ).fetchall()
        return [_Segment(row) for row in rows]

    # What people type is rarely a whole name, so these return every reading of it.

    def streets_like(self, text, limit=12):
        """Return the street names that ``text`` is, or is the beginning of."""
        key = street_key(text)
        if len(key) < 2:
            return []
        with closing(sqlite3.connect(f"file:{self.path}?mode=ro&immutable=1", uri=True)) as conn:
            rows = conn.execute(
                " UNION ".join(["SELECT key FROM street WHERE key >= ? AND key < ?"] * 5),
                [bound for side in ("", "N ", "S ", "E ", "W ") for bound in (side + key, side + key + "~")],
            ).fetchall()
        # The exact name first, then the shortest completions.
        found = [name for (name,) in rows if name not in _UNMAPPED]
        bare = {name: re.sub(r"^[NSEW] (?=\S+ \S)", "", name) for name in found}
        return sorted(found, key=lambda name: (bare[name] != key, len(bare[name]), name))[:limit]

    def addresses(self, number, street):
        """Return {ZIP code: point} for a house number, one per town that has it."""
        best = {}
        for seg in self._street(street):
            gap = max(seg.low - number, number - seg.high, 0)
            if not seg.high or gap > NUMBER_GAP:
                continue
            for area in {seg.left_zip, seg.right_zip} - {0, None}:
                if area not in best or gap < best[area][0]:
                    best[area] = (gap, seg.at(min(max(number, seg.low), seg.high)))
        exact = {area: point for area, (gap, point) in best.items() if gap == 0}
        return exact or {area: point for area, (_, point) in best.items()}

    def corners(self, first, second):
        """Return {ZIP code: point} for each place where two streets meet."""
        found = {}
        for point, segments in self._corners(self._street(first), self._street(second)):
            found.setdefault(segments[0].left_zip or segments[0].right_zip, point)
        return found

    def stretches(self, street):
        """Return {ZIP code: point} near the middle of a street in each town it crosses."""
        towns = {}
        for seg in self._street(street):
            towns.setdefault(seg.left_zip or seg.right_zip, []).append(seg.middle)
        return {
            area: min(points, key=lambda point: meters(point, _middle(points)))
            for area, points in towns.items() if area
        }

    def _segments(self, name, any_side=False):
        """Return a street's segments; ``any_side`` adds "N MAIN ST" to "MAIN ST"."""
        key = street_key(name)
        if not any_side or key.startswith("FWY"):
            return self._street(key)
        base = re.sub(r"^[NSEW] (?=\S+ \S)", "", key)
        return [seg for side in ("", "N ", "S ", "E ", "W ") for seg in self._street(side + base)]

    def locate(self, place, community=None):
        """Return (lat, lon, precision), or None unless the spot is unambiguous."""
        coordinates = _COORDINATES.search(place)
        if coordinates:
            return float(coordinates[1]), float(coordinates[2]), "street"
        if not os.path.exists(self.path):
            return None
        area = COMMUNITIES.get((community or "").upper())
        # Look in the reported area first, and county-wide only when that fails.
        areas = (area, None) if area else (None,)
        if area == "SD":
            areas = ("SB", None) if _SOUTH_BAY.search(place) else ("SD", "SB", None)
        parts = [part.strip() for part in re.split(r"\s+and\s+|\s*[&/]\s*", place.strip(), flags=re.IGNORECASE)]
        numbered = re.match(r"(\d+)(?:\s*-\s*\d+)?\s+(?:BLOCK\s+(?:OF\s+)?)?(\S.*)", parts[0], re.IGNORECASE)
        if numbered and not self._segments(parts[0]):
            spot = self._block(int(numbered[1]), numbered[2], areas)
            if spot:
                return (*spot, "street")
            parts[0] = numbered[2]
        parts = [part for part in parts if street_key(part) not in _UNMAPPED]
        if len(parts) > 1:
            spot = self._between(parts[0], parts[1:3], areas)
            if spot:
                return spot
        for part in () if numbered else parts:
            spot = self._whole_street(part, areas)
            if spot:
                return (*spot, "approximate")
        return None

    def _block(self, number, street, areas):
        # "3900" stands for the whole 3900 block, so aim for its middle.
        last = number + 99 if number % 100 == 0 else number
        target = (number + last) / 2

        def gap(seg):
            return max(seg.low - target, target - seg.high, 0)

        for area, any_side in itertools.product(areas, (False, True)):
            near = [
                s for s in self._segments(street, any_side)
                if s.high and s.within(area) and gap(s) <= NUMBER_GAP
            ]
            if near:
                best = min(map(gap, near))
                return _one_place([
                    s.at(min(max(target, s.low), s.high)) for s in near if gap(s) == best
                ])
        return None

    def _corners(self, first, second):
        """Return [(point, segments)] wherever two streets meet."""
        def ends(segments):
            nodes = {}
            for seg in segments:
                nodes.setdefault(seg.start_node, (seg.start, []))[1].append(seg)
                nodes.setdefault(seg.end_node, (seg.end, []))[1].append(seg)
            return nodes

        ours, theirs = ends(first), ends(second)
        shared = ours.keys() & theirs.keys()
        if shared:
            return [(ours[node][0], ours[node][1] + theirs[node][1]) for node in shared]
        found = []
        for a in first:
            for b in second:
                if abs(a.middle[0] - b.middle[0]) > 0.02 or abs(a.middle[1] - b.middle[1]) > 0.02:
                    continue
                gap, p, q = min(
                    (meters(p, q), p, q)
                    for p in a.trace() for q in b.trace()
                )
                if gap <= CROSSING_METERS:
                    found.append((gap, ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2), [a, b]))
        closest = min((gap for gap, *_ in found), default=0)
        return [(point, segs) for gap, point, segs in found if gap <= closest + 30]

    def _between(self, street, crosses, areas):
        """Place "on this street, at or between these cross streets"."""
        corners = []
        for area, any_side in itertools.product(areas, (False, True)):
            main = [s for s in self._segments(street, any_side) if s.within(area)]
            corners = [self._corners(main, self._segments(cross, any_side)) for cross in crosses]
            corners = [options for options in corners if options]
            if corners:
                break
        if not corners:
            return None
        if len(corners) == 2:
            a, b = min(
                ((p[0], q[0]) for p, q in itertools.product(*corners)), key=lambda pair: meters(*pair)
            )
            if meters(a, b) <= BETWEEN_METERS:
                middle = _middle([a, b])
                return (*min((s.middle for s in main), key=lambda point: meters(point, middle)), "intersection")
        points = [point for point, _ in corners[0]]
        spot = _one_place(points)
        if spot:
            return (*spot, "intersection")
        return (*_middle(points), "approximate") if _one_place(points, ROUGH_METERS / 2) else None

    def _whole_street(self, street, areas):
        for area, any_side in itertools.product(areas, (False, True)):
            segments = [s for s in self._segments(street, any_side) if s.within(area)]
            if segments:
                return _one_place([s.middle for s in segments], ROUGH_METERS)
        return None
