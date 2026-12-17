import os
import tempfile
import unittest
from unittest.mock import patch

from backend import geocoding
from backend.street_index import StreetIndex, meters, street_key


class StreetKeyTests(unittest.TestCase):
    def test_feed_spellings_share_one_key(self):
        for spellings in (
            ("03RD AVE", "3rd Ave", "3RD AVENUE"),
            ("W ASH ST W", "W ASH ST", "West Ash St"),
            ("INTERSTATE 5 SB", "I-5 SB", "I 5 SB", "SB 5"),
            ("STATE ROUTE 67", "SR 67", "SR-67"),
            ("PALM (SB) AVE", "PALM AVE"),
            ("16TH SB ST", "16TH ST"),
            ("WOODLAND PKWY", "WOODLAND PKY"),
        ):
            self.assertEqual(len({street_key(name) for name in spellings}), 1, spellings)


class LocateTests(unittest.TestCase):
    """Expected positions come from Census and OpenStreetMap, not the road map."""

    def setUp(self):
        self.index = StreetIndex()

    def assertNear(self, place, community, expected, precision, within=150):
        found = self.index.locate(place, community)
        self.assertIsNotNone(found, place)
        self.assertLess(meters(found[:2], expected), within, place)
        self.assertEqual(found[2], precision, place)

    def test_blocks_and_corners(self):
        self.assertNear("14600 VIA FIESTA", "San Diego", (32.98920, -117.16394), "street")
        self.assertNear("9300 W HEANEY CIR", "SANTEE", (32.84576, -117.00260), "street")
        self.assertNear("700 CHAPARRAL LN", "ESCONDIDO", (33.10024, -117.05536), "street")
        self.assertNear("C St & 03rd Ave", "San Diego", (32.71676, -117.16202), "intersection")
        self.assertNear("17TH ST and G ST", "San Diego", (32.71264, -117.14911), "intersection")

    def test_between_two_cross_streets_lands_between_them(self):
        a = self.index.locate("F ST and 15TH ST", "San Diego")
        b = self.index.locate("F ST and 16TH ST", "San Diego")
        spot = self.index.locate("F ST and 15TH ST/16TH ST", "San Diego")
        self.assertAlmostEqual(meters(a[:2], spot[:2]), meters(b[:2], spot[:2]), delta=20)

    def test_south_bay_marker_picks_the_right_copy_of_a_street(self):
        self.assertGreater(self.index.locate("800 16TH ST", "San Diego")[0], 32.7)
        self.assertLess(self.index.locate("800 16TH (SB) ST", "San Diego")[0], 32.6)

    def test_freeway_crossing_without_a_shared_junction(self):
        self.assertNear("NOBEL DR & I-5", "San Diego", (32.8683, -117.2290), "intersection", 400)

    def test_coordinates_are_used_as_given(self):
        self.assertEqual(self.index.locate("33.268136, -116.955599", "VALLEY CENTER"), (33.268136, -116.955599, "street"))

    def test_unplaceable_text_is_refused(self):
        for place in ("(unknown)", "PRIVATE RD / PRIVATE DRWY", "1 NOWHERE ST", "", "&", "47TH ST and Dead End/Dead End"):
            self.assertIsNone(self.index.locate(place, "San Diego"), place)

    def test_missing_index_is_not_an_error(self):
        self.assertIsNone(StreetIndex("/nonexistent/streets.db").locate("3900 35TH ST", "San Diego"))


class GeocodeLocationTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.cache = geocoding.GeocodingCache(os.path.join(folder.name, "geo.db"))

    def geocode(self, query):
        return geocoding.geocode_location(query, self.cache, lambda *_: None)

    def test_road_map_beats_an_old_wrong_cache_entry_without_a_network_call(self):
        self.cache.set("3900 35TH ST, San Diego, CA", 32.6, -117.0, "approximate")
        with patch.object(geocoding.Nominatim, "geocode", side_effect=AssertionError("network")):
            result = self.geocode("3900 35TH ST, San Diego, CA")
        self.assertEqual(result["precision"], "street")
        self.assertGreater(result["Latitude"], 32.7)

    def test_failed_lookup_is_not_repeated_every_cycle(self):
        with patch.object(geocoding.Nominatim, "geocode", return_value=None) as lookup, \
                patch.object(geocoding.time, "sleep"):
            self.assertIsNone(self.geocode("1 NOWHERE ST, San Diego, CA"))
            asked = lookup.call_count
            self.assertIsNone(self.geocode("1 NOWHERE ST, San Diego, CA"))
        self.assertGreater(asked, 0)
        self.assertEqual(lookup.call_count, asked)


if __name__ == "__main__":
    unittest.main()
