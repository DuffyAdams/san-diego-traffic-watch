import os
import tempfile
import unittest
from datetime import timedelta
from unittest.mock import patch

from backend import db, routes
from backend.commute import is_road_event, road_label, route_map
from backend.config import now_pst
from backend.sqlite_utils import sqlite_connection
from backend.street_index import meters

CHULA_VISTA = (32.64006, -117.08421)
UC_SAN_DIEGO = (32.8749, -117.23447)
PACIFIC_BEACH = (32.79984, -117.23504)
DOWNTOWN = (32.7157, -117.1611)


class PlaceTests(unittest.TestCase):
    def first(self, text):
        found = route_map.suggest(text)
        self.assertTrue(found, text)
        return found[0]

    def assertNear(self, text, point, within=600):
        place = self.first(text)
        self.assertLess(meters((place["lat"], place["lon"]), point), within, place)

    def test_places_people_name(self):
        for text, point in (
            ("petco park", (32.7076, -117.1570)),
            ("Petco P", (32.7076, -117.1570)),
            ("ucsd", (32.8785, -117.2359)),
            ("airport", (32.7338, -117.1933)),
            ("fashion valley", (32.7675, -117.1665)),
            ("3225 n harbor dr", (32.7300, -117.1920)),
            ("500 broadway el cajon", (32.8077, -116.9567)),
            ("500 Broadway, El Cajon, CA 92021", (32.8077, -116.9567)),
            ("garnet & ingraham", (32.7998, -117.2409)),
        ):
            self.assertNear(text, point)
        self.assertNear("92103", (32.7473, -117.1671), 2000)

    def test_same_address_in_several_towns_is_a_choice(self):
        towns = {place["area"] for place in route_map.suggest("1200 main st")}
        self.assertGreater(len(towns), 1)

    def test_nonsense_finds_nothing(self):
        for text in ("", "a", "99999 nowhere at all", "%%%", "_____"):
            self.assertEqual(route_map.suggest(text), [], text)


class RouteTests(unittest.TestCase):
    def test_routes_use_the_freeways_drivers_use(self):
        options = [route.main_roads for route in route_map.plan(CHULA_VISTA, UC_SAN_DIEGO)]
        self.assertIn(["I-805 N"], options)
        self.assertIn(["I-5 N"], options)
        back = [route.main_roads for route in route_map.plan(UC_SAN_DIEGO, CHULA_VISTA)]
        self.assertIn(["I-805 S"], back)

    def test_a_route_is_one_unbroken_line_between_the_places(self):
        for route in route_map.plan((33.1959, -117.3795), DOWNTOWN):
            gaps = [meters(a[2][-1], b[2][0]) for a, b in zip(route.legs, route.legs[1:])]
            self.assertLess(max(gaps), 1)
            self.assertLess(meters(route.line[0], (33.1959, -117.3795)), 500)
            self.assertLess(meters(route.line[-1], DOWNTOWN), 500)
            self.assertAlmostEqual(route.meters / 1609, 38, delta=3)

    def test_nowhere_to_go(self):
        self.assertEqual(route_map.plan(DOWNTOWN, DOWNTOWN), ())
        self.assertEqual(route_map.plan(DOWNTOWN, (32.70, -117.60)), ())

    def test_labels(self):
        self.assertEqual(road_label("FWY 805 NB"), "I-805 N")
        self.assertEqual(road_label("FWY 67"), "SR-67")
        self.assertEqual(road_label("TORREY PINES RD"), "Torrey Pines Rd")
        self.assertEqual(road_label("W 3RD AVE"), "W 3rd Ave")


class MatchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.north = next(r for r in route_map.plan(CHULA_VISTA, UC_SAN_DIEGO) if r.main_roads == ["I-805 N"])
        cls.beach = route_map.plan(PACIFIC_BEACH, DOWNTOWN)[0]

    def affects(self, route, location, spot, source="CHP", kind="Traffic Collision"):
        return route.affected_by(source, kind, location, *spot)

    def test_direction_of_travel(self):
        governor = (32.861503, -117.186839)
        self.assertTrue(self.affects(self.north, "I805 N / Governor No", governor))
        self.assertTrue(self.affects(self.north, "NB 805 & GOVERNOR DR", governor, "SDPD", "NO DETAIL ACCIDENT"))
        self.assertTrue(self.affects(self.north, "I805 N Sr52 W Con / I805 N", governor))
        self.assertFalse(self.affects(self.north, "I805 S / Governor No", governor))
        self.assertTrue(self.affects(self.north, "I805 / Governor Dr", governor))

    def test_a_crossing_road_is_not_the_route(self):
        self.assertFalse(self.affects(self.north, "I8 E / I805", (32.7707, -117.1330)))
        self.assertFalse(self.affects(
            self.north, "GOVERNOR DR & I-805", (32.861503, -117.186839), "SDPD", "NO DETAIL ACCIDENT"))

    def test_the_same_freeway_far_from_the_route(self):
        self.assertFalse(self.affects(self.beach, "I5 S / Palomar St Ofr", (32.6030, -117.0870)))
        self.assertTrue(self.affects(self.beach, "I5 S / Old Town No", (32.7560, -117.2010)))

    def test_streets_match_by_name_or_by_being_on_the_route(self):
        key, _, path = max((leg for leg in self.beach.legs if leg[0] and not leg[0].startswith("FWY")), key=lambda leg: leg[1])
        spot = path[len(path) // 2]
        beside = (spot[0] + 0.0012, spot[1])
        self.assertTrue(self.affects(self.beach, "OTHER ST & ELSEWHERE AVE", spot, "SDPD", "MISD HIT/RUN"))
        self.assertTrue(self.affects(self.beach, f"1200 {key}", beside, "SDPD", "MISD HIT/RUN"))
        self.assertFalse(self.affects(self.beach, "OTHER ST", (spot[0] + 0.004, spot[1]), "SDPD", "MISD HIT/RUN"))

    def test_only_reports_that_slow_traffic(self):
        for source, kind in (
            ("CHP", "Traffic Hazard"), ("CHP", "SIG Alert"), ("CHP", "Construction"), ("SDPD", "NO DETAIL ACCIDENT"),
            ("SDPD", "MISD HIT/RUN"), ("SDPD", "SIGNALS OUT OF ORDER"), ("SDSO", "1182 - VEHICLE ACCIDENT - NON INJURY"),
            ("SDSO", "11-82 ACCIDENT NON-INJURY"), ("SDFD", "Vehicle Fire Freeway"), ("SDFD", "Traffic Accident (L1)"),
            ("SDFD", "Vegetation Fire"),
        ):
            self.assertTrue(is_road_event(source, kind), kind)
        for source, kind in (
            ("CHP", "Missing Elderly"), ("SDPD", "DISTURBING PEACE"), ("SDPD", "HIT AND RUN REPORT"),
            ("SDPD", "TRAFFIC STOP FROM THE MOBILE COMPUTER"), ("SDSO", "R1182 - REPORT - VEHICLE ACCIDENT - NON INJURY"),
            ("SDFD", "Medical"), ("SDFD", "Ringing Alarm"), ("SDFD", ""), ("SDFD", None),
        ):
            self.assertFalse(is_road_event(source, kind), kind)

    def test_missing_position(self):
        self.assertFalse(self.north.affected_by("CHP", "Traffic Hazard", "I805 N", None, None))


class CommuteApiTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = os.path.join(folder.name, "traffic.db")
        for module in (db, routes):
            patcher = patch.object(module, "DB_FILE", self.path)
            patcher.start()
            self.addCleanup(patcher.stop)
        patcher = patch.object(routes, "_record_api_event")
        patcher.start()
        self.addCleanup(patcher.stop)
        db.init_db(self.path)
        routes._clear_response_cache()
        routes._rate_limiter._hits.clear()
        self.client = routes.app.test_client()
        self.commute = "{},{};{},{};I-805 N".format(*CHULA_VISTA, *UC_SAN_DIEGO)

    def add(self, number, location, hours_ago=1, active=1, kind="Traffic Collision"):
        when = (now_pst() - timedelta(hours=hours_ago)).strftime("%Y-%m-%d %H:%M:%S")
        with sqlite_connection(self.path) as conn:
            conn.execute(
                "INSERT INTO incidents (incident_no, date, timestamp, location, type, details, latitude, longitude,"
                " active, source) VALUES (?, ?, ?, ?, ?, '[]', 32.861503, -117.186839, ?, 'CHP')",
                (number, when[:10], when, location, kind, active),
            )
            conn.commit()

    def feed(self, commute=None, query=""):
        response = self.client.get(f"/api/incidents{query}", headers={"X-Commute": commute} if commute else {})
        self.assertEqual(response.status_code, 200, response.data)
        return [incident["incident_no"] for incident in response.get_json()]

    def test_feed_keeps_what_affects_the_commute_now(self):
        self.add("north", "I805 N / Governor No")
        self.add("south", "I805 S / Governor No")
        self.add("yesterday", "I805 N / Governor No", hours_ago=30, active=0)
        self.add("still-open", "I805 N / Governor No", hours_ago=30)
        self.assertEqual(self.feed(self.commute), ["north", "still-open"])
        # The plain feed shares neither the filter nor the cached answer.
        self.assertEqual(sorted(self.feed()), ["north", "south", "still-open", "yesterday"])
        self.assertEqual(self.feed(self.commute, "?limit=1"), ["north"])

    def test_feed_covers_every_commute_sent(self):
        self.add("north", "I805 N / Governor No")
        self.add("south", "I805 S / Governor No")
        self.add("elsewhere", "I15 N / Governor No")
        way_back = "{},{};{},{};I-805 S".format(*UC_SAN_DIEGO, *CHULA_VISTA)
        self.assertEqual(self.feed(way_back), ["south"])
        for both in (f"{self.commute}~{way_back}", f"{way_back}~{self.commute}", "~".join([self.commute, way_back, way_back])):
            self.assertEqual(sorted(self.feed(both)), ["north", "south"])
        self.assertEqual(self.feed(self.commute), ["north"])

    def test_commute_returns_lines_for_the_map(self):
        options = self.client.post("/api/commute", json={"from": CHULA_VISTA, "to": UC_SAN_DIEGO}).get_json()
        self.assertEqual(set(options[0]), {"roads", "miles", "line"})
        self.assertLess(options[0]["line"][0][0], -117)
        self.assertEqual(self.client.post("/api/commute", json={"from": DOWNTOWN, "to": DOWNTOWN}).get_json(), [])

    def test_bad_input_is_refused(self):
        for body in (None, [], {}, {"from": [1, 2], "to": [3, 4]}, {"from": "x", "to": CHULA_VISTA}, {"from": ["nan", 1], "to": CHULA_VISTA}):
            self.assertEqual(self.client.post("/api/commute", json=body).status_code, 400, body)
        for body in (None, {}, {"text": 5}, {"text": "x" * 101}):
            self.assertEqual(self.client.post("/api/places", json=body).status_code, 400, body)
        for header in ("x", "1,2;3,4;0", "32.7,-117.1;32.8;0", "32.7,-117.1;32.8,-117.2", "32.7,-117.1;32.7,-117.1;0",
                       f"{self.commute}~", f"{self.commute}~x", "~".join([self.commute] * 6)):
            self.assertEqual(self.client.get("/api/incidents", headers={"X-Commute": header}).status_code, 400, header)

    def test_new_routes_are_limited_but_a_planned_commute_keeps_updating(self):
        routes._rate_limiter._hits.clear()
        with patch.object(routes, "API_ROUTE_RATE_LIMIT", "1 per minute"):
            first = self.client.post("/api/commute", json={"from": PACIFIC_BEACH, "to": UC_SAN_DIEGO})
            second = self.client.post("/api/commute", json={"from": PACIFIC_BEACH, "to": CHULA_VISTA})
            self.assertEqual((first.status_code, second.status_code), (200, 429))
            self.assertEqual(self.client.get("/api/incidents", headers={"X-Commute": self.commute}).status_code, 200)


if __name__ == "__main__":
    unittest.main()
